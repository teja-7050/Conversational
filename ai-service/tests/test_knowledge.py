import difflib
import re
import sys
from pathlib import Path

import pytest

from app import knowledge
from app.text_te import clean

SAMPLES = Path(__file__).resolve().parents[2] / "sample-pdfs"
sys.path.insert(0, str(SAMPLES))
import make_samples  # noqa: E402


@pytest.mark.parametrize("name", make_samples.DOCS)
def test_pdf_text_is_extracted_accurately(name):
    """MuPDF still loses a rare "ు", so Telugu is held to 99% rather than 100%."""
    pages = knowledge.extract_pages((SAMPLES / f"{name}.pdf").read_bytes())
    sections = make_samples.DOCS[name][1]
    assert len(pages) == len(sections)
    for (heading, text), page in zip(sections, pages):
        expected = re.sub(r"\s+", " ", clean(f"{heading}. {text}"))
        actual = re.sub(r"\s+", " ", page)
        actual = actual[actual.index(heading + "."):]
        assert difflib.SequenceMatcher(None, expected, actual, autojunk=False).ratio() > 0.99
        assert actual.count(" ") == expected.count(" "), "words were split or joined"


def test_chunks_respect_the_size_and_overlap():
    chunks = knowledge.chunk_page(" ".join(f"ఇది {i} వ వాక్యం, ఇందులో కొంత సమాచారం ఉంది." for i in range(60)))
    assert len(chunks) > 2 and max(map(len, chunks)) <= 620
    assert chunks[1].split(".")[0] in chunks[0]


def test_bad_files_give_a_clear_error():
    with pytest.raises(knowledge.IngestError):
        knowledge.ingest("x.pdf", b"not a pdf")
