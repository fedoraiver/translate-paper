# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26.0,<2"]
# ///
import unittest

from prepare_paper import apply_reviewed_boundary, visual_label


class RomanPaperBoundaryTests(unittest.TestCase):
    def test_roman_table_captions_are_detected(self):
        self.assertEqual(visual_label("TABLE IX: Accuracy"), ("table", "table-IX"))
        self.assertIsNone(visual_label("Table information is unavailable"))

    def test_reviewed_roman_conclusion_needs_no_missing_conclusion_override(self):
        elements = [
            {"id": unit_id, "order": order, "kind": "heading",
             "render_mode": "text", "source_text": text, "span_runs": []}
            for order, (unit_id, text) in enumerate([
                ("intro", "I. INTRODUCTION"),
                ("conclusion", "VIII. CONCLUSION AND FUTURE WORKS"),
                ("references", "REFERENCES"),
            ], 1)
        ]
        boundary = apply_reviewed_boundary(elements, {
            "source_sha256": "source", "reviewed": True,
            "start_id": "intro", "stop_before_id": "references",
            "allow_missing_conclusion": False,
            "reason": "Verified Roman-numbered paper sections.",
        }, "source")
        self.assertEqual(boundary["conclusion_id"], "conclusion")
        self.assertTrue(elements[0]["translatable"])
        self.assertTrue(elements[1]["translatable"])
        self.assertFalse(elements[2]["translatable"])


if __name__ == "__main__":
    unittest.main()
