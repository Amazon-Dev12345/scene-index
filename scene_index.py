"""Build a local, reviewable index of UI strings in screenshots."""

import argparse
import base64
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path


def parse_table(records):
    records = iter(records)
    headers = [str(v).strip().lower() for v in next(records, ())]
    if any(headers.count(key) != 1 for key in ("id", "text")):
        raise ValueError("Expected one id column and one text column.")
    indexes = [headers.index(key) for key in ("id", "text")]
    rows = []
    for number, record in enumerate(records, 2):
        if all(v is None or not str(v).strip() for v in record):
            continue
        if len(record) > len(headers):
            raise ValueError(f"Row {number} has more fields than the header. Check CSV quoting.")
        fields = [str(record[i]).strip() if i < len(record) and record[i] is not None
                  else "" for i in indexes]
        if not all(fields):
            raise ValueError(f"Row {number} needs both id and text.")
        rows.append(tuple(fields))
    if not rows:
        raise ValueError("No strings found in the table.")
    return rows


def read_table(path):
    if path.suffix.lower() == ".csv":
        try:
            with path.open(encoding="utf-8-sig", newline="") as stream:
                return parse_table(csv.reader(stream, strict=True))
        except (UnicodeError, csv.Error):
            raise ValueError("Check CSV quoting and UTF-8 encoding.") from None
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Choose a CSV or XLSX file.")
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise ValueError("Install openpyxl to read XLSX files.") from None
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            records = list(workbook.worksheets[0].values)
        finally:
            workbook.close()
    except Exception:
        raise ValueError("Cannot read the first worksheet. Check the XLSX file.") from None
    return parse_table(records)


def thumbnail(path):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise ValueError("Install Pillow to read screenshots.") from None
    try:
        with Image.open(path) as image:
            # The report also uses this image for its enlarged reading view.
            # Bound either orientation without reducing a desktop label to a few pixels.
            image.thumbnail((1440, 1440))
            preview = ImageOps.exif_transpose(image).convert("RGBA")
            canvas = Image.new("RGB", preview.size, "white")
            canvas.paste(preview, mask=preview.getchannel("A"))
            buffer = io.BytesIO()
            canvas.save(buffer, "JPEG", quality=82)
        return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()
    except Exception:
        raise ValueError(f"Cannot decode screenshot {path.name}.") from None


def read_screen(path, language):
    sidecar = path.with_suffix(".txt")
    if sidecar.exists():
        try:
            return sidecar.read_text(encoding="utf-8-sig"), "sidecar"
        except (OSError, UnicodeError):
            raise ValueError(f"Cannot read {sidecar.name} as UTF-8.") from None
    try:
        result = subprocess.run(
            ["tesseract", str(path.absolute()), "stdout", "-l", language],
            capture_output=True, check=True, timeout=120, stdin=subprocess.DEVNULL,
        )
        return result.stdout.decode("utf-8"), "tesseract"
    except FileNotFoundError:
        raise ValueError(f"Install Tesseract or supply {sidecar.name}.") from None
    except subprocess.TimeoutExpired:
        raise ValueError(f"OCR timed out on {path.name}.") from None
    except (subprocess.CalledProcessError, UnicodeError):
        raise ValueError(f"OCR failed on {path.name}. Check Tesseract language data.") from None


def normalize(text):
    folded = unicodedata.normalize("NFKC", text).casefold().replace("\u2212", "-")
    # Keep numerical labels distinct, including their sign, decimal point and unit.
    tokens = re.findall(r"[+-]?[$€£¥]?\d+(?:[.,]\d+)*(?:%|°)?|[^\W_]+", folded)
    return " ".join(tokens) or " ".join(folded.split())


def candidate(phrase, screen):
    # Keep word boundaries so that e.g. "OK" cannot match "book".
    target = phrase.split()
    size = len(target)
    exact = [i for i in range(len(screen) - size + 1)
             if screen[i:i + size] == target]
    if exact:
        return 100, phrase, len(exact)
    if len(phrase) < 4:
        return None
    best = 0.74
    excerpt = ""
    for width in range(max(1, size - 1), size + 2):
        for i in range(len(screen) - width + 1):
            window = " ".join(screen[i:i + width])
            ratio = SequenceMatcher(None, phrase, window, autojunk=False)
            if ratio.real_quick_ratio() <= best:
                continue
            score = ratio.ratio()
            if score > best:
                best, excerpt = score, window
    if excerpt:
        return min(99, round(best * 100)), excerpt, 0
    return None


def build_report(strings, paths, language):
    images = []
    screens = {}
    for path in paths:
        preview = thumbnail(path)
        content, source = read_screen(path, language)
        screens[path.name] = normalize(content).split()
        images.append(dict(name=path.name, thumbnail=preview, source=source))

    ids = Counter(key for key, _ in strings)
    phrases = Counter(normalize(value) for _, value in strings)
    rows = []
    for key, value in strings:
        phrase = normalize(value)
        matches = []
        repeated = False
        for name, screen in screens.items():
            hit = candidate(phrase, screen)
            if hit:
                score, excerpt, count = hit
                repeated |= count > 1
                matches.append(dict(image=name, score=score, excerpt=excerpt))
        matches.sort(key=lambda hit: -hit["score"])
        reasons = []
        if ids[key] > 1:
            reasons.append("Duplicate id")
        if phrases[phrase] > 1:
            reasons.append("Duplicate text")
        if repeated:
            reasons.append("Repeated in a screenshot")
        if len(matches) > 1:
            reasons.append("Multiple screenshots")
        if any(hit["score"] < 100 for hit in matches):
            reasons.append("Approximate OCR match")
        status = "review" if reasons else "matched" if matches else "missing"
        if not matches:
            reasons.append("No matching screenshot")
        rows.append(dict(id=key, text=value, status=status,
                         reason=". ".join(reasons) or "Exact normalized match",
                         matches=matches))
    counts = Counter(row["status"] for row in rows)
    summary = {key: counts[key] for key in ("matched", "review", "missing")}
    summary.update(total=len(rows), images=len(images))
    return dict(summary=summary, rows=rows, images=images)


def validate_outputs(outputs, inputs):
    protected = {path.resolve() for path in inputs}
    for path in outputs:
        if path.resolve() in protected or path.is_symlink() or (
            path.exists() and any(path.samefile(p) for p in inputs if p.exists())
        ):
            raise ValueError("Use distinct output files separate from the inputs.")
        if path.is_dir():
            raise ValueError("Output must be a file.")
        protected.add(path.resolve())
        inputs.append(path)


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w",
                                     encoding="utf-8") as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(content, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("strings", type=Path)
    parser.add_argument("screenshots", type=Path)
    parser.add_argument("--html", required=True, type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--language", default="eng")
    args = parser.parse_args(argv)
    try:
        if not re.fullmatch(r"[a-zA-Z0-9_]+(?:\+[a-zA-Z0-9_]+)*", args.language):
            raise ValueError("Use Tesseract language codes such as eng or eng+swe.")
        if not args.strings.is_file() or not args.screenshots.is_dir():
            raise ValueError("Provide a strings file and a screenshot directory.")
        paths = sorted((p for p in args.screenshots.iterdir() if p.is_file()
                        and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}),
                       key=lambda p: (p.name.casefold(), p.name))
        if not paths:
            raise ValueError("No PNG, JPEG or WebP screenshots found.")
        outputs = [args.html] + ([args.json] if args.json else [])
        validate_outputs(outputs, [args.strings, *paths, *(p.with_suffix(".txt") for p in paths)])
        data = build_report(read_table(args.strings), paths, args.language)
        from report import render
        save(args.html, render(data))
        if args.json:
            save(args.json, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        print(" | ".join(f"{key}: {value}" for key, value in data["summary"].items()))
        return 0
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
    except OSError:
        print("Error: Check file access, output location and available disk space.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
