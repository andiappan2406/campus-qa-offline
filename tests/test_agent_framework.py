import unittest
from fastapi.testclient import TestClient
from legacy_sample_app import app
from app.agent_framework import agent_framework, INNOVATION_PRINCIPLES, AgentRole


class TestAgentFramework(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_registered_agents_count_and_roles(self):
        agents = agent_framework.get_registered_agents()
        self.assertEqual(len(agents), 5)
        roles = [a["role"] for a in agents]
        self.assertIn(AgentRole.SUPERVISOR.value, roles)
        self.assertIn(AgentRole.SQL_SPECIALIST.value, roles)
        self.assertIn(AgentRole.POLICY_RESEARCHER.value, roles)
        self.assertIn(AgentRole.PLACEMENT_ADVISOR.value, roles)
        self.assertIn(AgentRole.GROUNDING_AUDITOR.value, roles)

    def test_innovation_principles_structure(self):
        self.assertEqual(len(INNOVATION_PRINCIPLES), 5)
        for p in INNOVATION_PRINCIPLES:
            self.assertIn("id", p)
            self.assertIn("title", p)
            self.assertIn("badge", p)
            self.assertIn("summary", p)
            self.assertIn("mechanisms", p)
            self.assertGreaterEqual(len(p["mechanisms"]), 2)

    def test_agentic_ask_personal_sql(self):
        res = agent_framework.execute(
            question="What is my attendance percentage?",
            user_id="U101",
            use_llm=False,
        )
        self.assertIn("answer", res)
        self.assertIn("84.5%", res["answer"])
        self.assertIn("agentic_trace", res)
        trace = res["agentic_trace"]
        self.assertIn(AgentRole.SUPERVISOR.value, trace["active_agents"])
        self.assertIn(AgentRole.SQL_SPECIALIST.value, trace["active_agents"])
        self.assertGreaterEqual(len(trace["steps"]), 2)

    def test_agentic_ask_placement(self):
        res = agent_framework.execute(
            question="Suggest students for Google opening",
            user_id=None,
            use_llm=False,
        )
        self.assertIn("answer", res)
        self.assertIn("Google", res["answer"])
        trace = res["agentic_trace"]
        self.assertIn(AgentRole.PLACEMENT_ADVISOR.value, trace["active_agents"])

    def test_agentic_endpoints_api(self):
        # 1. Principles endpoint
        res = self.client.get("/api/v1/agent/principles")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["total_principles"], 5)

        # 2. Framework endpoint
        res = self.client.get("/api/v1/agent/framework")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["total_agents"], 5)

        # 3. Direct agent ask endpoint
        res = self.client.post(
            "/api/v1/agent/ask",
            json={"question": "Hello there!", "use_llm": False},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("AMYPO", data["answer"])
        self.assertIn("agentic_trace", data)

        # 4. Standard /api/v1/ask includes agentic metadata
        res = self.client.post(
            "/api/v1/ask",
            json={"question": "What is my attendance?", "user_id": "U101"},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("agentic_trace", data)
        self.assertIn("active_agents", data)
        self.assertIn("principles_cited", data)


if __name__ == "__main__":
    unittest.main()
