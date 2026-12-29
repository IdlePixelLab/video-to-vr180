"""Optional macOS 26+ video super-resolution for a 1920x1080 SDR master with an integer frame rate."""

import argparse
import os
import platform
import subprocess as sp
import sys
import tempfile
from pathlib import Path

import cv2 as cv
import imageio_ffmpeg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--download", action="store_true", help="Allow VideoToolbox to download its model if absent"
    )
    a = parser.parse_args()
    src = a.source.expanduser().resolve(strict=True)
    dest = a.output.expanduser().absolute()
    if dest.exists() or dest.suffix.lower() != ".mp4":
        parser.error("Use a new .mp4 path")
    if (
        sys.platform != "darwin"
        or platform.machine() != "arm64"
        or int(platform.mac_ver()[0].split(".")[0]) < 26
    ):
        parser.error("Requires Apple Silicon, macOS 26+ and a supported VideoToolbox model")
    cap = cv.VideoCapture(str(src), cv.CAP_FFMPEG)
    width, height, fps, n = (cap.get(i) for i in (3, 4, 5, 7))
    cap.release()
    f = round(fps)
    if (width, height) != (1920, 1080) or not 1 <= f <= 60 or abs(f - fps) > 0.005:
        parser.error("Use a 1920x1080 CFR source with an integer frame rate")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        tool = Path(tmp) / "scale"
        out = Path(tmp) / "result.mp4"
        sp.run(
            [
                "clang",
                "-fobjc-arc",
                "-fblocks",
                "-mcpu=native",
                "-O2",
                *[
                    arg
                    for name in ("Foundation", "VideoToolbox", "CoreVideo", "CoreMedia")
                    for arg in ("-framework", name)
                ],
                str(Path(__file__).resolve().parent / "mac/sr.m"),
                "-o",
                str(tool),
            ],
            check=True,
        )
        args = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error", "-xerror"]
        decode = args + [
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(src),
            "-map",
            "0:v:0",
            "-vf",
            "scale=in_color_matrix=bt709,format=rgba",
            "-f",
            "rawvideo",
            "-",
        ]
        encode = args + [
            "-f",
            "rawvideo",
            "-s",
            "3840x2160",
            "-pix_fmt",
            "rgba",
            "-r",
            str(f),
            "-i",
            "-",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(src),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0?",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-c:v",
            "hevc_videotoolbox",
            "-b:v",
            "55000000",
            "-profile:v",
            "main",
            "-tag:v",
            "hvc1",
            "-g",
            str(2 * f),
            "-movflags",
            "+faststart",
            str(out),
        ]
        jobs = []
        try:
            jobs.append(sp.Popen(decode, stdout=sp.PIPE))
            jobs.append(
                sp.Popen(
                    [str(tool), str(f)] + (["--download"] if a.download else []),
                    stdin=jobs[0].stdout,
                    stdout=sp.PIPE,
                )
            )
            jobs[0].stdout.close()
            jobs.append(sp.Popen(encode, stdin=jobs[1].stdout))
            jobs[1].stdout.close()
            if any(job.wait() for job in reversed(jobs)):
                raise SystemExit(
                    "Super-resolution failed. Check model availability and --download."
                )
        finally:
            for job in jobs:
                if job.poll() is None:
                    job.kill()
                    job.wait()
        cap = cv.VideoCapture(str(out), cv.CAP_FFMPEG)
        valid = cap.get(3) == 3840 and cap.get(4) == 2160 and cap.get(7) == n and n > 0
        cap.release()
        if not valid:
            raise SystemExit("Unexpected resolution or frame count")
        os.link(out, dest)
    print("3840x2160 super-resolution", dest)


if __name__ == "__main__":
    main()
