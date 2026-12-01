# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26.0,<2"]
# ///
import unittest
from pathlib import Path
import tempfile
import pymupdf
import native_latex
import check_translation
from render_translation import partition_translation_body


class InterleavedFrontMetadataTests(unittest.TestCase):
    def test_interleaved_front_preserves_vertical_outer_imprint(self):
        records = [
            ("title", "title", [60, 50, 550, 100], False),
            ("teaser", "figure", [54, 110, 550, 188], False),
            ("intro", "heading", [320, 200, 490, 218], True),
            ("abstract", "front-matter", [54, 226, 290, 375], False),
            ("imprint", "front-matter", [10, 140, 25, 340], False),
            ("opening", "body", [54, 520, 290, 650], True),
        ]
        units = [
            {"id": key, "kind": kind, "bbox": box, "translatable": translated,
             "order": order, "page": 1}
            for order, (key, kind, box, translated) in enumerate(records, 1)
        ]
        body, front, _ = partition_translation_body(units, {
            "page_count": 1,
            "pages": [{"page": 1, "width": 612, "height": 792, "columns": 2}],
            "boundary": {"introduction_id": "intro"},
        })
        clips = [pymupdf.Rect(segment["source_bbox"]) for segment in front]
        self.assertEqual([item["id"] for item in body], ["intro", "opening"])
        for unit in units:
            box = pymupdf.Rect(unit["bbox"])
            if unit["translatable"]:
                self.assertTrue(all((clip & box).is_empty for clip in clips))
            else:
                self.assertEqual(sum(clip.contains(box) for clip in clips), 1, unit["id"])
        for i, clip in enumerate(clips):
            self.assertTrue(all((clip & other).is_empty for other in clips[i + 1:]))

    def test_strict_boundary_checks_relocated_metadata_for_real_coverage(self):
        units = [
            {"id": key, "order": order, "page": 1, "kind": kind,
             "bbox": box, "translatable": translated}
            for order, (key, kind, box, translated) in enumerate([
                ("title", "title", [50, 50, 550, 100], False),
                ("abstract", "front-matter", [50, 205, 300, 545], False),
                ("intro", "heading", [100, 552, 250, 562], True),
                ("opening", "body", [50, 567, 300, 588], True),
                ("ack", "front-matter", [50, 594, 300, 641], False),
                ("author", "front-matter", [340, 120, 500, 170], False),
                ("continuation", "body", [312, 205, 562, 545], True),
            ], 1)
        ]
        manifest = {"page_count": 1,
                    "pages": [{"page": 1, "width": 612, "height": 792, "columns": 2}],
                    "boundary": {"introduction_id": "intro"}}
        _, front, tail = partition_translation_body(units, manifest)
        with tempfile.TemporaryDirectory() as directory, pymupdf.open() as source:
            source.new_page(width=612, height=792)
            for item in units:
                source[0].insert_text((item["bbox"][0], item["bbox"][1]+6), item["id"], fontsize=5)
            root = Path(directory)
            body_path, output_path = root / "body.pdf", root / "output.pdf"
            with pymupdf.open() as body:
                body.new_page().insert_text((72, 72), "translated")
                body.save(body_path)
            start, end, _, segments = native_latex.compose_final_pdf(output_path, body_path, source, front, tail)
            layout = {"boundary_layout": {
                "profile": "original-front-translated-body-original-tail",
                "translation_page_start": start, "translation_page_end": end,
                "segments": segments}}
            with pymupdf.open(output_path) as output:
                errors, metrics = check_translation.validate_boundary_layout(source, output, layout, units, manifest)
                self.assertEqual(errors, [])
                self.assertEqual(metrics["original_units_checked"], 4)
                layout["boundary_layout"]["segments"] = [s for s in segments
                    if not pymupdf.Rect(s["source_bbox"]).contains(pymupdf.Rect(units[4]["bbox"]))]
                errors, _ = check_translation.validate_boundary_layout(source, output, layout, units, manifest)
                self.assertTrue(any("ack" in error and "not completely preserved" in error for error in errors))

    def test_author_and_acknowledgement_remain_original_without_body_duplication(self):
        records = [
            ("title", "title", [50, 50, 550, 100], False),
            ("abstract", "front-matter", [50, 205, 300, 545], False),
            ("intro", "heading", [100, 552, 250, 562], True),
            ("opening", "body", [50, 567, 300, 588], True),
            ("ack", "front-matter", [50, 594, 300, 641], False),
            ("publisher", "front-matter", [50, 692, 300, 736], False),
            ("author", "front-matter", [340, 120, 500, 170], False),
            ("continuation", "body", [312, 205, 562, 545], True),
        ]
        units = [{"id": key, "kind": kind, "bbox": box, "translatable": translatable,
                  "order": order, "page": 1} for order, (key, kind, box, translatable)
                 in enumerate(records, 1)]
        body, front, tail = partition_translation_body(units, {
            "page_count": 1, "pages": [{"page": 1, "width": 612, "height": 792, "columns": 2}],
            "boundary": {"introduction_id": "intro"},
        })
        self.assertEqual([x["id"] for x in body], ["intro", "opening", "continuation"])
        self.assertEqual(tail, [])
        clips = [pymupdf.Rect(segment["source_bbox"]) for segment in front]
        for item in units:
            rect = pymupdf.Rect(item["bbox"])
            if item["translatable"]:
                self.assertTrue(all((clip & rect).is_empty for clip in clips), item["id"])
            else:
                self.assertEqual(sum(clip.contains(rect) for clip in clips), 1, item["id"])
        self.assertTrue(any(clip.contains(pymupdf.Rect(535, 18, 580, 85)) for clip in clips))


if __name__ == "__main__":
    unittest.main()
