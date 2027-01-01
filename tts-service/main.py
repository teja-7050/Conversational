"""Chatterbox Telugu voice service, based on tts_gpu.ipynb. Runs on this computer's CPU or on a GPU server.

On this computer `npm start` starts it when CHATTERBOX_URL=local.
On a server:  TTS_API_KEY=<secret> REFERENCE_VOICE=/path/voice.wav uvicorn main:app --host 0.0.0.0 --port 8100

REFERENCE_VOICE is optional. Use 6 to 15 seconds of clean speech from someone who agreed to it:
the model only uses the first 10 seconds. Without it, Chatterbox's built-in voice speaks.
"""
import hashlib
import io
import logging
import os
import secrets
import threading
import time
import wave
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path
from typing import Annotated

import numpy as np
import torch
from chatterbox.models.t3.modules.t3_config import T3Config
from chatterbox.mtl_tts import SUPPORTED_LANGUAGES, ChatterboxMultilingualTTS
from fastapi import FastAPI, Header, HTTPException, Response
from huggingface_hub import snapshot_download
from pydantic import BaseModel, Field

log = logging.getLogger("uvicorn.error")
API_KEY = os.environ.get("TTS_API_KEY", "")
REFERENCE_VOICE = os.environ.get("REFERENCE_VOICE", "")
REPO = "shankarpandala/chatterbox-telugu"
REVISION = "d4341468c1738ea669ef096baccecc68cc8ba9f3"  # the version tested in the notebook
TELUGU_VOCABULARY = 2521
HERE = Path(__file__).resolve().parent
LOCAL_MODEL = HERE / "models" / "chatterbox-telugu"  # filled by `npm run setup:voice`

# On a CPU the vocoder is made about four times faster: fewer refinement steps, and a shorter piece of the
# reference voice. Do not quantize the speech model to 8 bits: it is no faster and it speaks nonsense.
ON_GPU = torch.cuda.is_available()
VOCODER_STEPS = 10 if ON_GPU else 4
CPU_REFERENCE_SECONDS = 3

# Finished sentences are kept, so a repeated answer is spoken at once.
CACHE = HERE / "cache"
CACHE_FILES = 500

_one_at_a_time = threading.Lock()
model: ChatterboxMultilingualTTS | None = None


def load_model() -> ChatterboxMultilingualTTS:
    # The Telugu checkpoint has a larger text vocabulary than stock Chatterbox.
    T3Config.multilingual = classmethod(lambda cls: cls(text_tokens_dict_size=TELUGU_VOCABULARY))
    SUPPORTED_LANGUAGES["te"] = "Telugu"
    device = "cuda" if ON_GPU else "cpu"
    if not ON_GPU:
        torch.set_num_threads(max(1, (os.cpu_count() or 2) // 2))  # physical cores
    folder = LOCAL_MODEL if LOCAL_MODEL.exists() else snapshot_download(REPO, revision=REVISION)
    loaded = ChatterboxMultilingualTTS.from_local(folder, device=device, t3_model="t3_mtl_te.safetensors")
    if REFERENCE_VOICE:
        # Prepared once, so every answer has the same voice and no time is spent on it per sentence.
        loaded.prepare_conditionals(REFERENCE_VOICE)
    if not ON_GPU:
        voice, tokens = loaded.conds.gen, CPU_REFERENCE_SECONDS * 25  # 25 speech tokens and 50 mel frames a second
        if voice["prompt_token"].shape[1] > tokens:
            voice["prompt_token"] = voice["prompt_token"][:, :tokens]
            voice["prompt_token_len"] = torch.tensor([tokens])
            voice["prompt_feat"] = voice["prompt_feat"][:, :2 * tokens]
    loaded.s3gen.inference = partial(loaded.s3gen.inference, n_cfm_timesteps=VOCODER_STEPS)
    log.info("Chatterbox Telugu is ready on %s", device)
    return loaded


@asynccontextmanager
async def lifespan(_: FastAPI):
    global model
    if not API_KEY:
        raise RuntimeError("Set TTS_API_KEY, and put the same value in CHATTERBOX_KEY in the project's .env")
    CACHE.mkdir(exist_ok=True)
    model = load_model()
    yield


def cache_file(text: str) -> Path:
    voice = f"{REFERENCE_VOICE}:{os.path.getmtime(REFERENCE_VOICE)}" if REFERENCE_VOICE else "built-in"
    return CACHE / (hashlib.sha256(f"{REVISION}|{VOCODER_STEPS}|{voice}|{text}".encode()).hexdigest() + ".wav")


def save(file: Path, data: bytes) -> None:
    part = file.with_suffix(".part")
    part.write_bytes(data)
    part.replace(file)
    for old in sorted(CACHE.glob("*.wav"), key=os.path.getmtime)[:-CACHE_FILES]:
        old.unlink(missing_ok=True)


app = FastAPI(title="Chatterbox Telugu", lifespan=lifespan)


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=600)


@app.get("/health")
def health():
    return {"ok": model is not None, "device": str(model.device) if model else None,
            "reference_voice": bool(REFERENCE_VOICE)}


@app.post("/synthesize")
def synthesize(speech: Speech, x_api_key: Annotated[str, Header()] = ""):
    if not secrets.compare_digest(x_api_key.encode(), API_KEY.encode()):
        raise HTTPException(401, "Wrong API key")
    saved = cache_file(speech.text)
    if saved.exists():
        return Response(saved.read_bytes(), media_type="audio/wav")
    with _one_at_a_time, torch.inference_mode():
        started = time.perf_counter()
        audio = model.generate(speech.text, language_id="te").squeeze(0).cpu().numpy()
        elapsed = time.perf_counter() - started
    seconds = len(audio) / model.sr
    log.info("%.1f s of speech in %.1f s (RTF %.2f)", seconds, elapsed, elapsed / max(seconds, 0.01))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(model.sr)
        wav.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    save(saved, buffer.getvalue())
    return Response(buffer.getvalue(), media_type="audio/wav")
