"""Download a pinned multilingual encoder, checking both files before use."""

import hashlib
import shutil
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent / ".models"
BASE = "https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/2c4055b12046f11709e9df2c122e59ffbdc2f900/"
FILES = {
    "tokenizer.json": "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441",
    "onnx/model_quantized.onnx": "66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc",
}


def valid(path, digest):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == digest


def install():
    ROOT.mkdir(exist_ok=True)
    for name, digest in FILES.items():
        path = ROOT / Path(name).name
        if not valid(path, digest):
            print("Downloading", name)
            tmp = path.with_suffix(".part")
            with urlopen(BASE + name, timeout=120) as response, tmp.open("wb") as out:
                shutil.copyfileobj(response, out)
            if not valid(tmp, digest):
                raise ValueError("SHA-256 mismatch: " + name)
            tmp.replace(path)
        print("Verified", path.name)


if __name__ == "__main__":
    install()
