"""Latin Modern math-symbol backslash retains its set-difference glyph."""

import unittest

import prepare_paper


class LatinModernSetminusTests(unittest.TestCase):
    def test_math_symbols_backslash_is_a_set_difference(self):
        for font in ("LMMathSymbols10-Regular", "LMMathSymbols8-Regular"):
            with self.subTest(font=font):
                tex = prepare_paper.math_run_tex({"text": "L \\ {", "font": font})
                self.assertEqual(tex, r"\mathcal{L} \setminus  \{")

    def test_plain_text_backslash_keeps_its_existing_representation(self):
        self.assertEqual(prepare_paper.math_run_tex(
            {"text": "\\", "font": "LMMono10-Regular"}), "\\")


if __name__ == "__main__":
    unittest.main()
