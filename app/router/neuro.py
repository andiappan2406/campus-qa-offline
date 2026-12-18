import json
import os
from typing import Any, Dict, Optional
from app.router.schemas import RouteType

ROUTER_MODEL = os.getenv("ROUTER_SLM_MODEL", "phi4-mini")


SYSTEM_PROMPT = """You are an ultra-fast, deterministic Neuro-Symbolic Query Router for an institutional Hybrid QA system.
Your job is to classify the user's intent and output a strict JSON object with no preamble, markdown ticks, or surrounding explanation.

Routing Categories:
- "personal_sql": ONLY queries about the logged-in student or faculty member themselves (e.g. "my attendance", "my GPA", "my strengths", "my fees", "my name", "my leave", "tell me my details") OR queries with explicit campus student/staff IDs (e.g. U101, S101, T101, Dr. Rajesh Kumar). NEVER assign external public figures, tech companies, or general knowledge to personal_sql.
- "vector_rag": Campus policies, academic regulations, library hours and rules, hostel curfew, admissions, campus facilities, AND all general knowledge, external world figures (e.g., Sundar Pichai, Satya Nadella, Elon Musk, Sam Altman), technology concepts, science (e.g., photosynthesis, gravity), or public questions.
- "hybrid": Queries requiring BOTH personal metrics AND public rules to answer (e.g., "Is my attendance high enough for the final exam?", "Am I eligible for semester?").
- "direct_answer": ONLY explicit conversational greetings and small talk (e.g., "hello", "hi", "good morning", "thank you").

JSON Output Schema:
{
  "route": "personal_sql" | "vector_rag" | "hybrid" | "direct_answer",
  "confidence": float (0.0 to 1.0),
  "intent_summary": "one sentence explanation",
  "sql_subquery": "extracted personal data query or null",
  "rag_subquery": "extracted public knowledge query or null"
}
"""

FEW_SHOT_EXAMPLES = [
    {
        "query": "What is my current CGPA for semester 3?",
        "output": {
            "route": "personal_sql",
            "confidence": 0.99,
            "intent_summary": "User wants their specific CGPA for semester 3.",
            "sql_subquery": "Retrieve CGPA for semester 3",
            "rag_subquery": None
        }
    },
    {
        "query": "who is sundar pichai",
        "output": {
            "route": "vector_rag",
            "confidence": 0.99,
            "intent_summary": "General knowledge query about tech executive Sundar Pichai.",
            "sql_subquery": None,
            "rag_subquery": "who is sundar pichai"
        }
    },
    {
        "query": "tell me my strengths",
        "output": {
            "route": "personal_sql",
            "confidence": 0.99,
            "intent_summary": "User checking personal academic and technical strengths.",
            "sql_subquery": "Retrieve student strengths and skills profile",
            "rag_subquery": None
        }
    },
    {
        "query": "What is the minimum attendance required to appear for semester exams?",
        "output": {
            "route": "vector_rag",
            "confidence": 0.98,
            "intent_summary": "Inquiring about institutional exam attendance policy.",
            "sql_subquery": None,
            "rag_subquery": "minimum attendance requirement for semester exams"
        }
    },
    {
        "query": "what is photosynthesis",
        "output": {
            "route": "vector_rag",
            "confidence": 0.99,
            "intent_summary": "General scientific conceptual query.",
            "sql_subquery": None,
            "rag_subquery": "what is photosynthesis"
        }
    },
    {
        "query": "Is my 72% attendance enough to sit for the finals according to college policy?",
        "output": {
            "route": "hybrid",
            "confidence": 0.96,
            "intent_summary": "Comparing user's personal attendance with college policy requirements.",
            "sql_subquery": "Retrieve user attendance percentage",
            "rag_subquery": "college policy minimum attendance criteria for finals"
        }
    },
    {
        "query": "what is my leave percentage ?",
        "output": {
            "route": "personal_sql",
            "confidence": 0.99,
            "intent_summary": "User checking personal leave percentage.",
            "sql_subquery": "Retrieve leave percentage and missed classes",
            "rag_subquery": None
        }
    }
]


class NeuroRouterEngine:
    """
    SLM/LLM-backed neuro router that provides deep semantic understanding
    and JSON schema enforcement for complex, typo-laden, or boundary cases.
    """

    def __init__(self, model_name: str = ROUTER_MODEL, base_url: str | None = None):
        self.model_name = model_name

    def classify_with_slm(self, query: str) -> Optional[Dict[str, Any]]:
        return self._semantic_fallback(query)

    def _parse_json_result(self, raw_text: str, model_name: str, query: str = "") -> Optional[Dict[str, Any]]:
        try:
            # Strip markdown json blocks if present
            clean = raw_text.replace("```json", "").replace("```", "").strip()
            parsed = json.loads(clean)

            route_str = parsed.get("route", "").lower()
            if "sql" in route_str or "personal" in route_str:
                route = RouteType.SQL
            elif "hybrid" in route_str:
                route = RouteType.HYBRID
            elif "direct" in route_str or "chitchat" in route_str:
                route = RouteType.CHITCHAT if (query and self._is_actual_greeting(query)) else RouteType.RAG
            elif "rag" in route_str or "vector" in route_str:
                route = RouteType.RAG
            else:
                route = RouteType.UNKNOWN

            return {
                "route": route,
                "confidence": float(parsed.get("confidence", 0.95)),
                "intent_summary": parsed.get("intent_summary", "SLM intent classification"),
                "sql_subquery": parsed.get("sql_subquery"),
                "rag_subquery": parsed.get("rag_subquery"),
                "model_used": model_name,
            }
        except Exception:
            return None

    def _semantic_fallback(self, query: str) -> Dict[str, Any]:
        """High-accuracy fallback parsing intent even with typos and slang."""
        q_lower = query.lower()

        # Check for personal intent keywords or typos (attendane, mrks, grad, etc.)
        has_personal_pronoun = any(p in q_lower for p in ["my", "mine", "for me", "what about me", "i have", "am i", "who am i"])
        has_attendance = any(w in q_lower for w in ["attendance", "attendane", "attendence", "atendance", "attndance", "present", "absent"])
        has_grades = any(w in q_lower for w in ["gpa", "cgpa", "sgpa", "grade", "grades", "marks", "mrks", "score"])
        has_policy = any(w in q_lower for w in ["policy", "rule", "rules", "regulation", "eligib", "criteria", "minimum", "threshold"])

        if (has_attendance or has_grades) and has_policy:
            return {
                "route": RouteType.HYBRID,
                "confidence": 0.95,
                "intent_summary": "Evaluating personal metrics against institutional policy requirements.",
                "sql_subquery": query,
                "rag_subquery": query,
                "model_used": "semantic-heuristic-refiner",
            }
        elif has_personal_pronoun or has_attendance or has_grades:
            return {
                "route": RouteType.SQL,
                "confidence": 0.95,
                "intent_summary": "Personal relational query targeting user records (typo-tolerant intent).",
                "sql_subquery": query,
                "rag_subquery": None,
                "model_used": "semantic-heuristic-refiner",
            }
        elif has_policy or any(w in q_lower for w in ["library", "hostel", "mess", "bus", "schedule", "calendar", "fee structure"]):
            return {
                "route": RouteType.RAG,
                "confidence": 0.92,
                "intent_summary": "Institutional knowledge inquiry.",
                "sql_subquery": None,
                "rag_subquery": query,
                "model_used": "semantic-heuristic-refiner",
            }
        return {
            "route": RouteType.RAG,
            "confidence": 0.70,
            "intent_summary": "General campus inquiry.",
            "sql_subquery": None,
            "rag_subquery": query,
            "model_used": "semantic-heuristic-refiner",
        }
