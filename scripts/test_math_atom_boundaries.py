"""PDF-span regressions for complete bases, operators and nested scripts."""

import unittest

import prepare_paper
import source_review


def span(text, x, y=20.0, size=10.9, font="LMRoman10-Regular", style="text", line=0):
    return {"text": text, "font": font, "size": size, "style": style,
            "flags": 0, "origin": [x, y], "bbox": [x, y-size, x+len(text)*size/2, y+2],
            "line": line}


class MathAtomBoundariesTests(unittest.TestCase):
    def protect(self, text, runs):
        return list(prepare_paper.build_rich_protection(text, runs)[2].values())

    def test_numeric_base_owns_nested_exponent(self):
        text = "Time 2τCn+o(n) suffices."
        runs = [span("Time", 0), span("2", 30),
                span("τ", 35, 16, 7.97, "LMMathItalic8-Regular", "math"),
                span("C", 39, 17.37, 5.978, "LMRoman6-Regular"),
                span("n+o(n)", 44, 16, 7.97, "LMMathItalic8-Regular", "math"),
                span("suffices.", 75)]
        atoms = self.protect(text, runs)
        self.assertEqual([a["text"] for a in atoms], ["2τCn+o(n)"])
        self.assertEqual(atoms[0]["tex"], r"2^{\tau _{C}n+o(n)}")
        element = {"id": "u", "page": 1, "order": 1, "kind": "body",
                   "translatable": True, "source_text": text, "span_runs": runs,
                   "inline_fragments": {"f": atoms[0]}, "flow_role": "paragraph"}
        self.assertFalse(source_review.structured_source_issues([element]))

    def test_numeric_base_at_end_of_prose_span_owns_its_exponent(self):
        atoms = self.protect("These algorithms take 2Θ(n) time.", [
            span("These algorithms take 2", 0),
            span("Θ(", 120, 16, 7.97, "LMRoman8-Regular"),
            span("n", 128, 16, 7.97, "LMMathItalic8-Regular", "math"),
            span(")", 132, 16, 7.97, "LMRoman8-Regular"),
            span("time.", 145)])
        self.assertEqual([a["text"] for a in atoms], ["2Θ(n)"])
        self.assertEqual(atoms[0]["tex"], r"2^{\Theta (n)}")

    def test_single_variable_in_reliable_math_font_is_protected(self):
        atoms = self.protect("For n-dimensional lattices.", [span("For", 0),
            span("n", 25, font="LMMathItalic10-Regular", style="math"),
            span("-dimensional lattices.", 30)])
        self.assertEqual([a["text"] for a in atoms], ["n"])

    def test_upright_greek_base_owns_math_subscript(self):
        atoms = self.protect("Use ΓD here.", [span("Use", 0), span("Γ", 25),
            span("D", 32, 22.6, 7.97, "LMMathItalic8-Regular", "math"),
            span("here.", 40)])
        self.assertEqual([a["tex"] for a in atoms], [r"\Gamma _{D}"])

    def test_nested_superscript_stays_inside_exponent(self):
        atoms = self.protect("Use e−n2 here.", [span("Use", 0),
            span("e", 25, font="LMMathItalic10-Regular", style="math"),
            span("−n", 30, 16, 7.97, "LMMathItalic8-Regular", "math"),
            span("2", 40, 13.2, 5.978, "LMRoman6-Regular"), span("here.", 50)])
        self.assertEqual([a["tex"] for a in atoms], [r"e^{−n^{2}}"])

    def test_upright_function_and_argument_share_the_atom(self):
        atoms = self.protect("Use log2(n+2) here.", [span("Use", 0),
            span("log", 25), span("2", 40, 22.6, 7.97, "LMRoman8-Regular"),
            span("(", 45), span("n", 50, font="LMMathItalic10-Regular", style="math"),
            span("+2)", 55), span("here.", 80)])
        self.assertEqual([a["text"] for a in atoms], ["log2(n+2)"])
        self.assertEqual(atoms[0]["tex"], r"\log _{2}(n+2)")

    def test_stacked_fraction_boundary_is_complete_but_requires_review(self):
        atoms = self.protect("Use 12 log2(4/3).", [span("Use", 0),
            span("1", 25, 16, 7.97), span("2", 25, 24, 7.97, line=1),
            span("log", 34, line=1), span("2", 49, 22.6, 7.97, line=1),
            span("(4", 54, line=1), span("/", 64, style="math", line=1),
            span("3)", 70, line=1), span(".", 80, line=1)])
        self.assertEqual([a["text"] for a in atoms], ["12 log2(4/3)"])
        self.assertEqual(atoms[0]["review_status"], "unresolved")

    def test_plain_numbers_and_prose_functions_remain_values(self):
        atoms = self.protect("The log records 20 events.", [span("The", 0),
            span("log", 20), span("records", 40), span("20", 80), span("events.", 100)])
        self.assertFalse(atoms)

    def test_upright_source_operators_remain_inside_math(self):
        for name in ("vol", "Var", "Pr", "poly", "diag", "rank"):
            with self.subTest(name=name):
                atoms = self.protect(f"Use {name}(x) here.", [span("Use", 0),
                    span(name, 25), span("(", 50),
                    span("x", 55, font="LMMathItalic10-Regular", style="math"),
                    span(")", 60), span("here.", 70)])
                self.assertEqual([a["text"] for a in atoms], [f"{name}(x)"])
                self.assertIn(prepare_paper.UPRIGHT_MATH_FUNCTIONS[name], atoms[0]["tex"])
        protected = prepare_paper.build_rich_protection("Its rank n is small.", [
            span("Its", 0), span("rank", 20),
            span("n", 45, font="LMMathItalic10-Regular", style="math"), span("is small.", 55)])[0]
        self.assertIn("rank", protected)

    def test_math_alphabets_preserve_source_weight_and_family(self):
        self.assertEqual(prepare_paper.math_run_tex(span("x", 0, font="LMRoman10-Bold")),
                         r"\mathbf{x}")
        self.assertEqual(prepare_paper.math_run_tex(span("Q", 0, font="LMSans8-Regular")),
                         r"\mathsf{Q}")

    def test_latin_modern_symbol_capital_keeps_calligraphic_identity(self):
        for font in ("LMMathSymbols10-Regular", "LMMathSymbols8-Regular",
                     "ABCDEF+LMMathSymbols6-Regular"):
            with self.subTest(font=font):
                self.assertEqual(prepare_paper.math_run_tex(span("L", 0, font=font)),
                                 r"\mathcal{L}")
                self.assertEqual(prepare_paper.math_run_tex(span("∈", 0, font=font)), "∈")
        self.assertEqual(prepare_paper.math_run_tex(span("L", 0)), "L")


if __name__ == "__main__":
    unittest.main()
