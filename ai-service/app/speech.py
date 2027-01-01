"""Speech adapters: Deepgram / Sarvam for input, Chatterbox / Piper for output."""
import io
import threading
import wave
from functools import lru_cache

import httpx

from . import config
from .text_te import clean


class SpeechError(RuntimeError):
    """code is shown to the user through a translated message in the web app."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


# ------------------------------------------------------------------ speech to text

# Multilingual recognition sometimes writes a Telugu word partly in Kannada letters; the two Unicode blocks line up.
KANNADA_TO_TELUGU = {code: code - 0x80 for code in range(0x0C80, 0x0D00)}


def stt_ready() -> bool:
    return bool({"deepgram": config.DEEPGRAM_API_KEY, "sarvam": config.SARVAM_API_KEY}.get(config.STT_PROVIDER))


def transcribe(audio: bytes, mime: str, provider: str = config.STT_PROVIDER) -> dict:
    """Return {"text", "confidence"}; confidence is None when the provider does not report one."""
    mime = (mime or "audio/webm").split(";")[0]
    try:
        if provider == "deepgram":
            if not config.DEEPGRAM_API_KEY:
                raise SpeechError("stt_not_configured")
            # "multi", not "te": on our test clips "te" often stopped after the first word and turned
            # "95 thousand" into 950000, whatever the formatting options.
            reply = httpx.post("https://api.deepgram.com/v1/listen", content=audio, timeout=40,
                               params={"model": "nova-3", "language": "multi", "punctuate": "true"},
                               headers={"Authorization": f"Token {config.DEEPGRAM_API_KEY}", "Content-Type": mime})
            reply.raise_for_status()
            best = reply.json()["results"]["channels"][0]["alternatives"][0]
            text, confidence = best["transcript"], best.get("confidence")
        elif provider == "sarvam":
            if not config.SARVAM_API_KEY:
                raise SpeechError("stt_not_configured")
            reply = httpx.post("https://api.sarvam.ai/speech-to-text", timeout=40,
                               headers={"api-subscription-key": config.SARVAM_API_KEY},
                               files={"file": ("question." + mime.split("/")[-1], audio, mime)},
                               data={"model": "saaras:v4", "language_code": "te-IN", "mode": "transcribe"})
            reply.raise_for_status()
            text, confidence = reply.json()["transcript"], None
        else:
            raise SpeechError("stt_not_configured", f"Unknown STT_PROVIDER: {provider}")
    except httpx.HTTPStatusError as exc:
        raise SpeechError("stt_failed", f"{provider} returned {exc.response.status_code}: {exc.response.text[:300]}") from exc
    except httpx.HTTPError as exc:
        raise SpeechError("stt_failed", f"{provider}: {exc!r}") from exc
    text = clean(text.translate(KANNADA_TO_TELUGU))
    if not text or (confidence is not None and confidence < config.STT_MIN_CONFIDENCE):
        raise SpeechError("stt_unclear")
    return {"text": text, "confidence": confidence}


# ------------------------------------------------------------------ text to speech

_piper_lock = threading.Lock()


def tts_engine() -> str:
    return "chatterbox" if config.CHATTERBOX_URL else "piper"


@lru_cache(maxsize=1)
def _piper():
    from piper import PiperVoice
    path = next((config.MODELS_DIR / "piper").rglob("*.onnx"), None)
    if path is None:
        raise SpeechError("tts_failed", "The local voice is missing. Run: python download_models.py")
    return PiperVoice.load(str(path))


def synthesize(spoken_text: str) -> bytes:
    """Return WAV bytes for text already passed through text_te.to_spoken."""
    if config.CHATTERBOX_URL:
        try:
            reply = httpx.post(f"{config.CHATTERBOX_URL}/synthesize", json={"text": spoken_text}, timeout=300,
                               headers={"X-API-Key": config.CHATTERBOX_KEY})
            reply.raise_for_status()
            return reply.content
        except httpx.HTTPError as exc:
            raise SpeechError("tts_failed", f"Chatterbox service: {exc!r}") from exc
    buffer = io.BytesIO()
    with _piper_lock, wave.open(buffer, "wb") as wav:
        _piper().synthesize_wav(spoken_text, wav)
    return buffer.getvalue()


def wav_seconds(data: bytes) -> float:
    with wave.open(io.BytesIO(data)) as wav:
        return wav.getnframes() / wav.getframerate()
