"""Download the models that run on this machine (about 650 MB) into ai-service/models."""
from pathlib import Path

from huggingface_hub import hf_hub_download

MODELS = Path(__file__).resolve().parent / "models"
VOICE = "te/te_IN/padmavathi/medium/te_IN-padmavathi-medium.onnx"

FILES = [
    ("Xenova/bge-m3", "onnx/model_int8.onnx", "bge-m3"),
    ("Xenova/bge-m3", "tokenizer.json", "bge-m3"),
    ("rhasspy/piper-voices", VOICE, "piper"),
    ("rhasspy/piper-voices", VOICE + ".json", "piper"),
]

if __name__ == "__main__":
    for repo, filename, folder in FILES:
        print(f"{repo}/{filename}", flush=True)
        hf_hub_download(repo, filename, local_dir=MODELS / folder)
    print("Models are ready in", MODELS)
