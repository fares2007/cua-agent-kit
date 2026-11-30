#!/usr/bin/env python3
"""Unit tests for tools/cua_vision.py and tools/cua_preflight.py."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _import_tool(module_name: str) -> object:
    tools_dir = str(ROOT / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    return __import__(module_name)


class VisionToolTests(unittest.TestCase):
    def test_grid_crop_scale_and_mark(self) -> None:
        vision = _import_tool("cua_vision")
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src.png"
            out = Path(td) / "grid.png"
            w, h = 120, 80
            buf = bytearray([30, 40, 50] * (w * h))
            vision.write_png(src, w, h, buf)

            meta = vision.render_grid(src, out, crop=(20, 10, 80, 50), scale=2, step=25, marks=[(50, 30, "Btn")])
            self.assertEqual(meta["src_size"], [120, 80])
            self.assertEqual(meta["out_size"], [120, 80])
            self.assertEqual(meta["crop"], [20, 10, 80, 50])
            out_w, out_h, out_rgb = vision.read_png(out)
            self.assertEqual((out_w, out_h), (120, 80))
            self.assertEqual(len(out_rgb), 120 * 80 * 3)

    def test_diff_detects_exact_changed_bbox(self) -> None:
        vision = _import_tool("cua_vision")
        with tempfile.TemporaryDirectory() as td:
            before = Path(td) / "before.png"
            after = Path(td) / "after.png"
            diff_out = Path(td) / "diff.png"
            w, h = 100, 60
            base = bytearray([20, 20, 20] * (w * h))
            vision.write_png(before, w, h, base)
            vision.write_png(after, w, h, base)

            same = vision.diff_images(before, after)
            self.assertFalse(same["changed"])
            self.assertIsNone(same["changed_bbox"])

            mod = bytearray(base)
            for y in range(20, 30):
                for x in range(40, 50):
                    p = (y * w + x) * 3
                    mod[p : p + 3] = bytes([200, 200, 200])
            vision.write_png(after, w, h, mod)

            res = vision.diff_images(before, after, out_path=diff_out)
            self.assertTrue(res["changed"])
            self.assertEqual(res["changed_pixels"], 100)
            self.assertEqual(res["changed_bbox"], [40, 20, 49, 29])
            self.assertTrue(diff_out.is_file())


class PreflightToolTests(unittest.TestCase):
    def test_collect_preflight_shape(self) -> None:
        preflight = _import_tool("cua_preflight")
        report = preflight.collect_preflight()
        self.assertIn("cua_driver", report)
        self.assertIn("agent_browser", report)
        self.assertIn("apps", report)
        self.assertIn("git", report)
        valid_statuses = {"native-ready", "native-needs-setup", "cu-only", "not-detected"}
        for app_name in ("fusion360", "excel", "solidworks", "blender", "kicad", "chromium"):
            self.assertIn(app_name, report["apps"])
            self.assertIn(report["apps"][app_name]["status"], valid_statuses)


if __name__ == "__main__":
    unittest.main(verbosity=2)
