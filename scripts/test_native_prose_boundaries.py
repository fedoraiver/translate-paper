#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26.0,<2"]
# ///
"""Reviewed math keeps its identity across translated prose boundaries."""

from collections import Counter
import copy
from pathlib import Path
import shutil
import tempfile
import unittest

import pymupdf

import native_latex
from typography import ZH_ACADEMIC_V1


class NativeProseBoundaryTests(unittest.TestCase):
    def fixture(self, tex=r"j\ge1.\ \mdlgwhtsquare", source="j ≥1. □",
                translated="其中 [[Fproof]] 不增这一事实", tail=""):
        fragment = {"token": "[[Fproof]]", "kind": "math", "text": source}
        element = {"id": "proof", "kind": "body", "page": 1,
                   "bbox": [50, 50, 450, 100], "translatable": True,
                   "source_text": "Use " + source + tail,
                   "style_tokens": {"Iproof": "italic"},
                   "inline_fragments": {"[[Fproof]]": fragment}}
        node = {"id": "proof", "ids": ["proof"], "element": element,
                "elements": [element], "text": translated}
        review = {"[[Fproof]]": {"kind": "inline", "tex": tex,
                                 "source_text": source,
                                 "review_status": "manually_reviewed"}}
        return node, review

    def render(self, node, reviews):
        proofs, punctuation, statuses = [], [], Counter()
        rendered = native_latex.rich_text_to_latex(
            node, reviews, statuses, proof_end_provenance=proofs,
            prose_punctuation_provenance=punctuation)
        return rendered, proofs, punctuation, statuses

    def test_composite_proof_end_follows_complete_translation(self):
        node, reviews = self.fixture()
        before = copy.deepcopy((node, reviews))
        rendered, proof, punctuation, statuses = self.render(node, reviews)
        self.assertEqual(rendered, r"其中 \TPInlineBreak\(j\ge1\) 不增这一事实\(.\ \mdlgwhtsquare\)")
        self.assertEqual(len(proof), 1)
        self.assertEqual(proof[0]["math_tex"] + proof[0]["source_suffix_tex"],
                         reviews["[[Fproof]]"]["tex"])
        self.assertEqual(proof[0]["source_id"], "proof")
        self.assertEqual(statuses, Counter(manually_reviewed=1))
        self.assertEqual(punctuation, [])
        self.assertEqual((node, reviews), before)

    def test_existing_translation_period_is_emitted_once(self):
        node, reviews = self.fixture(translated="其中 [[Fproof]] 不增这一事实。")
        rendered, proofs, _, _ = self.render(node, reviews)
        self.assertTrue(rendered.endswith(r"事实。\(\ \mdlgwhtsquare\)"))
        self.assertEqual(proofs[0]["sentence_period"], "existing-translation")

    def test_styles_close_before_proof_end_including_merged_runs(self):
        node, reviews = self.fixture(translated="[[Iproof_OPEN]]其中 [[Fproof]] 不增[[Iproof_CLOSE]]")
        node["element"]["block_style"] = "italic"
        rendered, proofs, _, _ = self.render(node, reviews)
        self.assertTrue(rendered.endswith(r" 不增}}\(.\ \mdlgwhtsquare\)"), rendered)
        self.assertEqual(len(proofs), 1)
        node, reviews = self.fixture(translated="前段 [[Fproof]] 不增这一事实")
        node["text_style_runs"] = [{"start": 0, "block_style": "italic"},
                                   {"start": 3, "block_style": "normal"}]
        rendered, proofs, _, _ = self.render(node, reviews)
        self.assertIn(r"{\itshape 前段 }\TPInlineBreak\(j\ge1\)", rendered)
        self.assertEqual(rendered.count(r"\mdlgwhtsquare"), 1)
        self.assertEqual(len(proofs), 1)

    def test_nonterminal_unreviewed_and_mathematical_squares_stay_in_place(self):
        cases = [dict(tail=" Continuing prose."),
                 dict(translated="[[Fproof]]。"),
                 dict(translated="[[Fproof]][[PAR]]另一段"),
                 dict(tex=r"j+\square", source="j + □"),
                 dict(tex=r"\text{j. \square}", source="j. □"),
                 dict(tex=r"j.\square\square", source="j. □"),
                 dict(tex=r"\square", source="□")]
        for fields in cases:
            with self.subTest(fields=fields):
                node, reviews = self.fixture(**fields)
                rendered, proofs, _, _ = self.render(node, reviews)
                self.assertEqual(proofs, [])
                self.assertIn(r"\(" + reviews["[[Fproof]]"]["tex"] + r"\)", rendered)
        for field, value in (("review_status", "auto_validated"),
                             ("source_text", "j ≥1."), ("kind", "display")):
            node, reviews = self.fixture()
            reviews["[[Fproof]]"][field] = value
            self.assertEqual(self.render(node, reviews)[1], [])

    def test_duplicate_punctuation_keeps_complete_native_atom(self):
        for punctuation, target in ((".", "。"), (",", "，"), (".", "."), (",", ",")):
            with self.subTest(punctuation=punctuation, target=target):
                node, reviews = self.fixture(tex="1/2" + punctuation,
                    source="1/2" + punctuation, translated="值为 [[Fproof]] " + target + "此相关性成立。")
                rendered, proofs, evidence, _ = self.render(node, reviews)
                self.assertEqual(rendered, r"值为 \TPInlineBreak\(1/2" + punctuation + r"\) 此相关性成立。")
                self.assertEqual(proofs, [])
                self.assertEqual(evidence[0]["native_tex"], reviews["[[Fproof]]"]["tex"])
                self.assertEqual(evidence[0]["omitted_translation_punctuation"], target)

    def test_source_terminal_proof_period_keeps_complete_reviewed_atom(self):
        for square in (r"\square", r"\Box", r"\mdlgwhtsquare"):
            for target in ("。", "."):
                with self.subTest(square=square, target=target):
                    tex = r"1-o(1).\ " + square
                    node, reviews = self.fixture(tex=tex, source="1 −o(1). □",
                        translated="因此成功概率 [[Fproof]] " + target)
                    before = copy.deepcopy((node, reviews))
                    rendered, proofs, evidence, _ = self.render(node, reviews)
                    self.assertEqual(rendered, r"因此成功概率 \TPInlineBreak\(" + tex + r"\) ")
                    self.assertEqual(proofs, [])
                    self.assertEqual(evidence[0]["native_tex"], tex)
                    self.assertEqual(evidence[0]["reason"],
                        "sentence-period-already-in-reviewed-source-terminal-proof-end")
                    self.assertEqual((node, reviews), before)

    def test_terminal_proof_period_respects_style_scopes(self):
        node, reviews = self.fixture(translated="[[Iproof_OPEN]]概率 [[Fproof]]。[[Iproof_CLOSE]]")
        rendered, _, evidence, _ = self.render(node, reviews)
        self.assertTrue(rendered.endswith(r"\(j\ge1.\ \mdlgwhtsquare\)}"), rendered)
        self.assertEqual(len(evidence), 1)
        node, reviews = self.fixture(translated="前段 [[Fproof]]。")
        node["text_style_runs"] = [{"start": 0, "block_style": "italic"},
                                   {"start": 3, "block_style": "normal"}]
        rendered, _, evidence, _ = self.render(node, reviews)
        self.assertTrue(rendered.endswith(r"\(j\ge1.\ \mdlgwhtsquare\)"), rendered)
        self.assertEqual(len(evidence), 1)
        node["text_style_runs"] = [{"start": 0, "block_style": "italic"},
                                   {"start": len(node["text"]), "block_style": "normal"}]
        # A later style run with real content must prevent terminal suppression.
        node["text"] += " 后续内容"
        self.assertEqual(self.render(node, reviews)[2], [])

    def test_only_redundant_terminal_proof_period_is_suppressed(self):
        cases = [dict(tex=r"\mdlgwhtsquare", source="□"),
                 dict(tex=r"x\ \mdlgwhtsquare", source="x □"),
                 dict(tex=r"x.\ \mdlgwhtsquare", source="x □"),
                 dict(tex=r"x+\square", source="x + □"),
                 dict(tex=r"\text{x. \square}", source="x. □"),
                 dict(tail=" Continuing prose."),
                 dict(translated="[[Fproof]]。后续内容"),
                 dict(translated="[[Fproof]]。[[PAR]]后续内容")]
        for fields in cases:
            with self.subTest(fields=fields):
                node, reviews = self.fixture(**{**dict(translated="[[Fproof]]。"), **fields})
                rendered, proofs, evidence, _ = self.render(node, reviews)
                self.assertEqual(evidence, [])
                if not proofs:
                    self.assertIn(r"\(" + reviews["[[Fproof]]"]["tex"] + r"\)。", rendered)
                self.assertEqual(rendered.count(r"\mdlgwhtsquare") + rendered.count(r"\square"), 1)
        for field, value in (("review_status", "auto_validated"),
                             ("source_text", "j ≥1."), ("kind", "display")):
            node, reviews = self.fixture(translated="[[Fproof]]。")
            reviews["[[Fproof]]"][field] = value
            self.assertEqual(self.render(node, reviews)[2], [])

    def test_nondoubled_decimal_ellipsis_and_mismatched_punctuation_stay(self):
        for tex, source, target in (("1.5", "1.5", "。"),
                                    ("x...", "x...", "。"),
                                    ("x. . .", "x. . .", "。"),
                                    (r"x+\ldots.", "x + · · ·.", "。"),
                                    (r"x\,", "x,", "，"),
                                    ("x.", "x.", ".5"),
                                    ("x.", "x.", ". . ."),
                                    ("x,", "x,", "。"),
                                    ("x.", "x.", "随后")):
            with self.subTest(tex=tex):
                node, reviews = self.fixture(tex=tex, source=source,
                                             translated="[[Fproof]]" + target)
                rendered, _, evidence, _ = self.render(node, reviews)
                self.assertEqual(evidence, [])
                self.assertIn(r"\(" + tex + r"\)" + target, rendered)

    @unittest.skipUnless(shutil.which("lualatex"), "LuaLaTeX is unavailable")
    def test_production_preamble_with_styles_footnote_and_display(self):
        node, reviews = self.fixture(translated="[[Iproof_OPEN]]由[[Fnote]]与 [[Fproof]] 可知中文结论。[[Iproof_CLOSE]]")
        node["element"]["inline_fragments"]["[[Fnote]]"] = {
            "kind": "footnote-marker", "text": "1", "footnote_id": "note"}
        note_element = {"id": "note", "kind": "footnote", "anchor_id": "proof",
                        "source_text": "Footnote.", "inline_fragments": {}, "style_tokens": {}}
        note = {"id": "note", "element": note_element, "text": "脚注边界内容。"}
        display_element = {"id": "display", "kind": "equation", "inline_fragments": {}}
        display = {"id": "display", "element": display_element, "flow_role": "display-math"}
        reviews["display"] = {"kind": "display", "review_status": "manually_reviewed",
                              "tex": r"a=a.\qquad\mdlgwhtsquare"}
        with tempfile.TemporaryDirectory() as directory, pymupdf.open() as source:
            work = Path(directory)
            body, placements, statuses = native_latex.build_body_tex(
                [node, note, display], reviews, ZH_ACADEMIC_V1, source, work)
            self.assertEqual(len(placements[0]["deferred_proof_ends"]), 1)
            self.assertNotIn("deferred_proof_ends", placements[2])
            self.assertEqual(statuses["manually_reviewed"], 1)
            path = work / "boundaries.tex"
            path.write_text(body, encoding="utf-8")
            pdf, metrics = native_latex.compile_body_tex(work, path)
            self.assertEqual(metrics["missing_glyphs"], 0)
            with pymupdf.open(pdf) as document:
                text = "".join(page.get_text() for page in document)
                self.assertEqual(text.count("□"), 2, text)
                self.assertIn("中文结论。", text)
                self.assertIn("脚注边界内容。", text)
                self.assertNotIn(".。", text)
                self.assertFalse(any(page.get_images() for page in document))
                self.assertFalse(any(page.get_xobjects() for page in document))


if __name__ == "__main__":
    unittest.main()
