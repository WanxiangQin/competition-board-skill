"""Check ordering, filename safety and failure modes with tiny synthetic exports."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills" / "competition-board" / "scripts")
)
from collection import collect


class GalleryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name) / "out"
        self.src = Path(tmp.name) / "input"
        self.src.mkdir()
        Image.new("RGB", (20, 30), "teal").save(self.src / "preview.png")
        for name in ("board.pdf", "board.svg", "board.png", "share.jpg", "unpublished.txt"):
            (self.src / name).write_bytes(name.encode())

    def test_metadata_is_text(self):
        meta = {"title": "../画册<script>x()</script>", "accent": '#fff" onclick="foo'}
        (self.src / "meta.json").write_text(json.dumps(meta), encoding="utf8")
        collect(self.dest, [self.src] * 2)
        html = (self.dest / "index.html").read_text(encoding="utf8")
        self.assertNotIn("<script>x()", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn('onclick="foo', html)
        self.assertFalse((self.dest / "01" / "unpublished.txt").exists())
        with Image.open(self.dest / "overview.jpg") as im:
            im.verify()
        for archive, name in (("print.zip", "board.pdf"), ("share.zip", "share.jpg")):
            with ZipFile(self.dest / archive) as z:
                self.assertEqual([p[:3] for p in z.namelist()], ["01-", "02-"])
                for item in z.namelist():
                    self.assertIn("画册", item)
                    self.assertNotRegex(item, r"[/\\]")
                    self.assertEqual(z.read(item), name.encode())

    def test_missing_and_existing(self):
        for items in ([], [self.src]):
            with self.assertRaises(ValueError):
                collect(self.dest, items)
            self.assertFalse(self.dest.exists())
        (self.src / "meta.json").write_text('{"title":"Test"}', encoding="utf8")
        collect(self.dest, [self.src])
        with self.assertRaises(FileExistsError):
            collect(self.dest, [self.src])


if __name__ == "__main__":
    unittest.main()
