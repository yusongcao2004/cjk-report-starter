# Keeping a paragraph on the right page

I write both pages in one UTF-8 file. I start each page with a `# ` heading and give each paragraph its own line. I reserve lines starting with `#` for headings and lines starting with `[` for links. I put `---` on a line by itself between the two pages. Each page can end with one link to the other page, such as `[翻页](#page-2)`. I use blank lines to make the source easier to read.

I set both pages explicitly. Body text wraps inside the column. A title or link that is too wide, or body text that reaches the bottom margin, stops the export. To check a draft before choosing a font, run this from the repository root.

```sh
/usr/bin/python3 -B build_report.py --check-source sample.md
```

In `fixtures/wrong-page.md` the second heading appears on the first page. Move the break just above that heading and put the link at the end of the first page to repair the source. A subtler error is moving only a body paragraph while leaving both headings in place. The tests build that case and compare the PDF with the original source. Both pages still exist, but the first unexpected character identifies where the contents start to differ.

When reviewing a print, look for one drawn corner above the first title and two above the second. The first page ends with an underlined link. Click the label in a PDF viewer and check that the next page begins with 从开口读出差别. Compare the last sentence on each page with its source. Finally, look down each column for overlapping lines and clipped strokes, especially at line breaks.
