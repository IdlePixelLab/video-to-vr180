"""Local 2D → stereo, MP4 in, full-SBS MP4 out. All paths stay on this machine."""

import os

os.environ.update(
    HF_HUB_OFFLINE="1",
    TRANSFORMERS_OFFLINE="1",
    PYTORCH_ENABLE_MPS_FALLBACK="1",
    HF_HUB_DISABLE_TELEMETRY="1",
    TOKENIZERS_PARALLELISM="false",
)
import argparse
import json
import signal
import subprocess as sp
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

import cv2 as cv
import imageio_ffmpeg
import numpy as np
from metadata import inject
from stereo import Depth, Stereo

FF = imageio_ffmpeg.get_ffmpeg_exe()
BASE = [FF, "-nostdin", "-hide_banner", "-loglevel", "error", "-xerror"]


def status(*args):
    print(*args, flush=True)


def probe(path, mode, eye):
    cap = cv.VideoCapture(str(path), cv.CAP_FFMPEG)
    try:
        if not cap.isOpened():
            raise RuntimeError("无法读取视频，请先转为普通 SDR MP4 再试。")
        w, h, fps, frames = [cap.get(k) for k in [3, 4, 5, 7]]
        if not (w >= 32 and h >= 32 and 1 <= fps <= 240):
            raise ValueError("无法识别分辨率或帧率。")
        scale = min(1.0, (eye if mode == "sbs" else 3840) / max(w, h))
        dims = tuple(max(2, round(a * scale / 2) * 2) for a in (w, h))
        standard = [24, 25, 30, 48, 50, 60, 24000 / 1001, 30000 / 1001, 60000 / 1001]
        rate = min(min(standard, key=lambda r: abs(r - fps)), 60)
        if abs(rate - fps) > 0.24:
            rate = min(fps, 60)
        if abs(fps - round(fps)) < 0.005 and fps <= 60:
            rate = round(fps)
        return dims, Fraction(rate).limit_denominator(1001), round(frames / fps * rate)
    finally:
        cap.release()


def encoder(dims, rate, software):
    w, h = dims
    bitrate = int(np.clip(w * h * float(rate) * 0.127, 7e6, 95e6))
    if sys.platform == "darwin" and not software:
        cmd = BASE + [
            "-f",
            "lavfi",
            "-i",
            f"color=black:s={w}x{h}:r={rate}",
            "-frames:v",
            "2",
            "-c:v",
            "hevc_videotoolbox",
            "-b:v",
            str(bitrate),
            "-f",
            "null",
            "-",
        ]
        if sp.run(cmd, stderr=sp.DEVNULL, check=False).returncode == 0:
            return [
                "-c:v",
                "hevc_videotoolbox",
                "-b:v",
                str(bitrate),
                "-tag:v",
                "hvc1",
                "-profile:v",
                "main",
            ]
    return [
        "-c:v",
        "libx265",
        "-preset",
        "veryfast",
        "-crf",
        "17",
        "-tag:v",
        "hvc1",
        "-x265-params",
        "log-level=error:pools=6",
    ]


def segment(spec):
    start, end, gain = map(float, spec.split(","))
    if not 0 <= start < end <= 86400 or not 0 <= gain <= 1:
        raise argparse.ArgumentTypeError("Expected start < end in seconds and gain between 0 and 1")
    return start, end, gain


def damping_gain(t, ranges):
    gain = 1.0
    for start, end, level in ranges:
        a = max(0.0, min(1.0, 1 + min(t - start, end - t) / 0.16))
        gain = min(gain, 1 - (1 - level) * a * a * (3 - 2 * a))
    return gain


def foreground(z, masks, index):
    """Raise relative inverse depth locally with a sparse, shot-specific mask."""
    path = masks / f"{index:06d}.png"
    if not path.exists():
        return z
    mask = cv.imread(str(path), cv.IMREAD_GRAYSCALE)
    if mask is None or abs(mask.shape[1] / mask.shape[0] - z.shape[1] / z.shape[0]) > 0.01:
        raise ValueError(f"Unreadable mask or mismatched aspect ratio: {path.name}")
    field = cv.resize(mask, (z.shape[1], z.shape[0]), interpolation=cv.INTER_LINEAR)
    return np.maximum(z, field.astype("f") / 255.0)


def cancelled(*_):
    raise KeyboardInterrupt


def convert(a, target, work):
    start = time.monotonic()
    progress = lambda: round(time.monotonic() - start, 2)
    cv.setNumThreads(6)
    (w, h), rate, total = probe(a.input, a.mode, a.eye)
    status("PHASE", "载入本地深度模型")
    # Run temporal depth on a smaller proxy. Warp RGB at the full working resolution.
    ratio = min(1.0, 1920 / max(w, h))
    proxy = (round(w * ratio), round(h * ratio))
    depth = Depth(*proxy, a.detail, a.cpu)
    renderer = Stereo
    if getattr(a, "projection", "rectilinear") == "mercator":
        from sideview import MercatorStereo

        renderer = MercatorStereo
    stereo = renderer(w, h, a.eye, a.fov, a.strength, a.mode, a.edge)
    W, H = stereo.out
    codec = encoder((W, H), rate, a.cpu)
    limit = round(a.seconds * float(rate)) if a.seconds else None
    if limit:
        total = min(total, limit) if total else limit
    status("DEVICE", depth.device, codec[1], f"{W}×{H}", round(float(rate), 3))
    cmd = BASE + [
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(a.input),
        "-map",
        "0:v:0",
        "-an",
        "-sn",
        "-dn",
        "-vf",
        f"fps={rate}:round=near,scale={w}:{h}:flags=lanczos,format=rgb24",
    ]
    if limit:
        cmd += ["-frames:v", str(limit)]
    decode = cmd + ["-f", "rawvideo", "pipe:1"]
    encode = (
        BASE
        + [
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgb24",
            "-video_size",
            f"{W}x{H}",
            "-framerate",
            str(rate),
            "-i",
            "pipe:0",
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1",
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-g",
            str(round(2 * rate)),
        ]
        + codec
        + [str(work / "silent.mp4")]
    )
    frame_size = w * h * 3
    count = 0
    last = time.monotonic() - 1
    status("PHASE", "估算景深并生成双目画面")
    dec = sp.Popen(decode, stdout=sp.PIPE)
    enc = None
    try:
        enc = sp.Popen(encode, stdin=sp.PIPE)
        while True:
            data = dec.stdout.read(frame_size)
            if len(data) == 0:
                break
            if len(data) != frame_size:
                raise RuntimeError("输入视频解码不完整")
            frame = np.frombuffer(data, np.uint8).reshape(h, w, 3)
            small = (
                cv.resize(frame, proxy, interpolation=cv.INTER_AREA) if proxy != (w, h) else frame
            )
            z = depth(small)
            if proxy != (w, h):
                z = cv.resize(z, (w, h), interpolation=cv.INTER_LINEAR)
            if a.foreground:
                z = foreground(z, a.foreground, count)
            if a.damping:
                z *= damping_gain(count / float(rate), a.damping)
            pair = stereo(frame, z)
            enc.stdin.write(memoryview(pair))
            if a.inspect and (count % max(1, int(rate)) == 0 or count in depth.cuts):
                a.inspect.mkdir(exist_ok=True, parents=True)
                cv.imwrite(
                    str(a.inspect / f"depth{count:04}.png"),
                    np.uint8(cv.resize(z, (w // 2, h // 2)) * 255),
                )
                cv.imwrite(
                    str(a.inspect / f"pair{count:04}.jpg"),
                    cv.cvtColor(
                        cv.resize(pair, (1440, int(1440 * H / W)), interpolation=cv.INTER_AREA),
                        cv.COLOR_RGB2BGR,
                    ),
                )
            count += 1
            if time.monotonic() - last > 0.45 or count == total:
                last = time.monotonic()
                status("PROGRESS", count, total, progress())
        enc.stdin.close()
        if enc.wait() != 0 or dec.wait() != 0 or count == 0:
            raise RuntimeError("视频编码或解码失败，请检查文件、磁盘空间和编码格式。")
    finally:
        for p in (dec, enc):
            if p and p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=3)
                except sp.TimeoutExpired:
                    p.kill()
                    p.wait()
    status("PHASE", "合并声音，写入投影和左右眼信息")
    # Map only the first audio track, never copy unrelated chapters or graphics.
    sp.run(
        BASE
        + [
            "-i",
            str(work / "silent.mp4"),
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(a.input),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0?",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-c:v",
            "copy",
            "-tag:v",
            "hvc1",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ac",
            "2",
            "-af",
            "aresample=async=1:first_pts=0",
            "-t",
            f"{count / float(rate):.8f}",
            str(target),
        ],
        check=True,
    )
    inject(target, vr=stereo.vr)
    cap = cv.VideoCapture(str(target), cv.CAP_FFMPEG)
    ok, check = cap.read()
    cap.release()
    if not ok or check.shape[:2] != (H, W):
        raise RuntimeError("导出后读取首帧失败。")
    return {
        "frames": count,
        "seconds": round(count / float(rate), 4),
        "resolution": [W, H],
        "rate": str(rate),
        "cuts": depth.cuts,
        "elapsed": progress(),
        "depth": depth.device,
        "encoder": codec[1],
        "mode": a.mode,
        "edge": a.edge,
        "fov": a.fov if stereo.vr else None,
        "strength": a.strength,
        "bytes": target.stat().st_size,
        "projection": getattr(a, "projection", "rectilinear") if stereo.vr else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mode", choices=["vr180", "sbs"], default="vr180")
    parser.add_argument(
        "--eye", type=int, choices=[1024, 1440, 1920, 2048, 2880, 3840], default=2048
    )
    parser.add_argument("--fov", type=float, default=105)
    parser.add_argument(
        "--projection",
        choices=["rectilinear", "mercator"],
        default="rectilinear",
        help="Input mapping for VR180. Mercator uses --fov for horizontal degrees. Output is always half equirectangular in VR180 mode.",
    )
    parser.add_argument("--edge", choices=["ambient", "dark"], default="ambient")
    parser.add_argument("--strength", type=float, default=1.1)
    parser.add_argument("--seconds", type=float, default=0)
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--detail", action="store_true")
    parser.add_argument(
        "--damping",
        action="append",
        type=segment,
        metavar="START,END,GAIN",
        help="Attenuate disparity in seconds during splash, glare or unreliable depth. Repeatable.",
    )
    parser.add_argument(
        "--foreground",
        type=Path,
        help="Folder with optional per-frame grayscale depth floors, e.g. 000120.png",
    )
    parser.add_argument("--inspect", type=Path)
    a = parser.parse_args()
    if a.foreground and not a.foreground.is_dir():
        parser.error("Foreground mask directory does not exist")
    if a.inspect and a.inspect.exists():
        parser.error("Use a new inspection directory")
    if a.seconds and a.seconds < 0.05:
        parser.error("Preview must be at least 0.05 s")
    if a.projection == "mercator" and a.mode != "vr180":
        parser.error("墨卡托映射仅适用于 VR180。")
    max_fov = 174 if a.projection == "mercator" else 135
    if not 65 <= a.fov <= max_fov or not 0 <= a.strength <= 1.65 or not 0 <= a.seconds <= 86400:
        parser.error(f"请使用 65–{max_fov}° 视角，0–1.65 的强度，非负时长。")
    a.input = a.input.expanduser().resolve(strict=True)
    if a.input.suffix.lower() not in (".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi"):
        parser.error("请选择本地 MP4、MOV、MKV、M4V、WebM 或 AVI")
    out = a.output.expanduser().absolute()
    if out.suffix.lower() != ".mp4" or out.exists():
        parser.error("请使用新的 .mp4 文件名，已有文件会保留。")
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.inspect:
        a.inspect.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, cancelled)
    with tempfile.TemporaryDirectory(prefix=".vr-", dir=out.parent) as temp:
        pending = Path(temp) / "stereo.mp4"
        report = convert(a, pending, Path(temp))
        if out.exists():
            raise FileExistsError("目标已存在，请使用其他文件名")
        os.link(pending, out)  # atomically refuse even a concurrently created destination
        status("DONE", json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, ValueError, RuntimeError, sp.SubprocessError, cv.error) as ex:
        import traceback

        traceback.print_exc()
        status("FAILED", str(ex))
        sys.exit(1)
