import json
import re
from typing import Dict, List, Optional, Tuple

from app.db_manager import db_manager
from app.placement_engine import (
    format_role_suggestions_for_chat,
    format_student_suggestions_for_chat,
    get_all_company_openings,
    get_student_skills_profile,
    suggest_openings_for_student,
    suggest_students_for_opening,
    get_company_opening_by_id_or_keyword,
    calculate_candidate_match,
    generate_personalized_skill_roadmap,
    calculate_interview_readiness_index,
)


def get_student_evaluation_record(student_id: str) -> Optional[Dict]:
    """Fetch record specifically from student_evaluations (train.csv / test.csv)."""
    return get_student_record(f"CAND-{student_id}")


def get_student_record(student_id: str, prefer_source: Optional[str] = None) -> Optional[Dict]:
    """
    Fetch a student's full record from active DB (Supabase / SQLite), case-insensitively.
    Seamlessly checks:
      1. Institutional students table (U101-U112, S101-S112)
      2. student_evaluations (train.csv / test.csv) if prefixed with EVAL- / CAND- or prefer_source='evaluations'
      3. student_placement_records (100,000 records from student_placement_prediction_dataset_2026)
      4. student_evaluations fallback
    """
    if not student_id:
        return None
    raw_id = str(student_id).strip()

    # Check for evaluation prefix
    is_eval_target = False
    clean_id = raw_id
    if prefer_source == "evaluations" or raw_id.upper().startswith(("EVAL-", "CAND-", "EVAL_", "CAND_")):
        is_eval_target = True
        clean_id = re.sub(r"^(?:EVAL|CAND)[-_]", "", raw_id, flags=re.IGNORECASE).strip()

    # 1. Standard institutional students table (unless explicitly requested eval)
    if not is_eval_target:
        try:
            row = db_manager.execute_query(
                """
                SELECT student_id, name, department, semester, section,
                       attendance_percentage, gpa, fees_status, pending_dues,
                       email, mentor, hostel_details
                FROM students
                WHERE UPPER(TRIM(student_id)) = UPPER(TRIM(?))
                """,
                (clean_id,),
                fetch="one",
            )
            if row:
                return {
                    "student_id": row["student_id"] if isinstance(row, dict) else row[0],
                    "name": row["name"] if isinstance(row, dict) else row[1],
                    "department": row["department"] if isinstance(row, dict) else row[2],
                    "branch": row["department"] if isinstance(row, dict) else row[2],
                    "semester": row["semester"] if isinstance(row, dict) else row[3],
                    "section": row["section"] if isinstance(row, dict) else row[4],
                    "attendance_percentage": row["attendance_percentage"] if isinstance(row, dict) else row[5],
                    "gpa": row["gpa"] if isinstance(row, dict) else row[6],
                    "cgpa": row["gpa"] if isinstance(row, dict) else row[6],
                    "fees_status": row["fees_status"] if isinstance(row, dict) else row[7],
                    "pending_dues": row["pending_dues"] if isinstance(row, dict) else row[8],
                    "email": row["email"] if isinstance(row, dict) else row[9],
                    "mentor": row["mentor"] if isinstance(row, dict) else row[10],
                    "hostel_details": row["hostel_details"] if isinstance(row, dict) else row[11],
                    "record_source": "students",
                    "user_type": "student",
                }
        except Exception as e:
            print(f"[SQL Engine] Student DB error: {e}")

    # 2. If eval target specifically requested:
    if is_eval_target and clean_id.isdigit():
        try:
            se = db_manager.execute_query(
                "SELECT * FROM student_evaluations WHERE student_id = ? LIMIT 1",
                (int(clean_id),),
                fetch="one",
            )
            if se:
                split_name = se["dataset_split"].title() if "dataset_split" in se and se["dataset_split"] else "Evaluation"
                return {
                    "student_id": raw_id,
                    "name": f"Candidate #{clean_id}",
                    "degree": se["degree"],
                    "branch": se["branch"],
                    "department": se["branch"],
                    "cgpa": float(se["cgpa"]),
                    "gpa": float(se["cgpa"]),
                    "age": se["age"],
                    "gender": se["gender"],
                    "coding_skills": float(se["coding_skills"]),
                    "communication_skills": float(se["communication_skills"]),
                    "aptitude_test_score": float(se["aptitude_test_score"]),
                    "soft_skills_rating": float(se["soft_skills_rating"]),
                    "backlogs": int(se["backlogs"]),
                    "internships": int(se["internships"]),
                    "internships_count": int(se["internships"]),
                    "projects": int(se["projects"]),
                    "projects_count": int(se["projects"]),
                    "certifications": int(se["certifications"]),
                    "certifications_count": int(se["certifications"]),
                    "placement_status": se["placement_status"],
                    "section": f"{se['degree']} ({split_name} Split)",
                    "record_source": "student_evaluations",
                    "user_type": "student",
                }
        except Exception as e:
            print(f"[SQL Engine] student_evaluations lookup error: {e}")

    # 4. Check student_placement_records and student_evaluations (100k + 50k dataset)
    if clean_id.isdigit():
        spr = None
        se = None
        try:
            spr = db_manager.execute_query(
                "SELECT * FROM student_placement_records WHERE student_id = ?",
                (int(clean_id),),
                fetch="one",
            )
        except Exception as e:
            print(f"[SQL Engine] student_placement_records lookup error: {e}")
            spr = None

        try:
            se = db_manager.execute_query(
                "SELECT * FROM student_evaluations WHERE student_id = ? LIMIT 1",
                (int(clean_id),),
                fetch="one",
            )
        except Exception as e:
            print(f"[SQL Engine] student_evaluations lookup error: {e}")
            se = None

        if spr or se:
            res = {
                "student_id": clean_id,
                "name": f"Student #{clean_id}",
                "user_type": "student",
            }
            if spr:
                res["branch"] = spr["branch"]
                res["department"] = spr["branch"]
                res["cgpa"] = float(spr["cgpa"])
                res["gpa"] = float(spr["cgpa"])
                res["age"] = spr["age"]
                res["gender"] = spr["gender"]
                res["backlogs"] = int(spr["backlogs"])
                res["internships_count"] = int(spr["internships_count"])
                res["projects_count"] = int(spr["projects_count"])
                res["certifications_count"] = int(spr["certifications_count"])
                res["placement_status"] = spr["placement_status"]
                res["college_tier"] = spr["college_tier"]
                res["coding_skill_score"] = float(spr["coding_skill_score"])
                res["aptitude_score"] = float(spr["aptitude_score"])
                res["communication_skill_score"] = float(spr["communication_skill_score"])
                res["logical_reasoning_score"] = float(spr["logical_reasoning_score"])
                res["mock_interview_score"] = float(spr["mock_interview_score"])
                res["hackathons_participated"] = int(spr["hackathons_participated"])
                res["github_repos"] = int(spr["github_repos"])
                res["linkedin_connections"] = int(spr["linkedin_connections"])
                res["attendance_percentage"] = float(spr["attendance_percentage"])
                res["salary_package_lpa"] = float(spr["salary_package_lpa"])
                res["volunteer_experience"] = spr["volunteer_experience"]
                res["sleep_hours"] = float(spr["sleep_hours"])
                res["study_hours_per_day"] = float(spr["study_hours_per_day"])
                res["record_source"] = "student_placement_records"
            else:
                # Only se exists
                res["degree"] = se["degree"]
                res["branch"] = se["branch"]
                res["department"] = se["branch"]
                res["cgpa"] = float(se["cgpa"])
                res["gpa"] = float(se["cgpa"])
                res["age"] = se["age"]
                res["gender"] = se["gender"]
                res["coding_skills"] = float(se["coding_skills"])
                res["communication_skills"] = float(se["communication_skills"])
                res["aptitude_test_score"] = float(se["aptitude_test_score"])
                res["soft_skills_rating"] = float(se["soft_skills_rating"])
                res["backlogs"] = int(se["backlogs"])
                res["internships"] = int(se["internships"])
                res["internships_count"] = int(se["internships"])
                res["projects"] = int(se["projects"])
                res["projects_count"] = int(se["projects"])
                res["certifications"] = int(se["certifications"])
                res["certifications_count"] = int(se["certifications"])
                res["placement_status"] = se["placement_status"]
                res["record_source"] = "student_evaluations"

            return res

    return None


def get_staff_record(staff_id: str) -> Optional[Dict]:
    """Fetch a faculty/staff member's record from active DB, case-insensitively."""
    if not staff_id:
        return None
    try:
        row = db_manager.execute_query(
            """
            SELECT staff_id, name, department, role, email, office, specialization
            FROM staff
            WHERE UPPER(TRIM(staff_id)) = UPPER(TRIM(?))
            """,
            (staff_id,),
            fetch="one",
        )
    except Exception as e:
        print(f"[SQL Engine] Staff DB error: {e}")
        return None

    if row is None:
        return None

    return {
        "staff_id": row["staff_id"] if isinstance(row, dict) else row[0],
        "name": row["name"] if isinstance(row, dict) else row[1],
        "department": row["department"] if isinstance(row, dict) else row[2],
        "role": row["role"] if isinstance(row, dict) else row[3],
        "email": row["email"] if isinstance(row, dict) else row[4],
        "office": row["office"] if isinstance(row, dict) else row[5],
        "specialization": row["specialization"] if isinstance(row, dict) else row[6],
        "user_type": "staff",
    }


def get_enrolled_courses(department: str, semester: int) -> list:
    """Fetch registered courses for a student's department and semester."""
    try:
        rows = db_manager.execute_query(
            """
            SELECT course_code, course_name, credits, instructor
            FROM courses
            WHERE department = ? AND semester = ?
            ORDER BY course_code
            """,
            (department, semester),
            fetch="all",
        )
        return [
            {
                "course_code": r["course_code"] if isinstance(r, dict) else r[0],
                "course_name": r["course_name"] if isinstance(r, dict) else r[1],
                "credits": r["credits"] if isinstance(r, dict) else r[2],
                "instructor": r["instructor"] if isinstance(r, dict) else r[3],
            }
            for r in rows
        ]
    except Exception as e:
        print(f"[SQL Engine] Courses DB error: {e}")
        return []


def get_courses_taught_by_staff(staff_name: str) -> list:
    """Fetch courses instructed by a faculty member."""
    try:
        name_parts = [p.strip() for p in staff_name.replace("Dr.", "").replace("Prof.", "").split() if len(p.strip()) > 2]
        query = "SELECT course_code, course_name, department, semester, credits, instructor FROM courses WHERE "
        conditions = ["instructor LIKE ?"]
        params = [f"%{staff_name}%"]
        for part in name_parts:
            conditions.append("instructor LIKE ?")
            params.append(f"%{part}%")
        query += " OR ".join(conditions) + " ORDER BY course_code"

        rows = db_manager.execute_query(query, tuple(params), fetch="all")
        return [
            {
                "course_code": r["course_code"] if isinstance(r, dict) else r[0],
                "course_name": r["course_name"] if isinstance(r, dict) else r[1],
                "department": r["department"] if isinstance(r, dict) else r[2],
                "semester": r["semester"] if isinstance(r, dict) else r[3],
                "credits": r["credits"] if isinstance(r, dict) else r[4],
                "instructor": r["instructor"] if isinstance(r, dict) else r[5],
            }
            for r in rows
        ]
    except Exception as e:
        print(f"[SQL Engine] Staff Courses DB error: {e}")
        return []


def get_student_subject_attendance(student_id: str) -> List[Dict]:
    """Fetch student subject-wise attendance from student_course_attendance."""
    try:
        rows = db_manager.execute_query(
            """
            SELECT course_code, course_name, attendance_percentage, classes_attended, total_classes, status
            FROM student_course_attendance
            WHERE UPPER(TRIM(student_id)) = UPPER(TRIM(?))
            ORDER BY course_code
            """,
            (student_id,),
            fetch="all",
        )
        return [
            {
                "course_code": r["course_code"] if isinstance(r, dict) else r[0],
                "course_name": r["course_name"] if isinstance(r, dict) else r[1],
                "attendance": r["attendance_percentage"] if isinstance(r, dict) else r[2],
                "attended": r["classes_attended"] if isinstance(r, dict) else r[3],
                "total": r["total_classes"] if isinstance(r, dict) else r[4],
                "status": r["status"] if isinstance(r, dict) else r[5],
            }
            for r in rows
        ]
    except Exception as e:
        print(f"[SQL Engine] Subject Attendance error: {e}")
        return []


def calculate_attendance_recovery(student_id: str, target_pct: float = 75.0) -> List[Dict]:
    """
    Diagnostic Calculator: Computes exact number of consecutive classes a student
    must attend (or can afford to miss) to achieve target_pct attendance.
    Mathematical derivation:
      Attended + X / (Total + X) >= target_pct / 100
      X * (1 - target) >= target * Total - Attended
      X >= ceil((target * Total - Attended) / (1 - target))
    """
    subjects = get_student_subject_attendance(student_id)
    if not subjects:
        return []
    import math
    results = []
    t_ratio = target_pct / 100.0
    for s in subjects:
        att = s["attended"]
        tot = s["total"]
        curr_pct = s["attendance"]
        if tot <= 0:
            continue

        # Classes needed to reach target_pct
        if curr_pct < target_pct:
            needed = math.ceil((t_ratio * tot - att) / (1.0 - t_ratio))
            needed = max(1, needed)
            status_desc = f"Shortage: Attend next {needed} consecutive class{'es' if needed > 1 else ''} to reach {target_pct}%"
            can_miss = 0
        else:
            # Classes safe to miss: (att) / (tot + Y) >= t_ratio => Y <= (att - t_ratio * tot) / t_ratio
            safe_miss = math.floor((att - (t_ratio * tot)) / t_ratio)
            can_miss = max(0, safe_miss)
            needed = 0
            status_desc = f"Safe: Can safely miss up to {can_miss} class{'es' if can_miss > 1 else ''} while maintaining >={target_pct}%"

        results.append({
            "course_code": s["course_code"],
            "course_name": s["course_name"],
            "current_pct": curr_pct,
            "classes_attended": att,
            "total_classes": tot,
            "target_pct": target_pct,
            "classes_needed": needed,
            "classes_safe_to_miss": can_miss,
            "diagnostic_summary": status_desc,
        })
    return results


def calculate_gpa_projection(student_id: str, target_cgpa: float, next_sem_credits: int = 24) -> Dict:
    """
    GPA Goal Projection & Feasibility Simulator:
    Calculates the SGPA required in the upcoming semester to attain target_cgpa.
    Formula:
      Target_CGPA * (Completed_Credits + Next_Credits) = (Current_CGPA * Completed_Credits) + (Required_SGPA * Next_Credits)
    """
    student = get_student_record(student_id)
    if not student or not isinstance(student.get("semester"), int):
        return {}
    current_gpa = student["gpa"]
    semester = student["semester"]
    # Estimate completed credits (approx 22-24 credits per completed semester)
    completed_sems = max(1, semester - 1)
    completed_credits = completed_sems * 23
    total_credits = completed_credits + next_sem_credits

    required_sgpa = ((target_cgpa * total_credits) - (current_gpa * completed_credits)) / next_sem_credits
    required_sgpa = round(required_sgpa, 2)

    feasible = required_sgpa <= 10.0
    difficulty = "Achievable" if required_sgpa <= 8.5 else ("Demanding" if required_sgpa <= 9.5 else "Extreme / Requires Near 10.0 SGPA")
    if required_sgpa > 10.0:
        difficulty = f"Mathematically Infeasible in 1 semester (Max possible CGPA with 10.0 SGPA is {round(((current_gpa * completed_credits) + (10.0 * next_sem_credits)) / total_credits, 2)})"

    return {
        "student_id": student["student_id"],
        "name": student["name"],
        "current_cgpa": current_gpa,
        "completed_semesters": completed_sems,
        "assumed_completed_credits": completed_credits,
        "target_cgpa": target_cgpa,
        "next_sem_credits": next_sem_credits,
        "required_sgpa": required_sgpa,
        "is_feasible": feasible,
        "feasibility_assessment": difficulty,
    }


def get_exam_schedule(search_term: str = "") -> List[Dict]:
    """Fetch exam schedule from relational database."""
    try:
        if search_term:
            term = f"%{search_term.strip()}%"
            rows = db_manager.execute_query(
                """
                SELECT course_code, course_name, exam_date, exam_time, venue, session
                FROM exam_schedule
                WHERE course_name LIKE ? OR course_code LIKE ?
                ORDER BY exam_date
                """,
                (term, term),
                fetch="all",
            )
        else:
            rows = db_manager.execute_query(
                """
                SELECT course_code, course_name, exam_date, exam_time, venue, session
                FROM exam_schedule
                ORDER BY exam_date
                """,
                fetch="all",
            )
        return [
            {
                "course_code": r["course_code"] if isinstance(r, dict) else r[0],
                "course_name": r["course_name"] if isinstance(r, dict) else r[1],
                "exam_date": r["exam_date"] if isinstance(r, dict) else r[2],
                "exam_time": r["exam_time"] if isinstance(r, dict) else r[3],
                "venue": r["venue"] if isinstance(r, dict) else r[4],
                "session": r["session"] if isinstance(r, dict) else r[5],
            }
            for r in rows
        ]
    except Exception as e:
        print(f"[SQL Engine] Exam Schedule DB error: {e}")
        return []


def resolve_entity_from_query(
    question: str,
    session_user_id: str = "",
) -> Tuple[str, bool, bool, Optional[str]]:
    """
    Deterministically extracts and resolves target Student ID or Staff ID from query text,
    preventing personal data mismatch when asking about specific individuals.
    Supports:
      - Explicit prefixes: "student 1", "student #1048", "student id: 15202", "candidate 4573"
      - Alphanumeric institutional IDs: U101-U112, S101-S112, T101-T110
      - Numerical possessives: "1048's gpa", "1's placement status"
      - Contextual numeric targets: "about 1048", "for student 25", "status of 1"
      - Known student & staff names
      - Fallback to authenticated session user_id
    Returns: (resolved_id, is_staff, is_third_party, matched_name)
    """
    q_low = question.lower()

    # 1. Regex for explicit evaluation candidate prefix: "candidate 1048", "candidate #15202", "eval 1048"
    match_cand = re.search(
        r"\b(?:candidate|eval|evaluation)\s*(?:id|#|no\.?|number)?\s*[:=#]?\s*(\d+)\b",
        question,
        re.IGNORECASE,
    )
    if match_cand:
        cid = f"CAND-{match_cand.group(1)}"
        is_3rd = bool(not session_user_id or cid != session_user_id.upper())
        return cid, False, is_3rd, f"Candidate #{match_cand.group(1)}"

    # 2. Regex for explicit Student ID with prefix "student", "learner", "roll", "id"
    match_student = re.search(
        r"\b(?:student|learner|roll|id)\s*(?:id|#|no\.?|number)?\s*[:=#]?\s*([ustUST]?\d+)\b",
        question,
        re.IGNORECASE,
    )
    if match_student:
        sid = match_student.group(1).upper()
        is_stf = sid.startswith("T")
        is_3rd = bool(not session_user_id or sid != session_user_id.upper())
        matched_display = f"Staff {sid}" if is_stf else f"Student #{sid}"
        return sid, is_stf, is_3rd, matched_display

    # 2. Regex check for explicit institutional Student ID (U101-U112, S101-S112) or Staff ID (T101-T110)
    id_match = re.search(r"\b([ustUST]\d{3,4})\b", question)
    if id_match:
        matched_id = id_match.group(1).upper()
        is_stf = matched_id.startswith("T")
        is_3rd = bool(not session_user_id or matched_id != session_user_id.upper())
        return matched_id, is_stf, is_3rd, None

    # 3. Numerical possessive or contextual student target: e.g. "1048's gpa", "status of 1", "for 1048"
    match_possessive = re.search(
        r"\b(\d+)'s\s+(?:cgpa|gpa|attendance|backlogs|placement|status|skills|score|package|details|marks|record)\b",
        question,
        re.IGNORECASE,
    )
    if match_possessive:
        sid = match_possessive.group(1)
        is_3rd = bool(not session_user_id or sid != session_user_id)
        return sid, False, is_3rd, f"Student #{sid}"

    match_num = re.search(
        r"\b(?:about|for|details of|status of|cgpa of|gpa of|attendance of|backlogs of|marks of|record of)\s+(\d+)\b",
        question,
        re.IGNORECASE,
    )
    if match_num:
        sid = match_num.group(1)
        is_3rd = bool(not session_user_id or sid != session_user_id)
        return sid, False, is_3rd, f"Student #{sid}"

    # 4. Known students name mapping
    student_names = {
        "arun kumar": "U101", "arun": "U101",
        "divya priya": "U102", "divya": "U102",
        "karthik raja": "U103", "karthik": "U103",
        "ananya iyer": "U104", "ananya": "U104",
        "rohan deshmukh": "U105", "rohan": "U105",
        "sneha patel": "U106", "sneha": "U106",
        "vikramaditya rao": "U107", "vikramaditya": "U107", "vikram": "U107",
        "mohammed farhan": "U108", "farhan": "U108",
        "kavya sundaram": "U109", "kavya": "U109",
        "siddharth menon": "U110", "siddharth": "U110",
        "rhea sengupta": "U111", "rhea": "U111",
        "aditya varma": "U112", "aditya": "U112",
    }
    for name, sid in student_names.items():
        if re.search(r"\b" + re.escape(name) + r"\b", q_low):
            is_3rd = bool(not session_user_id or sid != session_user_id.upper())
            return sid, False, is_3rd, name.title()

    # 5. Known staff name mapping
    staff_names = {
        "rajesh kumar": "T101", "rajesh": "T101", "dr. rajesh kumar": "T101", "dr rajesh kumar": "T101",
        "anitha raman": "T102", "anitha": "T102", "prof. anitha raman": "T102", "prof anitha raman": "T102",
        "meenakshi sundaram": "T103", "meenakshi": "T103", "dr. meenakshi": "T103", "dr meenakshi": "T103",
        "suresh babu": "T104", "suresh": "T104", "prof. suresh babu": "T104", "prof suresh babu": "T104",
        "vandana hegde": "T105", "vandana": "T105", "dr. vandana hegde": "T105", "dr vandana hegde": "T105",
        "radhakrishnan": "T106", "dr. radhakrishnan": "T106", "dr radhakrishnan": "T106",
        "ramesh varma": "T107", "prof. ramesh varma": "T107", "prof ramesh varma": "T107",
        "harish natarajan": "T108", "harish": "T108", "dr. harish natarajan": "T108", "dr harish natarajan": "T108",
        "pooja nair": "T109", "pooja": "T109", "prof. pooja nair": "T109", "prof pooja nair": "T109",
        "vijayaraghavan": "T110", "col. vijayaraghavan": "T110", "col vijayaraghavan": "T110",
    }
    for name, tid in staff_names.items():
        if re.search(r"\b" + re.escape(name) + r"\b", q_low):
            is_3rd = bool(not session_user_id or tid != session_user_id.upper())
            return tid, True, is_3rd, name.title()

    # Fall back to session user_id
    clean = session_user_id.strip() if session_user_id else ""
    is_stf = clean.upper().startswith("T") or clean.lower().startswith("staff")
    return clean, is_stf, False, None


def _opening_evidence(opening: dict) -> str:
    return json.dumps({key: opening[key] for key in (
        "opening_id", "company_name", "role_title", "min_cgpa", "min_attendance",
        "eligible_departments", "required_skills", "preferred_skills", "ctc", "location", "deadline",
    )})


def _match_evidence(match: dict) -> str:
    return json.dumps({key: match[key] for key in (
        "student_id", "name", "gpa", "attendance_percentage", "department",
        "matched_skills", "missing_skills", "eligibility_flags",
    )})


def answer_personal_query(question: str, user_id: str) -> Tuple[str, Optional[Dict], float]:
    """
    Lookup over relational SQLite records, including:
    1. Student recommendations for specific company opening roles (Anti-Random Selection)
    2. Student personalized company opening recommendations (Skill-to-Role matching)
    3. User's OWN personal academic and faculty records.
    Always runs fresh from SQLite database — never cached.
    Returns (answer_str, source_dict, confidence_float).
    """
    q_clean = question.strip()
    q_lower = q_clean.lower()

    # ══════════════════════════════════════════════════════════════════════════
    # PLACEMENT FEATURE: Corporate Job Postings Search (from postings.csv)
    # ══════════════════════════════════════════════════════════════════════════
    is_job_postings_search = (
        any(k in q_lower for k in ["job posting", "job postings", "external jobs", "industry postings", "corporate postings", "find jobs", "search jobs"])
        or (("postings for" in q_lower or "jobs for" in q_lower or "postings at" in q_lower or "openings at" in q_lower)
            and not any(k in q_lower for k in ["for me", "roles for me", "suggest student", "who matches", "suggest candidates"]))
    )
    if is_job_postings_search:
        STOPWORDS = {"what", "are", "is", "available", "show", "me", "tell", "any", "the", "for", "with", "postings", "posting", "jobs", "job", "find", "search", "list", "openings", "there"}
        words = [w for w in re.findall(r"\b[a-zA-Z0-9#\+\.]+\b", q_lower) if w not in STOPWORDS and len(w) > 1]
        try:
            if words:
                conditions = []
                params = []
                for w in words:
                    conditions.append("(company LIKE ? OR job_title LIKE ? OR job_skills LIKE ?)")
                    params.extend([f"%{w}%", f"%{w}%", f"%{w}%"])
                where_clause = " AND ".join(conditions)
                sql = f"SELECT job_title, company, job_location, job_level, job_type, job_skills, job_link FROM job_postings WHERE {where_clause} LIMIT 5"
                job_rows = db_manager.execute_query(sql, tuple(params), fetch="all")
            else:
                job_rows = db_manager.execute_query("SELECT job_title, company, job_location, job_level, job_type, job_skills, job_link FROM job_postings LIMIT 5", fetch="all")

            if job_rows:
                lines = [
                    f"### 💼 Verified Corporate Job Postings ({len(job_rows)} matching opportunities)",
                    "Indexed from the institutional industry talent exchange:\n"
                ]
                for r in job_rows:
                    skills_preview = r['job_skills'][:140] + ("..." if len(r['job_skills']) > 140 else "") if r.get('job_skills') else "Not specified"
                    lines.append(
                        f"• **{r['job_title']}** at **{r['company']}**\n"
                        f"  - **Location:** {r['job_location']} | **Level:** {r['job_level']} | **Type:** {r['job_type']}\n"
                        f"  - **Key Skills:** {skills_preview}\n"
                        f"  - **Application Link:** [View Job]({r['job_link']})\n"
                    )
                source = {
                    "record_id": "job_postings:search",
                    "snippet": f"Found {len(job_rows)} corporate postings matching '{' '.join(words)}' in job_postings table.",
                }
                return "\n".join(lines), source, 0.95
            else:
                return f"No corporate job postings found matching '{' '.join(words)}' in the database.", None, 0.90
        except Exception as e:
            print(f"[SQL Engine] Job postings error: {e}")

    # ══════════════════════════════════════════════════════════════════════════
    # PLACEMENT FEATURE: Skill Gap Learning Roadmap Generator
    # ══════════════════════════════════════════════════════════════════════════
    clean_id = user_id.strip() if user_id else ""
    is_roadmap_query = any(k in q_lower for k in [
        "roadmap", "learning path", "how to prepare for", "study plan for", "skill gap roadmap",
        "prepare for google", "prepare for microsoft", "prepare for amazon", "how to prepare"
    ])
    if is_roadmap_query:
        active_sid = clean_id
        target_co = "Google"
        for c in ["Google", "Microsoft", "Amazon", "Zoho", "Bosch", "L&T", "TCS", "Razorpay"]:
            if c.lower() in q_lower:
                target_co = c
                break
        roadmap = generate_personalized_skill_roadmap(active_sid, target_role_or_company=target_co)
        if "error" not in roadmap:
            lines = [
                f"### 🗺️ Phased Technical Preparation Roadmap for **{roadmap['target_company']}** ({roadmap['target_role']})",
                f"Candidate: **{roadmap['student_name']}** (`{roadmap['student_id']}`) | Current Match Alignment: **{roadmap['current_match_score']}%**\n",
            ]
            for p in roadmap["roadmap_phases"]:
                lines.append(f"#### 📅 {p['phase']}")
                lines.append(f"• **Focus Skills:** {', '.join(p['focus_skills'])}")
                for act in p["action_items"]:
                    lines.append(f"  - {act}")
                lines.append(f"• 🎯 **Milestone Project:** *{p['milestone_project']}*\n")
            lines.append("💡 *Guidance: Once you complete Phase 1 projects, retake the AMYPO Skill Quiz to update your verified profile badge.*")
            source = {
                "record_id": f"student:{active_sid}:roadmap:{target_co.lower()}",
                "snippet": f"Personalized 8-week skill bridge roadmap for {roadmap['student_name']} targeting {target_co}.",
            }
            return "\n".join(lines), source, 0.98

    # ══════════════════════════════════════════════════════════════════════════
    # PLACEMENT FEATURE: Interview Pass Probability Index
    # ══════════════════════════════════════════════════════════════════════════
    is_interview_prob = any(k in q_lower for k in [
        "interview probability", "pass probability", "chances of getting hired", "chance of clearing",
        "selection odds", "readiness index", "interview readiness"
    ])
    if is_interview_prob:
        active_sid = clean_id
        target_co = "Google"
        for c in ["Google", "Microsoft", "Amazon", "Zoho", "Bosch", "L&T", "TCS", "Razorpay"]:
            if c.lower() in q_lower:
                target_co = c
                break
        readiness = calculate_interview_readiness_index(active_sid, opening_id_or_company=target_co)
        if "error" not in readiness:
            f_comp = readiness["component_factors"]
            lines = [
                f"### 🎯 Interview Readiness Score: **{readiness['company']}**",
                f"Candidate: **{readiness['student_name']}** (`{readiness['student_id']}`) | Target Role: *{readiness['role']}*\n",
                f"• **Readiness Score:** **{readiness['readiness_score_pct']}%**",
                f"• **Readiness Classification:** **{readiness['readiness_level']}**\n",
                f"**Mathematical Component Breakdown:**",
                f"• Verified Skill Fit Factor: **{f_comp['skill_fit_score']}%** (45% weight)",
                f"• Technical Quiz Mastery Index: **{str(f_comp['quiz_mastery_pct']) + '%' if f_comp['quiz_mastery_pct'] is not None else 'No attempts'}** (25% weight)",
                f"• Cumulative CGPA Factor: **{f_comp['academic_cgpa']:.2f} / 10.0** (20% weight)",
                f"• Institutional Attendance Factor: **{f_comp['attendance_pct']}%** (10% weight)\n",
                f"💡 *Formula: Inputs are weighted by skill fit (45), quiz mastery (25), CGPA (20), and attendance (10). Missing quiz history is omitted and the other weights are normalized.*",
            ]
            source = {
                "record_id": f"student:{active_sid}:readiness:{target_co.lower()}",
                "snippet": f"Interview readiness score {readiness['readiness_score_pct']}% for {readiness['student_name']} at {target_co}.",
            }
            return "\n".join(lines), source, 0.98

    # ══════════════════════════════════════════════════════════════════════════
    # PLACEMENT FEATURE 1: Student Suggestions for Specific Company Opening Roles
    # ══════════════════════════════════════════════════════════════════════════
    is_suggest_students_for_opening = (
        any(
            k in q_lower
            for k in [
                "suggest student", "suggest students", "recommend student", "recommend students",
                "candidates for", "students for", "who matches", "who is suitable for",
                "who should we select", "selection for company", "skill and role get match",
                "best match for", "who should be selected", "students eligible for",
                "student suggestion for specific opening", "student suggestion", "student suggestions"
            ]
        ) or (
            any(comp in q_lower for comp in ["google", "microsoft", "amazon", "zoho", "bosch", "l&t", "tcs", "razorpay"])
            and any(w in q_lower for w in ["student", "students", "candidate", "candidates", "recommend", "suggest", "select", "hire"])
            and not any(w in q_lower for w in ["prepare", "roadmap", "probability", "readiness", "for me", "role for me", "job for me"])
        )
    )

    if is_suggest_students_for_opening:
        result = suggest_students_for_opening(q_clean, top_n=3)
        opening = result.get("opening")
        matches = result["matched_students"]
        if opening and matches:
            source = {
                "record_id": f"placement:opening:{opening['opening_id']}",
                "snippet": _opening_evidence(opening),
                "related": [
                    {"record_id": f"student:{match['student_id']}:placement_profile",
                     "snippet": _match_evidence(match)} for match in matches
                ],
            }
            return format_student_suggestions_for_chat(result), source, 0.98
        return None, None, 0.0

    # ══════════════════════════════════════════════════════════════════════════
    # PLACEMENT FEATURE 2: Personalized Role Suggestions for the Student
    # ══════════════════════════════════════════════════════════════════════════
    is_student_role_suggestion = any(
        k in q_lower
        for k in [
            "role for me", "roles for me", "job for me", "jobs for me", "company for me", "companies for me",
            "opening for me", "openings for me", "match my skills", "match my profile",
            "where should i apply", "which company should i apply", "what roles can i apply",
            "suggest company", "suggest companies", "recommend openings", "recommend jobs",
            "placement match", "roles matching my skills", "roles match my skills",
            "companies am i eligible", "companies can i apply"
        ]
    )

    asks_eligibility = bool(re.search(r"\b(eligible|qualify|can i apply)\b", q_lower))
    if asks_eligibility and not is_student_role_suggestion:
        opening = get_company_opening_by_id_or_keyword(q_clean)
        student = get_student_skills_profile(clean_id) if opening and clean_id else None
        if student:
            match = calculate_candidate_match(student, opening)
            verdict = "Meets the recorded academic and department cutoffs" if match["is_fully_eligible"] else "; ".join(match["eligibility_flags"])
            gaps = ", ".join(match["missing_required_skills"]) or "None recorded"
            answer = f"**{opening['company_name']} — {opening['role_title']}**\n\n{verdict}.\n\nRequired skill gaps: {gaps}."
            return answer, {
                "record_id": f"placement:opening:{opening['opening_id']}",
                "snippet": _opening_evidence(opening),
                "related": [{"record_id": f"student:{student['student_id']}:placement_profile",
                             "snippet": _match_evidence(match)}],
            }, 0.98

    if is_student_role_suggestion:
        result = suggest_openings_for_student(clean_id, top_n=4)
        if result.get("student") and result["recommended_openings"]:
            student = result["student"]
            opening_ids = {entry["opening_id"] for entry in result["recommended_openings"]}
            openings = [opening for opening in get_all_company_openings() if opening["opening_id"] in opening_ids]
            return format_role_suggestions_for_chat(result), {
                "record_id": f"student:{student['student_id']}:placement_matches",
                "snippet": json.dumps({key: student[key] for key in ("student_id", "name", "gpa", "attendance_percentage", "all_skills")}),
                "related": [{"record_id": f"placement:opening:{opening['opening_id']}",
                             "snippet": _opening_evidence(opening)} for opening in openings],
            }, 0.98
        return None, None, 0.0

    # ══════════════════════════════════════════════════════════════════════════
    # PLACEMENT FEATURE 3: List All Active Corporate Openings
    # ══════════════════════════════════════════════════════════════════════════
    if any(k in q_lower for k in ["all company openings", "list openings", "what companies are hiring", "placement openings", "campus drives", "active openings", "list company roles", "show all openings", "all openings"]):
        openings = get_all_company_openings()
        if openings:
            lines = [
                "### 🏢 Active Campus Placement Openings (AMYPO Career Center)",
                "To maximize selection chances and prevent wasted quotas, apply to roles matching your primary skills:\n"
            ]
            for op in openings:
                lines.append(
                    f"• **{op['company_name']}** — *{op['role_title']}* (`{op['opening_id']}`)\n"
                    f"  - **Package:** {op['ctc']} | **Location:** {op['location']} | **Vacancies:** {op['positions_open']}\n"
                    f"  - **Required Skills:** {', '.join(op['required_skills'])}\n"
                    f"  - **Cutoff:** Min CGPA {op['min_cgpa']} | Attendance {op['min_attendance']}%\n"
                    f"  - **Deadline:** {op['deadline']}"
                )
            source = {
                "record_id": "placement:openings:directory",
                "snippet": f"Directory of {len(openings)} verified corporate placement openings at AMYPO Institute.",
            }
            return "\n".join(lines), source, 0.95

    # ══════════════════════════════════════════════════════════════════════════
    # QUIZ & TALENT EVALUATION FEATURE: Interactive Quiz Asking & Score Queries
    # ══════════════════════════════════════════════════════════════════════════
    if any(k in q_lower for k in ["quiz", "quizzes", "test my skill", "test my skills", "skill assessment", "quiz me", "start a quiz"]):
        from app.quiz_engine import get_available_quiz_topics, get_student_quiz_history
        sid = user_id.strip() if user_id else "U101"
        history = get_student_quiz_history(sid)
        topics = get_available_quiz_topics()

        lines = [
            "### 📝 Student Interactive Quiz & Skill Assessment System",
            "Test your technical accuracy in core computer science, engineering, and placement stacks. Verified scores feed directly into the Placement Matcher to showcase your skills to top companies:\n",
            "**Available Assessment Tracks:**"
        ]
        for t in topics:
            lines.append(f"• **{t['title']}** (`{t['topic_key']}`) — *{t['category']}* [{t['total_questions']} Questions]")
            lines.append(f"  - {t['description']}")

        if history.get("talent_badges"):
            lines.append("\n**Your Current Verified Skill Badges:**")
            for b in history["talent_badges"]:
                lines.append(f"• 🏅 **{b['title']}**: {b['best_score_pct']}% [{b['mastery_level']}]")

        lines.append("\n👉 *Click the **'Skill Quiz'** button in the header bar or ask `Start quiz on DBMS` to begin your assessment.*")

        source = {
            "record_id": "quiz:assessment:system",
            "snippet": f"Interactive quiz system offering {len(topics)} technical assessment tracks with verified score logging.",
        }
        return "\n".join(lines), source, 0.98

    # ══════════════════════════════════════════════════════════════════════════
    # EXAM TIMETABLE & SCHEDULE QUERY
    # ══════════════════════════════════════════════════════════════════════════
    is_exam_query = (
        not any(att_k in q_lower for att_k in ["attendance", "attendane", "attendence", "classes attended"])
        and (
            any(k in q_lower for k in [
                "exam schedule", "exam timetable", "exam dates", "when is my exam", "exam date",
                "timetable", "exam hall", "when is the exam", "examination schedule",
                "exam slot", "exam timing", "end sem timetable", "exam session"
            ]) or ("exam" in q_lower and any(c in q_lower for c in ["cs501", "cs502", "cs503", "cs504", "hs101", "ec501", "me501", "dbms", "tamil", "dsp", "thermal", "networks", "operating systems", "algorithms"]))
        )
    )

    if is_exam_query:
        search_kw = ""
        for code in ["CS501", "CS502", "CS503", "CS504", "HS101", "EC501", "ME501"]:
            if code.lower() in q_lower:
                search_kw = code
                break
        if not search_kw:
            for kw in ["dbms", "database", "operating systems", "algorithms", "networks", "tamil", "signal", "dsp", "thermal"]:
                if kw in q_lower:
                    search_kw = kw
                    break

        exams = get_exam_schedule(search_kw)
        if exams:
            lines = [
                "### 📅 Official Semester Examination Timetable",
                f"Verified records from Institutional Exam Cell ({len(exams)} scheduled session{'s' if len(exams) > 1 else ''}):\n"
            ]
            for ex in exams:
                lines.append(
                    f"• **{ex['course_code']}** ({ex['course_name']}):\n"
                    f"  - **Date & Session:** {ex['exam_date']} | {ex['exam_time']} ({ex['session']})\n"
                    f"  - **Venue:** {ex['venue']}"
                )
            lines.append("\n⚠️ *Reminder: All candidates must be seated 15 minutes prior to session commencement with verified hall tickets.*")
            source = {
                "record_id": f"exam_schedule:{search_kw or 'all'}",
                "snippet": f"Exam Timetable: {len(exams)} courses scheduled. First exam: {exams[0]['course_code']} on {exams[0]['exam_date']} at {exams[0]['venue']}.",
            }
            return "\n".join(lines), source, 0.98

    # ══════════════════════════════════════════════════════════════════════════
    # DETERMINISTIC ENTITY RESOLUTION (Student/Staff differentiation)
    # ══════════════════════════════════════════════════════════════════════════
    target_id, is_likely_staff, is_third_party, matched_name = resolve_entity_from_query(question, user_id)

    if not target_id:
        return (
            "User ID was not provided. Please supply your Student ID (e.g. U101) or Staff ID (e.g. T101) to access your personal academic records.",
            None,
            0.0,
        )

    clean_id = target_id
    staff_record = None
    student_record = None

    if is_likely_staff:
        staff_record = get_staff_record(clean_id)
        if not staff_record:
            student_record = get_student_record(clean_id)
    else:
        student_record = get_student_record(clean_id)
        if not student_record:
            staff_record = get_staff_record(clean_id)

    # ══════════════════════════════════════════════════════════════════════════
    # Staff / Faculty Persona
    # ══════════════════════════════════════════════════════════════════════════
    if staff_record:
        record = staff_record
        q = question.lower()
        field = "profile"
        value = ""

        if any(k in q for k in ["email", "mail", "contact"]) and any(k in q for k in ["specialization", "research", "domain", "expertise"]):
            field = "email_and_specialization"
            if is_third_party:
                answer = (
                    f"{record['name']}'s registered faculty institutional email is **{record['email']}** "
                    f"and registered specialization is **{record['specialization']}** (Department of {record['department']})."
                )
            else:
                answer = (
                    f"Your registered faculty institutional email is **{record['email']}** "
                    f"and your registered specialization is **{record['specialization']}** (Department of {record['department']})."
                )
            value = f"{record['email']} | {record['specialization']}"

        elif any(k in q for k in ["office", "room", "cabin", "location", "desk"]):
            field = "office"
            val = record["office"]
            if is_third_party:
                answer = f"{record['name']}'s faculty office is located at {val} ({record['department']})."
            else:
                answer = f"Your faculty office is located at {val} ({record['department']})."
            value = val

        elif any(k in q for k in ["role", "designation", "position", "title"]):
            field = "role"
            val = record["role"]
            if is_third_party:
                answer = f"{record['name']}'s official designation is {val} in the Department of {record['department']}."
            else:
                answer = f"Your current official designation is {val} in the Department of {record['department']}."
            value = val

        elif any(k in q for k in ["department", "branch"]):
            field = "department"
            val = record["department"]
            if is_third_party:
                answer = f"{record['name']} is appointed to the Department of {val} as {record['role']}."
            else:
                answer = f"You are appointed to the Department of {val} as {record['role']}."
            value = val

        elif any(k in q for k in ["specialization", "research", "domain", "expertise"]):
            field = "specialization"
            val = record["specialization"]
            if is_third_party:
                answer = f"{record['name']}'s registered area of specialization is: {val}."
            else:
                answer = f"Your registered area of specialization and research is: {val}."
            value = val

        elif any(k in q for k in ["email", "mail", "contact"]):
            field = "email"
            val = record["email"]
            if is_third_party:
                answer = f"{record['name']}'s registered faculty institutional email address is {val}."
            else:
                answer = f"Your registered faculty institutional email address is {val}."
            value = val

        elif any(k in q for k in ["course", "courses", "subject", "subjects", "teach", "teaching", "classes", "lectures"]):
            field = "courses_taught"
            courses = get_courses_taught_by_staff(record["name"])
            if courses:
                lines = [
                    f"• {c['course_code']}: {c['course_name']} ({c['credits']} credits, Sem {c['semester']} {c['department']})"
                    for c in courses
                ]
                intro = f"{record['name']} is listed as instructor for {len(courses)} active course(s):" if is_third_party else f"You are listed as instructor for {len(courses)} active course(s):"
                answer = intro + "\n" + "\n".join(lines)
                value = ", ".join(c["course_code"] for c in courses)
            else:
                intro = f"{record['name']} currently has no course sections mapped in the active term database." if is_third_party else f"You currently have no course sections mapped under '{record['name']}' in the active term database."
                answer = intro
                value = "none"

        elif any(k in q for k in ["attendance", "present", "absent", "gpa", "cgpa", "fee", "dues", "tuition"]):
            # Student-only queries asked with staff persona
            field = "profile"
            if is_third_party:
                answer = (
                    f"As a faculty member ({record['name']}, {record['role']}), student academic metrics "
                    f"such as semester attendance, CGPA, and student fee ledger do not apply to this profile. "
                    f"Faculty office is {record['office']}."
                )
            else:
                answer = (
                    f"As a faculty member ({record['name']}, {record['role']}), student academic metrics "
                    f"such as semester attendance, CGPA, and student fee ledger do not apply to your profile. "
                    f"Your faculty office is {record['office']}."
                )
            value = f"{record['role']} ({record['office']})"

        elif any(k in q for k in ["name", "who am i", "my id", "identity"]):
            field = "name"
            if is_third_party:
                answer = f"{record['name']} is a faculty member with Staff ID {record['staff_id']} ({record['role']})."
            else:
                answer = f"Your name is {record['name']} and your Staff ID is {record['staff_id']} ({record['role']})."
            value = record["name"]

        else:
            # Full Staff Profile Summary
            field = "profile"
            value = f"{record['name']} (ID: {record['staff_id']})"
            intro = f"Here is the faculty profile summary for {record['name']} (ID: {record['staff_id']}):" if is_third_party else "Here is your faculty profile summary:"
            answer = (
                f"{intro}\n"
                f"• Name: {record['name']} (ID: {record['staff_id']})\n"
                f"• Department: {record['department']}\n"
                f"• Designation: {record['role']}\n"
                f"• Office: {record['office']}\n"
                f"• Specialization: {record['specialization']}\n"
                f"• Email: {record['email']}"
            )

        source = {
            "record_id": f"staff:{record['staff_id']}:{field}",
            "snippet": f"{record['name']} (Staff) — {field.replace('_', ' ')}: {value}",
        }
        return answer, source, 0.95

    # ══════════════════════════════════════════════════════════════════════════
    # Student Persona
    # ══════════════════════════════════════════════════════════════════════════
    if student_record:
        record = student_record
        q = question.lower()
        field = "profile"
        value = ""

        clean_num = re.sub(r"\D", "", str(record["student_id"]))
        is_tp = bool(
            is_third_party
            or "candidate" in q
            or f"student {record['student_id']}".lower() in q
            or f"student #{record['student_id']}".lower() in q
            or (clean_num and re.search(r"\b" + clean_num + r"\b", q))
        )
        pronoun = f"{record['name']}'s" if is_tp else "Your"
        subj_pronoun = f"{record['name']} is" if is_tp else "You are"
        has_pronoun = f"{record['name']} has" if is_tp else "You have"

        # Leave Percentage & Absences Query
        is_leave_query = any(k in q for k in [
            "leave", "leaves", "leave percentage", "absent percentage", "absent days",
            "days absent", "missed classes", "sessions missed", "how many leaves",
            "my leave", "my leaves", "leave record", "absences"
        ])
        if is_leave_query:
            field = "leave_percentage"
            att_val = record["attendance_percentage"]
            leave_pct = round(max(0.0, 100.0 - att_val), 2)
            subject_records = get_student_subject_attendance(record["student_id"])

            lines = []
            total_missed = 0
            total_sessions = 0
            if subject_records:
                for s in subject_records:
                    missed = max(0, s["total"] - s["attended"])
                    total_missed += missed
                    total_sessions += s["total"]
                    s_leave_pct = round(100.0 - s["attendance"], 1)
                    lines.append(f"• **{s['course_code']}** ({s['course_name']}): {missed} sessions missed out of {s['total']} ({s_leave_pct}% leave rate)")

            breakdown_str = ("\n\n**Course-wise Leave Breakdown:**\n" + "\n".join(lines)) if lines else ""
            summary_str = f" Across registered courses, you have missed {total_missed} out of {total_sessions} scheduled sessions." if total_sessions > 0 else ""

            answer = (
                f"{pronoun} current overall leave percentage is **{leave_pct}%** "
                f"(attendance is **{att_val}%** in Semester {record.get('semester', 'unrecorded')}, {record['department']}).{summary_str}{breakdown_str}\n\n"
                f"{'✅ Your leave rate is safely below the maximum 25% threshold (satisfies 75% attendance rule).' if leave_pct <= 25.0 else '⚠️ Your leave rate exceeds the 25% allowance; please monitor remaining sessions closely.'}"
            )
            value = f"{leave_pct}% leave"
            source = {
                "record_id": f"student:{record['student_id']}:{field}",
                "snippet": f"{record['name']} (Student) — leave percentage: {value}",
            }
            return answer, source, 0.98

        # Semester & Exam Eligibility Evaluation
        is_eligibility_query = any(k in q for k in [
            "eligible for semester", "eligibility for semester", "can i write exam", "can i write semester",
            "am i eligible", "am i detained", "exam eligibility", "semester eligibility", "eligible for exams",
            "eligible for the semester", "allowed to write exams", "hall ticket eligibility", "exam clearance"
        ])
        if is_eligibility_query:
            field = "exam_eligibility"
            att_val = record["attendance_percentage"]
            pending = record.get("pending_dues", 0)
            backlogs = record.get("backlogs")
            if backlogs is None:
                return None, None, 0.0
            is_att_eligible = att_val >= 75.0
            is_fee_eligible = pending == 0
            overall_eligible = is_att_eligible and is_fee_eligible

            subject_records = get_student_subject_attendance(record["student_id"])
            subject_lines = [
                f"• {s['course_code']} ({s['course_name']}): {s['attendance']}% ({s['attended']}/{s['total']} sessions) — {'✅ Eligible' if s['attendance'] >= 75.0 else '⚠️ Shortage (Condonation required)'}"
                for s in (subject_records or [])
            ]
            sub_block = ("\n\n**Course Attendance Status:**\n" + "\n".join(subject_lines)) if subject_lines else ""

            if overall_eligible:
                answer = (
                    f"✅ **Yes, {subj_pronoun.lower()} fully eligible to appear for the Semester examinations.**\n\n"
                    f"• **Attendance Eligibility:** {pronoun} cumulative attendance is **{att_val}%**, safely above the mandatory 75% institutional cutoff.\n"
                    f"• **Financial Clearance:** Semester tuition fees are completely settled with **Rs. 0 pending dues**.\n"
                    f"• **Academic Registration:** Enrolled in Semester {record.get('semester', 'unrecorded')} ({record['department']}, Section {record.get('section', 'unrecorded')}) with CGPA {record['gpa']:.2f}."
                    f"{sub_block}"
                )
            else:
                reasons = []
                if not is_att_eligible:
                    reasons.append(f"Attendance shortage: {att_val}% is below the mandatory 75% requirement (medical condonation required).")
                if not is_fee_eligible:
                    reasons.append(f"Outstanding tuition fee balance of Rs. {pending:,}.")
                answer = (
                    f"⚠️ **Attention: Currently Pending Requirements for Semester Examination Eligibility**\n\n"
                    + "\n".join(f"• {r}" for r in reasons) +
                    f"\n\nDepartment: {record['department']}, Semester {record.get('semester', 'unrecorded')} | CGPA: {record['gpa']:.2f}."
                    f"{sub_block}\n\n"
                    f"💡 *Action Required: Contact your faculty mentor ({record['mentor']}) or the Dean's Office to resolve pending clearances before hall ticket issuance.*"
                )
            value = "Eligible" if overall_eligible else "Shortage/Hold"
            source = {
                "record_id": f"student:{record['student_id']}:{field}",
                "snippet": f"{record['name']} (Student) — semester exam eligibility: {value} (Attendance: {att_val}%, Fees: {record.get('fees_status', 'N/A')})",
            }
            return answer, source, 0.98

        # Student Strengths & Core Competencies
        is_strengths_query = any(k in q for k in [
            "strength", "strengths", "strong areas", "what am i good at", "my capabilities",
            "tell me my strengths", "what are my strengths", "my forte", "core competencies",
            "what are my best", "my achievements"
        ])
        if is_strengths_query:
            field = "strengths"
            sk_profile = get_student_skills_profile(record["student_id"])
            p_skills = ", ".join(sk_profile["primary_skills"]) if sk_profile else "Computer Science Fundamentals"
            subject_records = get_student_subject_attendance(record["student_id"])
            top_subject = max(subject_records, key=lambda s: s["attendance"]) if subject_records else None

            top_sub_line = f"• **Academic Focus:** Demonstrates highest consistency in **{top_subject['course_code']}** ({top_subject['course_name']}) at **{top_subject['attendance']}%** attendance." if top_subject else ""
            coding_line = f"• **Coding & Analytical Competency:** Coding skill rating of **{record.get('coding_skill_score', record.get('coding_skills', 8.5))}/100**." if "coding_skill_score" in record or "coding_skills" in record else ""

            answer = (
                f"### 🌟 Academic & Technical Strengths Overview for **{record['name']}** (`{record['student_id']}`)\n\n"
                f"Based on your verified institutional academic and placement database records, here are your standout strengths:\n\n"
                f"• **Academic Performance:** Strong cumulative CGPA of **{record['gpa']:.2f} / 10.00** in {record['department']} (Semester {record.get('semester', 'unrecorded')}).\n"
                f"{top_sub_line}\n"
                f"• **Technical Skill Stack:** Verified expertise in **{p_skills}**.\n"
                f"{coding_line}\n"
                f"• **Institutional Discipline:** Consistent overall attendance of **{record['attendance_percentage']}%** (satisfies mandatory 75% cutoff) with fees cleared in full.\n\n"
                f"💡 *Recommendation: Leverage your {p_skills.split(',')[0] if p_skills else 'programming'} skills for upcoming campus placement drives and technical symposiums.*"
            )
            value = f"CGPA {record['gpa']:.2f}, Tech: {p_skills}"
            source = {
                "record_id": f"student:{record['student_id']}:{field}",
                "snippet": f"{record['name']} (Student) — verified strengths: {value}",
            }
            return answer, source, 0.98

        if record.get("record_source") != "students":
            unavailable_fields = {
                "fees_status": ("fee", "tuition", "dues", "outstanding balance"),
                "email": ("email", "mail address"),
                "mentor": ("mentor", "advisor"),
                "hostel_details": ("hostel", "residence", "room"),
                "semester": ("semester", "registered courses", "my classes"),
            }
            if any(key not in record and any(term in q for term in terms)
                   for key, terms in unavailable_fields.items()):
                return None, None, 0.0

        is_attendance_recovery = any(k in q for k in ["how many classes", "need to attend", "reach 75", "reach 80", "reach 85", "classes to attend", "safe to miss", "how many can i miss", "attendance recovery", "classes needed"])
        if is_attendance_recovery:
            field = "attendance_recovery"
            target = 85.0 if "85" in q else (80.0 if "80" in q else 75.0)
            recovery_data = calculate_attendance_recovery(record["student_id"], target_pct=target)
            if recovery_data:
                lines = [
                    f"• **{r['course_code']}** ({r['course_name']}): Current {r['current_pct']}% ({r['classes_attended']}/{r['total_classes']})\n"
                    f"  👉 *{r['diagnostic_summary']}*"
                    for r in recovery_data
                ]
                answer = (
                    f"### 📊 Attendance Recovery Diagnostic (Target: {target}% Threshold)\n"
                    f"Student: **{record['name']}** (`{record['student_id']}`) | Overall Attendance: **{record['attendance_percentage']}%**\n\n"
                    + "\n".join(lines)
                    + f"\n\n💡 *Action Plan: Maintain 100% attendance in listed shortage courses to prevent semester examination condonation disqualification.*"
                )
                value = f"Attendance recovery calculated for target {target}%"
            else:
                answer = f"Attendance diagnostic records not found for {record['student_id']}."
                value = "none"

        elif any(k in q for k in ["attendance", "attendane", "attendence", "atendance", "attndance", "present", "absent", "classes attended"]):
            field = "attendance_percentage"
            val = record.get("attendance_percentage")
            if val is None:
                return None, None, 0.0
            subject_records = get_student_subject_attendance(record["student_id"])

            # Check if specific course requested
            specific_course = None
            if subject_records:
                for s in subject_records:
                    c_code = s["course_code"].lower()
                    c_name = s["course_name"].lower()
                    if re.search(r"\b" + re.escape(c_code) + r"\b", q) or c_name in q:
                        specific_course = s
                        break
                    if "dbms" in q and "cs501" in c_code:
                        specific_course = s
                        break
                    if ("signals" in q or "signal" in q) and "204" in c_code:
                        specific_course = s
                        break
                    if "distributed" in q and "301" in c_code:
                        specific_course = s
                        break

            requested_codes = re.findall(r"\b[a-z]{2,8}\d{2,5}\b", q)
            if requested_codes and not specific_course:
                return None, None, 0.0

            if specific_course:
                s = specific_course
                answer = (
                    f"{pronoun} attendance in **{s['course_code']}** ({s['course_name']}) "
                    f"is **{s['attendance']}%** ({s['attended']}/{s['total']} sessions attended). {s['status']}"
                )
                value = f"{s['course_code']}: {s['attendance']}%"
            elif any(k in q for k in ["all", "subject", "subjects", "course", "courses", "each", "breakdown"]) and subject_records:
                lines = [
                    f"• {s['course_code']} ({s['course_name']}): {s['attendance']}% ({s['attended']}/{s['total']} classes attended) — {s['status']}"
                    for s in subject_records
                ]
                intro = f"Here is {record['name']}'s subject-wise attendance breakdown" if is_tp else "Here is your subject-wise attendance breakdown"
                answer = (
                    f"{intro} for Semester {record.get('semester', 'unrecorded')} "
                    f"({record['department']}, Section {record.get('section', 'unrecorded')}):\n"
                    + "\n".join(lines)
                    + f"\n\nOverall Cumulative Attendance: {val}%"
                )
                value = f"{val}% across {len(subject_records)} subjects"
            elif subject_records:
                lines = [
                    f"• {s['course_code']} ({s['course_name']}): {s['attendance']}% ({s['attended']}/{s['total']} attended) — {s['status']}"
                    for s in subject_records
                ]
                answer = (
                    f"{pronoun} current overall attendance is {val}% in Semester {record.get('semester', 'unrecorded')} "
                    f"({record['department']}, Section {record.get('section', 'unrecorded')}).\n\n"
                    f"**Subject-wise Records:**\n" + "\n".join(lines)
                )
                value = f"{val}% across {len(subject_records)} subjects"
            else:
                answer = (
                    f"{pronoun} current overall attendance is {val}% in Semester {record.get('semester', 'unrecorded')} "
                    f"({record['department']}, Section {record.get('section', 'unrecorded')})."
                )
                value = f"{val}%"

        # Placement Status & Salary Package Query
        elif any(k in q for k in ["placement status", "placed", "placement", "salary", "package", "lpa", "offer", "job offer", "annual package"]):
            field = "placement_status"
            status = record.get("placement_status")
            if status is None:
                return None, None, 0.0
            pkg = record.get("salary_package_lpa", 0.0)
            is_placed = str(status).strip().lower() == "placed" or (isinstance(pkg, (int, float)) and pkg > 0)
            if is_placed:
                pkg_str = f" with a verified compensation package of **{pkg} LPA**" if pkg > 0 else ""
                answer = f"✅ {subj_pronoun} **Placed**{pkg_str} (Branch: {record['department']}, CGPA: {record['gpa']:.2f})."
            else:
                b_str = f" | Active Backlogs: {record.get('backlogs', 0)}" if 'backlogs' in record else ""
                answer = f"ℹ️ {subj_pronoun} currently **{status}** (Branch: {record['department']}, CGPA: {record['gpa']:.2f}{b_str})."
            value = f"{status} ({pkg} LPA)" if pkg else status

        # Backlogs Query
        elif any(k in q for k in ["backlog", "backlogs", "arrear", "arrears", "pending subjects", "failed subjects"]):
            field = "backlogs"
            backlogs = record.get("backlogs")
            if backlogs is None:
                return None, None, 0.0
            standing = "✅ Clear academic record with zero active backlogs." if backlogs == 0 else f"⚠️ Active backlog count is {backlogs}; student should complete remedial courses to maximize placement clearance."
            answer = f"{has_pronoun} **{backlogs} active backlog(s)** (Department: {record['department']}, CGPA: {record['gpa']:.2f})."
            value = str(backlogs)

        # Technical Competency, Coding Skill Scores & Aptitude
        elif any(k in q for k in ["coding skill", "coding skills", "coding score", "aptitude score", "aptitude test", "logical reasoning", "mock interview", "communication score", "soft skill"]):
            field = "technical_scores"
            if "coding_skill_score" in record:
                answer = (
                    f"{pronoun} verified technical & aptitude evaluation scores:\n"
                    f"• **Coding Skill Score:** **{record['coding_skill_score']:.2f} / 100**\n"
                    f"• **Aptitude Score:** **{record['aptitude_score']:.2f} / 100**\n"
                    f"• **Logical Reasoning Score:** **{record['logical_reasoning_score']:.2f} / 100**\n"
                    f"• **Communication Score:** **{record['communication_skill_score']:.2f} / 100**\n"
                    f"• **Mock Interview Score:** **{record['mock_interview_score']:.2f} / 100**\n"
                    f"• **GitHub Repositories:** {record.get('github_repos', 0)} | **LinkedIn Connections:** {record.get('linkedin_connections', 0)}"
                )
                value = f"Coding {record['coding_skill_score']:.1f}, Aptitude {record['aptitude_score']:.1f}"
            elif "coding_skills" in record:
                answer = (
                    f"{pronoun} evaluation metrics:\n"
                    f"• **Coding Skills Rating:** **{record['coding_skills']} / 10.0**\n"
                    f"• **Communication Skills:** **{record['communication_skills']} / 10.0**\n"
                    f"• **Aptitude Test Score:** **{record['aptitude_test_score']}**\n"
                    f"• **Soft Skills Rating:** **{record['soft_skills_rating']} / 10.0**"
                )
                value = f"Coding {record['coding_skills']}, Aptitude {record['aptitude_test_score']}"
            else:
                sk_profile = get_student_skills_profile(record["student_id"])
                p_skills = ", ".join(sk_profile["primary_skills"]) if sk_profile else "Not specified"
                answer = f"Coding proficiency for {record['name']}: Primary stack includes {p_skills}."
                value = p_skills

        # Practical Experience: Internships, Projects, Certifications, Hackathons
        elif any(k in q for k in ["internship", "internships", "project count", "projects count", "certifications count", "hackathon", "hackathons"]):
            field = "practical_experience"
            internships = record.get("internships_count", record.get("internships", 0))
            projects = record.get("projects_count", record.get("projects", 0))
            certs = record.get("certifications_count", record.get("certifications", 0))
            hackathons = record.get("hackathons_participated", 0)
            h_line = f"• **Hackathons Participated:** {hackathons}\n" if "hackathons_participated" in record else ""
            answer = (
                f"{has_pronoun} completed the following verified experiential work:\n"
                f"• **Internships:** {internships} internship(s)\n"
                f"• **Projects:** {projects} project(s)\n"
                f"• **Certifications:** {certs} certification(s)\n"
                f"{h_line}"
                f"Department: {record['department']} | Academic Standing: CGPA {record['gpa']:.2f}"
            )
            value = f"{internships} internships, {projects} projects, {certs} certs"

        elif any(k in q for k in ["project gpa", "target gpa", "target cgpa", "simulate gpa", "gpa goal", "how much sgpa", "what sgpa", "reach 8.5", "reach 9", "reach 8.0"]):
            field = "gpa_projection"
            m = re.search(r"(\d+(?:\.\d+)?)", q)
            target_gpa = float(m.group(1)) if m and float(m.group(1)) <= 10.0 and float(m.group(1)) >= 5.0 else 8.5
            proj = calculate_gpa_projection(record["student_id"], target_cgpa=target_gpa)
            if proj:
                answer = (
                    f"### 📈 Academic GPA Goal Projection Simulator\n"
                    f"Student: **{record['name']}** (`{record['student_id']}`) | Current CGPA: **{record['gpa']:.2f}**\n\n"
                    f"• **Target CGPA:** {proj['target_cgpa']:.2f}\n"
                    f"• **Upcoming Semester Credits:** {proj['next_sem_credits']} credits\n"
                    f"• **Required SGPA in Next Sem:** **{proj['required_sgpa']} / 10.0**\n"
                    f"• **Feasibility Rating:** {proj['feasibility_assessment']}\n\n"
                    f"{'✅ Highly attainable with steady academic performance.' if proj['is_feasible'] else '⚠️ Target is mathematically demanding within a single semester; consider a multi-semester ramp plan.'}"
                )
                value = f"Target {target_gpa}: required SGPA {proj.get('required_sgpa')}"
            else:
                answer = f"Could not compute GPA projection for {record['student_id']}."
                value = "none"

        elif any(k in q for k in ["gpa", "cgpa", "grade point", "sgpa", "grade", "marks", "score"]):
            field = "gpa"
            val = record["gpa"]
            if is_tp:
                answer = f"{record['name']}'s current cumulative GPA is {val:.2f} ({record['department']}, Semester {record.get('semester', 'unrecorded')})."
            else:
                answer = f"Your current cumulative GPA is {val:.2f} ({record['department']})."
            value = str(val)

        elif any(k in q for k in ["fee", "dues", "tuition", "balance", "payment", "pending"]):
            field = "fees_status"
            val = record["fees_status"]
            pending = record["pending_dues"]
            pronoun = f"{record['name']}'s" if is_third_party else "Your"
            subj_pronoun = f"{record['name']} has" if is_third_party else "You have"
            if pending > 0:
                answer = f"{pronoun} fee status is: {val}. Outstanding balance: Rs. {pending:,}."
            else:
                answer = f"{pronoun} fee status is: {val}. {subj_pronoun} no outstanding dues."
            value = val

        elif any(k in q for k in ["department", "branch", "major", "stream"]):
            field = "department"
            val = record["department"]
            pronoun = f"{record['name']} is" if is_third_party else "You are"
            answer = f"{pronoun} enrolled in the Department of {val} (Semester {record.get('semester', 'unrecorded')}, Section {record.get('section', 'unrecorded')})."
            value = val

        elif any(k in q for k in ["mentor", "advisor", "counselor", "guide", "faculty advisor"]):
            field = "mentor"
            val = record["mentor"]
            pronoun = f"{record['name']}'s" if is_third_party else "Your"
            answer = f"{pronoun} assigned faculty mentor/advisor is {val}."
            value = val

        elif any(k in q for k in ["hostel", "room", "accommodation", "stay", "bus route", "day scholar"]):
            field = "hostel_details"
            val = record["hostel_details"]
            pronoun = f"{record['name']}'s" if is_third_party else "Your"
            answer = f"{pronoun} accommodation/transit details: {val}."
            value = val

        elif any(k in q for k in ["email", "mail", "contact"]):
            field = "email"
            val = record["email"]
            pronoun = f"{record['name']}'s" if is_third_party else "Your"
            answer = f"{pronoun} registered institutional email address is {val}."
            value = val

        elif any(k in q for k in ["course", "courses", "subject", "subjects", "registered courses", "enrolled courses", "classes"]):
            field = "courses"
            courses = get_enrolled_courses(record["department"], record["semester"])
            pronoun = f"{record['name']} is" if is_third_party else "You are"
            if courses:
                lines = [
                    f"• {c['course_code']}: {c['course_name']} ({c['credits']} credits) — Instructor: {c['instructor']}"
                    for c in courses
                ]
                answer = (
                    f"{pronoun} registered for {len(courses)} courses in Semester {record.get('semester', 'unrecorded')} "
                    f"({record['department']}):\n" + "\n".join(lines)
                )
                value = ", ".join(c["course_code"] for c in courses)
            else:
                answer = f"No courses found for Semester {record.get('semester', 'unrecorded')} ({record['department']})."
                value = "none"

        elif any(k in q for k in ["semester", "term", "year", "current semester"]):
            field = "semester"
            sem = record["semester"]
            academic_year = (sem + 1) // 2
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(academic_year, "th")
            pronoun = f"{record['name']} is" if is_third_party else "You are"
            answer = f"{pronoun} currently in Semester {sem} ({academic_year}{suffix} Year, Section {record.get('section', 'unrecorded')}) of {record['department']}."
            value = str(sem)

        elif any(k in q for k in ["skill", "skills", "tech stack", "technologies", "project", "projects", "certifications", "certification", "placement profile"]):
            field = "skills"
            sk_profile = get_student_skills_profile(record["student_id"])
            if sk_profile:
                p_skills = ", ".join(sk_profile["primary_skills"])
                s_skills = ", ".join(sk_profile["secondary_skills"]) if sk_profile["secondary_skills"] else "None specified"
                certs = ", ".join(sk_profile["certifications"]) if sk_profile["certifications"] else "None"
                projs = ", ".join(sk_profile["projects"]) if sk_profile["projects"] else "None"
                header = f"registered technical skill & placement profile for {record['name']} ({record['student_id']}):" if is_third_party else f"your registered technical skill & placement profile ({record['name']} - {record['student_id']}):"
                answer = (
                    f"Here is {header}\n"
                    f"• **Primary Tech Stack:** {p_skills}\n"
                    f"• **Secondary Tools:** {s_skills}\n"
                    f"• **Verified Projects:** {projs}\n"
                    f"• **Certifications:** {certs}\n"
                    f"• **Target Domain:** {sk_profile['preferred_role']}\n"
                    f"• **Placement Status:** {sk_profile['placement_status']}\n\n"
                    f"💡 *Tip: Ask 'Which company roles match my skills?' to see matched campus openings without wasting applications.*"
                )
                value = p_skills
            else:
                answer = f"No specialized skills profile found for {record['name']}."
                value = "none"

        elif any(k in q for k in ["name", "who am i", "my id", "roll number", "identity"]):
            field = "name"
            if is_tp:
                answer = f"The student record matches {record['name']} (Student ID: {record['student_id']}, {record['department']})."
            else:
                answer = f"Your name is {record['name']} and your Student ID is {record['student_id']}."
            value = record["name"]

        elif any(k in q for k in ["profile", "details", "info", "record", "summary", "about me", "for me", "my", "who am i", "my name", "show me", "my data", "tell me about myself", "everything"]) or is_tp or (user_id and len(q.split()) <= 2):
            # Full comprehensive student record summary
            field = "profile"
            table_name = record.get("record_source", "students")
            if "degree" in record and "coding_skills" in record:
                intro = f"Here is the verified student evaluation record for {record['name']} (ID: {record['student_id']}):" if is_tp else "Here is your verified student evaluation summary:"
                pkg_line = f"• Placement Standing: **{record['placement_status']}**" + (f" ({record.get('salary_package_lpa', 0)} LPA)\n" if record.get('salary_package_lpa', 0) > 0 else "\n")
                answer = (
                    f"{intro}\n"
                    f"• Name: {record['name']} (Student ID: {record['student_id']})\n"
                    f"• Program: {record['degree']} in {record['department']}\n"
                    f"• Academic Standing: CGPA **{record['gpa']:.2f}** | Backlogs: **{record['backlogs']}**\n"
                    f"{pkg_line}"
                    f"• Skill Ratings: Coding **{record['coding_skills']}/10.0** | Communication **{record['communication_skills']}/10.0** | Aptitude Score **{record['aptitude_test_score']}**\n"
                    f"• Practical Record: {record.get('internships_count', 0)} Internships, {record.get('projects_count', 0)} Projects, {record.get('certifications_count', 0)} Certifications"
                )
                value = f"{record['name']} (ID: {record['student_id']})"
            elif "coding_skill_score" in record:
                intro = f"Here is the verified student record for {record['name']} (ID: {record['student_id']}):" if is_tp else "Here is your verified student profile summary:"
                pkg_line = f"• Placement Standing: **{record['placement_status']}**" + (f" ({record.get('salary_package_lpa', 0)} LPA)\n" if record.get('salary_package_lpa', 0) > 0 else "\n")
                answer = (
                    f"{intro}\n"
                    f"• Name: {record['name']} (Student ID: {record['student_id']})\n"
                    f"• Department/Branch: {record['department']} ({record.get('section', 'unrecorded')})\n"
                    f"• Academic Standing: CGPA **{record['gpa']:.2f}** | Attendance: **{record['attendance_percentage']:.2f}%** | Backlogs: **{record['backlogs']}**\n"
                    f"{pkg_line}"
                    f"• Technical Competency: Coding Score **{record['coding_skill_score']:.1f}/100** | Aptitude **{record['aptitude_score']:.1f}/100**\n"
                    f"• Practical Experience: {record['internships_count']} Internships, {record['projects_count']} Projects, {record['certifications_count']} Certifications, {record['hackathons_participated']} Hackathons\n"
                    f"• Professional Presence: {record['github_repos']} GitHub Repos, {record['linkedin_connections']} LinkedIn Connections\n"
                )
                value = f"{record['name']} (ID: {record['student_id']})"
            else:
                intro = f"Here is the student profile summary for {record['name']} (ID: {record['student_id']}):" if is_tp else "Here is your student profile summary:"
                answer = (
                    f"{intro}\n"
                    f"• Name: {record['name']} (ID: {record['student_id']})\n"
                    f"• Department: {record['department']} (Semester {record.get('semester', 'unrecorded')}, Section {record.get('section', 'unrecorded')})\n"
                    f"• Academic Standing: CGPA {record['gpa']:.2f} | Attendance: {record['attendance_percentage']}%\n"
                    f"• Fee Status: {record['fees_status']}\n"
                    f"• Faculty Mentor: {record['mentor']}\n"
                    f"• Accommodation: {record['hostel_details']}\n"
                    f"• Email: {record['email']}"
                )
                value = f"{record['name']} (ID: {record['student_id']})"
        else:
            # Query did not match any personal student/staff field and is not a profile request
            return None, None, 0.0

        source = {
            "record_id": f"student:{record['student_id']}:{field}",
            "snippet": f"Verified Student Database [{db_manager.active_dialect.upper()}] — Table: {record.get('record_source', 'students')} | {record['name']} (ID: {record['student_id']}) — {field.replace('_', ' ')}: {value}",
        }
        if field in {"attendance_percentage", "attendance_recovery"}:
            course_rows = get_student_subject_attendance(record["student_id"])
            if course_rows:
                source["snippet"] += " | Sessions: " + ", ".join(
                    f"{course['course_code']} {course['attended']}/{course['total']}" for course in course_rows
                )
        return answer, source, 0.98

    # If neither was found:
    return (
        f"No record was found for student ID '{clean_id}' in the database. "
        "Please verify the Student ID (e.g. 1, 1048, 15202, U101) or Staff ID (e.g. T101) or contact the administration.",
        None,
        0.0,
    )
