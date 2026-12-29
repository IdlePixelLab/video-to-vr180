"""Check, transfer or play this engine's VR180 LR exports on an authorized PICO Space Pro."""

import argparse
import hashlib
import os
import shutil
import subprocess as sp
import time
from pathlib import Path

from verify import decode


def select(devices, serial=None):
    rows = [line.split() for line in devices.splitlines()]
    matches = [
        r[0]
        for r in rows
        if len(r) > 2
        and r[1] == "device"
        and "model:B3110" in r
        and "device:swan" in r
        and (not serial or serial == r[0])
    ]
    if len(matches) != 1:
        raise ValueError("Connect one authorized PICO Space Pro B3110 or specify --serial")
    return matches[0]


def upload(adb, src, digest):
    # Never interpolate the local title in an Android shell command.
    dest = f"/storage/emulated/0/Movies/VR180_{digest[:16]}_SBS_180.mp4"

    def remote_hash():
        s = adb(
            "shell",
            f"if [ -f {dest} ]; then sha256sum {dest}; elif [ -e {dest} ]; then exit 1; else echo missing; fi",
        )
        return s.strip().split()[0] if s.strip() else "invalid"

    current = remote_hash()
    if current == "missing":
        adb("push", str(src), dest)
        current = remote_hash()
    if current != digest:
        raise ValueError("Remote hash differs. File retained. Check the Movies directory.")
    adb("shell", f"am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file://{dest}")
    return dest


def play(adb, dest, wait):
    end = time.monotonic() + wait
    while "mWakefulness=Awake" not in adb("shell", "dumpsys power"):
        if time.monotonic() >= end:
            raise ValueError("File transferred. Wear and wake the headset before retrying.")
        time.sleep(1)
    result = adb(
        "shell",
        f"am start -W -a picoxr.intent.action.player -n com.picoxr.videoplayer/.platform.MainActivity --es uri file://{dest} --es title {dest.rsplit('/', 1)[1]} --ei videoType 4 --ei playTime 0 --ez seekPlay false --ez loop false",
    )
    if "Status: ok" not in result:
        raise ValueError("Player did not acknowledge launch. Set 180° LR manually.")
    print("Launch acknowledged. Check 180° LR in the player. Playback completion is unverified.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--adb", help="Path to Android Platform Tools adb")
    p.add_argument("--serial")
    p.add_argument("--wait", type=int, default=45)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--transfer", action="store_true")
    group.add_argument("--play", action="store_true")
    a = p.parse_args()
    try:
        src = a.input.expanduser().resolve(strict=True)
        decode(src)
        with src.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        print("Verified VR180 container. SHA-256", digest, flush=True)
        if not (a.play or a.transfer):
            return
        tool = (
            a.adb
            or shutil.which("adb")
            or str(
                Path(os.getenv("ANDROID_HOME", str(Path.home() / "Library/Android/sdk")))
                / "platform-tools/adb"
            )
        )

        def run(*args):
            return sp.run(
                [tool, *args], capture_output=True, text=True, check=True, timeout=600
            ).stdout

        device = select(run("devices", "-l"), a.serial)

        def adb(*args):
            return run("-s", device, *args)

        dest = upload(adb, src, digest)
        print("Verified copy", dest, flush=True)
        if a.play:
            play(adb, dest, a.wait)
    except (OSError, ValueError, sp.SubprocessError) as e:
        p.error(
            str(e)
            if not isinstance(e, sp.SubprocessError)
            else "ADB command failed. Check USB authorization, available storage and player version."
        )


if __name__ == "__main__":
    main()
