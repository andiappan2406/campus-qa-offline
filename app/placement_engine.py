"""
Placement & Role Matching Engine for AMYPO Institute of Technology & Science.
Prevents random selection by evaluating exact skill-to-role compatibility,
academic eligibility (CGPA, attendance), and computing deterministic match scores
with skill gap analysis and fit rationales.
"""

import json
import os
import re
import sqlite3
from typing import Any, Dict, List, Optional, Set, Tuple

from app.db_manager import db_manager

DB_PATH = "data/college.db"

# Canonical synonyms for skill normalization

SKILL_SYNONYMS: Dict[str, str] = {
    "react.js": "react",
    "reactjs": "react",
    "node": "node.js",
    "nodejs": "node.js",
    "postgres": "postgresql",
    "fast api": "fastapi",
    "js": "javascript",
    "ts": "typescript",
    "k8s": "kubernetes",
    "dsa": "data structures & algorithms",
    "algorithms": "data structures & algorithms",
    "ml": "machine learning",
    "dl": "deep learning",
    "nlp": "nlp",
    "cv": "computer vision",
    "cad": "cad/cam",
    "cam": "cad/cam",
    "solid works": "solidworks",
    "embedded": "embedded c",
    "c": "embedded c",
    "devops": "ci/cd",
    "cicd": "ci/cd",
    "aws cloud": "aws",
    "cloud": "aws",
    "cyber security": "cybersecurity",
    "security": "cybersecurity",
    "rest": "rest apis",
    "rest api": "rest apis",
    "restful apis": "rest apis",
    "ui/ux": "css",
    "tailwind": "tailwind css",
    "nextjs": "next.js",
    "next": "next.js",
}


import functools
import time

@functools.lru_cache(maxsize=1024)
def normalize_skill(skill_name: str) -> str:
    """Normalize a skill token for fuzzy synonym-aware matching (LRU cached)."""
    s = skill_name.strip().lower()
    s = re.sub(r"[\-_/]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return SKILL_SYNONYMS.get(s, s)


def get_db_connection():
    return db_manager.get_sqlite_connection()


# ── In-Memory Placement Cache ──────────────────────────────────────────────────
_CACHED_OPENINGS: Optional[List[Dict[str, Any]]] = None
_CACHED_OPENINGS_TIME: float = 0.0
_CACHED_STUDENTS: Optional[List[Dict[str, Any]]] = None
_CACHED_STUDENTS_TIME: float = 0.0
_PLACEMENT_CACHE_TTL: float = 300.0


def invalidate_placement_cache():
    """Invalidate in-memory placement cache when database changes."""
    global _CACHED_OPENINGS, _CACHED_STUDENTS
    _CACHED_OPENINGS = None
    _CACHED_STUDENTS = None


# ══════════════════════════════════════════════════════════════════════════════
# 1. Company Openings Data Retrieval
# ══════════════════════════════════════════════════════════════════════════════

def get_all_company_openings(force_refresh: bool = False) -> List[Dict[str, Any]]:
    """Retrieve all company openings from the active database (with in-memory TTL caching)."""
    global _CACHED_OPENINGS, _CACHED_OPENINGS_TIME
    now = time.time()
    if not force_refresh and _CACHED_OPENINGS is not None and (now - _CACHED_OPENINGS_TIME < _PLACEMENT_CACHE_TTL):
        return _CACHED_OPENINGS

    try:
        rows = db_manager.execute_query("""
            SELECT opening_id, company_name, role_title, required_skills,
                   preferred_skills, min_cgpa, min_attendance,
                   eligible_departments, ctc, location, positions_open,
                   deadline, description
            FROM company_openings
            ORDER BY company_name ASC, role_title ASC
        """, fetch="all")

        openings = []
        for r in rows:
            req_s = json.loads(r["required_skills"]) if isinstance(r["required_skills"], str) else r["required_skills"]
            pref_s = json.loads(r["preferred_skills"]) if isinstance(r["preferred_skills"], str) else r["preferred_skills"]
            openings.append({
                "opening_id": r["opening_id"],
                "company_name": r["company_name"],
                "role_title": r["role_title"],
                "required_skills": req_s,
                "preferred_skills": pref_s,
                "_norm_req_skills": [normalize_skill(s) for s in req_s],
                "_norm_pref_skills": [normalize_skill(s) for s in pref_s],
                "min_cgpa": float(r["min_cgpa"]),
                "min_attendance": float(r["min_attendance"]),
                "eligible_departments": json.loads(r["eligible_departments"]) if isinstance(r["eligible_departments"], str) else r["eligible_departments"],
                "ctc": r["ctc"],
                "location": r["location"],
                "positions_open": int(r["positions_open"]),
                "deadline": r["deadline"],
                "description": r["description"],
            })
        _CACHED_OPENINGS = openings
        _CACHED_OPENINGS_TIME = now
        return openings
    except Exception as e:
        print(f"[Placement Engine] Error loading openings: {e}")
        return []


def get_company_opening_by_id_or_keyword(query: str) -> Optional[Dict[str, Any]]:
    """Find a company opening by exact ID, company name, or role keyword."""
    openings = get_all_company_openings()
    if not openings:
        return None

    q_clean = query.strip()
    q_lower = q_clean.lower()

    # Exact opening ID match
    for op in openings:
        if op["opening_id"].lower() == q_lower:
            return op

    if not q_lower:
        return None
    for opening in openings:
        company = opening["company_name"].lower()
        short_name = re.sub(r"\s+(corporation|technologies|limited|ltd)\.?$", "", company)
        role = opening["role_title"].lower()
        if q_lower == role or re.search(r"(?<!\w)" + re.escape(short_name) + r"(?!\w)", q_lower):
            return opening
    return None


# ══════════════════════════════════════════════════════════════════════════════
# 2. Student Skills & Profiles Retrieval
# ══════════════════════════════════════════════════════════════════════════════

def get_all_students_with_skills(force_refresh: bool = False) -> List[Dict[str, Any]]:
    """Fetch all students merged with their placement skills profile from active DB (with in-memory TTL caching)."""
    global _CACHED_STUDENTS, _CACHED_STUDENTS_TIME
    now = time.time()
    if not force_refresh and _CACHED_STUDENTS is not None and (now - _CACHED_STUDENTS_TIME < _PLACEMENT_CACHE_TTL):
        return _CACHED_STUDENTS

    try:
        rows = db_manager.execute_query("""
            SELECT s.student_id, s.name, s.department, s.semester, s.section,
                   s.attendance_percentage, s.gpa, s.fees_status, s.pending_dues,
                   s.email, s.mentor, s.hostel_details,
                   sk.primary_skills, sk.secondary_skills, sk.certifications,
                   sk.projects, sk.preferred_role, sk.placement_status
            FROM students s
            LEFT JOIN student_skills sk ON s.student_id = sk.student_id
            WHERE s.student_id LIKE 'U%'
            ORDER BY s.student_id ASC
        """, fetch="all")

        students = []
        for r in rows:
            primary_skills = json.loads(r["primary_skills"]) if r.get("primary_skills") else []
            secondary_skills = json.loads(r["secondary_skills"]) if r.get("secondary_skills") else []
            certs = json.loads(r["certifications"]) if r.get("certifications") else []
            projects = json.loads(r["projects"]) if r.get("projects") else []
            all_sk = list(set(primary_skills + secondary_skills))

            students.append({
                "student_id": r["student_id"],
                "name": r["name"],
                "department": r["department"],
                "semester": int(r["semester"]),
                "section": r["section"],
                "attendance_percentage": float(r["attendance_percentage"]),
                "gpa": float(r["gpa"]),
                "fees_status": r["fees_status"],
                "email": r["email"],
                "mentor": r["mentor"],
                "primary_skills": primary_skills,
                "secondary_skills": secondary_skills,
                "all_skills": all_sk,
                "_norm_all_skills": {normalize_skill(s) for s in all_sk},
                "_norm_primary_skills": {normalize_skill(s) for s in primary_skills},
                "certifications": certs,
                "projects": projects,
                "preferred_role": r.get("preferred_role") or "Software Engineer",
                "placement_status": r.get("placement_status") or "Active Seeking",
            })
        _CACHED_STUDENTS = students
        _CACHED_STUDENTS_TIME = now
        return students
    except Exception as e:
        print(f"[Placement Engine] Error loading students with skills: {e}")
        return []


def get_student_skills_profile(student_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve full placement profile for a single student."""
    if not student_id:
        return None
    clean_id = student_id.strip().upper()
    students = get_all_students_with_skills()
    for s in students:
        if s["student_id"].upper() == clean_id:
            return s
    return None


# ══════════════════════════════════════════════════════════════════════════════
# 3. Matching & Anti-Random Selection Algorithm
# ══════════════════════════════════════════════════════════════════════════════

def calculate_candidate_match(student: Dict[str, Any], opening: Dict[str, Any]) -> Dict[str, Any]:
    """
    Evaluates exact skill-to-role compatibility and academic readiness.
    Computes:
      - Skill Match Percentage (weighted by required vs preferred)
      - Matched Skills & Missing Skill Gaps
      - Academic Eligibility (GPA cutoff, attendance threshold, department)
      - Overall Composite Match Score (0 - 100%)
      - Recommendation Tier & Actionable Rationale to avoid random selection
    """
    # 1. Normalized Student Skill Set (reusing pre-normalized cache if present)
    student_all_norm = student.get("_norm_all_skills")
    if student_all_norm is None:
        student_all_norm = {normalize_skill(s) for s in student.get("all_skills", [])}

    req_skills = opening.get("required_skills", [])
    pref_skills = opening.get("preferred_skills", [])
    norm_req = opening.get("_norm_req_skills") or [normalize_skill(s) for s in req_skills]
    norm_pref = opening.get("_norm_pref_skills") or [normalize_skill(s) for s in pref_skills]

    matched_req: List[str] = []
    missing_req: List[str] = []

    for sk, sk_norm in zip(req_skills, norm_req):
        if sk_norm in student_all_norm:
            matched_req.append(sk)
        else:
            missing_req.append(sk)

    matched_pref: List[str] = []
    missing_pref: List[str] = []

    for sk, sk_norm in zip(pref_skills, norm_pref):
        if sk_norm in student_all_norm:
            matched_pref.append(sk)
        else:
            missing_pref.append(sk)

    # 2. Skill Score Calculation (0.0 to 100.0)
    req_ratio = (len(matched_req) / len(req_skills)) if req_skills else 1.0
    pref_ratio = (len(matched_pref) / len(pref_skills)) if pref_skills else 0.5
    # Required skills carry 75% weight, preferred skills carry 25% weight
    skill_score = (req_ratio * 75.0) + (pref_ratio * 25.0)

    # 3. Academic Checks
    min_cgpa = opening.get("min_cgpa", 7.0)
    student_gpa = student.get("gpa", 0.0)
    gpa_eligible = student_gpa >= min_cgpa

    min_att = opening.get("min_attendance", 75.0)
    student_att = student.get("attendance_percentage", 0.0)
    att_eligible = student_att >= min_att

    eligible_depts = opening.get("eligible_departments", [])
    student_dept = student.get("department", "")
    dept_eligible = (not eligible_depts) or (student_dept in eligible_depts)

    # Academic component score (0.0 to 100.0)
    # Scaled bonus for higher GPA over cutoff
    gpa_margin = max(0.0, student_gpa - min_cgpa)
    gpa_component = min(100.0, 70.0 + (gpa_margin * 20.0)) if gpa_eligible else max(20.0, 70.0 - ((min_cgpa - student_gpa) * 40.0))

    att_component = min(100.0, 80.0 + ((student_att - min_att) * 1.0)) if att_eligible else max(20.0, 60.0 - ((min_att - student_att) * 3.0))

    # 4. Composite Match Score
    # 60% Skill Fit, 25% GPA standing, 15% Attendance
    composite_score = (skill_score * 0.60) + (gpa_component * 0.25) + (att_component * 0.15)

    # Department mismatch soft penalty (unless student has 90%+ skill score)
    if not dept_eligible:
        composite_score = max(35.0, composite_score * 0.85)

    # Weight the attendance shortfall against the listed opening cutoff.
    if not att_eligible:
        composite_score = min(composite_score, 68.0)

    # GPA hard cutoff penalty
    if not gpa_eligible:
        composite_score = min(composite_score, 62.0)

    composite_score = round(min(99.0, max(15.0, composite_score)), 1)

    # 5. Recommendation Tier & Explanation
    matched_all = matched_req + matched_pref
    missing_all = missing_req + missing_pref

    eligibility_flags = []
    if not gpa_eligible:
        eligibility_flags.append(f"Below CGPA cutoff ({student_gpa:.2f} < {min_cgpa})")
    if not att_eligible:
        eligibility_flags.append(f"Below Attendance cutoff ({student_att}% < {min_att}%)")
    if not dept_eligible:
        eligibility_flags.append(f"Non-standard Department ({student_dept})")

    is_fully_eligible = len(eligibility_flags) == 0

    if composite_score >= 85.0 and is_fully_eligible:
        recommendation_tier = "Strong Match"
        recommendation_badge = "Excellent Fit (Top Tier)"
        suggest_attend_status = "Strongly Recommended to Attend"
        attend_guidance = "Top priority drive. This opening matches the listed academic criteria and several verified skills."
        fit_rationale = (
            f"Strong candidate for direct shortlisting. Possesses {len(matched_req)}/{len(req_skills)} "
            f"core required skills ({', '.join(matched_req[:3])}) with high GPA ({student_gpa:.2f}) "
            f"and reliable attendance ({student_att}%). The ranking reflects skill and academic fit "
            f"for the recorded criteria."
        )
    elif composite_score >= 72.0 and is_fully_eligible:
        recommendation_tier = "Strong Match"
        recommendation_badge = "Strong Contender"
        suggest_attend_status = "Recommended to Attend"
        attend_guidance = "Recommended to attend. Solid skills; brush up on gap tools before interview round."
        fit_rationale = (
            f"Solid technical alignment matching key skills ({', '.join(matched_req[:3])}). "
            f"Meets all academic cutoffs. Shortlisting this candidate avoids wasting chances; "
            f"recommend targeted preparation in missing skills: {', '.join(missing_req[:2]) or 'advanced tools'}."
        )
    elif composite_score >= 55.0:
        recommendation_tier = "Moderate Match"
        recommendation_badge = "Needs Skill Preparation"
        suggest_attend_status = "Attend with Caution" if is_fully_eligible else "Do Not Attend (Ineligible)"
        attend_guidance = "Attend only if willing to rapidly study missing skills. Significant screening risk."
        fit_rationale = (
            f"Partial match with foundational skills ({', '.join(matched_all[:2]) or 'general software'}). "
            f"Missing essential requirements ({', '.join(missing_req[:3])}). "
            f"{'Note: ' + '; '.join(eligibility_flags) if eligibility_flags else 'Eligible for screening tests.'}"
        )
    else:
        recommendation_tier = "Low Match / High Risk"
        recommendation_badge = "Not Recommended"
        suggest_attend_status = "Do Not Attend (Avoid Wasting Chance)"
        attend_guidance = "High risk of immediate elimination. Focus on other drives aligned with your primary skills."
        fit_rationale = (
            f"Significant skill mismatch. Candidate profile aligns with different domains. "
            f"Assigning randomly here risks immediate technical round elimination and wasted interview slots."
        )

    return {
        "student_id": student["student_id"],
        "name": student["name"],
        "department": student["department"],
        "semester": student["semester"],
        "gpa": student["gpa"],
        "attendance_percentage": student["attendance_percentage"],
        "email": student["email"],
        "preferred_role": student.get("preferred_role", "Software Engineer"),
        "placement_status": student.get("placement_status", "Active Seeking"),
        "match_percentage": composite_score,
        "skill_score": round(skill_score, 1),
        "matched_skills": matched_all,
        "matched_required_skills": matched_req,
        "matched_preferred_skills": matched_pref,
        "missing_skills": missing_all,
        "missing_required_skills": missing_req,
        "missing_preferred_skills": missing_pref,
        "is_fully_eligible": is_fully_eligible,
        "eligibility_flags": eligibility_flags,
        "recommendation_tier": recommendation_tier,
        "recommendation_badge": recommendation_badge,
        "suggest_attend_status": suggest_attend_status,
        "attend_guidance": attend_guidance,
        "fit_rationale": fit_rationale,
        "projects": student.get("projects", []),
        "certifications": student.get("certifications", []),
    }


# ══════════════════════════════════════════════════════════════════════════════
# 4. Public API & Query Functions
# ══════════════════════════════════════════════════════════════════════════════

def suggest_students_for_opening(
    opening_id_or_query: str,
    top_n: int = 5,
    department_filter: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Ranks all students for a specific company opening, prioritizing candidates
    with high skill and academic alignment to stop random recruitment allocations.
    """
    opening = get_company_opening_by_id_or_keyword(opening_id_or_query)
    if not opening:
        return {
            "opening": None,
            "matched_students": [],
            "total_evaluated": 0,
            "message": f"No company opening matched '{opening_id_or_query}'.",
        }

    students = get_all_students_with_skills()
    if department_filter:
        students = [s for s in students if department_filter.lower() in s["department"].lower()]

    matches = []
    for s in students:
        match_result = calculate_candidate_match(s, opening)
        matches.append(match_result)

    # Sort descending by match_percentage
    matches.sort(key=lambda m: (m["is_fully_eligible"], m["match_percentage"]), reverse=True)

    top_matches = matches[:top_n]

    return {
        "opening": opening,
        "matched_students": top_matches,
        "total_evaluated": len(students),
        "anti_random_selection_insight": (
            "Candidates meeting the opening's academic and department cutoffs are listed first. "
            "Within each group, ordering uses the documented skills, GPA, and attendance score."
        ),
    }


def suggest_openings_for_student(student_id: str, top_n: int = 5) -> Dict[str, Any]:
    """
    Ranks all active company openings for a given student, showing them where they
    have the highest probability of selection so they do not waste application chances.
    """
    student = get_student_skills_profile(student_id)
    if not student:
        return {
            "student": None,
            "recommended_openings": [],
            "message": f"Student ID '{student_id}' not found.",
        }

    openings = get_all_company_openings()
    results = []

    for op in openings:
        match_data = calculate_candidate_match(student, op)
        results.append({
            "opening_id": op["opening_id"],
            "company_name": op["company_name"],
            "role_title": op["role_title"],
            "ctc": op["ctc"],
            "location": op["location"],
            "deadline": op["deadline"],
            "required_skills": op["required_skills"],
            "match_percentage": match_data["match_percentage"],
            "recommendation_tier": match_data["recommendation_tier"],
            "recommendation_badge": match_data["recommendation_badge"],
            "suggest_attend_status": match_data["suggest_attend_status"],
            "attend_guidance": match_data["attend_guidance"],
            "is_fully_eligible": match_data["is_fully_eligible"],
            "eligibility_flags": match_data["eligibility_flags"],
            "matched_skills": match_data["matched_skills"],
            "missing_skills": match_data["missing_skills"],
            "fit_rationale": match_data["fit_rationale"],
        })

    # Sort by match percentage descending
    results.sort(key=lambda r: (r["is_fully_eligible"], r["match_percentage"]), reverse=True)

    return {
        "student": student,
        "recommended_openings": results[:top_n],
        "all_openings_count": len(openings),
        "guidance": (
            "Review the opening's academic cutoffs and the listed skill gaps before applying."
        ),
    }


def generate_personalized_skill_roadmap(student_id: str, target_role_or_company: str = "Google") -> Dict[str, Any]:
    """
    Innovative Career Accelerator: Produces a phased week-by-week learning roadmap
    and project milestones to bridge exact skill gaps for target company/role.
    """
    student = get_student_skills_profile(student_id)
    if not student:
        return {"error": f"Student '{student_id}' not found"}

    opening = get_company_opening_by_id_or_keyword(target_role_or_company)
    if not opening:
        return {"error": f"Role or company '{target_role_or_company}' not found"}

    match_data = calculate_candidate_match(student, opening)
    missing_req = match_data["missing_required_skills"]
    missing_pref = match_data["missing_preferred_skills"]

    # Phased roadmap generation
    phases = []
    if missing_req:
        phases.append({
            "phase": "Phase 1: Core Technical Prerequisites (Weeks 1-3)",
            "focus_skills": missing_req[:3],
            "action_items": [
                f"Master fundamental concepts and API design in {sk}" for sk in missing_req[:3]
            ],
            "milestone_project": f"Build an end-to-end service implementing {', '.join(missing_req[:2])} with unit test coverage.",
        })
    if len(missing_req) > 3 or missing_pref:
        secondary_focus = missing_req[3:] + missing_pref[:2]
        phases.append({
            "phase": "Phase 2: Advanced Tooling & Architectural Optimization (Weeks 4-6)",
            "focus_skills": secondary_focus,
            "action_items": [
                f"Practice system design, caching, and scalability patterns using {sk}" for sk in secondary_focus
            ],
            "milestone_project": f"Deploy a production-grade cloud microservice integrating {', '.join(secondary_focus[:2])}.",
        })
    phases.append({
        "phase": "Phase 3: Mock Technical Screening & LeetCode/System Interview (Weeks 7-8)",
        "focus_skills": ["Data Structures", "Mock Coding Assessments", "Behavioral Leadership"],
        "action_items": [
            "Complete 3 timed placement mock assessments via AMYPO Skill Quiz module",
            f"Review resume bullet points highlighting projects aligned with {opening['company_name']} requirements",
        ],
        "milestone_project": f"Final technical readiness review for {opening['company_name']} ({opening['role_title']}).",
    })

    return {
        "student_id": student["student_id"],
        "student_name": student["name"],
        "target_company": opening["company_name"],
        "target_role": opening["role_title"],
        "current_match_score": match_data["match_percentage"],
        "missing_required_skills": missing_req,
        "missing_preferred_skills": missing_pref,
        "roadmap_phases": phases,
    }


def calculate_interview_readiness_index(student_id: str, opening_id_or_company: str = "Google") -> Dict[str, Any]:
    """
    Mathematical Probability Index: P(pass) = f(Skill_Fit, Academic_Merit, Quiz_Mastery, Attendance)
    """
    from app.quiz_engine import get_student_quiz_history
    student = get_student_skills_profile(student_id)
    if not student:
        return {"error": "Student not found"}
    opening = get_company_opening_by_id_or_keyword(opening_id_or_company)
    if not opening:
        return {"error": "Opening not found"}

    match_data = calculate_candidate_match(student, opening)
    attempts = get_student_quiz_history(student_id).get("attempts", [])
    avg_quiz_score = round(sum(item["percentage"] for item in attempts) / len(attempts), 1) if attempts else None

    # Probability weights:
    # 45% Skill Fit + 25% Quiz Mastery + 20% CGPA Ratio + 10% Attendance Ratio
    skill_factor = match_data["skill_score"] / 100.0
    gpa_factor = min(1.0, student["gpa"] / 10.0)
    att_factor = min(1.0, student["attendance_percentage"] / 100.0)

    weighted = skill_factor * 0.45 + gpa_factor * 0.20 + att_factor * 0.10
    weight = 0.75
    if avg_quiz_score is not None:
        weighted += (avg_quiz_score / 100.0) * 0.25
        weight += 0.25
    score = round(weighted / weight * 100.0, 1)

    readiness_level = "Very High Readiness" if score >= 85.0 else ("High Readiness" if score >= 72.0 else ("Moderate - Needs Preparation" if score >= 55.0 else "Critical Skill Gap"))

    return {
        "student_id": student["student_id"],
        "student_name": student["name"],
        "company": opening["company_name"],
        "role": opening["role_title"],
        "readiness_score_pct": score,
        "readiness_level": readiness_level,
        "component_factors": {
            "skill_fit_score": match_data["skill_score"],
            "quiz_mastery_pct": avg_quiz_score,
            "academic_cgpa": student["gpa"],
            "attendance_pct": student["attendance_percentage"],
        },
    }


# ══════════════════════════════════════════════════════════════════════════════
# 5. Natural Language Response Formatters for Chat
# ══════════════════════════════════════════════════════════════════════════════

def format_student_suggestions_for_chat(result: Dict[str, Any]) -> str:
    """Format suggested students for a company opening as Markdown for the chat interface."""
    opening = result.get("opening")
    if not opening:
        return result.get("message", "No matching opening found.")

    students = result.get("matched_students", [])
    if not students:
        return f"No eligible students found for {opening['company_name']} ({opening['role_title']})."

    lines = [
        f"### 🎯 Skill-Matched Candidates for {opening['company_name']} — {opening['role_title']}",
        f"**Package:** {opening['ctc']} | **Location:** {opening['location']} | **Vacancies:** {opening['positions_open']} | **Deadline:** {opening['deadline']}",
        f"**Required Tech Stack:** {', '.join(opening['required_skills'])}",
        f"**Eligibility Cutoff:** Min CGPA {opening['min_cgpa']} | Min Attendance {opening['min_attendance']}%",
        "",
        "> **Anti-Random Selection Rationale:** In random allocations, students often fail technical screening because of skill mismatches. The following candidates have verified skills and academic records that align with this specific opening:\n",
    ]

    for i, s in enumerate(students, 1):
        dept_short = s['department'].replace("Computer Science & Engineering", "CSE").replace("Information Technology", "IT").replace("Electronics & Communication Engineering", "ECE").replace("Mechanical Engineering", "Mech").replace("Artificial Intelligence & Data Science", "AI & DS")
        lines.append(
            f"**{i}. {s['name']}** (`{s['student_id']}` | {dept_short}, Sem {s['semester']}) — **{s['match_percentage']}% Match** [{s['recommendation_badge']}]"
        )
        lines.append(f"   • **Academic Standing:** CGPA {s['gpa']:.2f} | Attendance {s['attendance_percentage']}%")
        lines.append(f"   • **Matched Skills:** {', '.join(s['matched_skills']) if s['matched_skills'] else 'General engineering'}")
        if s['missing_required_skills']:
            lines.append(f"   • **Skill Gaps to Brush Up:** {', '.join(s['missing_required_skills'])}")
        if s['projects']:
            lines.append(f"   • **Key Projects:** {', '.join(s['projects'][:2])}")
        lines.append(f"   • **Selection Fit:** {s['fit_rationale']}")
        lines.append("")

    return "\n".join(lines)


def format_role_suggestions_for_chat(result: Dict[str, Any]) -> str:
    """Format suggested company openings for a student as Markdown for the chat interface."""
    student = result.get("student")
    if not student:
        return result.get("message", "Student profile not found.")

    openings = result.get("recommended_openings", [])
    if not openings:
        return f"No matching openings found for {student['name']}."

    lines = [
        f"### 🚀 Recommended Company Openings for {student['name']} (`{student['student_id']}`)",
        f"**Department:** {student['department']} | **CGPA:** {student['gpa']:.2f} | **Attendance:** {student['attendance_percentage']}%",
        f"**Your Primary Skills:** {', '.join(student['primary_skills'])}",
        f"**Preferred Domain:** {student['preferred_role']}",
        "",
        "The ranking combines verified skills, GPA, and attendance.\n",
    ]

    for i, op in enumerate(openings, 1):
        lines.append(
            f"**{i}. {op['company_name']}** — *{op['role_title']}* ({op['ctc']} | {op['location']}) — **{op['match_percentage']}% Match** [{op['recommendation_badge']}]"
        )
        lines.append(f"   • **Drive Attendance Advice:** **{op.get('suggest_attend_status', 'Recommended')}** — *{op.get('attend_guidance', '')}*")
        lines.append(f"   • **Matched Skills You Have:** {', '.join(op['matched_skills'][:4]) if op['matched_skills'] else 'None'}")
        if op['missing_skills']:
            lines.append(f"   • **Missing Skills to Prepare:** {', '.join(op['missing_skills'][:3])}")
        if op['eligibility_flags']:
            lines.append(f"   • **Eligibility Warning:** {'; '.join(op['eligibility_flags'])}")
        lines.append(f"   • **Fit Guidance:** {op['fit_rationale']}")
        lines.append("")

    lines.append(result.get("guidance", ""))
    return "\n".join(lines)
