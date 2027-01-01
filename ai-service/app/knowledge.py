"""PDF ingestion (extract, clean, chunk, embed, index) and retrieval."""
import hashlib
import re
import threading
import uuid
from collections import Counter

import pymupdf
from qdrant_client import QdrantClient, models

from . import config, store
from .embeddings import DIMENSION, embed
from .text_te import TELUGU, clean, split_sentences

COLLECTION = "documents"
_lock = threading.Lock()


class IngestError(ValueError):
    """A problem with the uploaded file that the administrator can act on."""


def _connect() -> QdrantClient:
    if config.QDRANT_URL:
        client = QdrantClient(url=config.QDRANT_URL)
    else:
        client = QdrantClient(path=str(config.DATA_DIR / "qdrant"), force_disable_check_same_thread=True)
    if not client.collection_exists(COLLECTION):
        client.create_collection(COLLECTION, vectors_config=models.VectorParams(
            size=DIMENSION, distance=models.Distance.COSINE))
    return client


_client = _connect()


def extract_pages(pdf: bytes) -> list[str]:
    try:
        doc = pymupdf.open(stream=pdf, filetype="pdf")
    except Exception as exc:
        raise IngestError("This file could not be opened as a PDF.") from exc
    with doc:
        if doc.needs_pass:
            raise IngestError("This PDF is password protected. Upload an unlocked copy.")
        pages = [[clean(line) for line in _page_text(page).splitlines()] for page in doc]

    # Lines repeated on most pages are running headers or footers.
    def key(line: str) -> str:
        return re.sub(r"\d+", "#", line)

    counts = Counter(k for lines in pages for k in {key(l) for l in lines if l})
    repeated = {k for k, n in counts.items() if len(pages) >= 3 and n >= 0.6 * len(pages)}
    return [_join_wrapped([l for l in lines if key(l) not in repeated]) for lines in pages]


def _page_text(page: pymupdf.Page) -> str:
    """Page text with the pieces of each printed row joined back together.

    MuPDF breaks lines inside Telugu conjuncts ("ప్ర" + "తి"). Pieces on the same baseline are one
    row, and a space is added only where there is a visible gap between them. Inside Telugu words
    MuPDF reports a false gap of 0.9 em, so there the gap must be wider (a table column).
    """
    rows = []
    for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
        baseline = right = None
        for line in block["lines"]:
            spans = line["spans"]
            if not spans:
                continue
            text, size, y = "".join(s["text"] for s in spans), spans[0]["size"], spans[0]["origin"][1]
            if baseline is not None and abs(y - baseline) < 0.2 * size:
                inside_word = TELUGU.match(rows[-1][-1:]) and TELUGU.match(text)
                gap = line["bbox"][0] - right
                rows[-1] += (" " if gap > (1.2 if inside_word else 0.2) * size else "") + text
            else:
                rows.append(text)
            baseline, right = y, line["bbox"][2]
        rows.append("")
    return "\n".join(rows)


def _join_wrapped(lines: list[str]) -> str:
    """Undo line wrapping: a line continues unless the previous one ended a sentence or a block."""
    text = ""
    for line in lines:
        if not line:
            text += "\n"
        elif not text or text.endswith("\n"):
            text += line
        elif re.search(r"[.!?:।]$", text) or re.match(r"(?:[•\-*]|\d+[.)])\s*", line):
            text += "\n" + line
        else:
            text += " " + line
    return re.sub(r"\n{2,}", "\n", text).strip()


def chunk_page(text: str) -> list[str]:
    """Group whole sentences into chunks of about CHUNK_CHARS, repeating the last ones as overlap."""
    chunks, current = [], []
    for sentence in split_sentences(text):
        for piece in (sentence[i:i + config.CHUNK_CHARS] for i in range(0, len(sentence), config.CHUNK_CHARS)):
            if current and len(" ".join(current)) + len(piece) > config.CHUNK_CHARS:
                chunks.append(" ".join(current))
                overlap = []
                while current and len(" ".join([current[-1], *overlap])) <= config.CHUNK_OVERLAP:
                    overlap.insert(0, current.pop())
                current = overlap
            current.append(piece)
    if current:
        chunks.append(" ".join(current))
    return chunks


def ingest(name: str, pdf: bytes) -> dict:
    digest = hashlib.sha256(pdf).hexdigest()
    with _lock:
        if existing := store.find_document(sha256=digest):
            raise IngestError(f"This PDF is already in the knowledge base as “{existing['name']}”.")
        doc = _index(uuid.uuid4().hex, name, digest, pdf)
        (config.UPLOADS_DIR / f"{doc['id']}.pdf").write_bytes(pdf)
        store.add_document(doc)
        return doc


def _index(doc_id: str, name: str, digest: str, pdf: bytes) -> dict:
    pages = extract_pages(pdf)
    chunks = [(number, text) for number, page in enumerate(pages, 1) for text in chunk_page(page)]
    if not chunks:
        raise IngestError("No text was found. This looks like a scanned PDF, which needs OCR first.")
    vectors = embed([f"{name}\n{text}" for _, text in chunks])
    _client.upsert(COLLECTION, wait=True, points=[
        models.PointStruct(id=str(uuid.uuid4()), vector=vector.tolist(), payload={
            "doc_id": doc_id, "file": name, "page": page, "chunk": i, "text": text})
        for i, ((page, text), vector) in enumerate(zip(chunks, vectors))])
    return {"id": doc_id, "name": name, "sha256": digest, "pages": len(pages), "chunks": len(chunks)}


def _delete_vectors(doc_id: str) -> None:
    _client.delete(COLLECTION, wait=True, points_selector=models.FilterSelector(filter=models.Filter(
        must=[models.FieldCondition(key="doc_id", match=models.MatchValue(value=doc_id))])))


def remove(doc_id: str) -> bool:
    with _lock:
        if not store.find_document(id=doc_id):
            return False
        _delete_vectors(doc_id)
        store.delete_document(doc_id)
        (config.UPLOADS_DIR / f"{doc_id}.pdf").unlink(missing_ok=True)
        return True


def reindex(doc_id: str) -> dict | None:
    """Rebuild a document's vectors, for example after changing the chunk size."""
    with _lock:
        if not (doc := store.find_document(id=doc_id)):
            return None
        pdf = (config.UPLOADS_DIR / f"{doc_id}.pdf").read_bytes()
        _delete_vectors(doc_id)
        doc = _index(doc_id, doc["name"], doc["sha256"], pdf)
        store.add_document(doc)
        return doc


def search(query: str, top_k: int = config.TOP_K, threshold: float = config.RELEVANCE_THRESHOLD) -> list[dict]:
    vector = embed([query])[0].tolist()
    with _lock:
        hits = _client.query_points(COLLECTION, query=vector, limit=top_k, score_threshold=threshold).points
    return [{**hit.payload, "score": round(hit.score, 4)} for hit in hits]
