# Scene Index

Match UI strings to screenshots and review the results in a self-contained HTML file. Translators can see where a label appears, compare ambiguous matches and flag missing context. All processing runs locally.

![Example review](docs/preview.png)

Use **Zoom in** in the image preview to read small text in the larger embedded screenshot. Check the original file if a label is still unclear.

## Windows app

[Download the Windows x64 ZIP](https://github.com/Amazon-Dev12345/scene-index/releases/latest/download/scene-index-windows-x64.zip), extract the whole folder and open `scene-index.exe`. No Python installation is needed. Select **Load example** or browse to your own files. Choose a destination and select **Create report** to open a new local report in your browser. The app creates a fresh folder each time. For images without TXT transcripts, install Tesseract with English data on your PATH.

The Windows builds are unsigned. To build from a clean Git checkout on x64 Windows, install the project's Python dependencies and PyInstaller 6. Run `python build_windows.py` to produce the portable folder and ZIP in `dist/`.

## 30-second quickstart

With Python 3.11+ installed, run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python scene_index.py examples/strings.csv examples/screens --html report.html
```

Open `report.html` in a browser. Select **Needs review** and search for `Charge`. Both the training screen and the market use that word. Click a thumbnail to inspect the scene, then use **Assign scene** to pair each ID with the right screenshot.

Use **Reject** to clear the selection and reject the entire row, or **Reset** to undo a decision. Before closing the tab, choose **Save HTML copy** to resume later with your decisions intact. **Download JSON** exports the current decisions for all rows, even when a filter is active.

## Use your own files

- Supply a UTF-8 CSV or an XLSX workbook with `id` and `text` columns. Scene Index reads the first worksheet and ignores extra columns.
- Put PNG, JPEG or WebP screenshots directly in one folder. Subfolders are skipped.
- For each screenshot, you can provide a UTF-8 transcript alongside it, such as `menu.txt` for `menu.png`. These sidecar files take precedence over OCR. The example includes one for every image.
- For images without sidecars, install Tesseract locally, put `tesseract` on your PATH and install the relevant language data. OCR defaults to English (`eng`).

```sh
python scene_index.py strings.xlsx screens --language eng+swe --html review.html --json initial.json
```

The optional `--json` file contains the initial candidates, scores and embedded previews. Both this file and the HTML include screenshot content. Check for sensitive information before sharing.

## Interpreting matches

A 100% score means the normalized words match. Case and punctuation differences can disappear during normalization. Lower scores measure text similarity, not the probability that a scene is correct. Duplicate IDs or text, repeated occurrences, multiple candidate scenes and approximate matches trigger review. Check the transcript or OCR language if a visible string comes up missing.

## Tests

```sh
python -m unittest discover -s tests
```

Released under the [MIT License](LICENSE).
