import json
import unittest
from pathlib import Path
from unittest.mock import Mock

import numpy as np

from retrieval import build_faiss_index, search


class RetrievalTests(unittest.TestCase):
    def test_single_chunk_appears_once(self):
        vector = np.array([[1, 0]], dtype=np.float32)
        self.assertEqual(search(build_faiss_index(vector), vector), [(0, 0.0)])

    def test_invalid_neighbors_are_skipped(self):
        index = Mock(ntotal=3)
        index.search.return_value = ([[0.2, 1, 2]], [[1, -1, 3]])
        self.assertEqual(search(index, np.zeros((1, 2))), [(1, 0.2)])

    def test_nearest_five_in_order(self):
        index = build_faiss_index([[i] for i in range(7)])
        matches = search(index, np.array([[6]], dtype=np.float32))
        self.assertEqual([i for i, _ in matches], [6, 5, 4, 3, 2])

    def test_handbook_labels(self):
        fixture = Path(__file__).parent / "evaluation" / "handbook.json"
        data = json.loads(fixture.read_text(encoding="utf-8"))
        pages = {page["page"]: page["text"] for page in data["pages"]}
        self.assertEqual(len(pages), 24)
        self.assertEqual(len(data["questions"]), 30)
        self.assertEqual(len({q["question"] for q in data["questions"]}), 30)
        for case in data["questions"]:
            if case["kind"] in {"absent", "ambiguous"}:
                self.assertIsNone(case["page"])
                self.assertIsNone(case["answer"])
            else:
                self.assertIn(case["answer"], pages[case["page"]])


if __name__ == "__main__":
    unittest.main()
