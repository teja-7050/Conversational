"""LangGraph workflow: shared state, conditional edges and bounded corrective loops.

load_memory -> understand_query -> retrieve -> generate -> validate -> update_memory
Failed checks go through rewrite_query or back to generate; after MAX_RETRIES the fallback answers.
"""
import sqlite3
import uuid
from typing import Iterator, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from . import agents, config, store

FALLBACK = "క్షమించండి, ఈ ప్రశ్నకు సరిపడా సమాచారం మా పత్రాలలో దొరకలేదు. దయచేసి కార్యాలయాన్ని సంప్రదించండి."
DIRECT_REPLIES = {
    "greeting": "నమస్కారం! {org} గురించి మీ ప్రశ్న అడగండి.",
    "thanks": "సంతోషం! ఇంకేమైనా తెలుసుకోవాలంటే అడగండి.",
    "unclear": "క్షమించండి, మీ ప్రశ్న నాకు స్పష్టంగా అర్థం కాలేదు. దయచేసి మరోసారి వివరంగా అడగండి.",
    "out_of_scope": "క్షమించండి, నేను {org} కు సంబంధించిన ప్రశ్నలకు మాత్రమే సమాధానం చెప్పగలను.",
}


class TurnState(TypedDict):
    turn_id: str
    session_id: str
    question: str
    history: list[dict]
    intent: str
    entities: list[str]
    rewritten_query: str
    passages: list[dict]
    draft: str
    sources: list[int]
    verdict: str
    reason: str
    feedback: str
    verdicts: list[dict]
    retry_count: int
    answer: str
    outcome: str  # answered | fallback | greeting | thanks | unclear | out_of_scope
    citations: list[dict]


def load_memory(state: TurnState) -> dict:
    return {"history": store.recent_turns(state["session_id"], config.HISTORY_TURNS)}


def regenerate(state: TurnState) -> dict:
    return {"retry_count": state["retry_count"] + 1}


def direct_reply(state: TurnState) -> dict:
    return {"answer": DIRECT_REPLIES[state["intent"]].format(org=config.ORG_NAME), "outcome": state["intent"]}


def fallback_response(state: TurnState) -> dict:
    return {"answer": FALLBACK, "outcome": "fallback", "citations": []}


def accept(state: TurnState) -> dict:
    used = state["sources"] or [1]
    citations, seen = [], set()
    for number in used:
        p = state["passages"][number - 1]
        if (p["doc_id"], p["page"]) not in seen:
            seen.add((p["doc_id"], p["page"]))
            citations.append({k: p[k] for k in ("doc_id", "file", "page", "text", "score")})
    return {"answer": state["draft"], "outcome": "answered", "citations": citations}


def update_memory(state: TurnState) -> dict:
    store.save_turn({"id": state["turn_id"], **{k: state[k] for k in (
        "session_id", "question", "rewritten_query", "answer", "outcome", "citations", "verdicts")},
        "retries": state["retry_count"], "timings": {}})
    return {}


def after_understanding(state: TurnState) -> str:
    return "retrieve" if state["intent"] == "question" else "direct_reply"


def after_retrieval(state: TurnState) -> str:
    if state["passages"]:
        return "generate"
    return "rewrite_query" if state["retry_count"] < config.MAX_RETRIES else "fallback_response"


def after_validation(state: TurnState) -> str:
    if state["verdict"] == "pass":
        return "accept"
    if state["retry_count"] >= config.MAX_RETRIES:
        return "fallback_response"
    return "rewrite_query" if state["verdict"] == "bad_evidence" else "regenerate"


def build(checkpointer=None):
    graph = StateGraph(TurnState)
    for name, node in {
        "load_memory": load_memory, "understand_query": agents.understand_query,
        "rewrite_query": agents.rewrite_query, "retrieve": agents.retrieve, "generate": agents.generate,
        "regenerate": regenerate, "validate": agents.validate, "accept": accept,
        "direct_reply": direct_reply, "fallback_response": fallback_response, "update_memory": update_memory,
    }.items():
        graph.add_node(name, node)
    graph.add_edge(START, "load_memory")
    graph.add_edge("load_memory", "understand_query")
    graph.add_conditional_edges("understand_query", after_understanding, ["retrieve", "direct_reply"])
    graph.add_conditional_edges("retrieve", after_retrieval, ["generate", "rewrite_query", "fallback_response"])
    graph.add_edge("rewrite_query", "retrieve")
    graph.add_edge("generate", "validate")
    graph.add_conditional_edges("validate", after_validation,
                                ["accept", "rewrite_query", "regenerate", "fallback_response"])
    graph.add_edge("regenerate", "generate")
    for name in ("accept", "direct_reply", "fallback_response"):
        graph.add_edge(name, "update_memory")
    graph.add_edge("update_memory", END)
    return graph.compile(checkpointer=checkpointer)


_checkpointer = SqliteSaver(sqlite3.connect(config.CHECKPOINT_PATH, check_same_thread=False))
_graph = build(_checkpointer)


def run_turn(session_id: str, question: str) -> Iterator[tuple[str, dict, dict]]:
    """Run one turn, yielding (finished node, its update, state so far)."""
    state = dict(turn_id=uuid.uuid4().hex, session_id=session_id, question=question, history=[], intent="",
                 entities=[], rewritten_query="", passages=[], draft="", sources=[], verdict="", reason="",
                 feedback="", verdicts=[], retry_count=0, answer="", outcome="", citations=[])
    settings = {"configurable": {"thread_id": session_id}}
    for event in _graph.stream(state, settings, stream_mode="updates"):
        for node, update in event.items():
            state.update(update or {})
            yield node, update or {}, state


def forget(session_id: str) -> None:
    store.delete_session(session_id)
    _checkpointer.delete_thread(session_id)
