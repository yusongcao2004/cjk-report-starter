"""Regression cases for reading sources, choosing fonts and replacing outputs."""

import os

from build_report import FONT_PATHS, checked_font


SHORT = "# 纸\n折\n---\n# 带\n痕"


def test_source_edges(work, command):
    source = work / "纸 带.md"
    source.write_bytes(SHORT.replace("\n", "\r\n").encode("utf-8-sig"))
    command("build_report.py", "--check-source", source)
    source.write_bytes(b"\xff")
    command("build_report.py", "--check-source", source, error="utf-8")
    source.write_bytes(b"")
    command("build_report.py", "--check-source", source, error="expected two pages")
    print("PASS: UTF-8 signature, CRLF, empty and invalid UTF-8 sources")

    source.write_text(SHORT.replace("折", "折\b折"), encoding="utf-8")
    command("build_report.py", "--check-source", source, error="U+0008")
    print("PASS: a control character in body text is identified")

    missing = work / "absent.md"
    command("build_report.py", "--check-source", missing, error="FAIL:")
    command("build_report.py", missing, error="output PDF path", status=2)
    for extra in (["--face-index", "-1"], ["--font", missing], [work / "out.pdf"]):
        command("build_report.py", "--check-source", missing, *extra,
                error="takes only a source file", status=2)
    print("PASS: command usage is checked before opening any file")

    pipe = work / "source.pipe"
    os.mkfifo(pipe)
    command("build_report.py", "--check-source", pipe, error="regular source file")
    print("PASS: a named pipe as source is rejected without waiting for input")
    return 4


def test_build(work, font, command):
    from reportlab.pdfbase.ttfonts import TTFontMaker

    source = work / "alias source.md"
    source.write_text(SHORT, encoding="utf-8")
    alias = work / "another name.md"
    os.link(source, alias)
    command("build_report.py", source, alias, "--font", font, error="separate")
    case_alias = source.with_name(source.name.upper())
    if case_alias.exists():
        command("build_report.py", source, case_alias, "--font", font, error="separate")
    assert alias.samefile(source) and source.read_text(encoding="utf-8") == SHORT
    print("PASS: source aliases cannot be overwritten by the PDF")

    loop = work / "loop.pdf"
    loop.symlink_to(loop.name)
    command("build_report.py", source, loop, "--font", font, error="FAIL:")
    assert loop.is_symlink()
    pipe = work / "output.pipe"
    os.mkfifo(pipe)
    command("build_report.py", source, pipe, "--font", font, error="regular output file")
    assert pipe.is_fifo()
    print("PASS: invalid output paths are rejected and preserved")

    output = work / "retained.pdf"
    original = b"previous output"
    output.write_bytes(original)
    face = checked_font(font, None, []).face
    # Copy one face's text and metrics tables, deliberately omitting outlines.
    # The font opens, but embedding it must fail before replacing the output.
    tables = TTFontMaker()
    for tag in ("head", "hhea", "maxp", "OS/2", "hmtx", "loca", "cmap", "name", "post"):
        tables.add(tag, face.get_table(tag))
    single = work / "single.ttf"
    single.write_bytes(tables.makeStream())
    command("build_report.py", source, output, "--font", single, "--face-index", "2",
            error="only face index 0")
    command("build_report.py", source, output, "--font", font, "--face-index", "-1",
            error="zero or greater")
    for system_font in FONT_PATHS[:2]:
        if system_font.is_file() and font.samefile(system_font):
            alternate = system_font.with_name(system_font.name.swapcase())
            if alternate.exists():
                assert checked_font(alternate, None, []).face.name == face.name
    assert output.read_bytes() == original
    print("PASS: font face selection respects file identity and valid indexes")

    broken = work / "damaged.ttf"
    broken.write_bytes(b"\x00\x01\x00\x00" + bytes(8))
    command("build_report.py", source, output, "--font", broken, error="could not load")
    command("build_report.py", source, output, "--font", single, error="could not embed")
    assert output.read_bytes() == original
    print("PASS: damaged fonts fail cleanly during loading and embedding")

    source.write_text(SHORT.replace("痕", "\U0002000b"), encoding="utf-8")
    command("build_report.py", source, output, "--font", font,
            error="page 2: cannot map U+2000B")
    assert output.read_bytes() == original
    print("PASS: an unmappable supplementary character preserves the previous PDF")
    return 5
