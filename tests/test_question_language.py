import unittest

from app.question_language import canonical_question


class LanguageTests(unittest.TestCase):
    def test_school_variants(self):
        for field, grades in (
            ("tenth_pct", ["10th", "tenth", "class X", "SSLC", "grade 10", "10th standard"]),
            ("twelfth_pct", ["12th", "twelfth", "class XII", "HSC", "grade 12", "plus two"]),
        ):
            for grade in grades:
                for score in ["%", "percentage", "marks", "pct", "score", "per cent"]:
                    for template in ["{} {}", "What was my {} {}?", "Kindly provide my {} {}."]:
                        question = template.format(grade, score)
                        with self.subTest(question=question):
                            self.assertEqual(canonical_question(question), field)

    def test_preserves_other_intents(self):
        self.assertEqual(canonical_question("marks in semester 1"), "my semester 1 marks")
        self.assertEqual(canonical_question("semester 6 overall result"), "my semester 6 result")
        for question in ("Minimum 10th % for ROL0001?", "Did I score above 80% in tenth?",
                         "My tenth percentile", "My attendance in CSE704", "10th % for 2023CSE002",
                         "What is my 10th maths score?", "10th % and CGPA"):
            self.assertEqual(canonical_question(question), question)
