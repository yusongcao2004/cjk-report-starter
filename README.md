# CJK report starter

English · [简体中文](README.zh-CN.md) · [Deutsch](README.de.md)

I use a short paper-fold experiment to show how a paragraph can end up on the wrong page of a PDF. Even when both pages still fit on A4, I want to know which page changed.

## Build and check the sample

I run these commands from the repository root on macOS. I tested with Python 3.9.6, ReportLab 4.5.1, PyMuPDF 1.26.5 and the system font STHeiti Light. If I have the packages in a virtual environment, I set `PYTHON` to its Python executable.

```sh
python_bin=${PYTHON:-/usr/bin/python3}
"$python_bin" -B build_report.py sample.md expected.pdf
"$python_bin" -B check_export.py sample.md expected.pdf
```

The first command writes two portrait A4 pages and replaces the output file only after the export succeeds. The second checks the page size, embedded fonts, text on each page and the link over its printed label. A failed check exits with an error and explains what it found.

I keep the PDF and font files out of the repository. To choose another local TrueType font, I pass its path with `--font`. [Font selection and glyph coverage](font-check.md)

## Run the tests

```sh
tests/run.sh
```

I use `PYTHON` to choose a different test interpreter and `CJK_FONT` to choose a font file. The source checks need only Python 3.9 or later. If the PDF packages or the font file are missing, the test summary says which checks were skipped.

In `fixtures/wrong-page.md` I deliberately put the second heading before the page break. The source check identifies page 1. In another test I move one paragraph across the break, build the PDF and check it against the original sample. Both versions have two pages and contain the same sentences. The checker reports where the text on page 1 first differs.

I compare text in reading order and ignore whitespace. I inspect the rendered pages for missing strokes, subtle overlaps and awkward line endings. I tested the Chinese sample on macOS. [Source format and visual checks](two-page-layout.md)
