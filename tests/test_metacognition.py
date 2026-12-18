import unittest
from fastapi.testclient import TestClient

from legacy_sample_app import app
from app.metacognition import EpisodicWorkingMemory, ProactiveInsightEngine, consciousness
from app.neuro_symbolic_engine import SchemaKnowledgeGraph, NeuroSymbolicSQLEngine
from app.db_manager import db_manager


class TestMetacognitionAndOptimizations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.graph = SchemaKnowledgeGraph(db_manager)
        cls.sql_engine = NeuroSymbolicSQLEngine(db_manager, cls.graph)

    def test_episodic_working_memory_coreference(self):
        mem = EpisodicWorkingMemory()
        mem.update("sess_1", "Who is Alan Turing?", "general_identification", entity="Alan Turing", entity_type="person")

        resolved, note = mem.resolve_query("sess_1", "What did he invent?")
        self.assertIn("Alan Turing", resolved)
        self.assertIsNotNone(note)

        resolved_more, _ = mem.resolve_query("sess_1", "Tell me more")
        self.assertEqual(resolved_more, "Tell me about Alan Turing")

    def test_proactive_conscious_insights(self):
        ans, triggered = ProactiveInsightEngine.inspect_personal_answer(
            "What is my attendance?",
            "Your current attendance percentage is 68.5%.",
            "personal_sql",
        )
        self.assertTrue(triggered)
        self.assertIn("Conscious Alert", ans)
        self.assertIn("75%", ans)

        ans_ok, triggered_ok = ProactiveInsightEngine.inspect_personal_answer(
            "What is my attendance?",
            "Your current attendance percentage is 88.5%.",
            "personal_sql",
        )
        self.assertFalse(triggered_ok)

    def test_multi_hop_comparative_and_join_sql(self):
        sql, _, conf = self.sql_engine.generate_sql("Compare average GPA across departments")
        self.assertIsNotNone(sql)
        self.assertIn("GROUP BY department", sql)
        self.assertGreaterEqual(conf, 0.95)
        res = self.sql_engine.execute_and_format(sql, "Compare")
        self.assertTrue(res["success"])
        self.assertGreater(res["row_count"], 1)

        sql_elig, _, _ = self.sql_engine.generate_sql("Which students are eligible for Google?")
        self.assertIsNotNone(sql_elig)
        self.assertIn("JOIN", sql_elig)
        res_elig = self.sql_engine.execute_and_format(sql_elig, "Eligibility")
        self.assertTrue(res_elig["success"])

    def test_ast_sql_self_healing(self):
        before = consciousness.self_healing_recoveries
        # Intentionally misspell 'department' as 'departmnt'
        res = self.sql_engine.execute_and_format(
            'SELECT student_id, name, departmnt FROM "students" LIMIT 3;',
            "Test self-healing",
        )
        self.assertTrue(res["success"])
        self.assertIn("department", res["sql"])
        self.assertGreaterEqual(consciousness.self_healing_recoveries, before + 1)

    def test_consciousness_endpoint(self):
        # Trigger a grounded document query so session telemetry populates
        r_ask = self.client.post(
            "/api/v1/ask",
            json={"question": "What are the central library hours?", "session_id": "test_conscious_sess"},
        )
        self.assertEqual(r_ask.status_code, 200)

        r_con = self.client.get("/api/v1/system/consciousness?session_id=test_conscious_sess")
        self.assertEqual(r_con.status_code, 200)
        data = r_con.json()
        self.assertEqual(data["status"], "CONSCIOUS_AND_OPTIMIZING")
        self.assertGreaterEqual(data["total_queries_processed"], 1)
        self.assertGreater(data["cognitive_metrics"]["verified_ontology_entities"], 0)
        self.assertIn(data["active_working_memory"]["last_route"], {"vector_rag", "cache_hit"})


if __name__ == "__main__":
    unittest.main()
