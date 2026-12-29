"""Build the native warp and verify pinned model weights in this project."""

import argparse
import os
import subprocess as sp
import sys
import tempfile
from pathlib import Path

from engine import weights

ROOT = Path(__file__).resolve().parent


def build():
    if sys.platform not in ("darwin", "linux"):
        raise SystemExit("Use macOS or Linux with a C++17 compiler")
    dst = ROOT / "engine" / ("warp.dylib" if sys.platform == "darwin" else "warp.so")
    flags = ["-dynamiclib"] if sys.platform == "darwin" else ["-fPIC", "-shared"]
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        out = Path(tmp) / dst.name
        sp.run(
            [
                os.environ.get("CXX", "c++"),
                "-O3",
                "-std=c++17",
                *flags,
                str(ROOT / "engine/warp.cpp"),
                "-o",
                str(out),
            ],
            check=True,
        )
        out.replace(dst)
    print("Built", dst.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    opts = parser.add_mutually_exclusive_group()
    opts.add_argument("--model", type=Path, help="Use a local copy of the pinned model")
    opts.add_argument(
        "--modelscope",
        action="store_true",
        help="Use ModelScope instead of Hugging Face, same digest",
    )
    opts.add_argument(
        "--build-only", action="store_true", help="Compile only, no network or model required"
    )
    args = parser.parse_args()
    build()
    if not args.build_only:
        weights.install(args.modelscope, args.model)
