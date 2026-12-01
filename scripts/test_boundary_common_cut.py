# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26.0,<2"]
# ///
"""Unequal column boundaries must retain spanning originals in one clip."""
from pathlib import Path
import tempfile
import unittest

import pymupdf

import native_latex
from render_translation import boundary_page_segments, partition_translation_body


class BoundaryCommonCutTests(unittest.TestCase):
    def fixture(self):
        records = [
            ("title", [54, 50, 558, 78]),
            ("figure", [54, 79, 558, 285]),
            ("abstract", [54, 308, 297, 505]),
            ("permissions", [54, 520, 297, 693]),
            ("metadata", [315, 307, 558, 365]),
            ("intro", [315, 385, 558, 700]),
        ]
        elements = [
            {"id": unit_id, "order": order, "page": 1, "bbox": bbox,
             "translatable": unit_id == "intro"}
            for order, (unit_id, bbox) in enumerate(records, 1)
        ]
        page = {"page": 1, "width": 612, "height": 792, "columns": 2}
        return elements, page

    def assert_partition_coverage(self, elements, original_ids, segments):
        clips = [pymupdf.Rect(segment["source_bbox"]) for segment in segments]
        for index, clip in enumerate(clips):
            for other in clips[index + 1:]:
                self.assertTrue((clip & other).is_empty)
        for element in elements:
            rect = pymupdf.Rect(element["bbox"])
            if element["id"] in original_ids:
                self.assertEqual(sum(clip.contains(rect) for clip in clips), 1,
                                 element["id"])
            else:
                self.assertTrue(all((clip & rect).is_empty for clip in clips),
                                element["id"])
        for segment in segments:
            self.assertEqual(segment["target_left"], segment["source_bbox"][0])
            self.assertEqual(segment["target_top"], segment["source_bbox"][1])

    def test_front_cut_moves_above_other_column_abstract(self):
        elements, page = self.fixture()
        body, front, tail = partition_translation_body(elements, {
            "page_count": 1, "pages": [page],
            "boundary": {"introduction_id": "intro"},
        })
        self.assertEqual([element["id"] for element in body], ["intro"])
        self.assertEqual(tail, [])
        self.assertEqual([segment["source_bbox"] for segment in front], [
            [0, 0, 612, 307], [0, 307, 306, 792], [306, 307, 612, 377],
        ])
        self.assert_partition_coverage(
            elements, {element["id"] for element in elements[:-1]}, front)

    def test_tail_cut_moves_below_other_column_original_prose(self):
        elements, page = self.fixture()
        for element in elements:
            left, top, right, bottom = element["bbox"]
            element["bbox"] = [left, 792 - bottom, right, 792 - top]
        original_ids = {element["id"] for element in elements[:-1]}
        segments = boundary_page_segments(elements, original_ids, page, "tail-original")
        self.assertEqual([segment["source_bbox"] for segment in segments], [
            [0, 485, 612, 792], [0, 0, 306, 485], [306, 415, 612, 485],
        ])
        self.assert_partition_coverage(elements, original_ids, segments)

    def test_fractional_front_cut_assembles_without_precision_overflow(self):
        elements, page = self.fixture()
        elements[4]["bbox"][1] = 307.474
        _, front, tail = partition_translation_body(elements, {
            "page_count": 1, "pages": [page],
            "boundary": {"introduction_id": "intro"},
        })
        with tempfile.TemporaryDirectory() as directory, pymupdf.open() as source:
            source.new_page(width=612, height=792)
            for element in elements:
                left, top, _, _ = element["bbox"]
                source[0].insert_text((left, top + 12), element["id"], fontsize=9)
            source[0].draw_rect(pymupdf.Rect(60, 100, 550, 270))
            root = Path(directory)
            body_path, output_path = root / "body.pdf", root / "output.pdf"
            with pymupdf.open() as body:
                body.new_page().insert_text((72, 72), "translated")
                body.save(body_path)
            start, end, count, placements = native_latex.compose_final_pdf(
                output_path, body_path, source, front, tail)
            self.assertEqual((start, end, count), (2, 2, 2))
            self.assertEqual(placements[1]["target_bbox"], [0, 307.474, 306, 792])
            with pymupdf.open(output_path) as output:
                text = output[0].get_text()
                for element in elements[:-1]:
                    self.assertEqual(text.split().count(element["id"]), 1)
                self.assertNotIn("intro", text)
                self.assertFalse(output[0].get_images())
                self.assertTrue(output[0].get_drawings())

    def test_boundary_assembly_still_rejects_real_target_overflow(self):
        with pymupdf.open() as source:
            source.new_page(width=612, height=792).insert_text((54, 350), "original")
            for top in (307.475, -0.001):
                with self.subTest(top=top), pymupdf.open() as output:
                    with self.assertRaisesRegex(ValueError, "Invalid original boundary geometry"):
                        native_latex._place_boundary_segment(output, source, {
                            "source_page": 1, "source_bbox": [0, 307.474, 306, 792],
                            "target_left": 0, "target_top": top,
                        })


if __name__ == "__main__":
    unittest.main()
