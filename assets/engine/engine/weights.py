"""One-time installer for the pinned Depth Anything V2 Small safetensors."""

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "model.safetensors"
REV = "5426e4f0f36572d16453bbda7a8389317b1bef99"
URL = f"https://huggingface.co/depth-anything/Depth-Anything-V2-Small-hf/resolve/{REV}/model.safetensors"
DIGEST = "3152477ce0d8d6978d76b995120de97cb5b928701fd0f817769f59e249a16b70"
SIZE = 99173660


def valid(path=MODEL):
    if not path.is_file() or path.stat().st_size != SIZE:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == DIGEST


def install(mirror=False, local=None):
    if valid():
        print("Local weights verified")
        return
    if MODEL.exists():
        raise SystemExit("Existing weights failed verification. Move them aside before installing.")
    url = (
        "https://modelscope.cn/models/depth-anything/Depth-Anything-V2-Small-hf/resolve/master/model.safetensors"
        if mirror
        else URL
    )
    MODEL.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=MODEL.parent) as tmp:
        part = Path(tmp) / "model.partial"
        if local is not None:
            shutil.copyfile(local.expanduser(), part)
        else:
            subprocess.run(
                [
                    "curl",
                    "--proto",
                    "=https",
                    "--proto-redir",
                    "=https",
                    "-fLS",
                    "--retry",
                    "3",
                    "--connect-timeout",
                    "25",
                    "--max-time",
                    "1200",
                    "--max-filesize",
                    str(SIZE),
                    url,
                    "-o",
                    str(part),
                ],
                check=True,
            )
        if not valid(part):
            raise SystemExit("Model digest mismatch. Nothing installed.")
        import os

        os.link(part, MODEL)
    print("Verified", DIGEST)


if __name__ == "__main__":
    install("--modelscope" in sys.argv)
