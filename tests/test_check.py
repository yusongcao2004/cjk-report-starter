"""Regressions for PDF text, link annotations and encryption."""

import os


def test_check(work, fitz, output, command, sample):
    pipe = work / "input pipe"
    os.mkfifo(pipe)
    command("check_export.py", sample, pipe, error="file")
    print("PASS: the PDF input must be a regular file")

    bogus = work / "altered export.pdf"
    with fitz.open(output) as document:
        page = document[0]
        for xref in page.get_contents():
            contents = document.xref_stream(xref)
            # PDF text rendering mode 3 leaves the text selectable but paints nothing.
            document.update_stream(xref, contents.replace(b"\nBT ", b"\nBT 3 Tr "))
        document.save(bogus)
    command("check_export.py", sample, bogus, error="page 1: text differs")
    print("PASS: invisible page text cannot satisfy the source comparison")

    for extra_page in (0, 1):
        with fitz.open(output) as document:
            page = document[extra_page]
            page.insert_link({"kind": fitz.LINK_GOTO, "page": 1 - extra_page,
                              "from": fitz.Rect(1, 1, 10, 10), "to": fitz.Point(0, 0)})
            if extra_page == 1:
                # The second page has no source link. Drop the action from the new one.
                xref = page.annot_xrefs()[0][0]
                document.xref_set_key(xref, "A", "null")
            document.save(bogus)
        expected = "expected one link" if extra_page == 0 else "unresolved link annotation"
        command("check_export.py", sample, bogus, error=expected)
    print("PASS: extra and unresolved PDF link annotations are detected")

    with fitz.open(output) as document:
        page = document[0]
        link = page.get_links()[0]
        label = fitz.Rect(page.get_text("words")[-1][:4])
        center = (label.y0 + label.y1) / 2
        strip = fitz.Rect(label.x0, center - 0.05, label.x1, center + 0.05)
        page.delete_link(link)
        page.insert_link({"kind": fitz.LINK_GOTO, "page": 1, "from": strip,
                          "to": fitz.Point(0, 0)})
        document.save(bogus)
    command("check_export.py", sample, bogus, error="link rectangle misses its label")
    print("PASS: a thin link through the label's center is rejected")

    with fitz.open(output) as document:
        document.save(bogus, encryption=fitz.PDF_ENCRYPT_AES_256)
    command("check_export.py", sample, bogus, error="unencrypted PDF")
    print("PASS: an encrypted report that opens without a password is detected")
    return 5
