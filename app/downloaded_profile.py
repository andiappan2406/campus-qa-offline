"""First-layer lookups for the downloaded card-format profile.db.

The card is a snapshot and a lookup hint. Facts are returned only when the
matching records in the installed handover confirm them.
"""

from pathlib import Path
import os
import re
import sqlite3

from app import institutional
from app.models import Source
from app.question_language import definition_term
from app.profile_cards import open_profile

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "Profile Database - Drive" / "profile.db"
CARD_FIELDS = {
    "cgpa": "CGPA",
    "tenth_pct": "10th-grade percentage",
    "twelfth_pct": "12th-grade percentage",
    "credits_earned": "Credits earned",
    "current_sem_attendance_pct": "Current-semester attendance",
}


def _path(root: Path) -> Path | None:
    packaged = root / "Profile Database/profile.db"
    if packaged.is_file():
        return packaged
    if root.parent.name == institutional.REVISIONS:
        return None
    path = Path(os.getenv("PS7_DOWNLOADED_PROFILE_DB", DEFAULT_PATH))
    return path if path.is_file() else None


def _metric(question: str) -> tuple[str, int | None] | None:
    text = question.casefold().strip(" ?.!")
    semester = re.fullmatch(r"what is my sgpa in sem(?:ester)? (\d+)", text)
    if semester:
        return "sgpa", int(semester[1])
    for name, pattern in (
        ("cgpa", r"what is my (?:cgpa|cumulative gpa)|cgpa"),
        ("tenth_pct", r"what is my (?:10th|tenth) percentage|tenth_pct"),
        ("twelfth_pct", r"what is my (?:12th|twelfth) percentage|twelfth_pct"),
        ("credits_earned", r"how many credits have i earned|credits_earned"),
        ("current_sem_attendance_pct", r"what is my (?:overall )?attendance percentage"),
    ):
        if re.fullmatch(pattern, text):
            return name, None
    return None


def _personal_answer(root: Path, student_id: str, question: str):
    path = _path(root)
    if path is None:
        return None
    metric = _metric(question)
    role = institutional.ROLE_ID.search(question)
    role_check = role and re.search(r"\b(?:eligible|qualify|match|skills?|apply)\b", question, re.I)
    if metric is None and not role_check:
        return None

    with open_profile(path) as db:
        if role_check:
            cached_role = db.execute("""
                SELECT r.role_id, r.company_name, r.title FROM student_role_match m
                JOIN role_card r USING (role_id) WHERE m.student_id = ? AND m.role_id = ?
            """, (student_id, role[0].upper())).fetchone()
            if cached_role is None:
                return None
        else:
            field, semester = metric
            section = "sgpa" if semester is not None else "academic"
            row = db.execute("SELECT json_extract(sections_json, ?) FROM student_profile WHERE student_id = ?",
                             (f"$.{section}", student_id)).fetchone()
            if not row or not row[0]:
                return None
            card_key = "overall_attendance_this_semester" if field == "current_sem_attendance_pct" else field
            pattern = rf"\bsemester {semester}: sgpa=([\d.]+)" if semester is not None else rf"\b{card_key}=([\d.]+)"
            value = re.search(pattern, row[0])
            if value is None:
                return None

    if role_check:
        with institutional.connect(root, "placement") as db:
            actual = db.execute("""
                SELECT company_name, role_title FROM v_role_overview WHERE role_id = ?
            """, (cached_role["role_id"],)).fetchone()
        if not actual or tuple(actual) != (cached_role["company_name"], cached_role["title"]):
            return None
        result = institutional.student_answer(root, student_id, question)
        if result and result[2] == "hybrid" and verify_policy(root, "policy:placement_policy:sec4"):
            return result
        return None

    with institutional.connect(root, "student") as db:
        if semester is not None:
            actual = db.execute("SELECT sgpa FROM semester_summary WHERE student_id = ? AND semester = ?",
                                (student_id, semester)).fetchone()
        else:
            actual = db.execute(f"SELECT {field} FROM students WHERE student_id = ?", (student_id,)).fetchone()
    if not actual or actual[0] is None or float(value[1]) != actual[0]:
        return None
    if semester is not None:
        answer, citation = f"Semester {semester} SGPA: {actual[0]:.2f}.", f"sgpa:semester{semester}"
    elif field == "current_sem_attendance_pct":
        answer, citation = f"Your current-semester attendance is **{actual[0]:.2f}%**.", "attendance"
    else:
        suffix = "%" if field.endswith("_pct") else ""
        answer, citation = f"{CARD_FIELDS[field]}: {actual[0]:g}{suffix}.", field
    return answer, [Source(record_id=f"student:{student_id}:{citation}", snippet=answer)], "personal_sql"


def personal_answer(root: Path, student_id: str, question: str):
    try:
        return _personal_answer(root, student_id, question)
    except sqlite3.Error:
        # A missing or incompatible optional snapshot must not block the sources.
        return None


def verify_policy(root: Path, record_id: str) -> bool:
    """Check whether the selected policy passage belongs to the Drive snapshot."""
    path = _path(root)
    if path is None or not record_id.startswith("policy:"):
        return False
    try:
        with open_profile(path) as db:
            cached = db.execute("SELECT text FROM policy_chunks WHERE record_id = ?", (record_id,)).fetchone()
    except sqlite3.Error:
        return False
    if cached is None:
        return False
    with institutional.connect(root, "knowledge") as db:
        actual = db.execute("SELECT text FROM parents WHERE parent_id = ?", (record_id,)).fetchone()
    return actual is not None and actual["text"] == cached["text"]


def card_answer(root: Path, question: str, student_id: str | None):
    """Read public definitions or a signed-in student's match from this revision."""
    path = root / "Profile Database/profile.db"
    if not path.is_file():
        return None
    text = " ".join(question.casefold().strip(" ?. !").split())
    term = definition_term(question)
    match = re.fullmatch(r"(?:(?:show|what is) )?my (?:skill )?match(?: score)? (?:for|with) (rol\d{4})", text)
    if match and student_id:
        role = match[1].upper()
        with open_profile(path) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(student_role_match)")}
            if "score" not in columns:
                return None
            row = db.execute("""
                SELECT score, req_met, req_total, pref_met, pref_total, gaps
                FROM student_role_match WHERE student_id = ? AND role_id = ?
            """, (student_id, role)).fetchone()
        if row:
            answer = (f"Your skill match for {role} is {row['score']}/100. "
                      f"You meet {row['req_met']} of {row['req_total']} required skills "
                      f"and {row['pref_met']} of {row['pref_total']} preferred skills.")
            if row["gaps"]:
                answer += f" Required skill gaps: {row['gaps']}."
            return answer, Source(record_id=f"student:{student_id}:match:{role}", snippet=answer)
    if not term:
        return None
    aliases = {
        "current arrear": "current_arrears", "current backlog": "current_arrears",
        "history of arrears": "history_arrears", "arrear history": "history_arrears",
        "education gap": "education_gap_years", "company tier": "category (tier)",
        "required and preferred skills": "Required / Preferred", "grades": "grade / result",
        "placement eligibility": "eligible", "credit": "credits_earned", "credits": "credits_earned",
        "offer rules": "offer rule", "skill levels": "skill level",
    }
    field = aliases.get(term, term)
    with open_profile(path) as db:
        row = db.execute("""
            SELECT field, meaning FROM field_dictionary
            WHERE lower(replace(field, '_', ' ')) = ? COLLATE NOCASE
        """, (field.replace("_", " "),)).fetchone()
    if row:
        label = term.upper() if term in {"cgpa", "sgpa", "ctc"} else term.capitalize()
        return f"{label} — {row['meaning']}", Source(
            record_id=f"profile:field_dictionary:{row['field']}", snippet=row["meaning"],
        )
