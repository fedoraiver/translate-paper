#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.26.0,<2"]
# ///
"""Production footnotes stay at the text bottom even on forced short pages."""

from pathlib import Path
import shutil
import tempfile
import unittest

import pymupdf

import native_latex
from typography import ZH_ACADEMIC_V1


def fixture_nodes():
    nodes = []
    cases = [
        ("short", "短页正文 ShortAnchor[[F1]]。[[BR]]第二行保持原有行距。"
         "[[PAR]]第三行保持原有段距。", [("1", "短页脚注 ShortNote。")]),
        ("long", "[[BR]]".join(
            ["长页正文 LongAnchor[[F2]]。"]
            + [f"长页正文保持正常行距 Row{index:02d}。" for index in range(1, 37)]),
         [("2", "长页脚注 LongNote。[[BR]]第二行脚注完整保留。")]),
        ("multi", "多脚注正文 MultiAnchor[[F3]]，第二锚点 SecondAnchor[[F4]]。"
         "[[BR]]多脚注正文第二行。",
         [("3", "第一条脚注 MultiFirst。[[BR]]第一条脚注的第二行。"),
          ("4", "第二条脚注 MultiLast。[[BR]]第二条脚注的第二行。")]),
    ]
    for name, text, notes in cases:
        body_id = name + "-body"
        fragments = {
            f"[[F{number}]]": {"kind": "footnote-marker", "text": number,
                               "footnote_id": name + "-note-" + number}
            for number, _ in notes
        }
        element = {"id": body_id, "kind": "body", "page": 1,
                   "bbox": [50, 50, 550, 700], "translatable": True,
                   "source_text": text, "inline_fragments": fragments,
                   "style_tokens": {}}
        nodes.append({"id": body_id, "ids": [body_id], "element": element,
                      "text": text})
        for number, note_text in notes:
            note_id = name + "-note-" + number
            note_element = {"id": note_id, "kind": "footnote", "page": 1,
                            "bbox": [50, 700, 550, 740], "anchor_id": body_id,
                            "footnote_number": number, "translatable": True,
                            "source_text": note_text, "inline_fragments": {},
                            "style_tokens": {}}
            nodes.append({"id": note_id, "ids": [note_id], "element": note_element,
                          "flow_role": "footnote", "text": note_text})
    return nodes


def compile_fixture(work):
    nodes = fixture_nodes()
    with pymupdf.open() as source:
        tex, placements, _ = native_latex.build_body_tex(
            nodes, {}, ZH_ACADEMIC_V1, source, work)
    for body_id in ("long-body", "multi-body"):
        tex = tex.replace(f"% TP-NODE {body_id}\n",
                          "\\pagebreak\n" + f"% TP-NODE {body_id}\n")
    path = work / "footnote-bottom.tex"
    path.write_text(tex, encoding="utf-8")
    pdf, metrics = native_latex.compile_body_tex(work, path)
    return pdf, metrics, nodes, placements


@unittest.skipUnless(shutil.which("lualatex"), "LuaLaTeX is unavailable")
class NativeFootnoteBottomTests(unittest.TestCase):
    def test_short_long_and_multiple_anchored_footnotes(self):
        with tempfile.TemporaryDirectory() as directory:
            pdf, metrics, nodes, stubs = compile_fixture(Path(directory))
            self.assertEqual(metrics["missing_glyphs"], 0)
            self.assertEqual(metrics["overfull_hboxes"], 0)
            with pymupdf.open(pdf) as document:
                self.assertEqual(len(document), 3)
                for page, anchor, last_note, note_names in zip(
                    document, ("ShortAnchor", "LongAnchor", "MultiAnchor"),
                    ("ShortNote", "第二行脚注完整保留", "第二条脚注的第二行"),
                    (("ShortNote",), ("LongNote",), ("MultiFirst", "MultiLast")),
                ):
                    with self.subTest(page=page.number + 1):
                        self.assertEqual(len(page.search_for(anchor)), 1)
                        self.assertEqual(len(page.search_for(last_note)), 1)
                        last_line = page.search_for(last_note)[0]
                        text_bottom = page.rect.height - ZH_ACADEMIC_V1.margin_bottom * 72 / 72.27
                        self.assertLess(abs(last_line.y1 - text_bottom), 8)
                        links = page.get_links()
                        self.assertEqual(len(links), len(note_names))
                        for link, note_name in zip(links, note_names):
                            self.assertIn(link["kind"], (pymupdf.LINK_GOTO, pymupdf.LINK_NAMED))
                            self.assertEqual(link["page"], page.number)
                            destination = link["to"]
                            if link["kind"] == pymupdf.LINK_NAMED:
                                destination = destination * page.transformation_matrix
                            self.assertGreater(destination.y, 700)
                            self.assertAlmostEqual(destination.y, page.search_for(note_name)[0].y0,
                                                   delta=10)
                        self.assertFalse(page.get_images())
                        self.assertFalse(page.get_xobjects())
                short = document[0]
                first = short.search_for("短页正文")[0]
                second = short.search_for("第二行保持原有行距")[0]
                third = short.search_for("第三行保持原有段距")[0]
                self.assertAlmostEqual(second.y0 - first.y0,
                                       ZH_ACADEMIC_V1.body_line_pitch * 72 / 72.27, delta=0.4)
                self.assertAlmostEqual(third.y0 - second.y0,
                                       (ZH_ACADEMIC_V1.body_line_pitch
                                        + ZH_ACADEMIC_V1.paragraph_spacing) * 72 / 72.27,
                                       delta=0.4)
                long = document[1]
                for index in range(1, 37):
                    self.assertEqual(len(long.search_for(f"Row{index:02d}")), 1)
                first_row = long.search_for("Row01")[0]
                last_row = long.search_for("Row36")[0]
                self.assertAlmostEqual((last_row.y0 - first_row.y0) / 35,
                                       ZH_ACADEMIC_V1.body_line_pitch * 72 / 72.27, delta=0.1)
                self.assertEqual(len(document[2].search_for("MultiFirst")), 1)
            located = native_latex.locate_placements(
                pdf, stubs, nodes, 1, 3, ZH_ACADEMIC_V1)
            notes = [item for item in located if item.get("anchor_id")]
            self.assertEqual([item["output_page"] for item in notes], [1, 2, 3, 3])
            self.assertTrue(all(item["output_page"] == item["anchor_output_page"]
                                for item in notes))


if __name__ == "__main__":
    unittest.main()
