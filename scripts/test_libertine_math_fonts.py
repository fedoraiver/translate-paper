"""Synthetic extracted-span regressions for Libertine/newtx mathematics."""

from __future__ import annotations

import unittest

import prepare_paper
import source_review


def span(text, font="LinLibertineT", size=9.0, y=20.0, flags=4):
    return {
        "text": text, "font": font, "size": size, "flags": flags,
        "origin": [0.0, y], "bbox": [0.0, y - size, 8.0, y + 2],
        "line": 0, "style": prepare_paper.span_style({"font": font, "flags": flags}),
    }


def fragments(text, runs):
    return list(prepare_paper.build_rich_protection(text, runs)[2].values())


class LibertineMathFontsTests(unittest.TestCase):
    def test_math_families_are_distinct_from_libertine_prose(self):
        for font in ("LinLibertineTZ", "LinLibertineZI", "LinLibertineI",
                     "LinLibertineI7", "LinLibertineI5", "txsys", "txsyb",
                     "txsyc", "txexs", "rtxr", "rtxmi", "ABCDEF+LinLibertineI7"):
            with self.subTest(font=font):
                self.assertEqual(span("x", font)["style"], "math")
        for font, flags, expected in (("LinLibertineT", 4, "text"),
                                      ("LinLibertineTI", 6, "italic"),
                                      ("LinLibertineTB", 20, "bold")):
            self.assertEqual(span("prose", font, flags=flags)["style"], expected)

    def test_feature_vector_reconstructs_accent_scripts_and_blackboard_space(self):
        runs = [span("x", "LinLibertineTZ"), span(" = ", "rtxr"),
                span("{Û", "txsys"), span("f", "LinLibertineTZ"),
                span("t", "LinLibertineI7", 7.2, 16.7, 7),
                span("} ∈", "txsys"), span("R", "txsyb"),
                span("6", size=7.2, y=16.7, flags=5), span(" is a vector.")]
        result = fragments("x = {Ûft} ∈R6 is a vector.", runs)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["kind"], "math")
        self.assertEqual(result[0]["tex"],
                         r"\mathbf{x} = \{\dot{\mathbf{f}}^{t}\} ∈\mathbb{R}^{6}")
        self.assertEqual(result[0]["review_status"], "auto_validated")

    def test_math_font_single_variables_and_lower_scripts_survive(self):
        result = fragments("Use x then yi.", [span("Use "),
                           span("x", "LinLibertineI"), span(" then "),
                           span("y", "LinLibertineTZ"),
                           span("i", "LinLibertineI7", 7.2, 22.0, 6), span(".")])
        self.assertEqual([f["tex"] for f in result], ["x", r"\mathbf{y}_{i}"])

    def test_type1_symbol_slots_keep_font_semantics(self):
        for value, font, expected in (("D", "txsys", r"\mathcal{D}"),
                                      ("R", "txsyb", r"\mathbb{R}"),
                                      ("Í", "txexs", r"\sum "),
                                      ("\r", "txexs", r"\Vert "),
                                      ("θ", "LinLibertineZI", r"\boldsymbol{θ}")):
            with self.subTest(value=value, font=font):
                self.assertEqual(prepare_paper.math_run_tex(span(value, font)), expected)

    def test_text_font_counts_years_and_prose_are_not_math(self):
        text = "See [Müller 2019; Lee 2020]. In 20, 40, and 60 frames."
        runs = [span("See [Müller "), span("2019;"), span(" Lee "),
                span("2020]. In"), span(" "), span("20,"), span(" "),
                span("40,"), span(" and "), span("60"), span(" frames.")]
        protected, tokens, result, _ = prepare_paper.build_rich_protection(text, runs)
        self.assertFalse(any(f["kind"] == "math" for f in result.values()))
        self.assertIn("2019", tokens.values())
        self.assertIn("2020", tokens.values())
        self.assertIn("In", protected)
        self.assertTrue(all(str(n) in tokens.values() for n in (20, 40, 60)))
        self.assertFalse(prepare_paper.looks_like_math_run(span("2018; Li et al")))

    def test_covered_dot_accent_is_not_an_orphan_variable(self):
        runs = [span("Use "), span("Û", "txsys", y=17.6, flags=5),
                span("f", "LinLibertineTZ"), span(" here.")]
        text = "Use Ûf here."
        _, _, atoms, _ = prepare_paper.build_rich_protection(text, runs)
        element = {"id": "u1", "page": 1, "order": 1, "kind": "body", "translatable": True,
                   "source_text": text, "span_runs": runs, "inline_fragments": atoms,
                   "flow_role": "paragraph", "font_size": 9.0}
        issues = source_review.structured_source_issues([element])
        self.assertNotIn("orphan_script", [item["code"] for item in issues])
        element["inline_fragments"] = {}
        issues = source_review.structured_source_issues([element])
        self.assertIn("uncovered_math_span", [item["code"] for item in issues])

    def test_numeric_expression_still_seeds_math(self):
        result = fragments("Use 1.0 + 2.0.", [span("Use "), span("1.0 + 2.0"), span(".")])
        self.assertEqual([f["tex"] for f in result], ["1.0 + 2.0"])

    def test_floating_query_hat_is_owned_by_its_math_token(self):
        runs = [span("Query "), span("ˆ"), span("x", "LinLibertineTZ"), span(" here.")]
        protected, _, atoms, _ = prepare_paper.build_rich_protection("Query ˆx here.", runs)
        self.assertEqual([f["text"] for f in atoms.values()], ["ˆx"])
        self.assertEqual([f["tex"] for f in atoms.values()], [r"\hat{\mathbf{x}}"])
        self.assertNotIn("ˆ", protected)
        self.assertEqual(next(iter(atoms.values()))["source_start"], len("Query "))

    def test_unattached_text_accent_does_not_become_mathematics(self):
        runs = [span("The ˆ symbol precedes "), span("x", "LinLibertineTZ"), span(".")]
        protected, _, atoms, _ = prepare_paper.build_rich_protection("The ˆ symbol precedes x.", runs)
        self.assertIn("ˆ", protected)
        self.assertEqual([f["tex"] for f in atoms.values()], [r"\mathbf{x}"])
        runs = [span("ˆ"), {**span("x", "LinLibertineTZ"), "bbox": [30, 11, 38, 22]}]
        self.assertEqual([f["text"] for f in fragments("ˆx", runs)], ["x"])


if __name__ == "__main__":
    unittest.main()
