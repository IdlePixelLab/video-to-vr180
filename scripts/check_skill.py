"""Package checks. Add --runtime with dependencies installed for media and native checks."""

import json
import re
import subprocess as sp
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = "--runtime" in sys.argv
if RUNTIME:
    sys.argv.remove("--runtime")
PYTHON = sys.executable


def cmd(*args, success=True):
    p = sp.run([PYTHON, *map(str, args)], capture_output=True, text=True, check=False)
    if (p.returncode == 0) != success:
        raise AssertionError(p.stderr[-600:] or p.stdout[-600:])
    return p


class Package(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name) / "双眼 test"

    def test_create(self):
        cmd(ROOT / "scripts/new_project.py", self.project)
        for name in (
            "engine/warp.cpp",
            "engine/convert.py",
            "mac/sr.m",
            "WORKFLOW.md",
            "LICENSE",
            "prepare.py",
            "pico.py",
            "verify.py",
            "upscale.py",
        ):
            self.assertTrue((self.project / name).is_file(), name)
        self.assertFalse(
            any(
                p.suffix in [".mp4", ".dylib", ".so", ".safetensors"]
                for p in self.project.rglob("*")
            )
        )
        marker = self.project / "LICENSE"
        marker.write_text("mine")
        cmd(ROOT / "scripts/new_project.py", self.project, success=False)
        self.assertEqual(marker.read_text(), "mine")

    def test_outside_skill(self):
        cmd(ROOT / "scripts/new_project.py", ROOT / "docs" / "never-write", success=False)
        self.assertFalse((ROOT / "docs/never-write").exists())

    def test_entry_and_links(self):
        text = (ROOT / "SKILL.md").read_text()
        self.assertTrue(text.startswith("---\nname: video-to-vr180\ndescription: "))
        self.assertIn("$video-to-vr180", (ROOT / "agents/openai.yaml").read_text())
        for path in [*ROOT.glob("*.md"), *ROOT.glob("references/*.md")]:
            for target in re.findall(r"\]\(([^)]+)\)", path.read_text()):
                if "://" not in target:
                    self.assertTrue((path.parent / unquote(target.split("#")[0])).exists(), target)


@unittest.skipUnless(RUNTIME, "pass --runtime after installing requirements")
class Runtime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.base = Path(cls.tmp.name) / "engine-test"
        cmd(ROOT / "scripts/new_project.py", cls.base)
        cmd(cls.base / "prepare.py", "--build-only")
        sys.path[:0] = [str(cls.base), str(cls.base / "engine")]

    def test_no_overwrite(self):
        dst = self.base / "existing.mp4"
        dst.write_bytes(b"keep")
        cmd(self.base / "engine/convert.py", ROOT / "docs/valley.mp4", dst, success=False)
        self.assertEqual(dst.read_bytes(), b"keep")
        cmd(self.base / "prepare.py", "--model", dst, success=False)
        self.assertFalse((self.base / "models/model.safetensors").exists())

    def test_tags_and_silent_demo(self):
        video = ROOT / "docs/valley_SBS_180.mp4"
        result = json.loads(cmd(self.base / "verify.py", video).stdout)
        self.assertEqual(result["frames"], 96)
        self.assertFalse(result["audio"])
        self.assertFalse(result["review"])
        self.assertEqual(result["size"], [2880, 1440])
        cmd(self.base / "pico.py", video, "--adb", "/no-such-adb")
        cmd(self.base / "verify.py", video, "--mode", "sbs", success=False)
        cmd(self.base / "verify.py", ROOT / "docs/valley.mp4", success=False)

    def test_stereo_and_zero(self):
        import numpy as np
        from stereo import Stereo
        from verify import disparity

        a = np.random.default_rng(28).integers(0, 256, (144, 320, 3), dtype="uint8")
        for strength in [0, 1]:
            s = Stereo(320, 144, 1024, 105, strength, "sbs", "dark")
            out = s(a, np.full((144, 320), 0.6, dtype="f"))
            left, right = np.split(out, 2, axis=1)
            if strength == 0:
                self.assertTrue(np.array_equal(a, left) and np.array_equal(left, right))
            else:
                m = disparity(left, right)
                self.assertGreater(m["dx95"], 1.5)
                self.assertLess(m["dy50"], 0.3)
        with self.assertRaises(ValueError):
            s(a, np.zeros((12, 8)))

    def test_foreground(self):
        import cv2 as cv
        import numpy as np
        from convert import foreground

        folder = self.base / "masks"
        folder.mkdir()
        z = np.full((180, 320), 0.33, dtype="f")
        mask = np.zeros((90, 160), dtype="uint8")
        mask[20:70, 40:120] = 230
        cv.imwrite(str(folder / "000120.png"), mask)
        raised = foreground(z, folder, 120)
        self.assertAlmostEqual(raised[90, 160], 230 / 255)
        self.assertAlmostEqual(raised[0, 0], 0.33)
        self.assertTrue(np.array_equal(foreground(z, folder, 121), z))
        cv.imwrite(str(folder / "000122.png"), mask[:50, :])
        with self.assertRaises(ValueError):
            foreground(z, folder, 122)

    def test_damping(self):
        from convert import damping_gain, segment

        r = [segment("2,3,0.25")]
        self.assertEqual(damping_gain(2.3, r), 0.25)
        self.assertEqual(damping_gain(1, r), 1)
        self.assertAlmostEqual(damping_gain(1.92, r), 0.625)

    def test_pico_isolation(self):
        from pico import play, select, upload

        devices = "A device model:B3110 device:swan\nB unauthorized model:B3110 device:swan\nC device model:phone device:foo"
        self.assertEqual(select(devices), "A")
        with self.assertRaises(ValueError):
            select(devices + "\nD device model:B3110 device:swan")
        with self.assertRaises(ValueError):
            select(devices, "B")
        calls = []

        def fake(*args):
            calls.append(args)
            if "sha256sum" in args[-1]:
                if any(x[0] == "push" for x in calls):
                    return "a" * 64
                return "missing"
            if args[-1] == "dumpsys power":
                return "mWakefulness=Awake"
            return "Status: ok"

        dest = upload(fake, Path("x';echo example.mp4"), "a" * 64)
        upload(fake, Path("again.mp4"), "a" * 64)
        self.assertEqual(sum(c[0] == "push" for c in calls), 1)
        self.assertNotIn("example", dest)
        import contextlib
        import io

        with contextlib.redirect_stdout(io.StringIO()):
            play(fake, dest, 1)
        self.assertIn("--ei videoType 4", calls[-1][-1])
        with self.assertRaises(ValueError):
            upload(lambda *args: "different", Path("never.mp4"), "a" * 64)


if __name__ == "__main__":
    unittest.main(verbosity=2)
