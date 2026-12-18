import unittest

from app.retrieval import BM25Retriever, normalize_institutional_query
from app.grounding import synthesize_hybrid_answer
from app.llm_engine import _grounded_factual_synthesis
from app.neuro_symbolic_engine import SymbolicMathSolver


class TestIntelligenceUpgrades(unittest.TestCase):
    def test_stemming_and_synonym_expansion(self):
        norm = normalize_institutional_query("What are the librery timngs and hod contact?")
        self.assertIn("library", norm.lower())
        self.assertIn("timings", norm.lower())
        self.assertIn("head of department", norm.lower())

        bm25 = BM25Retriever()
        bm25.fit([
            "The central library timing is 8:00 AM to 9:00 PM on weekdays.",
            "Hostel dining mess schedule starts at 7:30 AM.",
        ])
        res = bm25.search("library timings", top_k=1)
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["idx"], 0)

    def test_attendance_margin_and_recovery_synthesis(self):
        above = synthesize_hybrid_answer(
            "How many classes can I miss and still keep 75% attendance?",
            "Your attendance is 85.0%.",
            "Minimum 75% attendance required.",
            user_id="U101",
        )
        self.assertIn("CS501: 39/45", above)
        self.assertIn("7 consecutive absences", above)
        self.assertIn("85.0%", above)

        below = synthesize_hybrid_answer(
            "How many classes do I need to attend to reach 75%?",
            "Your attendance is 68.0%.",
            "Minimum 75% attendance required.",
            user_id="U102",
        )
        self.assertIn("Recorded course attendance against the policy", below)
        self.assertIn("Sessions to attend consecutively", below)
        self.assertIn("68.0%", below)

    def test_multi_company_placement_readiness_matrix(self):
        from app.sql_engine import answer_personal_query

        answer, source, confidence = answer_personal_query(
            "Which companies am I eligible for in campus placements?", "U101"
        )
        self.assertIn("Recommended Company Openings", answer)
        self.assertTrue(source["related"])
        self.assertGreater(confidence, 0.9)

    def test_symbolic_math_calculus_and_conversions(self):
        d_res = SymbolicMathSolver.solve("derivative of x^3 + 2*x")
        self.assertIsNotNone(d_res)
        self.assertIn("3*x^2 + 2", d_res["result"])

        i_res = SymbolicMathSolver.solve("integral of 3*x^2")
        self.assertIsNotNone(i_res)
        self.assertIn("x^3", i_res["result"])

        s_res = SymbolicMathSolver.solve("square root of 256")
        self.assertIsNotNone(s_res)
        self.assertEqual(s_res["result"], "16")

        m_res = SymbolicMathSolver.solve("average of 80, 90, 100")
        self.assertIsNotNone(m_res)
        self.assertEqual(m_res["result"], "90")

        c_res = SymbolicMathSolver.solve("convert 8.5 cgpa to percentage")
        self.assertIsNotNone(c_res)
        self.assertIn("77.5%", c_res["result"])

    def test_grounded_factual_synthesis_ranks_relevant_sentence_first(self):
        snippet = (
            "The campus has three cafeterias and an indoor stadium. "
            "Library hours are 8:00 AM to 9:00 PM Monday through Saturday. "
            "Students must carry their ID card at all times. "
            "Wi-Fi is available across all academic blocks."
        )
        out = _grounded_factual_synthesis("What are the library hours?", snippet)
        self.assertTrue(out.startswith("Library hours are 8:00 AM to 9:00 PM"))

    def test_database_intelligence_sql_patterns_and_cache(self):
        from app.db_manager import db_manager
        from app.neuro_symbolic_engine import get_neuro_symbolic_engine
        ns = get_neuro_symbolic_engine(db_manager)

        # 1. Course acronym expansion
        sql, _, _ = ns.sql_engine.generate_sql("Who teaches DBMS?")
        self.assertIsNotNone(sql)
        self.assertIn("database management", sql.lower())

        # 2. Department-filtered highest CGPA
        sql_max, _, _ = ns.sql_engine.generate_sql("Who has the highest CGPA in CSE?")
        self.assertIsNotNone(sql_max)
        self.assertIn("computer science", sql_max.lower())
        self.assertIn("desc limit 1", sql_max.lower())

        # 3. Company openings requiring Python
        sql_co, _, _ = ns.sql_engine.generate_sql("Which companies require Python?")
        self.assertIsNotNone(sql_co)
        self.assertIn("company_openings", sql_co.lower())
        self.assertIn("python", sql_co.lower())

        # 4. Staff HOD uses real columns (role, office)
        sql_hod, _, _ = ns.sql_engine.generate_sql("Who is the HOD of CSE?")
        self.assertIsNotNone(sql_hod)
        self.assertIn("role", sql_hod.lower())
        self.assertNotIn("designation", sql_hod.lower())

        # 5. Live execution + TTL cache hit
        res1 = ns.process("Who teaches DBMS?")
        res2 = ns.process("Who teaches DBMS?")
        self.assertTrue(res1.get("handled"))
        self.assertEqual(res1["answer"], res2["answer"])
        self.assertLess(res2["telemetry"]["total_ms"], 10.0)


if __name__ == "__main__":
    unittest.main()
