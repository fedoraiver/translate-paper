"""Reviewed page order must survive extraction replay without changing content."""
import copy
import unittest

import source_review


class ReviewedOrderTests(unittest.TestCase):
    def setUp(self):
        self.raw = [
            {"id": name, "page": 1, "order": i, "page_order": i,
             "kind": "body", "bbox": box, "source_text": name,
             "translatable": True}
            for i, (name, box) in enumerate([
                ("right", [320, 70, 550, 130]),
                ("left", [50, 70, 290, 130]),
            ], 1)
        ]
        self.review = {"schema_version": 1, "source_sha256": "source",
                       "reviewed": True, "reason": "Checked source columns.",
                       "operations": [{"op": "reorder_units", "page": 1,
                                       "ids": ["left", "right"],
                                       "reason": "Read left column before right."}]}

    def apply(self, raw, review=None):
        return source_review.apply_source_review(
            raw, review or self.review, "source",
            [{"page": 1, "width": 600, "height": 800}], lambda unit: None)

    def test_replay_restores_columns_without_changing_source(self):
        actual = copy.deepcopy(self.raw)
        self.apply(actual)
        self.assertEqual([x["id"] for x in actual], ["left", "right"])
        for index, unit in enumerate(actual, 1):
            self.assertEqual(unit["order"], index)
            self.assertEqual(unit["page_order"], index)
            before = next(x for x in self.raw if x["id"] == unit["id"])
            self.assertEqual(unit["source_text"], before["source_text"])
            self.assertEqual(unit["bbox"], before["bbox"])
        self.apply(actual)
        self.assertEqual([x["id"] for x in actual], ["left", "right"])

    def test_rejects_partial_duplicate_or_unknown_page_permutations_atomically(self):
        for ids in [["left"], ["left", "left"], ["left", "missing"]]:
            with self.subTest(ids=ids):
                actual = copy.deepcopy(self.raw)
                review = copy.deepcopy(self.review)
                review["operations"][0]["ids"] = ids
                with self.assertRaises(source_review.SourceReviewError):
                    self.apply(actual, review)
                self.assertEqual(actual, self.raw)

    def test_cross_page_insertions_are_grouped_in_source_page_order(self):
        actual = copy.deepcopy(self.raw)
        actual.insert(1, {**actual[0], "id": "next-left", "page": 2})
        actual.append({**actual[0], "id": "next-right", "page": 2})
        review = copy.deepcopy(self.review)
        review["operations"] = [{"op": "reorder_units", "page": 2,
                                  "ids": ["next-left", "next-right"],
                                  "reason": "Group cross-page recovered prose after source page 1."}]
        source_review.apply_source_review(
            actual, review, "source",
            [{"page": page, "width": 600, "height": 800} for page in (1, 2)],
            lambda unit: None)
        self.assertEqual([x["id"] for x in actual],
                         ["right", "left", "next-left", "next-right"])


if __name__ == "__main__":
    unittest.main()
