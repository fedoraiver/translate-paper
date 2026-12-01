# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26.0,<2", "pillow>=10.4.0,<13"]
# ///
import tempfile
from pathlib import Path
import unittest

import pymupdf
import native_latex
from render_translation import boundary_page_segments


class BoundaryInkClearanceTests(unittest.TestCase):
    def test_partial_tail_crop_omits_suppressed_running_header(self):
        units = [
            {"id": "header", "page": 4, "bbox": [45, 74, 460, 82],
             "render_suppressed": True},
            {"id": "conclusion", "page": 4, "bbox": [45, 545, 280, 665]},
            {"id": "references", "page": 4, "bbox": [45, 686, 280, 725]},
            {"id": "references-continued", "page": 4, "bbox": [309, 94, 549, 610]},
        ]
        segments = boundary_page_segments(
            units, {"references", "references-continued"},
            {"page": 4, "width": 595, "height": 842, "columns": 2},
            "tail-original",
        )
        self.assertEqual([item["source_bbox"][1] for item in segments], [674, 83])
        self.assertTrue(pymupdf.Rect(segments[1]["source_bbox"]).contains(
            pymupdf.Rect(units[3]["bbox"])))

    def test_tail_crop_clears_descender_ink_beyond_extracted_body_box(self):
        units = [
            {"id": "body", "page": 1, "bbox": [315, 90, 560, 100]},
            {"id": "references", "page": 1, "bbox": [380, 110, 475, 125]},
        ]
        segments = boundary_page_segments(units, {"references"}, {
            "page": 1, "width": 612, "height": 792, "columns": 2,
        }, "tail-original")
        self.assertEqual(segments[0]["source_bbox"][1], 101)
        self.assertTrue(pymupdf.Rect(segments[0]["source_bbox"]).contains(
            pymupdf.Rect(units[1]["bbox"])))
        with tempfile.TemporaryDirectory() as directory, pymupdf.open() as source:
            page = source.new_page(width=612, height=792)
            page.draw_line((400, 100.5), (402, 100.5), width=0.3)
            page.insert_text((380, 120), "REFERENCES", fontsize=9)
            root = Path(directory)
            with pymupdf.open() as body:
                body.new_page().insert_text((72, 72), "translated")
                body.save(root / "body.pdf")
            native_latex.compose_final_pdf(root / "output.pdf", root / "body.pdf", source, [], segments)
            with pymupdf.open(root / "output.pdf") as output:
                pixels = output[1].get_pixmap(matrix=pymupdf.Matrix(4, 4),
                    clip=pymupdf.Rect(399, 100.1, 403, 100.8), colorspace=pymupdf.csGRAY)
                self.assertTrue(all(value == 255 for value in pixels.samples))
                self.assertIn("REFERENCES", output[1].get_text())


if __name__ == "__main__":
    unittest.main()
