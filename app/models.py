from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional


class AskRequest(BaseModel):
    question: str = Field(max_length=2000)
    user_id: Optional[str] = Field(default=None, max_length=120)
    use_llm: Optional[bool] = False
    online_search: Optional[bool] = False
    session_id: Optional[str] = Field(default=None, max_length=120)
    agentic: Optional[bool] = True


class Source(BaseModel):
    record_id: str
    snippet: str
    priority: Optional[int] = 3
    relevance_score: Optional[float] = 1.0


class AskResponse(BaseModel):
    answer: str
    sources: List[Source]
    confidence: float
    route: Optional[str] = None
    offload_plan: Optional[List[Dict[str, Any]]] = None
    reasoning_trace: Optional[List[str]] = None
    execution_steps: Optional[List[str]] = None
    suggested_followups: Optional[List[str]] = None
    telemetry: Optional[Dict[str, float]] = None
    guardrail_status: Optional[str] = "VERIFIED_SAFE"
    agentic_trace: Optional[Dict[str, Any]] = None
    active_agents: Optional[List[str]] = None
    principles_cited: Optional[List[str]] = None
    is_database_backed: Optional[bool] = True
    is_external_knowledge: Optional[bool] = False
    disclaimer: Optional[str] = None


class QuizSubmissionRequest(BaseModel):
    student_id: str
    topic_key: str
    answers: Dict[str, int]  # question_id -> option index


class FeedbackRequest(BaseModel):
    message_id: str
    user_id: Optional[str] = None
    rating: str  # "thumbs_up" or "thumbs_down"
    query: Optional[str] = None
    comments: Optional[str] = None
