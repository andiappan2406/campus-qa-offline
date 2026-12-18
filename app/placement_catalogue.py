"""Public, revision-specific placement facts used by the local model."""
import json
import re
from functools import lru_cache
from pathlib import Path

from app.institutional import ROLE_ID, connect
from app.llm_engine import classify_student_intent
from app.models import Source

CATALOGUE = "placement_context.json"


def build_catalogue(root: Path):
    with connect(root, "student") as db:
        names = dict(db.execute("SELECT branch_code, branch_name FROM branches"))
    with connect(root, "placement") as db:
        roles = {}
        for row in db.execute("""
            SELECT r.*, e.batch_year FROM v_role_overview r
            JOIN eligibility_criteria e USING (role_id) ORDER BY role_id
        """):
            roles[row["role_id"]] = dict(row, branches={}, skills=[])
        for role, code in db.execute("SELECT role_id, branch FROM criteria_branches ORDER BY branch"):
            roles[role]["branches"][code] = names.get(code, code)
        for role, skill, importance, level in db.execute("""
            SELECT role_id, skill_name, importance, min_level
            FROM role_skills JOIN skills USING (skill_id) ORDER BY importance DESC, skill_name
        """):
            roles[role]["skills"].append(f"{skill} ({importance}, level {level})")
    return roles


def write_catalogue(root: Path):
    # Called while the new revision is still in its private staging directory.
    (root / CATALOGUE).write_text(json.dumps(build_catalogue(root), indent=2), encoding="utf-8")


def compact(text):
    return re.sub("[^a-z0-9]", "", text.casefold())


@lru_cache(maxsize=4)
def read_catalogue(path: Path, modified: int):
    return json.loads(path.read_text(encoding="utf-8"))


def placement_answer(root: Path, question: str, use_llm: bool):
    text = question.casefold()
    if re.search(r"\b(?:i|my|mine|rounds?|interviews?|selection|hiring process|compare)\b", text):
        return None
    path = root / CATALOGUE
    roles = read_catalogue(path, path.stat().st_mtime_ns) if path.is_file() else build_catalogue(root)
    ids = ROLE_ID.findall(question.upper())
    if ids:
        if len(ids) != 1 or ids[0] not in roles:
            return None
        matches = [roles[ids[0]]]
    else:
        query = compact(text)
        words = " " + " ".join(re.findall(r"[a-z0-9]+", text)) + " "
        matches = [r for r in roles.values() if " " + " ".join(
            re.findall(r"[a-z0-9]+", r["company_name"].casefold())) + " " in words]
        if not matches:
            tokens = set(re.findall(r"[a-z0-9]+", text))
            matches = [r for r in roles.values() if r["company_name"].casefold().split()[0] in tokens
                       and len(r["company_name"].split()[0]) >= 3]
        if not matches:
            return None
        companies = {r["company_name"] for r in matches}
        longest = max(companies, key=len)
        if not all(compact(name) in compact(longest) for name in companies):
            return None
        matches = [r for r in matches if r["company_name"] == longest]
        named = [r for r in matches if compact(r["role_title"].split(" (")[0]) in query]
        if named:
            matches = named
    fields = {
        "branches": r"branches|branch|departments?|streams?|disciplines?",
        "pay": r"salary|ctc|package|pay|lpa",
        "skills": r"skills?|technologies",
        "location": r"locations?|cities|city|where",
        "openings": r"openings?|vacancies|positions",
        "deadline": r"deadline|last date|registration closes",
        "cgpa": r"cgpa|gpa",
        "attendance": r"attendance",
        "batch": r"batch|graduation year",
    }
    requested = [k for k, pattern in fields.items() if re.search(rf"\b(?:{pattern})\b", text)]
    if not requested and re.search(r"\b(?:eligibility|eligible|criteria|qualifications?)\b", text):
        requested = ["eligibility"]
    if not requested and not use_llm:
        return None
    answers, sources = [], []
    for role in matches:
        title = f"{role['company_name']} · {role['role_title']}"
        branches = ", ".join(f"{code} ({name})" for code, name in role["branches"].items())
        facts = {
            "branches": "Eligible branches: " + (branches or "No branches recorded"),
            "pay": f"CTC: {role['ctc_min_lpa']:g}–{role['ctc_max_lpa']:g} LPA",
            "skills": "Skills: " + (", ".join(role["skills"]) or "None recorded"),
            "location": f"Work location: {role['work_location']}",
            "openings": f"Openings: {role['openings']}",
            "deadline": f"Registration deadline: {role['registration_deadline']}",
            "cgpa": f"Minimum CGPA: {role['min_cgpa']:g}",
            "attendance": f"Minimum attendance: {role['min_attendance_pct']:g}%",
            "batch": f"Graduation batch: {role['batch_year']}",
        }
        facts["eligibility"] = "\n".join([facts[k] for k in ("branches", "batch", "cgpa", "attendance")] + [
            f"Minimum school scores: 10th {role['min_10th_pct']:g}%, 12th {role['min_12th_pct']:g}%",
            f"Maximum arrears: {role['max_current_arrears']} current, {role['max_history_arrears']} historical",
            f"Maximum education gap: {role['max_education_gap_years']} years", facts["skills"],
        ])
        if use_llm and len(matches) == 1 and len(requested) <= 1:
            choice = classify_student_intent(f"{title} — {question}", facts)
            if choice in facts and (not requested or choice in requested):
                requested = [choice]
        if not requested:
            return None
        answer = f"**{title}**\n" + "\n".join(facts[key] for key in requested)
        answers.append(answer)
        sources.append(Source(record_id="placement:" + role["role_id"], snippet=answer))
    return "\n\n".join(answers), sources
