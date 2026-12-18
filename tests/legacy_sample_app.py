"""Historical sample application used only by the legacy regression tests."""

import base64
import hmac
import os
import re
import time
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"

from fastapi import FastAPI, HTTPException, File, Request, UploadFile
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.cors import CORSMiddleware
from typing import Any, Dict, List, Optional

from app.auth import get_account, require_browser_session, router as auth_router
from app.cache import SemanticCache
from app.db_manager import db_manager
from app.grounding import REFUSAL, apply_grounding, matching_evidence, synthesize_hybrid_answer
from app import institutional
from app.guardrails import GuardrailScanner
from app.llm_engine import CHITCHAT_REPLIES, model_configured, select_evidence
from app.models import AskRequest, AskResponse, Source, FeedbackRequest, QuizSubmissionRequest
from app.placement_engine import (
    get_all_company_openings,
    get_student_skills_profile,
    suggest_openings_for_student,
    suggest_students_for_opening,
)
from app.quiz_engine import (
    evaluate_quiz_submission,
    get_available_quiz_topics,
    get_quiz_questions,
    get_student_quiz_history,
)
from app.agent_framework import agent_framework, INNOVATION_PRINCIPLES, AgentRole
from app.retrieval import DocumentRetriever
from app.router import (
    ContextItem,
    DataPriority,
    DatabaseHealthStatus,
    DynamicQueryPayload,
    NeuroSymbolicRouter,
    RouteType,
    RouterInput,
    StructuredContextSorter,
    get_router,
)
from app.sql_engine import answer_personal_query, resolve_entity_from_query
from app.pdf_engine import pdf_engine
from app.neuro_symbolic_engine import get_neuro_symbolic_engine
from app.metacognition import consciousness
from app.pdf_database_addon import pdf_database_addon

app = FastAPI(title="AMYPO Local Neuro-Symbolic Hybrid QA System")
app.include_router(auth_router)
app.middleware("http")(require_browser_session)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "backend", "testserver"])


@app.middleware("http")
async def require_operator(request: Request, call_next):
    password = os.getenv("PS7_OPERATOR_PASSWORD")
    if password and request.url.path != "/api/v1/health" and request.method != "OPTIONS":
        expected = b"Basic " + base64.b64encode(f"operator:{password}".encode())
        supplied = request.headers.get("Authorization", "").encode()
        if not hmac.compare_digest(supplied, expected):
            return JSONResponse(
                {"detail": "Operator authentication required."},
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="PS7 Local Operator"'},
            )
    return await call_next(request)


# ── Singletons ────────────────────────────────────────────────────────────────
retriever = DocumentRetriever()
# The public endpoint reuses exact questions only and needs no cache embeddings.
cache = SemanticCache(model=None)
router: NeuroSymbolicRouter = get_router()
neuro_symbolic = get_neuro_symbolic_engine(db_manager)


# ── Startup & Lifecycle ───────────────────────────────────────────────────────
@app.on_event("startup")
def startup_event():
    """Load previously indexed PDF database chunks into live retriever and refresh schema."""
    try:
        count = pdf_engine.load_all_into_retriever(retriever)
        if count > 0:
            print(f"[PDF Engine] Restored {count} PDF knowledge chunks into live vector retriever.")
    except Exception as e:
        print(f"[PDF Engine] Startup load error: {e}")

    try:
        neuro_symbolic.schema_graph.refresh()
        print("[Neuro-Symbolic] Knowledge graph synchronized with active database schemas.")
    except Exception as e:
        print(f"[Neuro-Symbolic] Schema graph startup sync error: {e}")



# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_sources(items: List[ContextItem]) -> List[Source]:
    return [
        Source(
            record_id=item.source_id,
            snippet=item.snippet,
            priority=item.priority.value,
            relevance_score=item.relevance_score,
        )
        for item in items
    ]


def _make_context_item(
    source_id: str,
    target: str,
    snippet: str,
    score: float,
    priority: DataPriority = DataPriority.HIGH,
) -> ContextItem:
    return ContextItem(
        source_id=source_id,
        database_target=target,
        snippet=snippet,
        relevance_score=score,
        priority=priority,
    )


def _generate_followup_suggestions(
    query: str,
    route: str,
    user_id: Optional[str] = None,
) -> List[str]:
    q_lower = query.lower()

    if route == "chitchat":
        return [
            "What is my attendance percentage?",
            "What are the central library timings and rules?",
            "What companies are currently hiring on campus?",
        ]

    if any(k in q_lower for k in ["attendance", "present", "absent", "shortage", "onduty", "on duty", "od"]):
        return [
            "Is my attendance enough for semester exams according to college policy?",
            "What is the institutional policy for medical on-duty (OD) leave?",
            "What is my current GPA and academic standing?",
        ]

    if any(k in q_lower for k in ["gpa", "cgpa", "grade", "marks", "score"]):
        return [
            "Which company openings match my CGPA and skills?",
            "What are my registered courses for this semester?",
            "Who is my assigned faculty mentor?",
        ]

    if any(k in q_lower for k in ["fee", "fees", "due", "dues", "balance", "tuition"]):
        return [
            "What is the deadline for semester tuition fee payment?",
            "Where is the campus accounts and finance office located?",
            "What are the scholarship criteria for merit concessions?",
        ]

    return [
        "What are the central library hours?",
        "What is my attendance percentage?",
        "What companies are hiring on campus?",
    ]


def _make_ask_response(
    answer: str,
    sources: List[Source],
    confidence: float,
    route: str,
    offload_plan: List[Dict[str, Any]],
    reasoning_trace: List[str],
    execution_steps: List[str],
    suggested_followups: Optional[List[str]] = None,
    telemetry: Optional[Dict[str, float]] = None,
    guardrail_status: str = "VERIFIED_SAFE",
    user_id: Optional[str] = None,
    question: Optional[str] = None,
    is_database_backed: bool = True,
    is_external_knowledge: bool = False,
    disclaimer: Optional[str] = None,
    session_key: Optional[str] = None,
    active_entity: Optional[str] = None,
    active_entity_type: Optional[str] = None,
) -> AskResponse:
    if suggested_followups is None and question:
        suggested_followups = _generate_followup_suggestions(question, route, user_id)
    if suggested_followups is None:
        suggested_followups = [
            "What is my current attendance percentage?",
            "What are the central library timings and rules?",
            "What companies are currently hiring on campus?",
        ]
    if telemetry is None:
        telemetry = {"total_ms": 15.0}

    # Record live telemetry & update episodic working memory
    consciousness.record_query(route, telemetry.get("total_ms", 15.0), confidence)
    if question and session_key:
        consciousness.working_memory.update(
            session_key,
            question,
            route,
            entity=active_entity,
            entity_type=active_entity_type,
        )

    active_agents = ["Neuro-Symbolic Gatekeeper", "Relational Offload Planner", "Grounding Synthesizer"]
    if "sql" in route:
        active_agents.append("SQL Specialist Agent")
    elif "placement" in route:
        active_agents.append("Placement Advisor Agent")
    elif route in ("general_identification", "symbolic_math"):
        active_agents.append("Metacognitive Ontology Agent")

    agentic_trace = {
        "route": route,
        "active_agents": active_agents,
        "working_principles": [p["title"] for p in INNOVATION_PRINCIPLES],
        "reflection_verdict": "CITED" if sources else "NO_EVIDENCE",
    }

    return AskResponse(
        answer=answer,
        sources=sources,
        confidence=confidence,
        route=route,
        offload_plan=offload_plan,
        reasoning_trace=reasoning_trace,
        execution_steps=execution_steps,
        suggested_followups=suggested_followups,
        telemetry=telemetry,
        guardrail_status=guardrail_status,
        agentic_trace=agentic_trace,
        active_agents=active_agents,
        principles_cited=[p["title"] for p in INNOVATION_PRINCIPLES],
        is_database_backed=is_database_backed,
        is_external_knowledge=is_external_knowledge,
        disclaimer=disclaimer,
    )



# ── Health & Consciousness Endpoints ───────────────────────────────────────────

@app.get("/api/v1/health")
def health():
    return {
        "status": "ok",
        "router": "neuro-symbolic",
        "retriever": "ready" if retriever.index is not None else "index_missing",
        "documents": len(retriever.documents),
        "answer_model_configured": model_configured(),
        "institutional_databases": list(institutional.DATABASES) if institutional.bundle_path() else [],
        "database_engine": db_manager.active_engine_name,
        "database_dialect": db_manager.dialect.value,
    }


@app.get("/api/v1/system/consciousness")
def system_consciousness(session_id: Optional[str] = None, user_id: Optional[str] = None):
    """Returns live metacognitive self-awareness, working memory, and self-optimization metrics."""
    session_key = f"{user_id or 'anonymous'}:{session_id}" if session_id else None
    return consciousness.get_snapshot(
        cache_stats=cache.get_stats(),
        fact_base_size=len(retriever.documents),
        active_tables_count=len(neuro_symbolic.schema_graph.table_schemas),
        session_key=session_key,
    )


@app.get("/api/v1/database/status", response_model=DatabaseHealthStatus)
def database_status():
    """
    Returns live database health, connectivity status, active dialect (Supabase PostgreSQL / SQLite),
    roundtrip query latency, and record counts across institutional tables.
    """
    return db_manager.get_health_status()


@app.post("/api/v1/database/query")
def dynamic_database_query(payload: DynamicQueryPayload):
    """
    Versatile dynamic querying endpoint across authorized institutional tables.
    Supports equality filters, column projection, ordering, and pagination.
    """
    try:
        return db_manager.query_dynamic(payload)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/database/sync")
def sync_database():
    """
    Synchronizes initial records from local SQLite data/students.db into
    PostgreSQL/Supabase if tables are newly created or empty.
    """
    try:
        db_manager.sync_seed_data_to_postgres()
        return {"status": "success", "message": "Database sync routine completed."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sync error: {e}")



@app.get("/api/v1/placement/openings")
def list_placement_openings():
    """Returns all verified company job openings and their skill/academic criteria."""
    openings = get_all_company_openings()
    return {"openings": openings, "total": len(openings)}


@app.get("/api/v1/placement/suggest-students")
def suggest_students_api(
    opening_id: Optional[str] = None,
    company: Optional[str] = None,
    role: Optional[str] = None,
    query: Optional[str] = None,
    department: Optional[str] = None,
    top_n: int = 5,
):
    """
    Ranks and suggests best matched students for a company opening to eliminate random recruitment.
    """
    search_term = query or opening_id or company or role or "Google"
    result = suggest_students_for_opening(search_term, top_n=top_n, department_filter=department)
    return result


@app.get("/api/v1/placement/suggest-roles")
def suggest_roles_api(student_id: str, top_n: int = 5, http_request: Request = None):
    """
    Suggests suitable company openings for a student based on their skills and CGPA
    so they don't waste precious interview chances.
    """
    root = institutional.bundle_path()
    if root and institutional.STUDENT_ID.fullmatch(student_id):
        account = get_account(http_request) if http_request else None
        if account is None or not account.owns_student(student_id):
            raise HTTPException(403, "Sign in to view your own placement recommendations.")
        result = institutional.recommend_roles(root, student_id.upper(), top_n)
        if result is None:
            raise HTTPException(404, "Student record not found.")
        return result
    result = suggest_openings_for_student(student_id, top_n=top_n)
    return result


@app.get("/api/v1/placement/student-profile")
def student_skills_profile_api(student_id: str):
    """Returns a student's technical skills inventory, projects, and certifications."""
    profile = get_student_skills_profile(student_id)
    if not profile:
        raise HTTPException(status_code=404, detail=f"No student profile found for '{student_id}'.")
    return profile


# ── Main QA endpoint ───────────────────────────────────────────────────────────

def _answer_database_rows(result, decision, request, question, start, session_key):
    sources = [Source(**source) for source in result.get("sources", [])]
    grounded = apply_grounding(result["answer"], sources, result["confidence"])
    return _make_ask_response(
        **grounded, route="database_sql",
        offload_plan=[target.model_dump() for target in decision.offload_plan],
        reasoning_trace=decision.reasoning_trace + result.get("reasoning_trace", []),
        execution_steps=decision.execution_steps,
        telemetry={"total_ms": round((time.perf_counter() - start) * 1000, 2)},
        user_id=request.user_id, question=question, session_key=session_key,
        is_database_backed=bool(grounded["sources"]),
    )


def _retrieve_evidence(question, hybrid=False):
    root = institutional.bundle_path()
    if root and not hybrid:
        linked = institutional.search_documents(root, question)
        if linked:
            return {**linked, "score": max(linked["score"], 0.45)}
    lookup = question
    attendance_query = hybrid and re.search(r"\b(attendance|attend|classes)\b", question, re.I)
    if attendance_query:
        lookup = "minimum attendance required to appear for semester examinations"
    for candidate in retriever.search(lookup, top_k=6):
        if root and not hybrid and not candidate.get("pdf_metadata"):
            continue  # Keep handover policies authoritative once installed.
        if matching_evidence(question, candidate, hybrid=hybrid):
            return {**candidate, "score": max(candidate["score"], 0.45)}
    return None


def _answer_documents(question, request, decision, start, session_key):
    use_model = bool(request.use_llm)
    cached = cache.lookup(question, use_model, exact_only=True)
    if cached:
        grounded = {key: cached[key] for key in ("answer", "sources", "confidence")}
        route = "cache_hit"
    else:
        evidence = _retrieve_evidence(question)
        answer, sources, confidence = None, [], 0.0
        if evidence:
            snippet = evidence["snippet"]
            if use_model:
                selected = select_evidence(question, snippet)
                if matching_evidence(question, {**evidence, "snippet": selected}):
                    snippet = selected
            answer = f"According to {evidence['source']}: {snippet}"
            confidence = evidence["score"]
            sources = [Source(record_id=evidence["record_id"], snippet=snippet,
                              relevance_score=confidence)]
        grounded = apply_grounding(answer, sources, confidence)
        if grounded["sources"]:
            cache.store(question, answer, sources, confidence, use_model)
        route = "vector_rag"
    return _make_ask_response(
        **grounded, route=route,
        offload_plan=[target.model_dump() for target in decision.offload_plan],
        reasoning_trace=decision.reasoning_trace, execution_steps=decision.execution_steps,
        telemetry={"total_ms": round((time.perf_counter() - start) * 1000, 2)},
        user_id=request.user_id, question=question, session_key=session_key,
        is_database_backed=bool(grounded["sources"]),
    )


@app.post("/api/v1/ask", response_model=AskResponse)
def ask(request: AskRequest, http_request: Request = None):
    account = get_account(http_request) if http_request else None
    if account is None:
        if institutional.bundle_path() and (
            institutional.STUDENT_ID.search(request.question)
            or institutional.STUDENT_ID.fullmatch(request.user_id or "")
        ):
            raise HTTPException(403, "Sign in to view your own academic records.")
        return answer_question(request)

    # The signed-in account supplies the identity. User-supplied record IDs cannot
    # change it. The login ID is accepted as an alias for the account's sample row.
    question = re.sub(rf"\b{account.username}\b", account.record_id, request.question, flags=re.I)
    root = institutional.bundle_path()
    if root and any(not account.owns_student(match[0])
                    for match in institutional.STUDENT_ID.finditer(question)):
        raise HTTPException(403, "You can only view your own academic records.")
    if account.role == "student" and not institutional.STUDENT_ID.fullmatch(account.record_id):
        target, _, explicit_other, _ = resolve_entity_from_query(question, account.record_id)
        if explicit_other and not account.owns_student(target):
            raise HTTPException(403, "You can only view your own academic records.")
    reply = answer_question(request.model_copy(update={
        "question": question,
        "user_id": account.record_id,
    }), linked_student=account.record_id if root and account.role == "student"
            and institutional.STUDENT_ID.fullmatch(account.record_id) else None)
    if account.role == "student":
        for source in reply.sources:
            if source.record_id.startswith("student:") and not account.owns_student(source.record_id.split(":")[1]):
                raise HTTPException(403, "You can only view your own academic records.")
            if source.record_id.startswith("sqlite:") and not source.record_id.startswith(
                ("sqlite:courses:", "sqlite:exam_schedule:"),
            ):
                raise HTTPException(403, "This database query requires a staff account.")
    return reply


def answer_question(request: AskRequest, *, linked_student: str | None = None):
    t_start = time.perf_counter()
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    # 1. Autonomous Guardrail Scanner
    guard_res = GuardrailScanner.evaluate(question)
    if not guard_res.is_safe:
        return AskResponse(
            answer=f"⚠️ {guard_res.sanitized_message}",
            sources=[],
            confidence=0.0,
            route="refusal",
            is_database_backed=False,
            offload_plan=[],
            reasoning_trace=[f"Intercepted by Autonomous Security Guardrail ({guard_res.audit_code})"],
            execution_steps=["Security Gateway Prompt Evaluation"],
            suggested_followups=[],
            guardrail_status=guard_res.audit_code,
            agentic_trace={"blocked": True},
            active_agents=["Guardrail Security Agent"],
            principles_cited=["Hard Grounding & Cryptographic Traceability"],
        )

    session_key = (
        f"{request.user_id or 'anonymous'}:{request.session_id}" if request.session_id else None
    )
    mem_note = None
    if session_key:
        question, mem_note = consciousness.working_memory.resolve_query(session_key, question)
        if mem_note:
            consciousness.record_memory_resolution()

    router_input = RouterInput(
        raw_query=question,
        user_id=request.user_id,
        session_id=request.session_id,
    )
    decision = router.route(router_input)
    if mem_note:
        decision.reasoning_trace.insert(0, mem_note)
    primary_route = decision.primary_route

    root = institutional.bundle_path()
    if root and linked_student:
        linked = institutional.student_answer(root, linked_student, question)
        if linked:
            answer, sources, route = linked
            return _make_ask_response(
                **apply_grounding(answer, sources, 0.95), route=route,
                offload_plan=[], reasoning_trace=["Used the signed-in student's linked SQLite records."],
                execution_steps=["Retrieve linked records and build citations"],
                user_id=linked_student, question=question, session_key=session_key,
                telemetry={"total_ms": round((time.perf_counter() - t_start) * 1000, 2)},
            )
        if institutional.STUDENT_ID.search(question) or re.search(r"\b(?:my|mine)\b", question, re.I):
            return _make_ask_response(
                answer=REFUSAL, sources=[], confidence=0.0, route="refusal", offload_plan=[],
                reasoning_trace=["No matching evidence was found in the signed-in student's records."],
                execution_steps=[], user_id=linked_student, question=question, session_key=session_key,
                is_database_backed=False,
            )

    role_id = institutional.ROLE_ID.search(question)
    if root and role_id and not re.search(r"\b(?:i|my|mine)\b", question, re.I):
        source = institutional.public_role(root, role_id[0].upper())
        role_question = institutional.ROLE_ID.sub("", question).strip(" ?.")
        general = re.fullmatch(
            r"(?:tell me about|show me|describe|what is|role details(?: for)?|role)?",
            role_question, re.I,
        )
        if source and (general or matching_evidence(role_question, {"source": "", "snippet": source.snippet})):
            return _make_ask_response(
                answer=source.snippet, sources=[source], confidence=0.98, route="database_sql",
                offload_plan=[], reasoning_trace=["Found the exact role ID in placement.db."],
                execution_steps=["Read the cited role document"], question=question, session_key=session_key,
                telemetry={"total_ms": round((time.perf_counter() - t_start) * 1000, 2)},
            )

    context_items: List[ContextItem] = []

    # PATH 0: Chitchat / Greeting
    # ══════════════════════════════════════════════════════════════════════════
    if primary_route == RouteType.CHITCHAT:
        answer = CHITCHAT_REPLIES[0]

        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return _make_ask_response(
            answer=answer,
            sources=[],
            confidence=1.0,
            route=primary_route.value,
            is_database_backed=False,
            offload_plan=[],
            reasoning_trace=decision.reasoning_trace + ["Detected conversational chitchat. Responding directly."],
            execution_steps=decision.execution_steps,
            telemetry={"total_ms": total_ms},
            user_id=request.user_id,
            question=question,
            session_key=session_key,
        )

    # ══════════════════════════════════════════════════════════════════════════
    # PATH 1: Personal SQL & Placement Skill Matching
    # ══════════════════════════════════════════════════════════════════════════
    elif primary_route == RouteType.SQL:
        q_lower = question.lower()
        is_opening_candidate_query = any(k in q_lower for k in [
            "suggest student", "suggest students", "recommend student", "recommend students",
            "candidates for", "students for", "who matches", "who is suitable", "best match for",
            "selection for company", "skill and role get match", "all company openings", "list openings",
            "what companies are hiring", "campus drives", "active openings", "student suggestion",
            "student suggestions"
        ]) or (
            any(comp in q_lower for comp in ["google", "microsoft", "amazon", "zoho", "bosch", "l&t", "tcs", "razorpay"])
            and any(w in q_lower for w in ["student", "students", "candidate", "candidates", "recommend", "suggest", "select", "hire", "opening", "role"])
        )

        # Distinguish explicit personal queries ("my attendance", "my gpa") from general database questions
        is_explicitly_personal = any(p in q_lower for p in [
            "my attendance", "my gpa", "my cgpa", "my marks", "my fees", "my dues", "my name",
            "who am i", "my details", "am i eligible", "my timetable", "my classes", "my mentor",
            "my hostel", "my room", "my section", "for me", "what about me", "tell me my"
        ])

        # Check if query is a directory/analytical database query (even when user_id is logged in)
        has_personal_pronoun_in_q = bool(re.search(r"\b(my|mine|i|me|myself)\b", q_lower))
        if not is_opening_candidate_query and not is_explicitly_personal and not has_personal_pronoun_in_q:
            db_intel = neuro_symbolic.process(question, user_id=None, database_only=True)
            if db_intel.get("handled") and db_intel.get("route") == "database_sql":
                return _answer_database_rows(db_intel, decision, request, question, t_start, session_key)

        if not request.user_id and not is_opening_candidate_query:
            target_id, _, _, _ = resolve_entity_from_query(question, "")
            if not target_id:
                if is_explicitly_personal:
                    total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                    return _make_ask_response(
                        answer="Please select or provide your Student ID (e.g., U101, S101) or Staff ID (e.g., T101, T102) in the top bar to access your personal academic records or faculty records.",
                        sources=[],
                        confidence=0.0,
                        route=primary_route.value,
                        offload_plan=[t.model_dump() for t in decision.offload_plan],
                        reasoning_trace=decision.reasoning_trace + [
                            "Personal query identified; requester must select a record."
                        ],
                        execution_steps=decision.execution_steps,
                        telemetry={"total_ms": total_ms},
                        user_id=request.user_id,
                        question=question,
                    )

        answer, source_dict, confidence = answer_personal_query(question, request.user_id or "")

        if not answer or confidence <= 0.0:
            return _answer_documents(question, request, decision, t_start, session_key)

        if source_dict:
            rec_id = source_dict.get("record_id", "")
            if rec_id.startswith("placement:"):
                target = "db_placement_openings_sql"
            elif rec_id.startswith("staff:"):
                target = "db_personal_staff_sql"
            else:
                target = "db_personal_students_sql"

            context_items.append(_make_context_item(
                source_id=rec_id or f"user:{request.user_id}",
                target=target,
                snippet=source_dict.get("snippet", answer or ""),
                score=confidence,
                priority=DataPriority.CRITICAL,
            ))

        if source_dict:
            for related in source_dict.get("related", []):
                context_items.append(_make_context_item(
                    source_id=related["record_id"], target="db_placement_openings_sql",
                    snippet=related["snippet"], score=confidence,
                ))

        sorted_batch = StructuredContextSorter.create_sorted_batch(
            query=question, route=primary_route, items=context_items,
        )
        sources = _build_sources(sorted_batch.items)
        grounded = apply_grounding(answer, sources, confidence)

        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return _make_ask_response(
            answer=grounded["answer"],
            sources=grounded["sources"],
            confidence=grounded["confidence"],
            route=primary_route.value,
            offload_plan=[t.model_dump() for t in decision.offload_plan],
            reasoning_trace=decision.reasoning_trace,
            execution_steps=decision.execution_steps,
            telemetry={"total_ms": total_ms},
            user_id=request.user_id,
            question=question,
            session_key=session_key,
        )

    # ══════════════════════════════════════════════════════════════════════════
    # PATH 2: Hybrid (SQL + Vector)
    # ══════════════════════════════════════════════════════════════════════════
    elif primary_route == RouteType.HYBRID:
        target_entity, _, _, _ = resolve_entity_from_query(question, request.user_id or "")
        effective_user_id = target_entity or request.user_id
        sql_answer, sql_source, sql_conf = None, None, 0.0

        if effective_user_id:
            sql_answer, sql_source, sql_conf = answer_personal_query(question, effective_user_id)
            if sql_source:
                is_staff = sql_source.get("record_id", "").startswith("staff:")
                context_items.append(_make_context_item(
                    source_id=sql_source.get("record_id", f"user:{effective_user_id}"),
                    target="db_personal_staff_sql" if is_staff else "db_personal_students_sql",
                    snippet=sql_source.get("snippet", sql_answer or ""),
                    score=sql_conf,
                    priority=DataPriority.CRITICAL,
                ))
        else:
            decision.reasoning_trace.append(
                "Hybrid query needs both a personal record and the relevant public policy."
            )

        policy = _retrieve_evidence(question, hybrid=True)
        if policy:
            context_items.append(_make_context_item(
                source_id=policy["record_id"],
                target="db_campus_knowledge_vector",
                snippet=policy["snippet"],
                score=policy["score"],
            ))
        sources = _build_sources(context_items)
        answer = synthesize_hybrid_answer(
            question, sql_answer if sql_source else None,
            policy["snippet"] if policy else None, effective_user_id,
        )
        confidence = min(sql_conf, policy["score"]) if sql_source and policy else 0.0
        grounded = apply_grounding(answer, sources, confidence)

        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return _make_ask_response(
            answer=grounded["answer"],
            sources=grounded["sources"],
            confidence=grounded["confidence"],
            route=primary_route.value,
            offload_plan=[t.model_dump() for t in decision.offload_plan],
            reasoning_trace=decision.reasoning_trace,
            execution_steps=decision.execution_steps,
            telemetry={"total_ms": total_ms},
            user_id=request.user_id,
            question=question,
            session_key=session_key,
        )

    # ══════════════════════════════════════════════════════════════════════════
    # PATH 3: Vector RAG / FAQ / Cache (with Relational DB Intercept)
    # ══════════════════════════════════════════════════════════════════════════
    else:
        # 0. Intercept analytical / relational queries misclassified as RAG
        db_intel = neuro_symbolic.process(question, user_id=None, database_only=True)
        if db_intel.get("handled") and db_intel.get("route") == "database_sql":
            return _answer_database_rows(db_intel, decision, request, question, t_start, session_key)

        return _answer_documents(question, request, decision, t_start, session_key)


# ══════════════════════════════════════════════════════════════════════════════
# Autonomous Agent Framework Endpoints
# ══════════════════════════════════════════════════════════════════════════

@app.get("/api/v1/agent/principles")
def get_agent_principles():
    """Returns the 5 core innovation working principles governing the system."""
    return {
        "principles": INNOVATION_PRINCIPLES,
        "total_principles": len(INNOVATION_PRINCIPLES),
    }


@app.get("/api/v1/agent/framework")
def get_agent_framework():
    """Returns the registered autonomous agents, their roles, and assigned principles."""
    agents = agent_framework.get_registered_agents()
    return {
        "agents": agents,
        "total_agents": len(agents),
    }


@app.post("/api/v1/agent/ask")
def agent_ask(request: AskRequest, http_request: Request):
    """Use the same evidence checks for both public answering entry points."""
    return ask(request, http_request)


# ══════════════════════════════════════════════════════════════════════════════
# Student Interactive Quiz & Skill Assessment Endpoints
# ══════════════════════════════════════════════════════════════════════════

@app.get("/api/v1/quiz/topics")
def get_quiz_topics_endpoint():
    """Returns all available technical evaluation tracks."""
    topics = get_available_quiz_topics()
    return {"topics": topics, "total": len(topics)}


@app.get("/api/v1/quiz/start")
def get_quiz_start_endpoint(topic: str = "dbms"):
    """Fetches randomized multiple-choice questions for the requested track."""
    quiz_data = get_quiz_questions(topic)
    if not quiz_data:
        raise HTTPException(status_code=404, detail=f"Topic '{topic}' not found.")
    return quiz_data


@app.post("/api/v1/quiz/submit")
def submit_quiz_endpoint(request: QuizSubmissionRequest, http_request: Request):
    """Evaluates student quiz answers, logs verified score and awards badges."""
    account = get_account(http_request)
    if account and account.role == "student" and not account.owns_student(request.student_id):
        raise HTTPException(403, "You can only submit your own quiz.")
    return evaluate_quiz_submission(
        student_id=request.student_id,
        topic_key=request.topic_key,
        answers=request.answers,
    )


@app.get("/api/v1/quiz/history")
def get_quiz_history_endpoint(student_id: str = "U101"):
    """Returns verified historical test attempts and earned talent badges."""
    return get_student_quiz_history(student_id)


# ══════════════════════════════════════════════════════════════════════════════
# User Feedback & Telemetry Endpoints
# ══════════════════════════════════════════════════════════════════════════

_feedback_store: List[Dict[str, Any]] = []

@app.post("/api/v1/feedback")
def submit_feedback(request: FeedbackRequest):
    entry = {
        "message_id": request.message_id,
        "user_id": request.user_id,
        "rating": request.rating,
        "query": request.query,
        "comments": request.comments,
        "timestamp": time.time(),
    }
    _feedback_store.append(entry)
    return {"status": "ok", "message": "Feedback recorded."}


@app.get("/api/v1/feedback/stats")
def get_feedback_stats():
    total = len(_feedback_store)
    thumbs_up = sum(1 for f in _feedback_store if f.get("rating") == "thumbs_up")
    thumbs_down = sum(1 for f in _feedback_store if f.get("rating") == "thumbs_down")
    return {
        "total_ratings": total,
        "thumbs_up": thumbs_up,
        "thumbs_down": thumbs_down,
    }



# ══════════════════════════════════════════════════════════════════════════════
# PDF-as-Database Knowledge Base Endpoints (Dual Mode: Vector RAG + Relational SQL)
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/api/v1/pdf/upload")
async def upload_pdf_document(file: UploadFile = File(...)):
    """
    Ingests an institutional PDF document:
    1. Chunks and indexes text into live FAISS & BM25 vector knowledge database.
    2. Converts PDF tables and records into structured relational SQLite database table with AUTO DUPLICATE REMOVAL.
    3. Synchronizes schema knowledge graph for instant natural language SQL querying.
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files (.pdf) are supported.")

    try:
        content = await file.read()
        if len(content) == 0:
            raise HTTPException(status_code=400, detail="Uploaded PDF file is empty.")
        if len(content) > 35 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="PDF exceeds 35MB maximum file size limit.")

        # 1. Vector Knowledge Indexing
        doc_record = pdf_engine.ingest_pdf(
            file_bytes=content,
            filename=file.filename,
            retriever=retriever,
        )

        # 2. Relational Database Conversion with Auto Duplicate Removal
        db_conversion = pdf_database_addon.convert_pdf_to_database(
            file_bytes=content,
            filename=file.filename,
            auto_deduplicate=True,
        )

        # 3. Synchronize Schema Knowledge Graph
        try:
            neuro_symbolic.schema_graph.refresh()
        except Exception as e:
            print(f"[Neuro-Symbolic] Schema refresh error after PDF upload: {e}")

        cache.clear()

        dedup_info = db_conversion.get("deduplication", {})
        dupes_removed = dedup_info.get("total_duplicates_removed", 0)
        clean_rows = db_conversion.get("rows_inserted", 0)
        table_name = db_conversion.get("table_name")

        message = (
            f"Successfully ingested '{file.filename}'. "
            f"Indexed {doc_record['total_chunks']} text chunks across {doc_record['total_pages']} pages into Vector DB. "
        )
        if table_name and clean_rows > 0:
            message += (
                f"Converted into SQL Table '{table_name}' with {clean_rows} unique records "
                f"({dupes_removed} duplicates automatically removed)."
            )

        return {
            "status": "success",
            "message": message,
            "document": doc_record,
            "database_conversion": db_conversion,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to ingest PDF: {str(e)}")


@app.post("/api/v1/pdf/convert-to-database")
async def convert_pdf_to_database_endpoint(
    file: UploadFile = File(...),
    custom_table_name: Optional[str] = None,
    auto_deduplicate: bool = True,
):
    """
    Dedicated Addon Endpoint: Converts any uploaded PDF into a queryable relational SQL database
    table with automatic multi-stage duplicate removal (hash + fuzzy normalization).
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files (.pdf) are supported.")

    try:
        content = await file.read()
        if len(content) == 0:
            raise HTTPException(status_code=400, detail="Uploaded PDF file is empty.")

        res = pdf_database_addon.convert_pdf_to_database(
            file_bytes=content,
            filename=file.filename,
            custom_table_name=custom_table_name,
            auto_deduplicate=auto_deduplicate,
        )

        # Synchronize schema graph
        try:
            neuro_symbolic.schema_graph.refresh()
        except Exception:
            pass

        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database conversion error: {str(e)}")


@app.get("/api/v1/database/tables")
def list_database_tables():
    """
    Returns all active database tables (both institutional and PDF-derived),
    their column schemas, and row counts.
    """
    try:
        tables = pdf_database_addon.list_all_tables_with_stats()
        return {
            "tables": tables,
            "total_tables": len(tables),
            "pdf_tables_count": sum(1 for t in tables if t.get("is_pdf_table")),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/database/tables/{table_name}/preview")
def preview_database_table(table_name: str, limit: int = 15):
    """
    Returns column metadata and top rows of any relational or PDF database table
    for visual inspection and data preview.
    """
    try:
        preview = pdf_database_addon.get_table_preview(table_name, limit=limit)
        if preview.get("status") == "error":
            raise HTTPException(status_code=404, detail=preview.get("message"))
        return preview
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/database/deduplicate")
def deduplicate_table_endpoint(table_name: str):
    """
    Scans an existing database table and automatically eliminates all duplicate rows.
    """
    try:
        res = pdf_database_addon.deduplicate_existing_table(table_name)
        cache.invalidate_by_keyword(table_name)
        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/pdf/documents")
def list_pdf_documents():
    """Returns all currently indexed PDF databases."""
    docs = pdf_engine.list_documents()
    return {
        "documents": docs,
        "total": len(docs),
    }


@app.delete("/api/v1/pdf/documents/{pdf_id}")
def delete_pdf_document(pdf_id: str):
    """Deletes an indexed PDF database and clears its vectors from live memory."""
    success = pdf_engine.delete_document(pdf_id, retriever=retriever)
    if not success:
        raise HTTPException(status_code=404, detail=f"PDF document with ID '{pdf_id}' not found.")
    cache.clear()
    return {"status": "success", "message": f"PDF document {pdf_id} deleted and unindexed from memory."}


# ══════════════════════════════════════════════════════════════════════════════
# Analytics & Placement Readiness Endpoints
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/v1/analytics/attendance-recovery")
def attendance_recovery_endpoint(student_id: str = "U101", target: float = 75.0):
    """Returns per-subject attendance recovery diagnostics for a student."""
    from app.sql_engine import calculate_attendance_recovery
    diagnostics = calculate_attendance_recovery(student_id, target)
    return {"student_id": student_id, "target_pct": target, "recovery_diagnostics": diagnostics}


@app.get("/api/v1/analytics/gpa-projection")
def gpa_projection_endpoint(student_id: str = "U101", target_cgpa: float = 8.5):
    """Returns GPA projection and feasibility analysis for a student."""
    from app.sql_engine import calculate_gpa_projection
    result = calculate_gpa_projection(student_id, target_cgpa)
    if not result:
        raise HTTPException(status_code=404, detail=f"Student '{student_id}' not found.")
    return result


@app.get("/api/v1/placement/readiness-index")
def placement_readiness_index_endpoint(student_id: str = "U101", target: str = "Google"):
    """Returns interview readiness index for a student vs a target company."""
    from app.placement_engine import calculate_interview_readiness_index
    result = calculate_interview_readiness_index(student_id, target)
    if not result:
        raise HTTPException(status_code=404, detail=f"Student '{student_id}' or company '{target}' not found.")
    return result
