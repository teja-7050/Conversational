"""Measure retrieval and end-to-end answers on questions.json (Table 3.1 of the report).

Run from the project folder, with the app stopped:
    ai-service/.venv/Scripts/python evaluation/run_eval.py

It uses a temporary knowledge base holding only the sample PDFs, so your own data is not touched.
"""
import json
import os
import statistics
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ai-service"))
sys.stdout.reconfigure(encoding="utf-8")
temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATA_DIR"] = temp.name
os.environ["QDRANT_URL"] = ""

from app import config, knowledge, llm, workflow  # noqa: E402


def squash(text: str) -> str:
    return text.replace(",", "").replace(" ", "")


def main() -> None:
    for pdf in sorted((ROOT / "sample-pdfs").glob("*.pdf")):
        knowledge.ingest(pdf.name, pdf.read_bytes())
    questions = json.loads((ROOT / "evaluation" / "questions.json").read_text(encoding="utf-8"))
    rows = []
    for item in questions:
        answerable = item.get("answerable", True)
        hits = knowledge.search(item["q"], threshold=-1)
        rank = next((i for i, h in enumerate(hits, 1)
                     if (h["file"], h["page"]) == (item.get("file"), item.get("page"))), None)
        start = time.perf_counter()
        for _, _, state in workflow.run_turn(uuid.uuid4().hex, item["q"]):
            pass
        correct = (state["outcome"] == "answered" and squash(item["expect"]) in squash(state["answer"])
                   if answerable else state["outcome"] in ("fallback", "out_of_scope"))
        rows.append({"question": item["q"], "answerable": answerable, "needs_llm": item.get("needs_llm", False),
                     "rank": rank, "top_score": hits[0]["score"], "outcome": state["outcome"],
                     "retries": state["retry_count"], "correct": correct,
                     "seconds": round(time.perf_counter() - start, 2), "answer": state["answer"]})
        print(f"{'ok ' if correct else 'BAD'} rank={rank} top={hits[0]['score']:.3f} {state['outcome']:<9} "
              f"{rows[-1]['seconds']:>5}s  {item['q']}\n      {state['answer']}")

    known = [r for r in rows if r["answerable"]]
    unknown = [r for r in rows if not r["answerable"]]
    summary = {
        "language_model": config.LLM_MODEL if llm.ready() else "offline mode (quoted sentences)",
        "questions": len(rows), "top_k": config.TOP_K, "threshold": config.RELEVANCE_THRESHOLD,
        "hit_rate_at_1": round(sum(r["rank"] == 1 for r in known) / len(known), 3),
        f"hit_rate_at_{config.TOP_K}": round(sum(bool(r["rank"]) for r in known) / len(known), 3),
        "mrr": round(sum(1 / r["rank"] for r in known if r["rank"]) / len(known), 3),
        "answer_accuracy": round(sum(r["correct"] for r in known) / len(known), 3),
        "correct_refusals": round(sum(r["correct"] for r in unknown) / len(unknown), 3),
        "average_retries": round(statistics.mean(r["retries"] for r in rows), 2),
        "median_seconds_without_speech": round(statistics.median(r["seconds"] for r in rows), 2),
    }
    print("\n" + json.dumps(summary, indent=2, ensure_ascii=False))
    (ROOT / "evaluation" / "results.json").write_text(
        json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
