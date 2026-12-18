import unittest
from app.retrieval import BM25Retriever, DocumentRetriever


class TestHybridRetrieval(unittest.TestCase):
    def test_bm25_lexical_tokenization_and_search(self):
        bm25 = BM25Retriever()
        docs = [
            "The central library is open Monday through Saturday from 8:00 AM to 8:00 PM.",
            "Hostel curfew for undergraduate students is strictly enforced at 9:30 PM.",
            "Relative grading curve requires a minimum of 45 marks to obtain a pass grade.",
            "Students with attendance below 75% are ineligible to sit for the semester end examinations.",
        ]
        bm25.fit(docs)
        self.assertEqual(bm25.corpus_size, 4)

        # Exact keyword search
        results = bm25.search("library timings open", top_k=2)
        self.assertGreater(len(results), 0)
        self.assertEqual(results[0]["idx"], 0)

        # Curfew search
        results_curfew = bm25.search("curfew undergraduate", top_k=2)
        self.assertGreater(len(results_curfew), 0)
        self.assertEqual(results_curfew[0]["idx"], 1)

    def test_hybrid_document_retriever_rrf(self):
        retriever = DocumentRetriever()
        if not retriever.documents:
            self.skipTest("No document metadata found to test FAISS/BM25")

        # Test hybrid search with reciprocal rank fusion
        results = retriever.search("library operating hours", top_k=2)
        self.assertGreater(len(results), 0)
        top = results[0]
        self.assertIn("score", top)
        self.assertIn("snippet", top)
        self.assertIn("retrieval_method", top)
        self.assertEqual(top["retrieval_method"], "hybrid_rrf")

        # Verify exact policy abbreviation / keyword retrieval
        results_policy = retriever.search("grading system pass marks", top_k=2)
        self.assertGreater(len(results_policy), 0)


if __name__ == "__main__":
    unittest.main()
