"""Compares the meaning of two sentences with a small model that runs on this computer. No internet is used.

scripts/get_word_model.py fetches it once. Without it the word rules still work, and the game says so on /api/demo.
"""

from __future__ import annotations

import logging
import os
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np

log = logging.getLogger("chanakya")
FOLDER = Path(os.environ.get("CHANAKYA_WORD_MODEL", Path(__file__).resolve().parents[2] / "models" / "minilm"))
_lock = threading.Lock()


@lru_cache(maxsize=1)
def _load():
    if not (FOLDER / "model.onnx").exists():
        log.warning("The word model is not here (%s). Word rules only.", FOLDER)
        return None
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(FOLDER / "tokenizer.json"))
    tokenizer.enable_truncation(128)
    tokenizer.no_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    return tokenizer, ort.InferenceSession(str(FOLDER / "model.onnx"), options, providers=["CPUExecutionProvider"])


def ready() -> bool:
    return _load() is not None


@lru_cache(maxsize=8192)
def _vector(text: str) -> np.ndarray:
    tokenizer, session = _load()
    enc = tokenizer.encode(text)
    ids = np.array([enc.ids], dtype=np.int64)
    mask = np.ones_like(ids)
    with _lock:
        out = session.run(None, {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
    v = out[0].mean(0)
    return v / np.linalg.norm(v)


def closeness(text: str, others: list[str]) -> float:
    """1.0 is the same meaning, 0 is nothing in common. -1 when there is no model."""
    if not others or not ready():
        return -1.0
    v = _vector(text)
    return max(float(v @ _vector(o)) for o in others)
