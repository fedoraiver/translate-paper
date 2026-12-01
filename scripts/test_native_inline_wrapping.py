"""Real production paragraphs retain native atoms at legal line boundaries."""

from collections import Counter
import copy
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest

import pymupdf

import native_latex
from typography import ZH_ACADEMIC_V1


FIXTURES = json.loads(Path(__file__).with_suffix('.fixtures.json').read_text(encoding='utf-8'))
ATOM_RE = re.compile(r'\\\((?P<math>.*?)\\\)|\\textsuperscript\{\\normalfont (?P<citation>[^}]+)\}')


class NativeInlineWrappingTests(unittest.TestCase):
    def render_fragment(self, kind, text):
        fragment = {'kind': kind, 'text': text, 'token': '[[Fwrap]]'}
        node = {'id': 'wrap', 'text': '[[Fwrap]]', 'element': {
            'id': 'wrap', 'source_text': text, 'inline_fragments': {'[[Fwrap]]': fragment}}}
        reviews = {'[[Fwrap]]': {'kind': 'inline', 'tex': text, 'source_text': text,
                                'review_status': 'manually_reviewed'}} if kind == 'math' else {}
        before = copy.deepcopy((node, reviews))
        result = native_latex.rich_text_to_latex(node, reviews, Counter())
        self.assertEqual((node, reviews), before)
        return result

    def test_citations_break_only_after_complete_source_separators(self):
        for citation in ('[Rog50, GMSS99, KS99, Kho03]', '[1; 3, 7]', '[AB12]'):
            result = self.render_fragment('citation', citation)
            pieces = re.findall(r'\\textsuperscript\{\\normalfont ([^}]*)\}', result)
            self.assertEqual(''.join(pieces), citation)
            self.assertEqual(result.count(r'\allowbreak{}'), len(pieces) - 1)
        self.assertEqual(self.render_fragment('math', r'x+\sqrt{y}'),
                         r'\TPInlineBreak\(x+\sqrt{y}\)')

    @unittest.skipUnless(shutil.which('lualatex'), 'LuaLaTeX is unavailable')
    def test_seven_production_overflows_keep_native_text_and_normal_spacing(self):
        chunks = [native_latex._document_preamble(ZH_ACADEMIC_V1)]
        for fixture in FIXTURES:
            def replace(match):
                kind = 'math' if match['math'] is not None else 'citation'
                return self.render_fragment(kind, match[kind])
            chunks += [ATOM_RE.sub(replace, fixture['latex']), r'\newpage']
        chunks.append(r'\end{document}')
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            tex = work / 'wrapping.tex'
            tex.write_text('\n'.join(chunks), encoding='utf-8')
            pdf, metrics = native_latex.compile_body_tex(work, tex)
            self.assertEqual(metrics['overfull_hboxes'], 0)
            self.assertEqual(metrics['missing_glyphs'], 0)
            with pymupdf.open(pdf) as document:
                self.assertEqual(len(document), len(FIXTURES))
                for page, fixture in zip(document, FIXTURES):
                    with self.subTest(source_id=fixture['source_id']):
                        self.assertFalse(page.get_images())
                        self.assertFalse(page.get_xobjects())
                        spans = [span for block in page.get_text('dict')['blocks']
                                 if block['type'] == 0 for line in block['lines']
                                 for span in line['spans'] if span['size'] > 1]
                        # SimSun italic glyphs and full-width punctuation can
                        # overhang their advances by up to half an em.
                        self.assertLessEqual(max(s['bbox'][2] for s in spans),
                                             page.rect.width - 53 + 6)
                        extracted = re.sub(r'\s+', '', page.get_text())
                        for match in ATOM_RE.finditer(fixture['latex']):
                            if match['citation']:
                                self.assertIn(re.sub(r'\s+', '', match['citation']), extracted)
                        self.assertTrue(any('LatinModernMath' in s['font'] for s in spans)
                                        or not any(m['math'] for m in ATOM_RE.finditer(fixture['latex'])))
                        # Break-specific fill leaves Chinese glyph advances at
                        # their natural pitch, even before a wide native atom.
                        chars = [c for block in page.get_text('rawdict')['blocks']
                                 if block['type'] == 0 for line in block['lines']
                                 for span in line['spans'] for c in span['chars']]
                        adjacent = [b['origin'][0] - a['origin'][0] for a, b in zip(chars, chars[1:])
                                    if native_latex.HAN_RE.fullmatch(a['c'])
                                    and native_latex.HAN_RE.fullmatch(b['c'])
                                    and abs(a['origin'][1] - b['origin'][1]) < .1]
                        self.assertLess(max(adjacent), 14)


if __name__ == '__main__':
    unittest.main()
