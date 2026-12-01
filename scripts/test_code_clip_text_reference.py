#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26.0,<2", "pillow>=10.4.0,<13"]
# ///
"""Separate reviewed transcription errors from actual code clip loss."""

import unittest

import pymupdf

from check_translation import validate_code_preservation


class CodeClipTextReferenceTests(unittest.TestCase):
    def validate(self, reviewed, output_text):
        bbox = [50, 50, 300, 110]
        unit = {"id": "code", "kind": "code", "page": 1, "bbox": bbox,
                "source_text": reviewed, "render_mode": "source_clip"}
        placement = {"id": "code", "ids": ["code"], "render_mode": "source_clip",
                     "source_page": 1, "source_bbox": bbox,
                     "output_page": 1, "bbox": bbox}
        with pymupdf.open() as source, pymupdf.open() as output:
            source.new_page(width=400, height=200).insert_text(
                (60, 75), "return x + 1\nreturn y")
            output.new_page(width=400, height=200).insert_text((60, 75), output_text)
            return validate_code_preservation(
                output, [unit], {"placements": [placement]}, source_document=source)

    def test_unchanged_actual_clip_reports_only_stale_review(self):
        errors = self.validate("return 1 + x\nreturn y", "return x + 1\nreturn y")
        self.assertEqual(errors, ["code: reviewed code text differs from its actual source clip."])

    def test_exact_review_and_clip_pass(self):
        self.assertEqual(self.validate("return x + 1\nreturn y", "return x + 1\nreturn y"), [])

    def test_missing_character_or_line_and_reordered_output_fail(self):
        for output_text in ("return x +\nreturn y", "return x + 1", "return 1 + x\nreturn y"):
            with self.subTest(output_text=output_text):
                errors = self.validate("return x + 1\nreturn y", output_text)
                self.assertEqual(errors, ["code: code text is missing or changed in its output clip."])

    def test_output_matching_wrong_review_still_fails_both_checks(self):
        errors = self.validate("return 1 + x\nreturn y", "return 1 + x\nreturn y")
        self.assertEqual(len(errors), 2)


if __name__ == "__main__":
    unittest.main()
