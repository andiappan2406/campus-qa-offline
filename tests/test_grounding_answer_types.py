import unittest

from app.grounding import matching_evidence
from app.retrieval import BM25Retriever


class TestGroundingAnswerTypes(unittest.TestCase):
    def test_duration_checks_validity_and_keeps_qualifiers(self):
        question = "How long is the hostel visitor permit valid?"
        source = {"source": "Hostel Visitor Permits", "snippet": "The permit is valid for four hours."}
        self.assertTrue(matching_evidence(question, source))
        self.assertFalse(matching_evidence(question[:-1] + " on holidays?", source))
        self.assertFalse(matching_evidence(
            question, {**source, "snippet": "The permit is valid. Processing takes two days."}
        ))

    def test_approval_requires_an_authority_in_the_cited_text(self):
        question = "Who must approve overnight visitor permits?"
        evidence = {"source": "Overnight Visitor Permits", "snippet": "Submit the request two days in advance."}
        self.assertFalse(matching_evidence(question, evidence))
        self.assertTrue(matching_evidence(question, {
            **evidence, "snippet": "The permit requires approval from the residence warden.",
        }))

    def test_bm25_keeps_original_tie_breaking_and_resets(self):
        index = BM25Retriever()
        index.fit(["Library opens daily.", "Hostel opens daily.", "Library opens daily."])
        self.assertEqual([item["idx"] for item in index.search("library daily")], [0, 2, 1])
        index.fit([])
        self.assertEqual(index.search("library"), [])
