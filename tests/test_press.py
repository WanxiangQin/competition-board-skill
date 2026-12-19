"""Offline smoke tests. The print integration case requires an installed browser."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills" / "competition-board" / "scripts")
)
from press import _layout, _validate, press

SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="594mm" height="841mm" viewBox="0 0 594 841">
<rect x="0" y="0" width="594" height="841" fill="#28745a"/>
<text x="20" y="30" font-size="12">HELLO</text>
<line x1="20" y1="45" x2="170" y2="45" stroke="white" stroke-width=".5"/>
</svg>"""


class PrintTests(unittest.TestCase):
    def test_inert_input_only(self):
        _validate(SVG)
        for tag in [
            "<script/>",
            '<image href="https://example.invalid/test.png"/>',
            '<rect onclick="alert(0)"/>',
            "<foreignObject/>",
            '<style>@import "style.css";</style>',
            '<style>rect { fill: url("file:///private.svg"); }</style>',
        ]:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                _validate(SVG.replace("</svg>", tag + "</svg>"))

    def test_overlapping_labels(self):
        box = {"text": "A", "x": 0, "y": 10, "w": 12, "h": 8, "pt": 12}
        audit = _layout({"boxes": [box, dict(box, x=4, text="B")]})
        self.assertEqual(len(audit["overflow"]), 1)
        self.assertEqual(len(audit["collisions"]), 1)

    def test_a1_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            report = press(SVG, out, {"check": ["HELLO"], "measure": [["A", 20, 45, 150]]}, dpi=72)
            self.assertEqual(report["paper_mm"], [594, 841])
            self.assertAlmostEqual(report["measures_mm"]["A"], 150, places=2)
            self.assertEqual(report, json.loads((out / "checks.json").read_text("utf-8")))
            self.assertEqual(report["warnings"], [])
            with Image.open(out / "share.jpg") as im:
                self.assertEqual(im.size, (2160, 2880))
                self.assertTrue(im.info.get("icc_profile"))
            with Image.open(out / "preview.png") as im:
                self.assertEqual(im.height, 1580)
            with Image.open(out / "board.png") as im:
                self.assertEqual(im.size, (1684, 2384))
            with Image.open(out / "proof.png") as im:
                self.assertEqual(im.size, (1123, 1590))


if __name__ == "__main__":
    unittest.main()
