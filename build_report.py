"""Print a small, explicitly paginated Chinese report."""

import argparse
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import stat
import struct
import sys
import tempfile
from typing import List, Optional


FONT_PATHS = (
    Path("/System/Library/Fonts/STHeiti Light.ttc"),
    Path("/System/Library/Fonts/STHeiti Medium.ttc"),
    Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
    Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
)


@dataclass
class Page:
    title: str
    paragraphs: List[str] = field(default_factory=list)
    link_text: str = ""
    link_page: Optional[int] = None


def read_pages(source):
    """Read the deliberately small input format, keeping page boundaries."""
    if not stat.S_ISREG(source.stat().st_mode):
        raise ValueError("expected a regular source file")
    groups = [[]]
    text = source.read_text(encoding="utf-8-sig")
    control = re.search(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\x9f]", text)
    if control:
        raise ValueError(f"source contains control character U+{ord(control[0]):04X}")
    for line in text.splitlines():
        line = line.strip()
        if line == "---":
            groups.append([])
        elif line:
            groups[-1].append(line)
    if len(groups) != 2:
        raise ValueError("expected two pages separated by one line containing ---")

    pages = []
    for number, lines in enumerate(groups, 1):
        if not lines or not lines[0].startswith("# "):
            raise ValueError(f"page {number}: start the page with a # heading")
        page = Page(lines[0][2:].strip())
        for line in lines[1:]:
            if line.startswith("#"):
                raise ValueError(f"page {number}: second heading before the page break")
            if page.link_page is not None:
                raise ValueError(f"page {number}: the page link must be last")
            if line.startswith("["):
                link = re.fullmatch(r"\[([^\[\]]+)\]\(#page-([12])\)", line)
                if not link or not link[1].strip() or int(link[2]) == number:
                    raise ValueError(f"page {number}: expected a link to the other page")
                page.link_text = link[1]
                page.link_page = int(link[2])
            else:
                page.paragraphs.append(line)
        if not page.paragraphs:
            raise ValueError(f"page {number}: include at least one body paragraph")
        pages.append(page)
    return pages


def find_default_font():
    return next((path for path in FONT_PATHS if path.is_file()), None)


def default_face_index(path):
    return int(any(p.is_file() and path.samefile(p) for p in FONT_PATHS[:2]))


def checked_font(path, face_index, pages):
    from reportlab.pdfbase.ttfonts import TTFont, TTFError

    if face_index is None:
        face_index = default_face_index(path)
    if face_index < 0:
        raise ValueError("face index must be zero or greater")
    try:
        font = TTFont("ReportText", str(path), subfontIndex=face_index)
    except (TTFError, LookupError, struct.error, ZeroDivisionError) as error:
        raise ValueError("could not load that TrueType font and face index") from error
    if face_index and font.face.fileKind != "TTC":
        raise ValueError("a standalone font has only face index 0")
    if "OS/2" not in font.face.table:
        raise ValueError("font lacks an OS/2 embedding-permissions table")
    flags = struct.unpack_from(">H", font.face.get_table("OS/2"), 8)[0]
    if flags & 0x0302:
        raise ValueError("the font flags restrict embedding TrueType outline subsets")
    for number, page in enumerate(pages, 1):
        content = "".join([page.title, *page.paragraphs, page.link_text])
        # ReportLab's TrueType Unicode map uses a single UTF-16 code unit.
        for char in content:
            if ord(char) > 0xFFFF:
                raise ValueError(f"page {number}: cannot map U+{ord(char):04X} to PDF text")
        missing = sorted({ord(char) for char in content
                          if not font.face.charToGlyph.get(ord(char))})
        if missing:
            codes = ", ".join(f"U+{value:04X}" for value in missing)
            raise ValueError(f"page {number}: font is missing {codes}")
    return font


def wrap_paragraph(text, font, size, width):
    """Break at glyph boundaries, keeping common closing punctuation with its text."""
    start = 0
    line_width = 0
    for index, char in enumerate(text):
        advance = font.stringWidth(char, size)
        if advance > width:
            raise ValueError("a glyph is wider than the text column")
        if line_width + advance > width:
            end = index
            if char in "。，；：！？、）》」』】" and index - start > 1:
                end -= 1
            yield text[start:end]
            start = end
            line_width = font.stringWidth(text[start:index], size)
        line_width += advance
    yield text[start:]


def draw_folio(canvas, page_number, x, y):
    """One or two folded corners mark the page, including on a monochrome print."""
    canvas.saveState()
    canvas.setStrokeColorRGB(0.13, 0.36, 0.36)
    canvas.setLineWidth(1.3)
    for offset in range(0, page_number * 10, 10):
        corner = canvas.beginPath()
        corner.moveTo(x + offset, y)
        corner.lineTo(x + offset, y + 13)
        corner.lineTo(x + offset + 8, y + 5)
        corner.close()
        canvas.drawPath(corner)
    canvas.restoreState()


def draw_page(canvas, font, page, number, width, height):
    left = 60
    right = width - left
    column = right - left
    canvas.bookmarkPage(f"page-{number}")
    canvas.setStrokeColorRGB(0.13, 0.36, 0.36)
    canvas.line(left, height - 58, right, height - 58)
    draw_folio(canvas, number, right - 20, height - 49)
    canvas.setFillColorRGB(0.10, 0.16, 0.17)
    canvas.setFont(font.fontName, 26)
    if font.stringWidth(page.title, 26) > column:
        raise ValueError(f"page {number}: title exceeds the text column")
    canvas.drawString(left, height - 117, page.title)

    size = 15
    y = height - 181
    canvas.setFont(font.fontName, size)
    for paragraph in page.paragraphs:
        for line in wrap_paragraph(paragraph, font, size, column):
            if y < 72:
                raise ValueError(f"page {number}: body exceeds the bottom margin")
            canvas.drawString(left, y, line)
            y -= 26
        y -= 19
    if page.link_page is not None:
        link_width = font.stringWidth(page.link_text, size)
        if link_width > column or y < 72:
            raise ValueError(f"page {number}: link does not fit inside the margins")
        canvas.setFillColorRGB(0.10, 0.32, 0.34)
        canvas.drawString(left, y, page.link_text)
        canvas.line(left, y - 4, left + link_width, y - 4)
        canvas.linkRect("", f"page-{page.link_page}",
                        (left, y - 6, left + link_width, y + size), thickness=0)
    canvas.showPage()


def export(pages, output, font_path, face_index):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.pdfdoc import PDFError
    from reportlab.pdfgen.canvas import Canvas

    font = checked_font(font_path, face_index, pages)
    pdfmetrics.registerFont(font)
    # Replace the destination only after every page fits and the PDF is closed.
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as handle:
        pending = Path(handle.name)
    try:
        canvas = Canvas(str(pending), pagesize=A4, invariant=1, lang="zh-Hans",
                        initialFontName=font.fontName, pageCompression=1)
        canvas.setAuthor("")
        canvas.setCreator("")
        canvas.setProducer("")
        canvas.setTitle(pages[0].title)
        canvas.setSubject("")
        canvas.setKeywords("")
        for number, page in enumerate(pages, 1):
            draw_page(canvas, font, page, number, *A4)
        try:
            canvas.save()
        except (PDFError, LookupError, struct.error, ZeroDivisionError) as error:
            raise ValueError("could not embed the selected TrueType font") from error
        os.replace(pending, output)
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--font", type=Path, help="path to a TrueType font or collection")
    parser.add_argument("--face-index", type=int, help="zero-based face in a collection")
    parser.add_argument("--check-source", action="store_true", help="check the source structure only")
    args = parser.parse_args()
    if args.check_source:
        if any(value is not None for value in (args.output, args.font, args.face_index)):
            parser.error("--check-source takes only a source file")
    elif args.output is None:
        parser.error("supply the output PDF path")
    try:
        pages = read_pages(args.source)
        if args.check_source:
            print("PASS: source has two structured pages")
            return 0
        font = args.font if args.font is not None else find_default_font()
        if font is None or not font.is_file():
            raise ValueError("no font file found; supply a CJK TrueType font with --font")
        try:
            existing = args.output.stat()
        except FileNotFoundError:
            pass
        else:
            if not stat.S_ISREG(existing.st_mode):
                raise ValueError("expected a regular output file")
            if args.output.samefile(args.source) or args.output.samefile(font):
                raise ValueError("output must be separate from the source and font")
        export(pages, args.output, font, args.face_index)
    except ImportError:
        print("FAIL: PDF export requires ReportLab in this interpreter", file=sys.stderr)
        return 1
    except (ValueError, OSError, struct.error) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print("PASS: wrote two A4 pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
