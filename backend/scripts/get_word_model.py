"""Fetches the small word model once (about 80 MB) and checks that it is the right one. Standard library only."""

from __future__ import annotations

import hashlib
import io
import sys
import tarfile
import urllib.request
from pathlib import Path

URL = "https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz"
FOLDER = Path(__file__).resolve().parents[1] / "models" / "minilm"
WANT = {
    "model.onnx": "4f148ba8ae9c2c7fbee4af2b132db8d06c6a6545b47fc83bbb98c3d22b8393e6",
    "tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
}


def right(name: str, data: bytes) -> bool:
    return hashlib.sha256(data).hexdigest() == WANT[name]


def main() -> int:
    if all((FOLDER / n).exists() and right(n, (FOLDER / n).read_bytes()) for n in WANT):
        print("The word model is here.")
        return 0
    print("Fetching the word model, about 80 MB ...")
    with urllib.request.urlopen(URL, timeout=60) as answer:  # noqa: S310
        packed = answer.read()
    FOLDER.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(packed)) as tar:
        for name in WANT:
            member = next(m for m in tar.getmembers() if m.isfile() and Path(m.name).name == name)
            data = tar.extractfile(member).read()
            if not right(name, data):
                print(f"{name} is not the file we expect. Nothing was saved.")
                return 1
            (FOLDER / name).write_bytes(data)
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
