"""BGE-M3 dense embeddings through ONNX Runtime (int8, CPU)."""
import threading
from functools import lru_cache

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from . import config

DIMENSION = 1024
_lock = threading.Lock()


@lru_cache(maxsize=1)
def _load():
    folder = config.MODELS_DIR / "bge-m3"
    model_path = folder / "onnx" / "model_int8.onnx"
    if not model_path.exists():
        raise RuntimeError("The embedding model is missing. Run: python download_models.py")
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_truncation(1024)
    tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
    return tokenizer, ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])


def embed(texts: list[str], batch_size: int = 8) -> np.ndarray:
    """Return one L2-normalised vector per text, so a dot product is the cosine similarity."""
    with _lock:
        tokenizer, session = _load()
        wanted = {i.name for i in session.get_inputs()}
        vectors = []
        for start in range(0, len(texts), batch_size):
            batch = tokenizer.encode_batch(texts[start:start + batch_size])
            inputs = {"input_ids": np.array([b.ids for b in batch], dtype=np.int64),
                      "attention_mask": np.array([b.attention_mask for b in batch], dtype=np.int64)}
            hidden = session.run(None, {k: v for k, v in inputs.items() if k in wanted})[0]
            vectors.append(hidden[:, 0])  # BGE-M3 uses the first (CLS) token
    result = np.concatenate(vectors)
    return result / np.linalg.norm(result, axis=1, keepdims=True)
