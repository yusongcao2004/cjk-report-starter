"""Run the public commands against the sample and controlled failures."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "sample.md"
FIXTURES = ROOT / "fixtures"
sys.path.insert(0, str(ROOT))
from build_report import find_default_font, read_pages
from test_build import test_build, test_source_edges
from test_check import test_check


def command(script, *args, error=None, status=None):
    cmd = [sys.executable, "-B", str(ROOT / script), *map(str, args)]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            encoding="utf-8", timeout=20)
    expected_status = int(error is not None) if status is None else status
    if result.returncode != expected_status:
        raise AssertionError(f"{script}: expected exit {expected_status}, "
                             f"got {result.returncode}: {result.stdout.strip()}")
    if error is not None and (error.lower() not in result.stdout.lower()
                              or "Traceback" in result.stdout):
        raise AssertionError(f"{script}: expected rejection mentioning {error!r}, "
                             f"got {result.stdout.strip()!r}")


def test_source():
    command("build_report.py", "--check-source", SAMPLE)
    pages = read_pages(SAMPLE)
    assert [p.title for p in pages] == ["做出两种折痕", "从开口读出差别"]
    assert all(p.paragraphs for p in pages) and pages[0].link_page == 2
    print("PASS: sample has two titled pages of text and a link to page 2")
    command("build_report.py", "--check-source", FIXTURES / "wrong-page.md",
            error="page 1: second heading before the page break")
    print("PASS: misplaced heading rejected on page 1")


def test_exit_status():
    # Invalid syntax exits 2. A test expecting an input rejection (1) must fail
    # even if it happens to match the diagnostic produced by the parser.
    try:
        command("build_report.py", "--face-index", "invalid", SAMPLE, error="invalid int value")
    except AssertionError as exc:
        assert "expected exit 1, got 2" in str(exc), exc
    else:
        raise AssertionError("argument parsing was mistaken for a rejected input file")
    print("PASS: argument errors and rejected input files have distinct exit codes")


def pdf_prerequisites():
    try:
        import reportlab
        import fitz
    except ImportError as exc:
        print(f"SKIP: PDF tests need ReportLab and PyMuPDF ({exc})")
        return None
    configured = os.environ.get("CJK_FONT")
    font = Path(configured).expanduser() if configured else find_default_font()
    if font is None or not font.is_file():
        print("SKIP: no CJK font found; set CJK_FONT to a supported font file")
        return None
    return fitz, font.resolve()


def test_pdf(work, fitz, font):
    output = work / "report.pdf"
    command("build_report.py", SAMPLE, output, "--font", font)
    command("check_export.py", SAMPLE, output)
    print("PASS: exported sample matches its text, pages and internal link")

    original = output.read_bytes()
    command("build_report.py", FIXTURES / "missing-glyph.md", output, "--font", font,
            error="U+0378")
    assert output.read_bytes() == original, "failed export changed the previous PDF"
    print("PASS: missing glyph U+0378 rejected and previous PDF preserved")

    first, second = SAMPLE.read_text(encoding="utf-8").split("\n---\n")
    moved = read_pages(SAMPLE)[1].paragraphs[0]
    assert second.count(moved) == 1
    heading, rest = first.split("\n", 1)
    first = "\n".join((heading, "", moved, rest))
    altered = work / "moved.md"
    altered.write_text(first + "\n---\n" + second.replace(moved, "", 1), encoding="utf-8")
    moved_pdf = work / "moved.pdf"
    command("build_report.py", altered, moved_pdf, "--font", font)
    command("check_export.py", altered, moved_pdf)
    command("check_export.py", SAMPLE, moved_pdf, error="page 1: text differs at character")
    print("PASS: a valid two-page PDF with one paragraph moved to page 1 is rejected")

    no_link = work / "no-link.pdf"
    with fitz.open(str(output)) as document:
        page = document[0]
        links = page.get_links()
        assert len(links) == 1, "expected one internal link on page 1"
        page.delete_link(links[0])
        document.save(str(no_link))
    command("check_export.py", SAMPLE, no_link, error="link")
    print("PASS: removing the PDF link while keeping its printed label is detected")

    no_font = work / "no-font.pdf"
    with fitz.open(str(output)) as document:
        original_text = [page.get_text() for page in document]
        font_xref = document[0].get_fonts()[-1][0]
        kind, reference = document.xref_get_key(font_xref, "FontDescriptor")
        assert kind == "xref", "expected an embedded TrueType font descriptor"
        document.xref_set_key(int(reference.split()[0]), "FontFile2", "null")
        document.save(str(no_font), garbage=4)
    with fitz.open(str(no_font)) as document:
        assert [page.get_text() for page in document] == original_text
    command("check_export.py", SAMPLE, no_font, error="font is not embedded")
    print("PASS: a removed font subset is detected even with all text still extractable")
    return 5 + test_build(work, font, command) + test_check(work, fitz, output, command, SAMPLE)


def test_runner(work):
    # A bad font is present. The suite should actually try exporting and fail.
    # Use a symlink for TMPDIR, as on macOS, and start outside the repository.
    scratch = work / "scratch"
    scratch.mkdir()
    alias = work / "temporary directory"
    alias.symlink_to(scratch, target_is_directory=True)
    tests_dir = work / "copy with newline\n" / "tests"
    tests_dir.mkdir(parents=True)
    for filename in ("run.sh", "test_report.py"):
        (tests_dir / filename).symlink_to(ROOT / "tests" / filename)
    env = dict(os.environ, PYTHON=sys.executable, PYTHONOPTIMIZE="2", TMPDIR=str(alias),
               CJK_FONT=str(SAMPLE))
    result = subprocess.run([str(tests_dir / "run.sh")], cwd=work, env=env,
                            capture_output=True, encoding="utf-8", timeout=60)
    assert result.returncode == 1, (result.stdout, result.stderr)
    assert "font" in result.stderr.lower() and "Traceback" not in result.stderr, result.stderr
    assert not list(scratch.glob("report tests *")), "test runner left its temporary directory"
    print("PASS: test entry point rejects an unusable font and cleans its temporary directory")


def main():
    if not __debug__:
        raise RuntimeError("test assertions are disabled")

    def stop(signum, frame):
        raise SystemExit(128 + signum)

    for signum in (signal.SIGHUP, signal.SIGTERM):
        signal.signal(signum, stop)
    with tempfile.TemporaryDirectory(prefix="report tests ") as directory:
        work = Path(directory).resolve(strict=True)
        test_source()
        test_exit_status()
        passed = 3 + test_source_edges(work, command)
        available = pdf_prerequisites()
        if available is None:
            print(f"SUMMARY: {passed} passed, PDF tests skipped")
        else:
            passed += test_pdf(work, *available)
            test_runner(work)
            print(f"SUMMARY: {passed + 1} passed")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"SUMMARY: FAILED ({exc or type(exc).__name__})", file=sys.stderr)
        sys.exit(1)
