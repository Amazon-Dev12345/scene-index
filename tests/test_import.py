import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from scene_index import read_table


ROOT = Path(__file__).resolve().parents[1]


class ImportTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def test_csv_bom_quoted_unicode_and_reordered_headers(self):
        path = self.folder / "strings.csv"
        path.write_text(' Text ,note,ID\n"Hej, 世界",unused,ö\n\n', encoding="utf-8-sig")
        self.assertEqual(read_table(path), [("ö", "Hej, 世界")])

    def test_xlsx_first_sheet_unicode_and_numeric_id(self):
        path = self.folder / "strings.xlsx"
        book = Workbook()
        book.active.append(["id", "text"])
        book.active.append([42, "Nästa väg → 東京"])
        book.active = book.create_sheet("Ignored")
        book.save(path)
        book.close()
        self.assertEqual(read_table(path), [("42", "Nästa väg → 東京")])

    def test_stray_delimiter_cannot_truncate_dialogue(self):
        path = self.folder / "strings.csv"
        path.write_text("id,text\nmsg.1,Hi, traveler!\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Row 2"):
            read_table(path)

    def test_invalid_headers(self):
        path = self.folder / "strings.csv"
        for header in ("id,label", "key,text", "ID,id,text", "id,text, Text "):
            with self.subTest(header=header):
                path.write_text(header + "\n1,foo,bar\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "id column.*text column"):
                    read_table(path)

    def run_cli(self, examples, html, output):
        return subprocess.run(
            [sys.executable, ROOT / "scene_index.py", examples / "strings.csv",
             examples / "screens", "--html", html, "--json", output],
            cwd=self.folder, capture_output=True, text=True, timeout=20,
        )

    def test_output_collisions_preserve_inputs_and_existing_report(self):
        examples = shutil.copytree(ROOT / "examples", self.folder / "examples")
        html = self.folder / "report.html"
        html.write_bytes(b"existing report")
        for path in (examples / "strings.csv", examples / "screens/menu.png",
                     examples / "screens/menu.txt", html):
            with self.subTest(path=path):
                original = path.read_bytes()
                result = self.run_cli(examples, html, path)
                self.assertEqual(result.returncode, 1)
                self.assertIn("distinct output files", result.stderr)
                self.assertEqual(path.read_bytes(), original)
                self.assertEqual(html.read_bytes(), b"existing report")

    def test_bundled_examples_cli(self):
        html = self.folder / "report.html"
        output = self.folder / "report.json"
        result = self.run_cli(ROOT / "examples", html, output)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(data["summary"], {
            "total": 7, "images": 3, "matched": 4, "review": 2, "missing": 1,
        })
        self.assertEqual({image["source"] for image in data["images"]}, {"sidecar"})
        rows = {row["id"]: row for row in data["rows"]}
        self.assertEqual(rows["quest.09"]["status"], "missing")
        self.assertEqual({hit["image"] for hit in rows["skill.01"]["matches"]},
                         {"battle.png", "market.png"})
        page = html.read_text(encoding="utf-8")
        self.assertIn("Repair the compass", page)
        self.assertIn("data:image/jpeg;base64,", page)
