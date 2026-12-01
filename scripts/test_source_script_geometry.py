"""Script diagnostics require source geometry when font flags are misleading."""

import unittest

import source_review


def span(text, x, y=20, size=11, flags=0, style="text", line=0):
    return {"text": text, "font": "LMRoman10-Italic", "size": size,
            "flags": flags, "style": style, "line": line,
            "origin": [x, y], "bbox": [x, y-size, x+len(text)*size/2, y+2]}


def issues(text, runs):
    element = {"id": "u", "page": 1, "order": 1, "kind": "body",
               "translatable": True, "source_text": text, "span_runs": runs,
               "font_size": 11, "flow_role": "paragraph"}
    return [i for i in source_review.structured_source_issues([element])
            if i["code"] == "orphan_script"]


class SourceScriptGeometryTests(unittest.TestCase):
    def test_normal_size_italic_with_script_flag_is_not_a_script(self):
        self.assertFalse(issues("For every n.", [span("For", 0),
            span("every", 20, flags=7), span("n", 50, flags=7, style="math"),
            span(".", 56)]))

    def test_small_unowned_script_still_requires_a_base(self):
        self.assertEqual(len(issues("Use n2 here.", [span("Use", 0),
            span("n", 25, style="math"), span("2", 31, 16, 8, flags=1),
            span("here.", 40)])), 1)

    def test_same_size_raised_script_still_requires_a_base(self):
        self.assertEqual(len(issues("Use nx here.", [span("Use", 0),
            span("n", 25, style="math"), span("x", 31, 16, flags=1),
            span("here.", 40)])), 1)

    def test_next_text_line_does_not_make_a_normal_symbol_a_script(self):
        self.assertFalse(issues("Use n.\nMore text.", [span("Use", 0),
            span("n", 25, flags=7, style="math"), span(".", 31),
            span("More text.", 0, 34, line=1)]))

    def test_missing_geometry_keeps_the_existing_flag_diagnostic(self):
        runs = [{"text": "Use", "size": 11, "flags": 0},
                {"text": "x", "size": 11, "flags": 1}]
        self.assertEqual(len(issues("Use x", runs)), 1)


if __name__ == "__main__":
    unittest.main()
