import unittest

from shero_backend.rag_eval.evaluate import TfidfBaseline, evaluate, load_cases, load_faqs, metrics


class RetrievalEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = load_faqs()
        cls.cases = load_cases()

    def test_labels_exist(self):
        ids = {doc["faq_id"] for doc in self.documents}
        self.assertTrue(self.cases)
        self.assertEqual(len({c["query"] for c in self.cases}), len(self.cases))
        for case in self.cases:
            with self.subTest(query=case["query"]):
                self.assertTrue(case["relevant"])
                self.assertTrue(set(case["relevant"]) <= ids)

    def test_metric_math(self):
        score = metrics(["a", "b", "c"], {"b", "c"}, 3)
        self.assertEqual(score["recall"], 1)
        self.assertAlmostEqual(score["precision"], 2 / 3)
        self.assertEqual(score["mrr"], 0.5)
        self.assertLess(score["ndcg"], 1)
        self.assertEqual(metrics(["b", "c"], {"b", "c"}, 2)["ndcg"], 1)
        self.assertEqual(metrics([], {"b"}, 3)["recall"], 0)
        with self.assertRaises(ValueError):
            metrics([], set(), 1)

    def test_empty_and_unknown_queries(self):
        retriever = TfidfBaseline(self.documents)
        self.assertEqual(retriever.search(""), [])
        self.assertEqual(retriever.search("zzzzunseenword"), [])
        self.assertEqual(retriever.search("delivery", 0), [])

    def test_exact_question_ranks_first(self):
        retriever = TfidfBaseline(self.documents)
        self.assertEqual(retriever.search("How long does standard delivery take?", 1),
                         ["FAQ-001"])

    def test_recall_regression(self):
        result = evaluate(self.cases, self.documents)
        self.assertGreaterEqual(result["averages"][3]["recall"], 0.70)
