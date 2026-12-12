# Choosing a font

The exporter reads a local TrueType outline font. A `.ttc` is a collection, so a valid file path can still select the wrong face. The default macOS collections use face 1 for Simplified Chinese. Other fonts start at face 0 unless you pass `--face-index`. For a custom font, pass `--font` followed by its file path. CFF outlines and system font fallback are outside the scope of this exporter.

Before drawing a page, the exporter looks up each source code point in the selected face. In `fixtures/missing-glyph.md`, the character between the brackets on the first page is U+0378, an unassigned code point. It may look blank in an editor. The macOS sample font has no glyph for it. The exporter reports `page 1: font is missing U+0378` and leaves any previous PDF in place.

The exporter also rejects characters above U+FFFF. With the tested ReportLab version, a font can draw one of these characters while the PDF loses it when I copy the text. The error gives the page and code point so I can find the character in the source.

The font's OS/2 table records embedding flags. The exporter refuses restricted embedding, bitmap-only embedding and a prohibition on subsetting. Check the font license for your intended use. The macOS sample face has an embedding flag value of zero. The exported PDF contains its own outline subset and Unicode mapping.

A positive character lookup cannot tell whether a regional glyph shape looks right. On the first page, compare the rendered title with the source heading and look closely at 折痕. Check the outlines in both large and body text. The small folded-corner marks at the top are drawn as paths, so they provide an independent visual reference.
