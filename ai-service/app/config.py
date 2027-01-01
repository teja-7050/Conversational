"""All settings in one place. Values come from environment variables or the project's .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

SERVICE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(SERVICE_DIR.parent / ".env")


def _get(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip() or default


DATA_DIR = Path(_get("DATA_DIR", str(SERVICE_DIR / "data")))
MODELS_DIR = Path(_get("MODELS_DIR", str(SERVICE_DIR / "models")))
UPLOADS_DIR = DATA_DIR / "uploads"
AUDIO_DIR = DATA_DIR / "audio"
DB_PATH = DATA_DIR / "app.db"
CHECKPOINT_PATH = DATA_DIR / "checkpoints.db"
for _folder in (UPLOADS_DIR, AUDIO_DIR):
    _folder.mkdir(parents=True, exist_ok=True)

# Shared secret between the Node server and this service.
INTERNAL_KEY = _get("INTERNAL_KEY")

ORG_NAME = _get("ORG_NAME", "డెమో ఇంజనీరింగ్ కాలేజ్")

# Language model: any OpenAI-compatible endpoint. Empty key = offline extractive mode.
LLM_BASE_URL = _get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
LLM_MODEL = _get("LLM_MODEL", "deepseek-flash")
LLM_API_KEY = _get("LLM_API_KEY")

# Speech to text
STT_PROVIDER = _get("STT_PROVIDER", "deepgram").lower()
DEEPGRAM_API_KEY = _get("DEEPGRAM_API_KEY")
SARVAM_API_KEY = _get("SARVAM_API_KEY")
STT_MIN_CONFIDENCE = float(_get("STT_MIN_CONFIDENCE", "0.45"))

# Text to speech: Chatterbox if its URL is set ("local" = on this computer), otherwise the small Piper voice.
CHATTERBOX_URL = _get("CHATTERBOX_URL").rstrip("/")
CHATTERBOX_KEY = _get("CHATTERBOX_KEY")
if CHATTERBOX_URL == "local":
    CHATTERBOX_URL, CHATTERBOX_KEY = f"http://127.0.0.1:{_get('TTS_PORT', '8100')}", INTERNAL_KEY

# Retrieval (Table 1.2 of the report)
QDRANT_URL = _get("QDRANT_URL")  # empty = embedded Qdrant in DATA_DIR
CHUNK_CHARS = int(_get("CHUNK_CHARS", "600"))
CHUNK_OVERLAP = int(_get("CHUNK_OVERLAP", "120"))
TOP_K = int(_get("TOP_K", "4"))
RELEVANCE_THRESHOLD = float(_get("RELEVANCE_THRESHOLD", "0.47"))

# Conversation
MAX_RETRIES = int(_get("MAX_RETRIES", "2"))
HISTORY_TURNS = int(_get("HISTORY_TURNS", "5"))
