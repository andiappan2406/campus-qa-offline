"""Evidence checks and deterministic comparisons for institutional answers."""

import math
import re

from app.retrieval import BM25Retriever, INSTITUTIONAL_TYPO_MAP

CONFIDENCE_THRESHOLD = 0.28
REFUSAL = "I don't have enough grounded information to answer this question from the institutional records."

# These forms express the same institutional concepts in questions and records.
_ALIASES = (
    (r"\b(hours?|timings?|opening times?|opens?|closes?|closed)\b", "hours"),
    (r"\b(finals|exam(?:ination)?s?)\b", "exam"),
    (r"\b(cgpa|sgpa|grade point average)\b", "gpa"),
    (r"\b(wi[ -]?fi|internet)\b", "internet"),
    (r"\b(hostel mess|mess|dining hall)\b", "dining"),
    (r"\b(backlogs?|arrears?)\b", "backlog"),
    (r"\b(?:low attendance|attendance shortage|shortage of attendance)\b", "attendance"),
    (r"\b(attend|attending|attendance)\b", "attendance"),
)
_GENERIC_TERMS = frozenset(BM25Retriever.tokenize(
    "amypo official college campus institutional institute information details please tell explain "
    "provide give know help find show say specific policy rule regulation guideline current "
    "semester requirement require required according applies about student"
))


_DURATION_QUESTION = re.compile(r"\bhow long\b", re.I)
_VALIDITY_TERM = re.compile(r"\b(?:valid|validity|expir(?:es?|ation|y)|lasts?)\b", re.I)
_APPROVAL_QUESTION = re.compile(
    r"\bwho\s+(?:(?:must|should|can|may|will)\s+)?(?:approves?|authori[sz]es?)\b", re.I,
)
_DURATION_VALUE = re.compile(
    r"\b(?:\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"twenty|thirty|sixty|half|a|an)\s+(?:working\s+|calendar\s+)?"
    r"(?:minute|hour|day|night|week|month|year)s?\b", re.I,
)
_LIMIT_QUESTION = re.compile(r"\bhow many\b.+\b(?:allowed|permitted)\b", re.I)
_LIMIT_VALUE = re.compile(
    r"\b(?:at most|up to|maximum(?: of)?|limited to)\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b",
    re.I,
)
_APPROVAL_AUTHORITY = re.compile(
    r"\b(?:approval|authorization)\s+from\s+(?:the\s+)?[a-z]"
    r"|\b(?:approved|authori[sz]ed)\s+by\s+(?:the\s+)?[a-z]"
    r"|\b(?:must|can|may)\s+(?:approve|authori[sz]e)\b", re.I,
)


def _terms(text: str) -> set[str]:
    text = re.sub(
        r"\b[\w'-]+\b",
        lambda match: INSTITUTIONAL_TYPO_MAP.get(match[0].lower(), match[0].lower()),
        text,
    )
    for pattern, canonical in _ALIASES:
        text = re.sub(pattern, canonical, text)
    return (set(BM25Retriever.tokenize(text)) - _GENERIC_TERMS) | set(re.findall(r"\b\d+\b", text))


def matching_evidence(question: str, evidence: dict, *, hybrid: bool = False) -> bool:
    """Require the passage to cover the requested subject and its qualifiers."""
    snippet = evidence["snippet"]
    if _DURATION_QUESTION.search(question):
        if _VALIDITY_TERM.search(question):
            clauses = re.split(r"(?<=[.!?;])\s+", snippet)
            if not any(_VALIDITY_TERM.search(clause) and _DURATION_VALUE.search(clause) for clause in clauses):
                return False
            question = _VALIDITY_TERM.sub("", question)
        elif not _DURATION_VALUE.search(snippet):
            return False
        question = _DURATION_QUESTION.sub("", question)
    elif _LIMIT_QUESTION.search(question):
        if not _LIMIT_VALUE.search(snippet):
            return False
        question = re.sub(r"\b(?:how many|allowed|permitted)\b", "", question, flags=re.I)
    elif _APPROVAL_QUESTION.search(question):
        if not _APPROVAL_AUTHORITY.search(snippet):
            return False
        question = _APPROVAL_QUESTION.sub("", question)

    required = _terms(question)
    available = _terms(f"{evidence['source']} {snippet}")
    if hybrid and "attendance" in required:
        comparison = {"high", "enough", "eligible", "eligibility", "appear", "sit", "write",
                      "minimum", "reach", "need", "miss", "safe", "class", "keep"}
        required -= comparison
        # Personal arithmetic uses the record for the user's target and the policy
        # for the actual institutional cutoff.
        required -= {term for term in required if term.isdecimal()}
    return bool(required) and required <= available


def synthesize_hybrid_answer(
    question: str,
    sql_answer: str | None,
    policy_snippet: str | None,
    user_id: str | None = None,
) -> str | None:
    """Compare values only when the relevant record and policy are both present."""
    if not sql_answer or not policy_snippet:
        return None

    if "attendance" in _terms(question):
        minimum = re.search(r"\bminimum(?:\s+of)?\s+(\d+(?:\.\d+)?)\s*%", policy_snippet, re.I)
        if minimum and user_id:
            threshold = float(minimum[1])
            from app.sql_engine import get_student_subject_attendance

            courses = get_student_subject_attendance(user_id)
            if courses and 0 < threshold <= 100:
                statuses = []
                for course in courses:
                    if not 0 <= course["attended"] <= course["total"] or not course["total"]:
                        continue
                    ratio = threshold / 100
                    attended, total = course["attended"], course["total"]
                    status = "meets" if attended >= total * ratio else "below"
                    detail = f"{course['course_code']}: {attended}/{total} sessions, {status} the {threshold:g}% minimum."
                    if re.search(r"\b(miss|skip|bunk)\b", question, re.I):
                        remaining = max(0, math.floor(attended / ratio - total + 1e-9))
                        detail += f" Recorded buffer: {remaining} consecutive absences."
                    elif ratio < 1 and re.search(r"\b(reach|recover|need to attend)\b", question, re.I):
                        needed = max(0, math.ceil((ratio * total - attended) / (1 - ratio) - 1e-9))
                        detail += f" Sessions to attend consecutively for the policy minimum: {needed}."
                    statuses.append(detail)
                if statuses:
                    return (
                        f"{sql_answer}\n\n**Recorded course attendance against the policy**\n"
                        + "\n".join(f"- {status}" for status in statuses)
                        + f"\n\n**Attendance policy**\n{policy_snippet}"
                    )

    return f"**Academic record**\n{sql_answer}\n\n**Institutional policy**\n{policy_snippet}"


def apply_grounding(answer, sources, confidence):
    if not answer or not sources or not math.isfinite(confidence) or confidence < CONFIDENCE_THRESHOLD:
        return {"answer": REFUSAL, "sources": [], "confidence": 0.0}
    return {"answer": answer, "sources": sources, "confidence": round(min(confidence, 1.0), 2)}
