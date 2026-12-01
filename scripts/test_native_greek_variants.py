"""Unicode Greek variants retain their shapes in the unicode-math runtime."""

import unittest

import prepare_paper


class NativeGreekVariantsTests(unittest.TestCase):
    def test_unicode_variants_match_native_glyphs(self):
        for source, expected in [("ε", r"\varepsilon"), ("ϵ", r"\epsilon"),
                                 ("φ", r"\varphi"), ("ϕ", r"\phi")]:
            with self.subTest(source=source):
                self.assertEqual(prepare_paper.normalize_math_tex(source), expected)

    def test_explicit_reviewed_commands_keep_their_meaning(self):
        for tex in (r"\epsilon", r"\varepsilon", r"\phi", r"\varphi"):
            with self.subTest(tex=tex):
                self.assertEqual(prepare_paper.normalize_math_tex(tex), tex)


if __name__ == "__main__":
    unittest.main()
