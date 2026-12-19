"""Check the generation interface without downloading fonts, contacting services or rendering."""

import argparse
import shutil
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills" / "competition-board" / "scripts")
)

import board
from layouts import LAYOUTS, PROFILES


class BoardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name) / "制图 sample"
        shutil.copytree(board.SKILL / "assets" / "example", self.folder)
        self.spec = board.read_spec(self.folder)

    @patch("board_fonts.font_css", return_value="")
    def test_all_starters(self, css):
        for profile, layout in zip(PROFILES, LAYOUTS):
            with self.subTest(layout=layout):
                path = Path(self.tmp.name) / profile
                args = argparse.Namespace(
                    path=path,
                    profile=profile,
                    layout=layout,
                    title="甲 & 乙",
                    english="TEST",
                    topic="试作",
                )
                board.new_project(args)
                with self.assertRaises(FileExistsError):
                    board.new_project(args)
                spec = board.read_spec(path)
                spec["fields"].update(thesis="设计主张", line1="第一行", line2="第二行")
                svg, images = board.compose(self.folder, spec, self.folder)
                self.assertIn("甲 &amp; 乙", svg)
                self.assertEqual(len(images), 4)
                self.assertNotIn("data-asset=", svg)
                self.assertNotIn("data-detail=", svg)
                self.assertIn("data:image/jpeg;base64,", svg)
                self.assertIn("休憩厅", svg)
                self.assertNotIn(str(self.folder), svg)

    @patch("board_fonts.font_css", return_value="")
    def test_custom_layout_and_ambiguous_input(self, css):
        xml = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 594 841" '
            'width="594mm" height="841mm"><image data-asset="hero" width="300" height="210"/>'
            '<text data-field="title" x="10" y="11"/></svg>'
        )
        (self.folder / "layout.svg").write_text(xml, encoding="utf-8")
        svg, images = board.compose(self.folder, self.spec, self.folder)
        self.assertEqual(len(images), 1)
        self.assertIn("泊岸", svg)
        (self.folder / "assets" / "hero.png").touch()
        with self.assertRaises(ValueError):
            board.compose(self.folder, self.spec, self.folder)

    def test_input_boundaries(self):
        bad = (
            "<script/>",
            '<text onload="void(0)"/>',
            '<image href="file:///a.jpg"/>',
            '<path fill="url(https://example.invalid/a)"/>',
        )
        for el in bad:
            with self.assertRaises(ValueError):
                board.parse_svg(f'<svg xmlns="{board.NS}">{el}</svg>')
        with self.assertRaises(ValueError):
            board.safe_file(self.folder, Path(__file__))
        self.spec["measure"] = [["dimension", 400, 20, 250]]
        board.dump(self.folder / "board.json", self.spec)
        with self.assertRaises(ValueError):
            board.read_spec(self.folder)


if __name__ == "__main__":
    unittest.main()
