"""Merged reviewed prose must be identified from complete native components."""
from __future__ import annotations

import unittest

import pymupdf

import check_translation as checker


class MergedSourceClipTests(unittest.TestCase):
    def fixture(self, source, *, extra_native=False, detached_math=False):
        page = source.new_page(width=500, height=450)
        page.insert_text((40, 300), "Proof. A reviewed approxi-", fontsize=10)
        page.insert_text((40, 313), "mation uses", fontsize=10)
        if not detached_math:
            page.insert_text((95, 313), "x+1", fontname="tiit", fontsize=10)
        page.insert_text((260, 90), "and concludes correctly.", fontsize=10)
        if extra_native:
            page.insert_text((260, 103), "Extra native paragraph content.", fontsize=10)
        page.insert_text((45, 60), "Figure content and caption.", fontsize=8)
        if detached_math:
            page.insert_text((95, 313), "x+1", fontname="tiit", fontsize=10)
        blocks = page.get_text("dict", sort=True)["blocks"]
        body = [b for b in blocks if b.get("type") == 0 and any(
            s["text"].startswith(("Proof.", "and concludes"))
            for line in b["lines"] for s in line["spans"])]
        boxes = [pymupdf.Rect(b["bbox"]) for b in body]
        union = boxes[0] | boxes[1]
        text = "Proof. A reviewed approximation uses x+1 and concludes correctly."
        unit = {"id": "merged", "page": 1, "kind": "body", "render_mode": "text",
                "translatable": True, "flow_reviewed": True, "bbox": list(union),
                "source_text": text,
                "span_runs": [
                    {"text": "Proof. A reviewed approximation uses ", "font": "Helvetica",
                     "size": 10, "semantic_kind": "prose", "bbox": list(union)},
                    {"text": "x+1", "font": "Times-Italic", "size": 10,
                     "semantic_kind": "math", "bbox": list(union)},
                    {"text": " and concludes correctly.", "font": "Helvetica",
                     "size": 10, "semantic_kind": "prose", "bbox": list(union)},
                ]}
        placement = {"id": "figure", "ids": ["figure", "caption"],
                     "render_mode": "source_clip", "source_page": 1,
                     "source_bbox": [35, 45, 220, 112]}
        return unit, placement

    def validate(self, source, unit, placement):
        return checker.validate_source_clip_envelopes(
            {"placements": [placement]}, [unit], source_document=source)[0]

    def test_cross_column_native_components_replace_coarse_reviewed_union(self):
        with pymupdf.open() as source:
            unit, placement = self.fixture(source)
            self.assertGreater((pymupdf.Rect(unit["bbox"]) &
                                pymupdf.Rect(placement["source_bbox"])).get_area(), 0.5)
            self.assertEqual(self.validate(source, unit, placement), [])

    def test_clip_swallowing_real_prose_is_still_rejected(self):
        with pymupdf.open() as source:
            unit, placement = self.fixture(source)
            placement["source_bbox"] = [35, 285, 220, 305]
            self.assertEqual(len(self.validate(source, unit, placement)), 1)

    def test_clip_swallowing_native_math_is_still_rejected(self):
        with pymupdf.open() as source:
            unit, placement = self.fixture(source)
            placement["source_bbox"] = [96, 305, 112, 316]
            self.assertEqual(len(self.validate(source, unit, placement)), 1)

    def test_clip_swallowing_detached_native_math_is_still_rejected(self):
        with pymupdf.open() as source:
            unit, placement = self.fixture(source, detached_math=True)
            placement["source_bbox"] = [96, 305, 112, 316]
            self.assertEqual(len(self.validate(source, unit, placement)), 1)

    def test_owned_math_outside_short_prose_block_envelope_is_still_rejected(self):
        for math_x in (140, 210):
            with self.subTest(math_x=math_x), pymupdf.open() as source:
                page = source.new_page(width=500, height=450)
                page.insert_text((40, 300), "Proof. Lead.", fontsize=10)
                page.insert_text((260, 90), "and concludes.", fontsize=10)
                page.insert_text((math_x, 300), "x+1", fontname="tiit", fontsize=10)
                union = [40, 79, 340, 305]
                pieces = [("Proof. Lead. ", "prose"), ("x+1", "math"),
                          (" and concludes.", "prose")]
                unit = {"id": "reviewed-proof", "page": 1, "kind": "body",
                        "translatable": True, "flow_reviewed": True, "bbox": union,
                        "source_text": "".join(text for text, _ in pieces),
                        "span_runs": [{"text": text, "semantic_kind": kind, "size": 10,
                                       "font": "Helvetica" if kind == "prose" else "Times-Italic",
                                       "bbox": union} for text, kind in pieces]}
                placement = {"id": "figure", "ids": ["figure"], "render_mode": "source_clip",
                             "source_page": 1,
                             "source_bbox": [math_x - 5, 289, math_x + 25, 305]}
                self.assertEqual(len(self.validate(source, unit, placement)), 1)

    def test_repeated_proof_prefix_is_resolved_only_by_native_column_continuity(self):
        with pymupdf.open() as source:
            page = source.new_page(width=500, height=450)
            page.insert_text((40, 300), "Proof. Reviewed lead.", fontsize=10)
            page.insert_text((40, 200), "Proof. Reviewed lead.", fontsize=10)
            page.insert_text((40, 313), "The exact continuation uses", fontsize=10)
            page.insert_text((260, 90), "and concludes correctly.", fontsize=10)
            page.insert_text((45, 60), "Figure content and caption.", fontsize=8)
            union = [40, 79.25, 390, 316]
            pieces = [("Proof. Reviewed lead. The exact continuation uses ", "prose"),
                      ("x+1", "math"), (" and concludes correctly.", "prose")]
            page.insert_text((170, 313), "x+1", fontname="tiit", fontsize=10)
            unit = {"id": "reviewed-proof", "page": 1, "kind": "body",
                    "translatable": True, "flow_reviewed": True, "bbox": union,
                    "source_text": "".join(text for text, _ in pieces),
                    "span_runs": [{"text": text, "semantic_kind": kind, "size": 10,
                                   "font": "Helvetica" if kind == "prose" else "Times-Italic",
                                   "bbox": union} for text, kind in pieces]}
            placement = {"id": "figure", "ids": ["figure", "caption"],
                         "render_mode": "source_clip", "source_page": 1,
                         "source_bbox": [35, 45, 220, 112]}
            self.assertEqual(self.validate(source, unit, placement), [])

    def test_incomplete_native_paragraph_coverage_keeps_conservative_union(self):
        with pymupdf.open() as source:
            unit, placement = self.fixture(source)
            unit["source_text"] += " A missing continuation."
            unit["span_runs"][-1]["text"] += " A missing continuation."
            self.assertEqual(len(self.validate(source, unit, placement)), 1)

    def test_repeated_native_component_is_ambiguous_and_keeps_union(self):
        with pymupdf.open() as source:
            unit, placement = self.fixture(source)
            source[0].insert_text((260, 150), "and concludes correctly.", fontsize=10)
            self.assertEqual(len(self.validate(source, unit, placement)), 1)

    def test_untyped_or_incomplete_review_runs_do_not_authorize_narrowing(self):
        with pymupdf.open() as source:
            unit, placement = self.fixture(source)
            del unit["span_runs"][0]["semantic_kind"]
            self.assertEqual(len(self.validate(source, unit, placement)), 1)

    def test_matching_sentence_inside_larger_native_block_does_not_authorize_narrowing(self):
        with pymupdf.open() as source:
            unit, placement = self.fixture(source, extra_native=True)
            self.assertEqual(len(self.validate(source, unit, placement)), 1)

    def test_without_native_document_union_is_conservative(self):
        with pymupdf.open() as source:
            unit, placement = self.fixture(source)
            errors, _ = checker.validate_source_clip_envelopes(
                {"placements": [placement]}, [unit])
            self.assertEqual(len(errors), 1)


if __name__ == "__main__":
    unittest.main()
