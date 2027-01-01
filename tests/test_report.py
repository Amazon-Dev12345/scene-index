import base64
import io
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from report import render
from scene_index import build_report


class ReportTests(unittest.TestCase):
    def embedded_data(self, page):
        marker = '<script id="data" type="application/json">'
        self.assertEqual(page.count(marker), 1)
        payload, end, _ = page.split(marker)[1].partition("</script>")
        self.assertTrue(end)
        return json.loads(payload)

    def test_script_terminator_is_escaped_and_text_round_trips(self):
        label = '</script><script>alert("雪")</script>'
        data = {"rows": [{"id": "<title>", "text": label}], "images": []}
        page = render(data)
        self.assertNotIn(label, page)
        self.assertNotIn("<title>", page.split('id="data"', 1)[1])
        self.assertEqual(self.embedded_data(page), data)

    def test_duplicate_ids_keep_order_and_distinct_scene_matches(self):
        labels = [("menu", "Resume adventure"), ("menu", "View credits")]
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for name, (_, text) in zip(["resume.png", "credits.png"], labels):
                path = Path(directory) / name
                Image.new("RGB", (24, 16), "white").save(path)
                path.with_suffix(".txt").write_text(text, encoding="utf-8")
                paths.append(path)
            page = render(build_report(labels, paths, "eng"))

        data = self.embedded_data(page)
        rows = data["rows"]
        self.assertEqual([(row["id"], row["text"]) for row in rows], labels)
        self.assertEqual([[hit["image"] for hit in row["matches"]] for row in rows],
                         [["resume.png"], ["credits.png"]])
        self.assertEqual([row["status"] for row in rows], ["review", "review"])
        self.assertCountEqual([image["name"] for image in data["images"]],
                              ["resume.png", "credits.png"])
        for image in data["images"]:
            prefix, encoded = image["thumbnail"].split(",", 1)
            self.assertEqual(prefix, "data:image/jpeg;base64")
            with Image.open(io.BytesIO(base64.b64decode(encoded, validate=True))) as preview:
                self.assertEqual(preview.format, "JPEG")
                self.assertEqual(preview.size, (24, 16))
                preview.load()

    def test_large_screens_keep_readable_text_in_both_orientations(self):
        with tempfile.TemporaryDirectory() as directory:
            for size, expected in [((1920, 1080), (1440, 810)), ((1080, 1920), (810, 1440))]:
                with self.subTest(size=size):
                    path = Path(directory) / "screen.png"
                    Image.new("RGB", size, "white").save(path)
                    path.with_suffix(".txt").write_text("Settings", encoding="utf-8")
                    page = render(build_report([("menu", "Settings")], [path], "eng"))
                    encoded = self.embedded_data(page)["images"][0]["thumbnail"].split(",", 1)[1]
                    with Image.open(io.BytesIO(base64.b64decode(encoded))) as image:
                        self.assertEqual(image.size, expected)
                    self.assertIn('id="zoom" aria-pressed="false"', page)
