# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26.0,<2", "pillow>=10.4.0,<13"]
# ///
"""An image-page transcription may introduce the real body boundary IDs."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pymupdf

import prepare_paper
from render_translation import partition_translation_body


class ReviewedSourceBoundaryOrderTests(unittest.TestCase):
    def test_included_final_equation_is_in_body_and_stays_invariant(self):
        elements = [
            {"id": "start", "order": 1, "page": 1, "bbox": [50, 50, 450, 90],
             "kind": "body", "render_mode": "text", "source_text": "Exercise."},
            {"id": "end", "order": 2, "page": 1, "bbox": [50, 100, 450, 150],
             "kind": "equation", "render_mode": "native_math", "source_text": "x=1"},
        ]
        boundary = prepare_paper.apply_reviewed_boundary(elements, {
            "source_sha256": "source", "reviewed": True, "start_id": "start",
            "stop_before_id": "end", "include_ids": ["end"],
            "allow_missing_conclusion": True, "reason": "The chapter ends in an equation.",
        }, "source")
        body, front, tail = partition_translation_body(elements, {
            "boundary": boundary, "page_count": 1,
            "pages": [{"page": 1, "width": 500, "height": 700, "columns": 1}],
        })
        self.assertEqual([unit["id"] for unit in body], ["start", "end"])
        self.assertFalse(elements[1]["translatable"])
        self.assertEqual(front, [])
        self.assertEqual(tail, [])

    def test_inserted_body_boundary_keeps_title_in_original_front(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.pdf"
            work = root / "work"
            work.mkdir()
            with pymupdf.open() as document:
                page = document.new_page(width=500, height=700)
                page.insert_text((50, 70), "Chapter title")
                page.insert_text((50, 220), "Opening prose.")
                page.insert_text((50, 320), "Final exercise.")
                document.save(source)
            source_hash = prepare_paper.sha256_file(source)
            title_id = "p0001-u0001"
            first_id = "review-p0001-u0001"
            final_id = "review-p0001-u0002"
            (work / "source-review.json").write_text(json.dumps({
                "schema_version": 1, "source_sha256": source_hash,
                "reviewed": True, "reason": "Read the image-only page.",
                "operations": [
                    {"op": "replace_unit", "id": title_id,
                     "kind": "front-matter", "render_mode": "source_clip",
                     "source_text": "Chapter title", "bbox": [50, 50, 300, 80],
                     "translatable": False, "reason": "Preserve original title."},
                    {"op": "insert_unit", "id": first_id, "after_id": title_id,
                     "page": 1, "bbox": [50, 200, 450, 230], "kind": "body",
                     "source_text": "Opening prose.", "translatable": True,
                     "flow_role": "paragraph", "reason": "Read opening prose."},
                    {"op": "insert_unit", "id": final_id, "after_id": first_id,
                     "page": 1, "bbox": [50, 300, 450, 330], "kind": "body",
                     "source_text": "Final exercise.", "translatable": True,
                     "flow_role": "paragraph", "reason": "Read final exercise."},
                ],
            }), encoding="utf-8")
            (work / "boundary-review.json").write_text(json.dumps({
                "schema_version": 1, "source_sha256": source_hash,
                "reviewed": True, "start_id": first_id,
                "stop_before_id": final_id, "include_ids": [final_id],
                "allow_missing_conclusion": True,
                "reason": "Complete chapter, including final exercise.",
            }), encoding="utf-8")
            placeholder = {"page": 1, "bbox": [0, 0, 500, 700],
                           "kind": "figure", "render_mode": "source_clip",
                           "source_text": "", "span_runs": [],
                           "font_size": 10, "font_names": []}
            with pymupdf.open(stream=source.read_bytes(), filetype="pdf") as input_document, \
                    patch.object(prepare_paper.pymupdf, "open", return_value=input_document), \
                    patch("sys.argv", ["prepare_paper.py", "--input", str(source),
                                    "--work-dir", str(work), "--ocr", "off"]), \
                    patch.object(prepare_paper, "extract_text_page",
                                 return_value=([placeholder], 1)), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(prepare_paper.main(), 0)
            manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
            units = [json.loads(line) for line in
                     (work / "translation-units.jsonl").read_text(encoding="utf-8").splitlines()]
            body, front, tail = partition_translation_body(units, manifest)
            self.assertEqual([unit["id"] for unit in body], [first_id, final_id])
            self.assertEqual(len(front), 1)
            self.assertLess(front[0]["source_bbox"][1], 80)
            self.assertEqual(tail, [])
            self.assertFalse(units[0]["translatable"])
            self.assertTrue(all(unit["translatable"] for unit in body))


if __name__ == "__main__":
    unittest.main()
