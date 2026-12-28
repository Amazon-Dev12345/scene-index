import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import scene_index as scene


class MatchingTests(unittest.TestCase):
    def test_numeric_labels_keep_signs_decimal_separators_and_units(self):
        for a, b in [("−10%", "+10%"), ("1.5", "1 5"), ("$10", "10"), ("10%", "10")]:
            with self.subTest(a=a, b=b):
                self.assertNotEqual(scene.normalize(a), scene.normalize(b))
        path = self.screenshot("stats.png", "Bonus +10%")
        row, = scene.build_report([("damage", "Bonus −10%")], [path], "eng")["rows"]
        self.assertNotEqual(row["status"], "matched")

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def screenshot(self, name, text=None):
        path = self.root / name
        Image.new("RGB", (32, 24), "white").save(path)
        if text is not None:
            path.with_suffix(".txt").write_text(text, encoding="utf-8-sig")
        return path

    @patch("scene_index.subprocess.run")
    def test_sidecar_normalization_and_missing_short_word(self, run):
        path = self.screenshot("home.png", "Straße\nBOOK!")
        report = scene.build_report([("title", "STRASSE book"), ("ok", "OK")],
                                    [path], "deu")
        run.assert_not_called()
        image, = report["images"]
        self.assertEqual(image["source"], "sidecar")
        self.assertTrue(image["thumbnail"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(report["summary"], dict(total=2, images=1, matched=1,
                                                 missing=1, review=0))
        title, ok = report["rows"]
        self.assertEqual(title["status"], "matched")
        self.assertEqual(title["matches"], [dict(image="home.png", score=100,
                                                 excerpt="strasse book")])
        self.assertEqual(ok["status"], "missing")
        self.assertEqual(ok["matches"], [])

    def test_duplicate_keys_and_normalized_text_preserve_rows(self):
        path = self.screenshot("menu.png", "Start Exit")
        strings = [("button", "Start"), ("button", "Exit"), ("quit", "EXIT!")]
        rows = scene.build_report(strings, [path], "eng")["rows"]
        self.assertEqual([(r["id"], r["text"]) for r in rows], strings)
        self.assertEqual([r["status"] for r in rows], ["review"] * 3)
        self.assertEqual([r["reason"] for r in rows],
                         ["Duplicate id", "Duplicate id. Duplicate text", "Duplicate text"])

    def test_ambiguous_matches_rank_exact_before_approximate(self):
        paths = [self.screenshot("first.png", "Continuee"),
                 self.screenshot("second.png", "Continue Continue")]
        row, = scene.build_report([("next", "Continue")], paths, "eng")["rows"]
        self.assertEqual(row["status"], "review")
        for reason in ("Repeated in a screenshot", "Multiple screenshots",
                       "Approximate OCR match"):
            self.assertIn(reason, row["reason"])
        exact, fuzzy = row["matches"]
        self.assertEqual((exact["image"], exact["score"]), ("second.png", 100))
        self.assertEqual((fuzzy["image"], fuzzy["excerpt"]), ("first.png", "continuee"))
        self.assertLess(fuzzy["score"], 100)

    @patch("scene_index.subprocess.run")
    def test_ocr_without_sidecar(self, run):
        path = self.screenshot("play.png")
        run.return_value.stdout = "Börja".encode()
        report = scene.build_report([("play", "Börja")], [path], "swe")
        self.assertEqual(report["images"][0]["source"], "tesseract")
        self.assertEqual(report["rows"][0]["status"], "matched")
        run.assert_called_once_with(
            ["tesseract", str(path.absolute()), "stdout", "-l", "swe"],
            capture_output=True, check=True, timeout=120, stdin=subprocess.DEVNULL)

    @patch("scene_index.subprocess.run")
    def test_ocr_errors_identify_input(self, run):
        path = self.screenshot("play.png")
        for error, message in [(FileNotFoundError(), "play.txt"),
                               (subprocess.TimeoutExpired("tesseract", 120), "timed out on play.png"),
                               (subprocess.CalledProcessError(1, "tesseract"), "failed on play.png")]:
            with self.subTest(error=error):
                run.side_effect = error
                with self.assertRaisesRegex(ValueError, message):
                    scene.read_screen(path, "eng")
