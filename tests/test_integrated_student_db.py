import unittest
from app.sql_engine import (
    get_student_record,
    resolve_entity_from_query,
    answer_personal_query,
)
from app.grounding import apply_grounding
from app.router import get_router, RouterInput, RouteType


class TestIntegratedStudentDatabase(unittest.TestCase):

    def setUp(self):
        self.router = get_router()

    # ── 1. Integrated Database Record Lookup ──────────────────────────────────

    def test_lookup_core_student(self):
        """Student U101 from institutional students table."""
        record = get_student_record("U101")
        self.assertIsNotNone(record)
        self.assertEqual(record["student_id"], "U101")
        self.assertEqual(record["name"], "Arun Kumar")
        self.assertAlmostEqual(record["gpa"], 8.40)

    def test_lookup_placement_prediction_student_1(self):
        """Student 1 from student_placement_records (100k dataset)."""
        record = get_student_record("1")
        self.assertIsNotNone(record)
        self.assertEqual(record["student_id"], "1")
        self.assertEqual(record["branch"], "IT")
        self.assertAlmostEqual(record["gpa"], 7.53, places=2)
        self.assertEqual(record["placement_status"], "Not Placed")
        self.assertGreater(record["coding_skill_score"], 90.0)
        self.assertEqual(record["backlogs"], 2)

    def test_lookup_evaluation_student_1048(self):
        """Student 1048 from student_evaluations (train.csv / test.csv)."""
        record = get_student_record("CAND-1048")
        self.assertIsNotNone(record)
        self.assertEqual(record["student_id"], "CAND-1048")
        self.assertEqual(record["degree"], "B.Tech")
        self.assertEqual(record["branch"], "ECE")
        self.assertAlmostEqual(record["gpa"], 6.29, places=2)
        self.assertEqual(record["backlogs"], 3)
        self.assertEqual(record["placement_status"], "Not Placed")

    def test_lookup_evaluation_student_15202(self):
        """Student 15202 from student_evaluations test.csv."""
        record = get_student_record("CAND-15202")
        self.assertIsNotNone(record)
        self.assertEqual(record["student_id"], "CAND-15202")
        self.assertEqual(record["degree"], "B.Tech")
        self.assertEqual(record["branch"], "Civil")
        self.assertAlmostEqual(record["gpa"], 7.32, places=2)

    def test_lookup_nonexistent_student(self):
        """Querying an ID not present in any student table returns None."""
        record = get_student_record("999999999")
        self.assertIsNone(record)

    # ── 2. Deterministic Entity Resolution ────────────────────────────────────

    def test_resolve_entity_explicit_student_prefixes(self):
        id1, is_stf, is_3rd, _ = resolve_entity_from_query("Tell me about student 1048")
        self.assertEqual(id1, "1048")
        self.assertFalse(is_stf)

        id2, is_stf, is_3rd, _ = resolve_entity_from_query("What is student 1's CGPA?")
        self.assertEqual(id2, "1")
        self.assertFalse(is_stf)

        id3, is_stf, is_3rd, _ = resolve_entity_from_query("What are the backlogs for student #4573?")
        self.assertEqual(id3, "4573")

        id4, is_stf, is_3rd, _ = resolve_entity_from_query("Show candidate 15202 record")
        self.assertEqual(id4, "CAND-15202")

    # ── 3. Particular Person Question Answering ───────────────────────────────

    def test_answer_student_1_cgpa_and_placement(self):
        ans, src, conf = answer_personal_query("What is student 1's placement status?", "1")
        self.assertIn("Student #1", ans)
        self.assertIn("Not Placed", ans)
        self.assertGreaterEqual(conf, 0.90)

    def test_answer_candidate_1048_backlogs(self):
        ans, src, conf = answer_personal_query("How many backlogs does candidate 1048 have?", "CAND-1048")
        self.assertIn("3 active backlog(s)", ans)
        self.assertGreaterEqual(conf, 0.90)

    def test_answer_student_1_coding_skills(self):
        ans, src, conf = answer_personal_query("What is student 1's coding score?", "1")
        self.assertIn("Coding Skill Score", ans)
        self.assertIn("99.24", ans)

    def test_answer_candidate_1048_profile(self):
        ans, src, conf = answer_personal_query("Tell me about candidate 1048", "CAND-1048")
        self.assertIn("Candidate #1048", ans)
        self.assertIn("B.Tech in ECE", ans)
        self.assertIn("6.29", ans)

    def test_answer_particular_person_not_in_database(self):
        ans, src, conf = answer_personal_query("What is student 99999999's CGPA?", "99999999")
        self.assertIn("No record was found", ans)
        self.assertIn("99999999", ans)
        self.assertIsNone(src)

    # ── 4. General Questions: State Clearly if Not in Database ────────────────

    def test_general_question_not_in_database_grounding(self):
        """When an arbitrary off-domain question is evaluated, grounding declares it not in database."""
        result = apply_grounding(None, [], 0.0)
        self.assertIn("enough grounded information", result["answer"])
        self.assertEqual(result["sources"], [])

    def test_general_question_low_confidence_refusal(self):
        """Answers with confidence below threshold are strictly refused with clear database state."""
        result = apply_grounding("Unverified guess", [{"record_id": "dummy"}], 0.15)
        self.assertIn("enough grounded information", result["answer"])
        self.assertEqual(result["sources"], [])

    # ── 5. Corporate Job Postings Search ──────────────────────────────────────

    def test_job_postings_search(self):
        ans, src, conf = answer_personal_query("What job postings are available for software engineer?", "")
        self.assertIn("Verified Corporate Job Postings", ans)
        self.assertIsNotNone(src)
        self.assertEqual(src["record_id"], "job_postings:search")


if __name__ == "__main__":
    unittest.main()
