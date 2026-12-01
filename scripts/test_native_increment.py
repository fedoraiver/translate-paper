#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26.0,<2"]
# ///
"""The Unicode increment symbol survives prose, emphasis and native math."""

from collections import Counter
from pathlib import Path
import shutil
import tempfile
import unittest

import pymupdf

import native_latex
from typography import ZH_ACADEMIC_V1


class NativeIncrementTests(unittest.TestCase):
    def test_increment_and_greek_delta_keep_distinct_commands(self):
        self.assertEqual(
            native_latex.latex_escape_text("增量∆与希腊Δ"),
            r"增量\(\increment\)与希腊\(\Delta\)",
        )

    def test_reviewed_unicode_increment_remains_native_math(self):
        tex, status = native_latex.resolve_inline_math({
            "token": "[[Fincrement]]", "kind": "math", "tex": "∆x",
            "review_status": "manually_reviewed",
        }, {})
        self.assertEqual((tex, status), ("∆x", "manually_reviewed"))

    @unittest.skipUnless(shutil.which("lualatex"), "LuaLaTeX is unavailable")
    def test_plain_italic_and_math_increment_compile_as_embedded_text(self):
        node = {
            "id": "increment-regression",
            "element": {
                "style_tokens": {"I0001": "italic"},
                "inline_fragments": {"[[Fincrement]]": {
                    "token": "[[Fincrement]]", "kind": "math", "tex": "∆x",
                    "review_status": "manually_reviewed",
                }},
            },
            "text": (
                "普通文本增量∆与希腊Δ。[[PAR]]"
                "[[I0001_OPEN]]Italic 斜体增量∆。[[I0001_CLOSE]][[PAR]]"
                "数学片段[[Fincrement]]。"
            ),
        }
        content = native_latex.rich_text_to_latex(node, {}, Counter())
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            path = work / "increment.tex"
            path.write_text(
                native_latex._document_preamble(ZH_ACADEMIC_V1)
                + content + "\n" + r"\end{document}", encoding="utf-8",
            )
            pdf, metrics = native_latex.compile_body_tex(work, path)
            self.assertEqual(metrics["missing_glyphs"], 0)
            with pymupdf.open(pdf) as document:
                text = "".join(page.get_text() for page in document)
                self.assertEqual(text.count("∆"), 3, text)
                self.assertEqual(text.count("Δ"), 1, text)
                self.assertIn("普通文本增量", text)
                self.assertIn("斜体增量", text)
                self.assertFalse(any(page.get_images() for page in document))
                self.assertFalse(any(page.get_xobjects() for page in document))
                math_fonts = [font for page in document for font in page.get_fonts()
                              if "Math" in font[3]]
                self.assertTrue(math_fonts)
                self.assertTrue(all(document.extract_font(font[0])[3]
                                    for font in math_fonts))


if __name__ == "__main__":
    unittest.main()
