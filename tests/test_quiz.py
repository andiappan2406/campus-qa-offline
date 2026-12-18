import unittest
from fastapi.testclient import TestClient

from legacy_sample_app import app
from app.quiz_engine import (
    evaluate_quiz_submission,
    get_available_quiz_topics,
    get_quiz_questions,
    get_student_quiz_history,
)


class TestQuizEngine(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_get_available_quiz_topics(self):
        topics = get_available_quiz_topics()
        self.assertGreaterEqual(len(topics), 6)
        keys = [t["topic_key"] for t in topics]
        self.assertIn("dbms", keys)
        self.assertIn("os", keys)
        self.assertIn("algorithms", keys)
        self.assertIn("ai_ml", keys)
        self.assertIn("web_dev", keys)
        self.assertIn("cloud_devops", keys)
        self.assertIn("embedded_iot", keys)

    def test_get_quiz_questions_sanitized(self):
        quiz = get_quiz_questions("dbms")
        self.assertIsNotNone(quiz)
        self.assertEqual(quiz["topic_key"], "dbms")
        self.assertEqual(len(quiz["questions"]), 5)
        # Verify correct_index is NOT leaked to client in question bank
        for q in quiz["questions"]:
            self.assertIn("id", q)
            self.assertIn("question", q)
            self.assertIn("options", q)
            self.assertNotIn("correct_index", q)
            self.assertNotIn("explanation", q)

    def test_evaluate_quiz_submission_scoring(self):
        # Perfect submission for DBMS
        answers = {
            "dbms_q1": 2,
            "dbms_q2": 1,
            "dbms_q3": 2,
            "dbms_q4": 2,
            "dbms_q5": 1,
        }
        res = evaluate_quiz_submission("U101", "dbms", answers)
        self.assertTrue(res["success"])
        self.assertEqual(res["score"], 5)
        self.assertEqual(res["total_questions"], 5)
        self.assertEqual(res["percentage"], 100.0)
        self.assertTrue(res["passed"])
        self.assertEqual(res["talent_tier"], "Expert / Strong Skill")
        self.assertGreaterEqual(len(res["breakdown"]), 5)
        # Breakdown provides ground-truth explanations
        for item in res["breakdown"]:
            self.assertTrue(item["is_correct"])
            self.assertIsNotNone(item["explanation"])

    def test_evaluate_quiz_submission_partial(self):
        # 3 correct out of 5
        answers = {
            "dbms_q1": 2,
            "dbms_q2": 1,
            "dbms_q3": 2,
            "dbms_q4": 0,  # Incorrect
            "dbms_q5": 0,  # Incorrect
        }
        res = evaluate_quiz_submission("U102", "dbms", answers)
        self.assertTrue(res["success"])
        self.assertEqual(res["score"], 3)
        self.assertEqual(res["percentage"], 60.0)
        self.assertTrue(res["passed"])

    def test_api_quiz_endpoints(self):
        # 1. GET /api/v1/quiz/topics
        res1 = self.client.get("/api/v1/quiz/topics")
        self.assertEqual(res1.status_code, 200)
        data1 = res1.json()
        self.assertIn("topics", data1)
        self.assertGreaterEqual(len(data1["topics"]), 6)

        # 2. GET /api/v1/quiz/start
        res2 = self.client.get("/api/v1/quiz/start?topic=algorithms")
        self.assertEqual(res2.status_code, 200)
        data2 = res2.json()
        self.assertEqual(data2["topic_key"], "algorithms")
        self.assertEqual(len(data2["questions"]), 5)

        # 3. POST /api/v1/quiz/submit
        res3 = self.client.post("/api/v1/quiz/submit", json={
            "student_id": "U103",
            "topic_key": "algorithms",
            "answers": {
                "algo_q1": 1,
                "algo_q2": 1,
                "algo_q3": 1,
                "algo_q4": 0,
                "algo_q5": 2
            }
        })
        self.assertEqual(res3.status_code, 200)
        data3 = res3.json()
        self.assertEqual(data3["score"], 5)
        self.assertEqual(data3["percentage"], 100.0)

        # 4. GET /api/v1/quiz/history
        res4 = self.client.get("/api/v1/quiz/history?student_id=U103")
        self.assertEqual(res4.status_code, 200)
        data4 = res4.json()
        self.assertGreaterEqual(len(data4["attempts"]), 1)
        self.assertGreaterEqual(len(data4["talent_badges"]), 1)


if __name__ == "__main__":
    unittest.main()
