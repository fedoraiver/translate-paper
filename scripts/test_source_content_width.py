"""Regression coverage for page-specific visual fallback calibration."""

import unittest

import prepare_paper


class SourceContentWidthTests(unittest.TestCase):
    def test_two_columns_use_content_envelope_not_largest_block(self):
        elements = [
            {"page": 1, "kind": "body", "render_mode": "text", "bbox": bbox}
            for bbox in ([50, 100, 290, 700], [320, 100, 560, 700])
        ]
        elements.extend([
            {"page": 1, "kind": "header", "render_mode": "text", "bbox": [0, 0, 610, 20]},
            {"page": 1, "kind": "body", "render_mode": "text", "bbox": [0, 30, 610, 50],
             "render_suppressed": True},
            {"page": 2, "kind": "body", "render_mode": "text", "bbox": [0, 100, 610, 700]},
        ])
        width = prepare_paper._source_content_width({"page": 1, "width": 612}, elements)
        self.assertEqual(width, 510)
        self.assertAlmostEqual(240 / width, 240 / 510)

    def test_one_column_and_missing_text_keep_existing_calibration(self):
        page = {"page": 1, "width": 600}
        self.assertEqual(prepare_paper._source_content_width(page, [
            {"page": 1, "kind": "body", "render_mode": "text", "bbox": [50, 100, 550, 700]}
        ]), 500)
        self.assertEqual(prepare_paper._source_content_width(page, []), 516)


if __name__ == "__main__":
    unittest.main()
