"""Verify a two-page report against its source and its internal links."""

import argparse
import sys
from pathlib import Path

from build_report import read_pages

try:
    import fitz
except ImportError:
    fitz = None


def compact(text):
    return "".join(text.split())


def page_glyphs(page):
    # Read past the page edge so clipped text can still be diagnosed.
    flags = fitz.TEXTFLAGS_RAWDICT & ~fitz.TEXT_PRESERVE_IMAGES & ~fitz.TEXT_MEDIABOX_CLIP
    data = page.get_text("rawdict", sort=True, clip=fitz.INFINITE_RECT(), flags=flags)
    bounds = page.rect + (-1, -1, 1, 1)
    glyphs = []
    rows = []
    for block in data["blocks"]:
        for line in block.get("lines", []):
            chars = [ch for span in line["spans"] if span["alpha"] > 0
                     for ch in span["chars"] if compact(ch["c"])]
            if not chars:
                continue
            for ch in chars:
                box = fitz.Rect(ch["bbox"])
                if not bounds.contains(box):
                    raise ValueError("text extends past the page edge")
                glyphs.append((compact(ch["c"]), box))
            if line["dir"] == (1.0, 0.0):
                box = fitz.Rect(line["bbox"])
                baseline = chars[0]["origin"][1]
                for other, other_baseline in rows:
                    height = min(box.height, other.height)
                    shared_width = min(box.x1, other.x1) - max(box.x0, other.x0)
                    if abs(baseline - other_baseline) < height / 4 and shared_width > height / 2:
                        raise ValueError("horizontal text rows overlap")
                rows.append((box, baseline))
    return glyphs


def destination(link):
    if link["kind"] == fitz.LINK_GOTO and link.get("page", -1) >= 0:
        return link["page"] + 1
    # MuPDF returns some PDF /Fit destinations as one-based page strings.
    if link["kind"] == fitz.LINK_NAMED and str(link.get("page", "")).isdigit():
        return int(link["page"])
    return None


def check_page(page, source):
    if abs(page.rect.width - 595.28) > 1 or abs(page.rect.height - 841.89) > 1:
        raise ValueError("expected an A4 portrait page")
    fonts = page.get_fonts()
    if not fonts:
        raise ValueError("page has no font resources")
    for xref, _, _, name, *_ in fonts:
        if not xref or not page.parent.extract_font(xref)[3]:
            raise ValueError("font is not embedded: {}".format(name))
    glyphs = page_glyphs(page)
    actual = "".join(text for text, _ in glyphs)
    expected = compact("".join([source.title] + list(source.paragraphs) + [source.link_text]))
    if actual != expected:
        offset = next((i for i, pair in enumerate(zip(actual, expected)) if pair[0] != pair[1]),
                      min(len(actual), len(expected)))
        raise ValueError("text differs at character {} (expected {!r}, read {!r})".format(
            offset + 1, expected[offset:offset + 8], actual[offset:offset + 8]))

    links = page.get_links()
    # get_links() omits annotations with an unresolvable destination.
    annotations = sum(kind == fitz.PDF_ANNOT_LINK for _, kind, _ in page.annot_xrefs())
    if len(links) != annotations:
        raise ValueError("unresolved link annotation")
    if source.link_page is None:
        if links:
            raise ValueError("unexpected link")
        return
    if not links:
        raise ValueError("missing internal link")
    if len(links) != 1:
        raise ValueError("expected one link for the printed label")
    link = links[0]
    if destination(link) != source.link_page:
        raise ValueError("expected an internal link to page {}".format(source.link_page))
    label_start = len(actual) - len(compact(source.link_text))
    offset = 0
    # Allow one point of rounding between extracted glyphs and annotation coordinates.
    label_bounds = link["from"] + (-1, -1, 1, 1)
    for text, box in glyphs:
        if offset >= label_start and not label_bounds.contains(box):
            raise ValueError("link rectangle misses its label")
        if offset < label_start and (box.tl + box.br) / 2 in link["from"]:
            raise ValueError("link rectangle covers other text")
        offset += len(text)


def verify(source_path, pdf_path):
    if getattr(fitz, "pymupdf_version_tuple", ()) < (1, 25, 3):
        raise ValueError("the PDF check needs PyMuPDF 1.25.3 or later")
    pages = read_pages(source_path)
    if len(pages) != 2:
        raise ValueError("expected two pages in the source")
    with fitz.open(str(pdf_path)) as document:
        if not document.is_pdf or document.needs_pass or document.metadata.get("encryption"):
            raise ValueError("expected a readable, unencrypted PDF")
        if len(document) != 2:
            raise ValueError("expected two PDF pages, found {}".format(len(document)))
        for index, source in enumerate(pages):
            try:
                check_page(document[index], source)
            except ValueError as exc:
                raise ValueError("page {}: {}".format(index + 1, exc)) from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    try:
        verify(args.source, args.pdf)
    except (OSError, RuntimeError, ValueError) as exc:
        print("FAIL: {}".format(exc), file=sys.stderr)
        return 1
    print("PASS: verified two A4 pages, embedded fonts, page text and internal links")
    return 0


if __name__ == "__main__":
    sys.exit(main())
