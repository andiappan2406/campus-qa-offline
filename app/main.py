"""Answer institutional questions using only the final three-database handover."""

import base64
from collections import Counter, OrderedDict
import hmac
import os
from pathlib import Path
import re
import sqlite3
from threading import Lock
import time

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import institutional
from app.auth import COOKIE_NAME, get_account, require_browser_session, router as auth_router
from app.cache import SemanticCache
from app.data_query import answer_data_query
from app.placement_catalogue import placement_answer
from app.downloaded_profile import card_answer, personal_answer as downloaded_answer, verify_policy as downloaded_policy
from app.grounding import REFUSAL, apply_grounding, matching_evidence
from app.guardrails import GuardrailScanner
from app.llm_engine import CHITCHAT_REPLIES, classify_student_intent, model_configured, select_evidence
from app.question_language import canonical_question, conversational_question, definition_term, normalize_semesters, term_candidates, TERM_INTENTS
from app.models import AskRequest, AskResponse, FeedbackRequest, Source

app = FastAPI(title="AMYPO Institutional Q&A")
app.include_router(auth_router)
app.middleware("http")(require_browser_session)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "backend", "testserver"])

cache = SemanticCache(model=None)
feedback_counts: Counter[str] = Counter()
feedback_lock = Lock()
chat_context: OrderedDict[tuple[Path, str, str], str] = OrderedDict()
context_lock = Lock()
PERCENTAGE = re.compile(r"(?:what(?: is|'s)\s+(?:the |my )?)?percentage[?.!\s]*", re.I)
PLACEMENT_ELIGIBILITY = re.compile(r"\b(?:eligible|eligibility|qualify)\b", re.I)

PERSONAL = re.compile(r"\b(?:i|my|mine|myself)\b", re.I)
GREETING = re.compile(r"(?:hi|hey|hello|good (?:morning|afternoon|evening)|thanks|thank you)[!. ]*", re.I)

STUDENT_LOOKUPS = {
    "attendance": "What is my overall attendance percentage?",
    "courses": "What are my current courses?",
    "cgpa": "What is my CGPA?",
    "credits": "How many credits have I earned?",
    "arrears": "What are my current arrears?",
    "skills": "What are my skills?",
    "offers": "What are my placement offers?",
    "semester": "What is my current semester?",
    "branch": "What is my branch?",
}


def question_parts(question: str) -> list[str]:
    """Split independent clauses while preserving compound fields and conditions."""
    parts = re.split(
        r"(?<=\?)\s+|\s+(?:and|also)\s+(?=(?:what|which|when|where|who|how|can|am|show|tell)\b)",
        question, flags=re.I,
    )
    if len(parts) == 1:
        pair = re.fullmatch(
            r"(what (?:is|are) my (?:cgpa|cumulative gpa))\s+and\s+((?:my )?sgpa\b.+)",
            question, re.I,
        )
        if pair:
            parts = [pair[1], "What is my " + re.sub(r"^my\s+", "", pair[2], flags=re.I)]
    return [part.strip() for part in parts if part.strip()]


@app.middleware("http")
async def require_operator(request: Request, call_next):
    password = os.getenv("PS7_OPERATOR_PASSWORD")
    if password and request.url.path != "/api/v1/health" and request.method != "OPTIONS":
        expected = b"Basic " + base64.b64encode(f"operator:{password}".encode())
        if not hmac.compare_digest(request.headers.get("Authorization", "").encode(), expected):
            return JSONResponse(
                {"detail": "Operator authentication required."}, status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="PS7 Local Operator"'},
            )
    return await call_next(request)


@app.exception_handler(sqlite3.Error)
async def database_unavailable(request: Request, error: sqlite3.Error):
    return JSONResponse({"detail": "The final database bundle could not be read."}, status_code=503)


def require_bundle() -> Path:
    root = institutional.bundle_path()
    if root is None:
        raise HTTPException(503, "The final bundle requires student.db, placement.db, and knowledge.db.")
    return root


@app.get("/api/v1/health")
@app.get("/api/v1/database/status")
def health(root: Path = Depends(require_bundle)):
    counts = {}
    for name, table in (("student", "students"), ("placement", "job_roles"), ("knowledge", "documents")):
        with institutional.connect(root, name) as db:
            counts[name] = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    return {
        "status": "ok",
        "institutional_databases": list(institutional.DATABASES),
        "record_counts": counts,
        "retriever": "hybrid_index" if getattr(institutional, "index_available", lambda r: (r / "policy_index.faiss").is_file())(root) else "sqlite_fts",
        "answer_model_configured": model_configured(),
        "database_engine": "SQLite",
        "database_dialect": "sqlite",
        "read_only": True,
    }


@app.get("/api/v1/placement/openings")
def list_placement_openings(root: Path = Depends(require_bundle)):
    openings = institutional.list_openings(root)
    return {"openings": openings, "total": len(openings)}


@app.get("/api/v1/placement/suggest-roles")
def suggest_roles(
    request: Request, student_id: str, top_n: int = Query(5, ge=1, le=25),
    root: Path = Depends(require_bundle),
):
    account = get_account(request)
    if account is None or not account.owns_student(student_id):
        raise HTTPException(403, "You can only view your own placement recommendations.")
    result = institutional.recommend_roles(root, account.record_id, top_n)
    if result is None:
        raise HTTPException(404, "Student roll number is absent from the final bundle.")
    return result


@app.post("/api/v1/ask", response_model=AskResponse)
@app.post("/api/v1/agent/ask", response_model=AskResponse)
def ask(payload: AskRequest, request: Request, root: Path = Depends(require_bundle)):
    started = time.perf_counter()
    question = payload.question.strip()
    if not question:
        raise HTTPException(400, "Question cannot be empty.")

    def respond(answer, sources, confidence, route, explanation):
        if not sources:
            route = "refusal"
        elif session and (institutional.ROLE_ID.search(question) or re.search(r"\bsemester \d+\b", question, re.I)
                          or any(":attendance" in source.record_id for source in sources)):
            with context_lock:
                chat_context[session] = question
                if len(chat_context) > 1024:
                    chat_context.popitem(last=False)
        return AskResponse(
            **apply_grounding(answer, sources, confidence), route=route,
            reasoning_trace=[explanation], is_database_backed=bool(sources),
            telemetry={"total_ms": round((time.perf_counter() - started) * 1000, 2)},
        )

    guard = GuardrailScanner.evaluate(question)
    if not guard.is_safe:
        return AskResponse(
            answer=guard.sanitized_message, sources=[], confidence=0.0, route="refusal",
            guardrail_status=guard.audit_code, is_database_backed=False,
        )

    account = get_account(request)
    roll_numbers = [match[0] for match in institutional.STUDENT_ID.finditer(question)]
    if account is None and institutional.STUDENT_ID.fullmatch(payload.user_id or ""):
        roll_numbers.append(payload.user_id)
    if any(account is None or not account.owns_student(roll) for roll in roll_numbers):
        raise HTTPException(403, "You can only view your own academic records.")

    parts = question_parts(question)
    if len(parts) == 1:
        # Split lists only when every item is independently identifiable.
        items = re.split(r"\s*(?:,|&|\band\b)\s*", question, flags=re.I)
        if len(items) > 1 and all(
            institutional.STUDENT_FIELD_ALIAS.fullmatch(canonical_question(item))
            or re.fullmatch(r"What is my SGPA in semester \d+\?", canonical_question(item))
            for item in items
        ):
            parts = items
    if len(parts) > 4:
        raise HTTPException(400, "Ask up to four questions at a time.")
    if len(parts) > 1:
        answers = [ask(payload.model_copy(update={"question": part, "session_id": None}), request, root)
                   for part in parts]
        sources = {source.record_id: source for item in answers for source in item.sources}
        return AskResponse(
            answer="\n\n".join(f"**{index}. {part.rstrip('?.')}**\n{item.answer}"
                                 for index, (part, item) in enumerate(zip(parts, answers, strict=True), 1)),
            sources=list(sources.values()),
            confidence=min(item.confidence for item in answers),
            route="hybrid" if sources else "refusal",
            is_database_backed=bool(sources),
            reasoning_trace=[step for item in answers for step in (item.reasoning_trace or [])],
            telemetry={"total_ms": round((time.perf_counter() - started) * 1000, 2)},
        )

    is_student = account is not None and account.role == "student"
    session = (root, request.cookies.get(COOKIE_NAME, ""), payload.session_id) if is_student and payload.session_id else None

    with context_lock:
        previous = chat_context.pop(session, None) if session else None
    if previous:
        followup = normalize_semesters(conversational_question(question)).strip(" ?.!")
        target = re.fullmatch(r"(?:(?:and|what about|how about|same for|now) )?(semester \d+|ROL\d{4})", followup, re.I)
        if target:
            pattern = institutional.ROLE_ID if institutional.ROLE_ID.fullmatch(target[1]) else re.compile(r"\bsemester \d+\b", re.I)
            if len(pattern.findall(previous)) == 1:
                question = pattern.sub(target[1], previous)

    question = conversational_question(question)
    rounds = institutional.selection_rounds(root, question)
    if rounds:
        answer, sources = rounds
        return respond(answer, sources, 0.98, "database_sql", "Read the selection rounds for each matching role.")
    schedule = institutional.schedule_answer(root, question)
    if schedule:
        return respond(schedule.snippet, [schedule], 0.98, "database_sql",
                       "Read the published hours for the requested schedule.")
    criteria = institutional.policy_requirements(root, question, use_llm=bool(payload.use_llm))
    if criteria:
        return respond(criteria.snippet, [criteria], 0.95, "vector_rag",
                       "Checked the requested conditions against the full policy section.")
    deadline = institutional.policy_deadline(root, question)
    if deadline:
        answer, source = deadline
        return respond(answer, [source], 0.98, "database_sql", "Verified the deadline in the matching policy section.")
    term = definition_term(question)
    source = institutional.policy_definition(root, term) if term else None
    if source:
        snippet = source.snippet
        answer = snippet.replace(
            "An arrear is a course in which the student has not yet passed.",
            "An arrear is a course you haven’t passed yet.",
        ).replace(
            "A current arrear is a course whose latest attempt is a fail. "
            "A history of arrears is the number of courses the student has failed at least once, including those cleared later.",
            "For example, if you fail a course and then pass it on your next attempt, "
            "it counts toward your arrear history but you have cleared that arrear.",
        )
        return respond(answer, [source], 0.98, "database_sql",
                       "Read the definition directly from the institutional policy.")

    student_id = account.record_id if account and account.role == "student" else None
    card = card_answer(root, question, student_id)
    if card:
        answer, source = card
        return respond(answer, [source], 0.98, "database_sql", "Read the active profile database.")

    question = normalize_semesters(canonical_question(question))

    if GREETING.fullmatch(question):
        return AskResponse(
            answer=CHITCHAT_REPLIES[0], sources=[], confidence=1.0, route="chitchat",
            is_database_backed=False,
        )

    def clarify(message):
        return AskResponse(answer=message, sources=[], confidence=0.0, route="clarification", is_database_backed=False)

    candidates = term_candidates(question) if is_student and payload.use_llm else {}
    if candidates:
        term = re.search(r"\bsemester (\d+)\b", question, re.I)[1]
        labels = {key: f"{desc} for semester {term}" for key, (desc, _) in TERM_INTENTS.items()}
        metric = classify_student_intent(question, labels)
        if metric not in candidates or len(candidates) != 1:
            return clarify("Which semester detail do you want — course results, SGPA, credits earned or backlogs?")
        lookup = {"results": "results", "sgpa": "sgpa", "credits": "credits earned", "backlogs": "pending arrears"}[metric]
        result = institutional.student_answer(root, account.record_id, f"my semester {term} {lookup}")
        if not result:
            return clarify(f"I couldn't verify {lookup} for semester {term}.")
        answer, sources, route = result
        return respond(answer, sources, 0.95, route,
                       f"Local model selected {lookup}. Verified the requested metric and semester {term} against the signed-in record.")

    if PERCENTAGE.fullmatch(question):
        if not previous or "attendance" not in previous.casefold():
            previous = None
        if previous is None:
            return clarify("Which percentage do you mean? For example, attendance overall or attendance for a particular course.")
        question = previous

    analytical = re.search(
        r"\b(?:average|mean|highest|lowest|maximum|minimum|top\s+\d+|above|below|at least|at most|more than|less than)\b",
        question, re.I,
    )
    personal_query = roll_numbers or PERSONAL.search(question) or institutional.STUDENT_FIELD_ALIAS.fullmatch(question)
    if is_student and re.search(r"\bsemester \d+\b", question, re.I) and not re.search(
        r"\b(?:policy|rules?|regulations?|placement|eligibility)\b", question, re.I
    ):
        personal_query = True
    if (
        personal_query and not roll_numbers
        and re.search(r"\b(?:policy|rules?|regulations?|guidelines?)\b", question, re.I)
        and not re.search(
            r"\bmy\s+(?:attendance|marks|grades?|cgpa|sgpa|record|profile|offers?|exam schedule)\b"
            r"|\b(?:eligible|qualify|enough)\b", question, re.I,
        )
    ):
        question = " ".join(re.sub(r"\b(?:my|mine|i|myself)\b", "", question, flags=re.I).split())
        personal_query = False
    if analytical and is_student and personal_query and not institutional.ROLE_ID.search(question):
        calculated = answer_data_query(root, question, student_id=account.record_id, use_llm=bool(payload.use_llm))
        if calculated:
            answer, sources, route = calculated
            return respond(answer, sources, 0.95, route, "Calculated from an authorized, read-only student query.")
        if payload.use_llm:
            return clarify("I could not verify that calculation. Which field, course, or semester should I use?")

    if personal_query:
        if is_student:
            wants_placement = "placement" in question.casefold() and PLACEMENT_ELIGIBILITY.search(question)
            general_placement = wants_placement and not institutional.ROLE_ID.search(question)
            first_layer = downloaded_answer(root, account.record_id, question) if not general_placement else None
            result = first_layer or (institutional.placement_eligibility(root, account.record_id) if general_placement
                                     else institutional.student_answer(root, account.record_id, question))
            if result is None and (missing := re.fullmatch(
                r"my semester (\d+) (?:results?|marks?|grades?)", question, re.I
            )):
                return clarify(f"No results are recorded for semester {missing[1]} under your login.")
            # Never drop a named course to answer with unrelated overall data.
            if result is None and re.search(
                r"\b(?:attendance(?: percentage)?|marks?|grades?|results?) (?:in|for) ", question, re.I
            ) and not analytical and not institutional.ROLE_ID.search(question):
                return clarify("I couldn't match that request to a course record. Please give the course code or full title.")
            if result is None and payload.use_llm and not institutional.ROLE_ID.search(question):
                result = answer_data_query(root, question, student_id=account.record_id)
            if result is None and re.search(r"\b(?:attendance|percentage)\b", question, re.I):
                return clarify("Which course or percentage do you mean? You can give a course name or code, or ask for your overall attendance.")
            has_specific_target = (
                institutional.ROLE_ID.search(question)
                or institutional.COURSE_ID.search(institutional.STUDENT_ID.sub("", question))
                or re.search(r"\b(?:previous|last|past|next|historical)\b|\bsemester\s+\d+", question, re.I)
            )
            if result is None and payload.use_llm and not has_specific_target:
                intent = classify_student_intent(question)
                if intent == "placement":
                    result = institutional.placement_eligibility(root, account.record_id)
                elif intent in STUDENT_LOOKUPS:
                    result = institutional.student_answer(root, account.record_id, STUDENT_LOOKUPS[intent])
            if result is not None:
                answer, sources, route = result
                trace = ("Read the downloaded profile.db first and verified against the final handover."
                         if first_layer else "Read the signed-in student's records and any cited policy or role.")
                return respond(answer, sources, 0.95, route, trace)
        policy_question = re.search(r"\b(?:policy|rules?|regulations?|guidelines?)\b", question, re.I)
        targeted_record = roll_numbers or re.search(
            r"\bmy\s+(?:marks|grades?|cgpa|sgpa|record|profile|offers?|attendance percentage)\b",
            question, re.I,
        )
        if not policy_question or targeted_record:
            return respond(REFUSAL, [], 0.0, "refusal", "No matching personal evidence was available.")
        question = re.sub(r"\b(?:my|mine|i|myself)\b", "", question, flags=re.I)

    placement = placement_answer(root, question, bool(payload.use_llm))
    if placement:
        answer, sources = placement
        return respond(answer, sources, 0.98, "database_sql", "Retrieved the requested fields from the active placement catalogue.")

    role = institutional.ROLE_ID.search(question)
    if role:
        source = institutional.public_role(root, role[0].upper())
        role_question = institutional.ROLE_ID.sub("", question).strip(" ?.")
        general = re.fullmatch(
            r"(?:tell me about|show me|describe|what is|role details(?: for)?|role)?",
            role_question, re.I,
        )
        if source and (general or matching_evidence(role_question, {"snippet": source.snippet, "source": ""})):
            return respond(source.snippet, [source], 0.98, "database_sql", "Read the cited role in placement.db.")

    public_data_request = re.search(
        r"\b(?:roles?|companies|drives?|placements?|policy documents|policies)\b", question, re.I,
    ) and re.search(r"\b(?:count|how many|list|show|which|top|compare|average|highest|lowest)\b", question, re.I)
    if public_data_request:
        queried = answer_data_query(root, question, use_llm=bool(payload.use_llm))
        if queried:
            answer, sources, route = queried
            return respond(answer, sources, 0.95, route, "Queried the public catalogue or policy metadata.")

    evidence = institutional.search_documents(root, question, use_llm=bool(payload.use_llm))
    if not evidence:
        return respond(REFUSAL, [], 0.0, "refusal", "No matching evidence was available in the final bundle.")

    snippet = evidence["snippet"]
    use_model = bool(payload.use_llm)
    cache_key = f"{root}:{evidence['record_id']}:{snippet}:{question}"
    cached = cache.lookup(cache_key, use_model, exact_only=True) if use_model else None
    if cached:
        return respond(
            cached["answer"], cached["sources"], cached["confidence"], "cache_hit",
            "Reused the answer for the same verified passage.",
        )
    if use_model and not evidence.get("full_section"):
        selected = select_evidence(question, snippet)
        if matching_evidence(question, {**evidence, "snippet": selected}):
            snippet = selected

    answer = f"According to {evidence['source']}: {snippet}"
    confidence = evidence["score"]
    sources = [Source(record_id=evidence["record_id"], snippet=snippet, relevance_score=confidence)]
    if use_model:
        cache.store(cache_key, answer, sources, confidence, use_model)
    trace = ("Verified the downloaded policy card against knowledge.db."
             if downloaded_policy(root, evidence["record_id"]) else "Retrieved and verified the cited passage in the final bundle.")
    return respond(answer, sources, confidence, "vector_rag", trace)


@app.post("/api/v1/feedback")
def submit_feedback(request: FeedbackRequest):
    if request.rating not in {"thumbs_up", "thumbs_down"}:
        raise HTTPException(400, "Unknown feedback rating.")
    with feedback_lock:
        feedback_counts[request.rating] += 1
    return {"status": "ok", "message": "Feedback recorded."}


@app.get("/api/v1/feedback/stats")
def get_feedback_stats():
    with feedback_lock:
        thumbs_up, thumbs_down = feedback_counts["thumbs_up"], feedback_counts["thumbs_down"]
    return {"total_ratings": thumbs_up + thumbs_down, "thumbs_up": thumbs_up, "thumbs_down": thumbs_down}
