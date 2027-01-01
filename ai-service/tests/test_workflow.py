"""The corrective loops, tested with scripted agents instead of a language model."""
import pytest

from app import agents, config, llm, workflow

PASSAGE = {"doc_id": "d", "file": "fees.pdf", "page": 1, "text": "ట్యూషన్ ఫీజు 85,000 రూపాయలు.", "score": 0.8}
GOOD = "ట్యూషన్ ఫీజు 85,000 రూపాయలు."


@pytest.fixture
def run(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "test")

    def _run(question="ఫీజు ఎంత?", drafts=(GOOD,), verdicts=("pass",), searches=([PASSAGE],), session="s" * 20):
        drafts, verdicts, searches, prompts = list(drafts), list(verdicts), list(searches), []

        def fake_llm(system, user, max_tokens=0):
            prompts.append(user)
            if "query understanding agent" in system:
                return {"intent": "question", "rewritten_query": question}
            if "different search query" in system:
                return {"rewritten_query": "కొత్త ప్రశ్న"}
            if "answering agent" in system:
                draft = drafts.pop(0)
                return {"sufficient": bool(draft), "answer": draft, "sources": [1]}
            return {"verdict": verdicts.pop(0), "reason": "r"}

        monkeypatch.setattr(llm, "ask_json", fake_llm)
        monkeypatch.setattr(agents.knowledge, "search", lambda q: searches.pop(0))
        path = []
        for node, _, state in workflow.run_turn(session, question):
            path.append(node)
        return path, state, prompts

    yield _run
    workflow.forget("s" * 20)


def test_normal_path_cites_the_source(run):
    path, state, _ = run()
    assert path == ["load_memory", "understand_query", "retrieve", "generate", "validate", "accept", "update_memory"]
    assert state["answer"] == GOOD and state["citations"][0]["page"] == 1


def test_invented_number_is_regenerated(run):
    path, state, prompts = run(drafts=["ఫీజు 90,000 రూపాయలు.", GOOD])
    assert path.count("generate") == 2 and "regenerate" in path and "rewrite_query" not in path
    assert state["answer"] == GOOD and state["retry_count"] == 1
    assert any("90000" in p for p in prompts), "the second attempt must be told what was wrong"


def test_missing_evidence_rewrites_the_query(run):
    path, state, _ = run(searches=[[], [PASSAGE]])
    assert path[2:5] == ["retrieve", "rewrite_query", "retrieve"]
    assert state["outcome"] == "answered"


def test_retries_are_bounded_and_end_in_fallback(run):
    path, state, _ = run(drafts=[GOOD] * 3, verdicts=["not_grounded"] * 3)
    assert path.count("generate") == config.MAX_RETRIES + 1
    assert state["outcome"] == "fallback" and state["answer"] == workflow.FALLBACK and not state["citations"]


def test_empty_knowledge_base_falls_back(run):
    _, state, _ = run(searches=[[]] * 3)
    assert state["outcome"] == "fallback"


def test_english_answer_is_rejected(run):
    _, state, _ = run(drafts=["The fee is 85,000 rupees.", GOOD])
    assert state["answer"] == GOOD and state["retry_count"] == 1


def test_greeting_skips_retrieval(run):
    path, state, _ = run(question="నమస్కారం!")
    assert "retrieve" not in path and state["outcome"] == "greeting"


def test_memory_reaches_the_next_turn(run):
    run()
    _, state, prompts = run(question="మరి హాస్టల్?")
    assert [t["question"] for t in state["history"]] == ["ఫీజు ఎంత?"]
    assert GOOD in prompts[0] and state["retry_count"] == 0


def test_totals_of_document_amounts_are_allowed():
    passages = [PASSAGE, {**PASSAGE, "text": "హాస్టల్ ఫీజు 95,000 రూపాయలు."}]
    assert agents.check_rules("మొత్తం ఎంత?", "మొత్తం 1,80,000 రూపాయలు.", passages) is None
    assert agents.check_rules("మొత్తం ఎంత?", "మొత్తం 1,90,000 రూపాయలు అవుతుంది.", passages)[0] == "not_grounded"
