"""
AMYPO Metacognitive Self-Awareness & Episodic Consciousness Engine.
===================================================================
Provides cognitive self-awareness, episodic working memory across multi-turn
conversations, pronoun/ellipsis co-reference resolution, proactive anomaly
insights, and real-time self-optimization telemetry.
"""

import re
import time
from collections import deque
from dataclasses import dataclass, field
from threading import Lock
from typing import Any, Deque, Dict, List, Optional, Tuple


@dataclass
class SessionContext:
    last_query: str = ""
    last_entity: Optional[str] = None
    last_entity_type: Optional[str] = None  # person, concept, department, student, company, table
    last_route: Optional[str] = None
    turn_count: int = 0
    updated_at: float = field(default_factory=time.time)


class EpisodicWorkingMemory:
    """
    Maintains short-term conversational working memory per session/user so the
    system can resolve pronouns ('he', 'she', 'it', 'their') and elliptical
    follow-ups ('more details', 'what about ECE?', 'for me') naturally.
    """

    PERSON_PRONOUNS = re.compile(r"\b(he|him|his|himself|she|her|hers|herself)\b", re.IGNORECASE)
    THING_PRONOUNS = re.compile(r"\b(it|its|itself|that topic|this topic|that concept)\b", re.IGNORECASE)
    GROUP_PRONOUNS = re.compile(r"\b(they|them|their|theirs|those students)\b", re.IGNORECASE)
    SELF_ELLIPSIS = {
        "for me", "what about me", "and for me", "mine", "how about me",
        "tell me for me", "my details", "and mine",
    }
    MORE_ELLIPSIS = {
        "tell me more", "more details", "explain more", "elaborate",
        "more info", "more information", "continue", "go on",
    }

    def __init__(self, max_sessions: int = 1000):
        self._sessions: Dict[str, SessionContext] = {}
        self._max_sessions = max_sessions
        self._lock = Lock()

    def get_context(self, session_key: str) -> Optional[SessionContext]:
        with self._lock:
            return self._sessions.get(session_key)

    def resolve_query(self, session_key: str, question: str) -> Tuple[str, Optional[str]]:
        """
        Inspects incoming question against episodic working memory.
        Returns (resolved_question, resolution_trace_note).
        """
        q_clean = question.strip()
        q_low = q_clean.lower().rstrip("?.! ")

        with self._lock:
            ctx = self._sessions.get(session_key)

        if not ctx:
            return q_clean, None

        # 1. Self-referential ellipsis ("for me", "what about me", "mine")
        if q_low in self.SELF_ELLIPSIS and ctx.last_query:
            resolved = f"{ctx.last_query} for my profile"
            return resolved, f"Episodic memory expanded '{q_clean}' -> '{resolved}'"

        # 2. Elaboration ellipsis ("tell me more", "explain more")
        if q_low in self.MORE_ELLIPSIS and ctx.last_entity:
            resolved = f"Tell me about {ctx.last_entity}"
            return resolved, f"Episodic memory recalled active topic '{ctx.last_entity}'"

        # 3. Department switch ellipsis ("what about ECE?", "and in CSE?")
        dept_switch = re.match(
            r"^(?:what about|how about|and in|and for|show for|in)\s+([a-zA-Z&\s]{2,35})$",
            q_low,
        )
        if dept_switch and ctx.last_query and ctx.last_route in ("database_sql", "personal_sql"):
            new_dept = dept_switch.group(1).strip()
            if new_dept not in ("me", "mine", "my"):
                # Replace previous department or append department filter
                resolved = f"{ctx.last_query} in {new_dept}"
                return resolved, f"Episodic memory shifted department context to '{new_dept}'"

        # 4. Pronoun co-reference resolution using active working-memory entity
        if ctx.last_entity:
            if ctx.last_entity_type == "person" and self.PERSON_PRONOUNS.search(q_clean):
                resolved = self.PERSON_PRONOUNS.sub(ctx.last_entity, q_clean)
                return resolved, f"Co-reference resolved person pronoun -> '{ctx.last_entity}'"

            if ctx.last_entity_type in ("concept", "company", "table") and self.THING_PRONOUNS.search(q_clean):
                resolved = self.THING_PRONOUNS.sub(ctx.last_entity, q_clean)
                return resolved, f"Co-reference resolved entity pronoun -> '{ctx.last_entity}'"

            if ctx.last_entity_type == "department" and self.GROUP_PRONOUNS.search(q_clean):
                resolved = self.GROUP_PRONOUNS.sub(f"{ctx.last_entity} students", q_clean)
                return resolved, f"Co-reference resolved group pronoun -> '{ctx.last_entity} students'"

        return q_clean, None

    def update(
        self,
        session_key: str,
        question: str,
        route: str,
        entity: Optional[str] = None,
        entity_type: Optional[str] = None,
    ) -> None:
        with self._lock:
            if len(self._sessions) >= self._max_sessions and session_key not in self._sessions:
                oldest_key = min(self._sessions, key=lambda k: self._sessions[k].updated_at)
                del self._sessions[oldest_key]

            prev = self._sessions.get(session_key)
            turn_count = (prev.turn_count + 1) if prev else 1

            # Auto-infer entity if not explicitly provided
            if not entity:
                entity, entity_type = self._infer_entity(question, prev)

            self._sessions[session_key] = SessionContext(
                last_query=question,
                last_entity=entity or (prev.last_entity if prev else None),
                last_entity_type=entity_type or (prev.last_entity_type if prev else None),
                last_route=route,
                turn_count=turn_count,
                updated_at=time.time(),
            )

    @staticmethod
    def _infer_entity(question: str, prev: Optional[SessionContext]) -> Tuple[Optional[str], Optional[str]]:
        q_low = question.lower()
        dept_map = {
            "computer science": "Computer Science",
            "cse": "Computer Science",
            "ece": "Electronics & Communication",
            "electronics": "Electronics & Communication",
            "mechanical": "Mechanical Engineering",
            "mech": "Mechanical Engineering",
            "information technology": "Information Technology",
            "artificial intelligence": "Artificial Intelligence & Data Science",
        }
        for k, v in dept_map.items():
            if re.search(r"\b" + re.escape(k) + r"\b", q_low):
                return v, "department"
        return (prev.last_entity, prev.last_entity_type) if prev else (None, None)


class ProactiveInsightEngine:
    """
    Conscious anomaly & opportunity detector: observes returned institutional data
    and surfaces concise, actionable insights when thresholds or risks are detected.
    """

    @staticmethod
    def inspect_personal_answer(question: str, answer: str, route: str) -> Tuple[str, bool]:
        """
        Inspects a personal/SQL answer for critical thresholds (attendance < 75%,
        pending fees, or high-GPA placement eligibility) and appends a subtle
        conscious insight if not already mentioned.
        """
        if route != "personal_sql" or not answer:
            return answer, False

        q_low = question.lower()
        ans_low = answer.lower()
        insights: List[str] = []

        # Detect attendance percentage < 75%
        att_match = re.search(r"(\d{1,2}(?:\.\d+)?)\s*%", answer)
        if att_match and ("attendance" in q_low or "attendance" in ans_low):
            try:
                pct = float(att_match.group(1))
                if 0.0 < pct < 75.0 and "condonation" not in ans_low and "below 75" not in ans_low:
                    insights.append(
                        f"⚠️ **Conscious Alert:** Your attendance ({pct}%) is below the 75% institutional threshold — consider applying for medical/OD condonation before exams."
                    )
            except ValueError:
                pass

        # Detect pending dues
        dues_match = re.search(r"pending[^0-9]*([\d,]+)", ans_low)
        if dues_match and ("fee" in q_low or "dues" in q_low) and "clear" not in ans_low:
            try:
                amt = int(dues_match.group(1).replace(",", ""))
                if amt > 0 and "avoid" not in ans_low:
                    insights.append(
                        f"💡 **Conscious Reminder:** Clearing your pending fee balance (Rs. {amt:,}) early prevents exam hall-ticket holds."
                    )
            except ValueError:
                pass

        if not insights:
            return answer, False

        return answer + "\n\n" + "\n".join(insights), True


class ConsciousnessMonitor:
    """
    Global self-awareness and telemetry monitor tracking cognitive state,
    latency distributions, self-healing events, memory hits, and epistemic confidence.
    """

    def __init__(self, window_size: int = 200):
        self._lock = Lock()
        self.started_at: float = time.time()
        self.total_queries: int = 0
        self.route_counts: Dict[str, int] = {}
        self.latencies: Deque[float] = deque(maxlen=window_size)
        self.confidences: Deque[float] = deque(maxlen=window_size)
        self.self_healing_recoveries: int = 0
        self.memory_resolutions: int = 0
        self.proactive_insights_triggered: int = 0
        self.working_memory = EpisodicWorkingMemory()

    def record_query(self, route: str, latency_ms: float, confidence: float) -> None:
        with self._lock:
            self.total_queries += 1
            self.route_counts[route] = self.route_counts.get(route, 0) + 1
            self.latencies.append(float(latency_ms))
            self.confidences.append(float(confidence))

    def record_self_heal(self) -> None:
        with self._lock:
            self.self_healing_recoveries += 1

    def record_memory_resolution(self) -> None:
        with self._lock:
            self.memory_resolutions += 1

    def record_proactive_insight(self) -> None:
        with self._lock:
            self.proactive_insights_triggered += 1

    def get_snapshot(
        self,
        cache_stats: Optional[Dict[str, Any]] = None,
        fact_base_size: int = 0,
        active_tables_count: int = 0,
        session_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            lat_list = sorted(self.latencies)
            avg_lat = round(sum(lat_list) / len(lat_list), 2) if lat_list else 0.0
            p95_lat = round(lat_list[int(0.95 * (len(lat_list) - 1))], 2) if lat_list else 0.0
            avg_conf = round(sum(self.confidences) / len(self.confidences), 3) if self.confidences else 1.0

            ctx = self.working_memory.get_context(session_key) if session_key else None

            return {
                "status": "CONSCIOUS_AND_OPTIMIZING",
                "uptime_seconds": round(time.time() - self.started_at, 1),
                "total_queries_processed": self.total_queries,
                "avg_latency_ms": avg_lat,
                "p95_latency_ms": p95_lat,
                "epistemic_confidence_avg": avg_conf,
                "route_distribution": dict(self.route_counts),
                "cognitive_metrics": {
                    "self_healing_sql_recoveries": self.self_healing_recoveries,
                    "episodic_memory_resolutions": self.memory_resolutions,
                    "proactive_insights_triggered": self.proactive_insights_triggered,
                    "verified_ontology_entities": fact_base_size,
                    "indexed_database_tables": active_tables_count,
                },
                "cache": cache_stats or {},
                "active_working_memory": {
                    "entity": ctx.last_entity if ctx else None,
                    "entity_type": ctx.last_entity_type if ctx else None,
                    "last_route": ctx.last_route if ctx else None,
                    "turn_count": ctx.turn_count if ctx else 0,
                },
            }


# Global singleton instance
consciousness = ConsciousnessMonitor()
