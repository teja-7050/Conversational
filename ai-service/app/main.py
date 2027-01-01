"""FastAPI service. It is private: only the Node server, which holds INTERNAL_KEY, may call it."""
import json
import logging
import re
import secrets
import time
from contextlib import asynccontextmanager
from typing import Annotated, Iterator

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, StreamingResponse

from . import config, embeddings, knowledge, llm, speech, store, workflow
from .text_te import clean, split_for_speech, to_spoken

log = logging.getLogger("uvicorn.error")
MAX_AUDIO, MAX_PDF, MAX_QUESTION = 10 * 2**20, 25 * 2**20, 500
AUDIO_LIFETIME = 3600  # seconds


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not config.INTERNAL_KEY:
        raise RuntimeError("INTERNAL_KEY is not set. Run `npm run setup` in the project folder first.")
    await run_in_threadpool(embeddings.embed, ["వేడెక్కడం"])  # load the model before the first question
    yield


def only_node_server(x_internal_key: Annotated[str, Header()] = "") -> None:
    if not secrets.compare_digest(x_internal_key.encode(), config.INTERNAL_KEY.encode()):
        raise HTTPException(401, "Unauthorised")


app = FastAPI(title="Telugu assistant AI service", lifespan=lifespan)
private = [Depends(only_node_server)]


@app.get("/health")
def health():
    return {"ok": True, "org": config.ORG_NAME, "llm": config.LLM_MODEL if llm.ready() else "offline",
            "stt": config.STT_PROVIDER if speech.stt_ready() else None, "tts": speech.tts_engine(),
            "documents": len(store.documents())}


# ------------------------------------------------------------------ conversation

def _turn_events(session_id: str, text: str, audio: bytes | None, mime: str, speak: bool) -> Iterator[dict]:
    timings: dict[str, float] = {}
    started = last = time.perf_counter()

    def lap(stage: str) -> None:
        nonlocal last
        now = time.perf_counter()
        timings[stage] = round(timings.get(stage, 0) + now - last, 3)
        last = now

    if audio is not None:
        text = speech.transcribe(audio, mime)["text"]
        lap("stt")
        yield {"type": "transcript", "text": text}

    state: dict = {}
    for node, update, state in workflow.run_turn(session_id, text):
        lap(node)
        event = {"type": "stage", "stage": node}
        if node in ("understand_query", "rewrite_query"):
            event["detail"] = update["rewritten_query"]
        elif node == "retrieve":
            event["detail"] = len(update["passages"])
        elif node == "validate":
            event["detail"] = update["verdict"]
        yield event
    yield {"type": "answer", **{k: state[k] for k in ("turn_id", "answer", "outcome", "citations")},
           "retries": state["retry_count"]}

    if speak:
        try:
            audio_seconds = 0.0
            for i, sentence in enumerate(split_for_speech(state["answer"])):
                wav = speech.synthesize(to_spoken(sentence))
                audio_seconds += speech.wav_seconds(wav)
                name = f"{state['turn_id']}-{i}.wav"
                (config.AUDIO_DIR / name).write_bytes(wav)
                lap("tts")
                if i == 0:
                    timings["first_audio"] = round(time.perf_counter() - started, 3)
                yield {"type": "audio", "name": name}
            timings["audio_seconds"] = round(audio_seconds, 3)
            timings["rtf"] = round(timings["tts"] / audio_seconds, 3) if audio_seconds else 0
        except Exception:  # the written answer is still useful without a voice
            log.exception("Speech synthesis failed")
            yield {"type": "error", "code": "tts_failed"}
    timings["total"] = round(time.perf_counter() - started, 3)
    store.update_timings(state["turn_id"], timings)
    yield {"type": "done", "timings": timings}


def _remove_old_audio() -> None:
    for file in config.AUDIO_DIR.glob("*.wav"):
        if time.time() - file.stat().st_mtime > AUDIO_LIFETIME:
            file.unlink(missing_ok=True)


@app.post("/turn", dependencies=private)
async def turn(session_id: Annotated[str, Query(pattern=r"^[\w-]{16,64}$")], text: Annotated[str, Form()] = "",
               speak: Annotated[bool, Form()] = True, audio: Annotated[UploadFile | None, File()] = None):
    """Stream one conversational turn as newline-delimited JSON events."""
    text = clean(text)
    sound = await audio.read(MAX_AUDIO + 1) if audio else None
    if sound is not None and len(sound) > MAX_AUDIO:
        raise HTTPException(413, "The recording is too long.")
    if not text and not sound:
        raise HTTPException(422, "Send a question as text or audio.")
    if len(text) > MAX_QUESTION:
        raise HTTPException(422, f"Questions can be at most {MAX_QUESTION} characters.")
    await run_in_threadpool(_remove_old_audio)

    def stream() -> Iterator[str]:
        try:
            for event in _turn_events(session_id, text, sound, audio.content_type if audio else "", speak):
                yield json.dumps(event, ensure_ascii=False) + "\n"
        except speech.SpeechError as exc:
            log.warning("Speech: %s", exc)
            yield json.dumps({"type": "error", "code": exc.code}) + "\n"
        except llm.LLMError as exc:
            log.error("Language model: %s", exc)
            yield json.dumps({"type": "error", "code": "llm_failed"}) + "\n"
        except Exception:
            log.exception("Turn failed")
            yield json.dumps({"type": "error", "code": "failed"}) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")


@app.get("/history/{session_id}", dependencies=private)
def history(session_id: str):
    fields = ("id", "question", "answer", "outcome", "citations", "retries")
    return [{k: t[k] for k in fields} for t in store.recent_turns(session_id, 50)]


@app.delete("/history/{session_id}", dependencies=private, status_code=204)
def forget(session_id: str):
    workflow.forget(session_id)


@app.get("/audio/{name}", dependencies=private)
def audio_file(name: str):
    path = config.AUDIO_DIR / name
    if not re.fullmatch(r"[0-9a-f]{32}-\d+\.wav", name) or not path.exists():
        raise HTTPException(404, "Audio not found")
    return FileResponse(path, media_type="audio/wav")


# ------------------------------------------------------------------ knowledge base and logs

@app.get("/documents", dependencies=private)
def list_documents():
    return [{k: d[k] for k in ("id", "name", "pages", "chunks", "added_at")} for d in store.documents()]


@app.post("/documents", dependencies=private, status_code=201)
async def add_document(file: UploadFile):
    pdf = await file.read(MAX_PDF + 1)
    if len(pdf) > MAX_PDF:
        raise HTTPException(413, "PDFs can be at most 25 MB.")
    name = re.sub(r"[\\/\x00-\x1f]", "_", file.filename or "document.pdf")[:150]
    try:
        return await run_in_threadpool(knowledge.ingest, name, pdf)
    except knowledge.IngestError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/documents/{doc_id}/file", dependencies=private)
def document_file(doc_id: str):
    if not (doc := store.find_document(id=doc_id)):
        raise HTTPException(404, "Document not found")
    return FileResponse(config.UPLOADS_DIR / f"{doc['id']}.pdf", media_type="application/pdf",
                        filename=doc["name"], content_disposition_type="inline")


@app.post("/documents/{doc_id}/reindex", dependencies=private)
def reindex_document(doc_id: str):
    if not (doc := knowledge.reindex(doc_id)):
        raise HTTPException(404, "Document not found")
    return doc


@app.delete("/documents/{doc_id}", dependencies=private, status_code=204)
def delete_document(doc_id: str):
    if not knowledge.remove(doc_id):
        raise HTTPException(404, "Document not found")


@app.get("/turns", dependencies=private)
def turns():
    return store.all_turns()
