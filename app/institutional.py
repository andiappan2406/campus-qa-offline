"""Read-only access to the three SQLite files supplied in the PS7 handover."""

from contextlib import contextmanager
from functools import lru_cache
import os
from pathlib import Path
import re
import sqlite3

from app.models import Source

DATABASES = {
    "student": "Student Database/student.db",
    "placement": "Placement Database/placement.db",
    "knowledge": "Academic Policies -  Database/knowledge.db",
}
STUDENT_ID = re.compile(r"\b20\d{2}[A-Z]{2,12}\d{3}\b", re.I)
ROLE_ID = re.compile(r"\bROL\d{4}\b", re.I)
COURSE_ID = re.compile(r"\b[A-Z]{2,5}\d{3}\b", re.I)
ACTIVE_REVISION = ".active-revision"
REVISIONS = ".revisions"

SCHOOL_PERCENTAGES = (
    (re.compile(r"\b(?:tenth_pct|(?:class\s+)?10th|class\s+(?:10|x)|tenth|sslc)\b", re.I),
     "tenth_pct", "10th-grade percentage"),
    (re.compile(r"\b(?:twelfth_pct|(?:class\s+)?12th|class\s+(?:12|xii)|twelfth|hsc)\b", re.I),
     "twelfth_pct", "12th-grade percentage"),
)
SCHOOL_PERCENTAGE_FIELD = re.compile(r"(?:tenth|twelfth)_pct[?.!\s]*", re.I)

STUDENT_FIELDS = (
    ("student_id", "Roll number", r"roll (?:number|no)|student id"),
    ("full_name", "Student name", r"name|who am i"),
    ("email", "Email", r"e[- ]?mail"),
    ("branch_code", "Branch code", r"(?:branch|department) code"),
    ("branch_name", "Branch", r"(?:branch|department)(?! code)"),
    ("admission_year", "Admission year", r"admission year|(?:year|when) (?:did )?i (?:join|enrol)"),
    ("batch_year", "Graduation batch", r"batch(?: year)?|graduation year"),
    ("current_semester", "Current semester", r"current semester|which semester am i in|what semester am i in"),
    ("section", "Section", r"section"),
    ("education_gap_years", "Education gap in years", r"(?:education|study|academic) gap(?: years)?"),
    ("cgpa", "CGPA", r"cgpa|gpa|cumulative grade point average"),
    ("credits_earned", "Credits earned", r"credits?(?: earned)?"),
    ("current_arrears", "Current arrears", r"(?<!history of )(?<!history )(?<!historical )(?<!past )(?<!previous )(?:arrears?|backlogs?)"),
    ("history_arrears", "History of arrears", r"(?:history|historical|past|previous) (?:of )?(?:arrears?|backlogs?)|(?:arrears?|backlog) history"),
    ("placement_status", "Placement status", r"placement status"),
    ("current_sem_attendance_pct", "Current-semester attendance", r"current semester attendance percentage"),
    ("data_source", "Record provenance", r"record provenance|data source"),
)
STUDENT_FIELD_ALIAS = re.compile(
    r"(?:tenth_pct|twelfth_pct|sgpa|credits_registered|pending_arrears|"
    + "|".join(field for field, _, _ in STUDENT_FIELDS) + r")[?.!\s]*", re.I,
)
SEMESTER_METRICS = (
    ("sgpa", "SGPA", r"sgpa|semester grade point average|gpa|grade point average"),
    ("credits_registered", "Credits registered", r"credits_registered|registered credits|credits registered"),
    ("credits_earned", "Credits earned", r"credits_earned|earned credits|credits earned|credits"),
    ("pending_arrears", "Pending arrears", r"pending_arrears|pending arrears|arrears|backlogs"),
)


def bundle_directory() -> Path | None:
    configured = os.getenv("PS7_DATABASE_BUNDLE")
    if configured == "off":
        return None
    return Path(configured) if configured else Path(__file__).resolve().parent.parent / "data" / "institutional"


def active_revision(directory: Path) -> str:
    try:
        return (directory / ACTIVE_REVISION).read_text(encoding="ascii").strip()
    except FileNotFoundError:
        return "base"


def revision_path(directory: Path, revision: str) -> Path | None:
    if revision == "base":
        root = directory
    elif re.fullmatch(r"[0-9a-f]{32}", revision):
        root = directory / REVISIONS / revision
    else:
        return None
    return root.resolve() if all((root / name).is_file() for name in DATABASES.values()) else None


def bundle_path() -> Path | None:
    directory = bundle_directory()
    if directory is None:
        return None
    try:
        return revision_path(directory, active_revision(directory))
    except (OSError, UnicodeError):
        return None


def _uri(path: Path) -> str:
    return path.resolve().as_uri() + "?mode=ro"


@contextmanager
def connect(root: Path, database: str, *, with_placement: bool = False):
    db = sqlite3.connect(_uri(root / DATABASES[database]), uri=True)
    db.row_factory = sqlite3.Row
    try:
        if with_placement:
            db.execute("ATTACH DATABASE ? AS placement", (_uri(root / DATABASES["placement"]),))
        db.execute("PRAGMA query_only = ON")
        yield db
    finally:
        db.close()


@lru_cache(maxsize=4)
def demo_students(root: Path) -> tuple[str, ...]:
    with connect(root, "student") as db:
        return tuple(row[0] for row in db.execute(
            """SELECT student_id FROM students
               WHERE student_id BETWEEN '2023CSE001' AND '2023CSE012'
                 AND data_source = 'synthetic-illustrative'
               ORDER BY student_id"""
        ))


def index_available(root: Path) -> bool:
    return all((root / name).is_file() for name in ("policy_index.faiss", "policy_metadata.json"))


@lru_cache(maxsize=4)
def _load_search(root: Path):
    from app.retrieval import DocumentRetriever

    return DocumentRetriever(
        str(root / "policy_index.faiss"), str(root / "policy_metadata.json"),
        allow_default_paths=False,
    )


def _policy_passage(db, child_id):
    return db.execute("""
        SELECT c.text AS snippet, p.text AS parent_text, p.parent_id,
               d.title || ' · ' || p.heading AS source
        FROM children c JOIN parents p USING (parent_id) JOIN documents d USING (doc_id)
        WHERE c.child_id = ?
    """, (child_id,)).fetchone()


def schedule_answer(root: Path, question: str):
    """Resolve short hours requests to a complete schedule with clock times."""
    text = question.casefold().strip(" ?.!")
    text = re.sub(r"^(?:(?:give|show|tell|provide|what is|what are|what's|when are|me|the|our) )+", "", text)
    text = re.sub(r"^(?:hours?|timings?) (?:of|for) (?:the )?(.+)$", r"\1 hours", text)
    if re.fullmatch(
        r"(?:(?:college|campus|school|class|academic) (?:working )?|working (?:day )?)"
        r"(?:hours?|timings?|time)|class periods?", text,
    ):
        section = "policy:student_faq:sec8"
    elif re.fullmatch(r"(?:central )?library (?:working |opening )?(?:hours?|timings?|time)", text):
        section = "policy:library_and_facilities_rules:sec2"
    elif re.fullmatch(r"(?:end[- ]semester )?exam(?:ination)? (?:hours?|timings?|time)", text):
        section = "policy:examination_regulations:sec4"
    else:
        return None
    with connect(root, "knowledge") as db:
        row = db.execute("SELECT text FROM parents WHERE parent_id = ?", (section,)).fetchone()
    if row and re.search(r"\b\d{1,2}:\d{2}\b", row["text"]):
        return Source(record_id=section, snippet=row["text"])
    return None


def policy_definition(root: Path, term: str):
    """Match a complete policy heading or a policy's own definition section."""
    aliases = {
        "backlog": "arrear", "backlogs": "arrear", "arrears": "arrear",
        "condonation": "condonation of shortage", "credit": "credits",
        "semester": "semesters", "internship": "internships",
        "pass marks": "passing rule", "attendance requirement": "minimum attendance",
        "cumulative grade point average": "cgpa", "semester grade point average": "sgpa",
    }
    heading = aliases.get(term, term)
    with connect(root, "knowledge") as db:
        rows = db.execute("""
            SELECT p.parent_id AS record_id, p.text AS snippet
            FROM parents p JOIN documents d USING (doc_id)
            WHERE lower(p.heading) = ?
               OR (lower(p.heading) = 'definition' AND lower(d.title) = ?)
            LIMIT 2
        """, (heading, heading + " policy")).fetchall()
    if len(rows) == 1:
        return Source(**dict(rows[0]))
    return None


def search_documents(root: Path, question: str, *, use_llm: bool = False):
    """Rank passages with the bundled index and verify citations in SQLite."""
    from app.grounding import matching_evidence
    from app.retrieval import BM25Retriever

    question = re.sub(r"\bcentral library\b", "library", question, flags=re.I)
    index = _load_search(root) if index_available(root) else None
    candidates = index.search(question, top_k=8) if index else []
    with connect(root, "knowledge") as knowledge, connect(root, "placement") as placement:
        parents = {}
        for candidate in candidates:
            record_id = candidate["record_id"]
            if record_id.startswith("placement:"):
                row = placement.execute(
                    "SELECT title AS source, text AS snippet FROM role_documents WHERE doc_id = ?",
                    (record_id,),
                ).fetchone()
                if row and matching_evidence(question, dict(row)):
                    return {**row, "record_id": record_id, "score": max(candidate["score"], 0.45)}
                continue
            row = _policy_passage(knowledge, record_id)
            if row is None:
                continue
            evidence = {
                "record_id": row["parent_id"], "source": row["source"], "snippet": row["snippet"],
                "score": max(candidate["score"], 0.45),
            }
            if matching_evidence(question, evidence):
                return evidence
            parents.setdefault(row["parent_id"], {**evidence, "snippet": row["parent_text"]})

        for evidence in parents.values():
            if matching_evidence(question, evidence):
                return evidence

        # The supplied SQLite files also contain searchable text indexes.
        terms = " OR ".join(f'"{token}"' for token in dict.fromkeys(BM25Retriever.tokenize(question))
                            if token.isalnum())
        if not terms:
            return None
        policy_hits = knowledge.execute("""
            SELECT c.child_id FROM children_fts f JOIN children c ON c.rowid = f.rowid
            WHERE children_fts MATCH ? ORDER BY rank LIMIT 12
        """, (terms,)).fetchall()
        for hit in policy_hits:
            row = _policy_passage(knowledge, hit["child_id"])
            evidence = {"record_id": row["parent_id"], "source": row["source"],
                        "snippet": row["parent_text"], "score": 0.45}
            if matching_evidence(question, evidence):
                return evidence
        for row in placement.execute("""
            SELECT d.doc_id AS record_id, d.title AS source, d.text AS snippet
            FROM role_documents_fts f JOIN role_documents d ON d.rowid = f.rowid
            WHERE role_documents_fts MATCH ? ORDER BY rank LIMIT 8
        """, (terms,)):
            if matching_evidence(question, dict(row)):
                return {**row, "score": 0.45}
        if use_llm:
            from app.grounding import _terms
            from app.llm_engine import classify_student_intent

            # Keep all substantive qualifiers, including numbers, when relaxing conversational wording.
            required = _terms(question) - {
                "get", "can", "need", "like", "want", "mean", "meaning", "define",
                "happen", "suppose", "understand", "work", "process", "could", "explain",
            }
            if not required:
                return None
            for hit in policy_hits:
                row = _policy_passage(knowledge, hit["child_id"])
                parents.setdefault(row["parent_id"], {
                    "record_id": row["parent_id"], "source": row["source"],
                    "snippet": row["parent_text"], "score": 0.45,
                })
            matches = [item for item in parents.values()
                       if required <= _terms(item["source"] + " " + item["snippet"])]
            options = {f"p{i}": item for i, item in enumerate(matches[:4])}
            if options:
                labels = {key: item["source"] + " — " + item["snippet"] for key, item in options.items()}
                choice = classify_student_intent(question, labels)
                if choice in options:
                    return {**options[choice], "full_section": True}
    return None


def _student_source(student_id: str, kind: str, text: str) -> Source:
    return Source(record_id=f"student:{student_id}:{kind}", snippet=text)


def _policy_source(db, section: str) -> Source | None:
    policy_id = f"policy:attendance_policy:{section}"
    row = db.execute("SELECT text FROM policy_sections WHERE parent_id = ?", (policy_id,)).fetchone()
    return Source(record_id=policy_id, snippet=row["text"]) if row else None


def _student_placement(db, student, role_id: str):
    role = db.execute("""
        SELECT * FROM v_role_overview WHERE role_id = ?
    """, (role_id,)).fetchone()
    if role is None:
        return None
    allowed_branches = {row[0] for row in db.execute(
        "SELECT branch FROM role_branches WHERE role_id = ?", (role_id,),
    )}
    student_id = student["student_id"]
    checks = [
        ("Graduation batch", student["batch_year"], "=", role["batch_year"]),
        ("CGPA", student["cgpa"], "≥", role["min_cgpa"]),
        ("10th marks (%)", student["tenth_pct"], "≥", role["min_10th_pct"]),
        ("12th marks (%)", student["twelfth_pct"], "≥", role["min_12th_pct"]),
        ("Current arrears", student["current_arrears"], "≤", role["max_current_arrears"]),
        ("History of arrears", student["history_arrears"], "≤", role["max_history_arrears"]),
        ("Education gap (years)", student["education_gap_years"], "≤", role["max_education_gap_years"]),
        ("Current-semester attendance (%)", student["current_sem_attendance_pct"], "≥", role["min_attendance_pct"]),
    ]
    failures = []
    recorded = [f"{label}: {value if value is not None else 'unrecorded'}" for label, value, _, _ in checks]
    for label, actual, relation, required in checks:
        if actual is None:
            failures.append(f"{label} is unrecorded")
        elif not {"=": actual == required, "≥": actual >= required, "≤": actual <= required}[relation]:
            failures.append(f"{label}: {actual} (requires {relation} {required})")
    if student["branch_code"] not in allowed_branches:
        failures.append(f"Branch {student['branch_code']} is outside the eligible branch list")
    skills = db.execute("""
        SELECT rs.skill_name, rs.importance, rs.min_level, COALESCE(ss.level, 0) AS student_level
        FROM role_requirements rs
        LEFT JOIN v_student_skill_matrix ss ON ss.skill_id = rs.skill_id AND ss.student_id = ?
        WHERE rs.role_id = ? ORDER BY rs.importance DESC, rs.skill_name
    """, (student_id, role_id)).fetchall()
    gaps = [
        f"{row['skill_name']} ({row['student_level']}/{row['min_level']})"
        for row in skills if row["importance"] == "Required" and row["student_level"] < row["min_level"]
    ]
    offers = db.execute(
        "SELECT offer_id, category FROM v_placement_outcomes WHERE student_id = ?", (student_id,),
    ).fetchall()
    category_rank = {"Mass": 1, "Regular": 2, "Dream": 3, "Super Dream": 4}
    if len(offers) >= 2:
        offer_result = "The recorded two-offer limit has been reached."
    elif offers and any(category_rank[role["category"]] <= category_rank[offer["category"]] for offer in offers):
        offer_result = "A later offer must be in a higher category than the recorded offer."
    else:
        offer_result = "The recorded offer history does not block this category."
    eligibility = "Meets the recorded academic and branch criteria." if not failures else "Academic or branch criteria not met: " + "; ".join(failures) + "."
    answer = (
        f"**{role['company_name']} · {role['role_title']} ({role_id})**\n\n{eligibility}\n\n"
        f"Required skill gaps (recorded level / minimum): {', '.join(gaps) if gaps else 'none recorded'}.\n\n"
        f"{offer_result}"
    )
    role_doc = db.execute("SELECT text FROM role_documents WHERE role_id = ?", (role_id,)).fetchone()
    sources = [_student_source(student_id, "placement_profile", ", ".join([*recorded, f"Branch: {student['branch_code']}"]))]
    if role_doc:
        sources.append(Source(record_id=f"placement:{role_id}", snippet=role_doc["text"]))
    if skills:
        sources.append(_student_source(student_id, "placement_skills", "; ".join(
            f"{row['skill_name']}: recorded level {row['student_level']}, {row['importance'].lower()} level {row['min_level']}"
            for row in skills
        )))
    sources.append(_student_source(student_id, "offers", ", ".join(
        f"{offer['offer_id']}: {offer['category']}" for offer in offers
    ) or "No offers recorded for this student."))
    rule = db.execute("""
        SELECT p.parent_id, p.text FROM policy_sections p
        JOIN student_context_topics t ON t.citation_id = p.parent_id WHERE t.topic = 'placement_offers'
    """).fetchone()
    if rule:
        sources.append(Source(record_id=rule["parent_id"], snippet=rule["text"]))
    return answer, sources, "hybrid"


def student_answer(root: Path, student_id: str, question: str):
    """Answer within the authenticated student's own records."""
    from app.student_context import connect_context

    text = question.casefold()
    role = ROLE_ID.search(question)
    personal = STUDENT_ID.search(question) or re.search(r"\b(?:my|mine|i|me)\b", text) or STUDENT_FIELD_ALIAS.fullmatch(text)
    if not personal:
        return None
    with connect_context(root) as db:
        student = db.execute("SELECT * FROM student_profile WHERE student_id = ?", (student_id,)).fetchone()
        if student is None:
            return None
        if role and re.search(r"\b(?:eligible|qualify|match|skills?|apply)\b", text):
            return _student_placement(db, student, role[0].upper())
        if re.search(r"\b(?:my (?:student |academic )?profile|my student details|my academic overview)\b", text):
            return _profile_overview(db, student)

        if SCHOOL_PERCENTAGE_FIELD.fullmatch(text) or re.search(r"\b(?:percentage|percent|marks|score)\b", text):
            school_marks = [
                (field, f"{label}: {student[field]:g}%.")
                for pattern, field, label in SCHOOL_PERCENTAGES
                if pattern.search(text) and student[field] is not None
            ]
            if school_marks:
                return (
                    "\n".join(line for _, line in school_marks),
                    [_student_source(student_id, field, line) for field, line in school_marks],
                    "personal_sql",
                )

        sem = re.search(r"\bsem(?:ester)?\.?\s*(\d+)\b|\b(\d+)(?:st|nd|rd|th)?\s+semester\b", text)
        if sem or re.search(r"\bsgpa\b|\bsemester grade point average\b|\bsemester summary\b|\b(?:credits_registered|pending_arrears|registered credits|credits registered)\b", text):
            semester = int(sem[1] or sem[2]) if sem else None
            if semester is None and re.search(r"\b(?:current|this)\s+semester\b", text):
                semester = student["current_semester"]
            if not sem and re.search(r"\b(?:previous|last|next|first|second|third)\b", text):
                return None
            metrics = [metric for metric in SEMESTER_METRICS if re.search(rf"\b(?:{metric[2]})\b", text)]
            if re.search(r"\b(?:credits_registered|registered credits|credits registered)\b", text) and not re.search(
                r"\b(?:earned|credits_earned)\b", text,
            ):
                metrics = [metric for metric in metrics if metric[0] != "credits_earned"]
            if "semester summary" in text:
                metrics = SEMESTER_METRICS
            if metrics:
                rows = db.execute("""
                    SELECT semester, sgpa, credits_registered, credits_earned, pending_arrears
                    FROM semester_summary WHERE student_id = ? AND (? IS NULL OR semester = ?)
                    ORDER BY semester
                """, (student_id, semester, semester)).fetchall()
                sources = []
                for row in rows:
                    for field, label, _ in metrics:
                        value = row[field]
                        if value is not None:
                            display = f"{value:.2f}" if field == "sgpa" else str(value)
                            line = f"Semester {row['semester']} {label}: {display}."
                            sources.append(_student_source(student_id, f"{field}:semester{row['semester']}", line))
                if not sources:
                    return None
                return "\n".join(source.snippet for source in sources), sources, "personal_sql"

        course_match = COURSE_ID.search(STUDENT_ID.sub("", question))
        course = course_match[0].upper() if course_match else None
        if re.search(r"\battendance\b|\bpercentage\s+(?:in|for)\b", text):
            current = student["current_semester"]
            target = semester if sem else None
            if re.search(r"\b(?:this|current) semester\b", text):
                target = current
            elif re.search(r"\b(?:last|previous) semester\b", text):
                target = current - 1
            eligibility = re.search(r"\b(?:eligible|eligibility|condonation|exams?|enough)\b", text)
            subject_text = re.sub(r"\b(?:(?:this|current|last|previous) semester|semester\s+\d+)\b", "", text)
            subject = re.search(r"\b(?>attendance(?: percentage)?|percentage)\s+(?:(?:in|for|of|is)\s+)?([^?]+)", subject_text.rstrip("?.! "))
            name = " ".join(re.findall(r"\w+", subject[1])) if subject and not course else ""
            if name in {"all courses", "all subjects", "in", "for", "the"} or eligibility:
                name = ""
            if not course and not name and target is None:
                target = current
            rows = db.execute("""
                SELECT a.course_code, c.course_name, a.semester, a.classes_attended, a.classes_held,
                       a.attendance_pct, v.exam_eligibility
                FROM attendance a JOIN courses c USING(course_code)
                LEFT JOIN v_current_attendance v ON v.student_id=a.student_id
                    AND v.course_code=a.course_code AND a.semester=?
                WHERE a.student_id=? AND (? IS NULL OR a.course_code=?)
                    AND (? IS NULL OR a.semester=?)
                ORDER BY a.semester DESC, a.course_code
            """, (current, student_id, course, course, target, target)).fetchall()
            if name:
                name = re.sub(r"\blab\b", "laboratory", name)
                titles = [(" ".join(re.findall(r"\w+", row["course_name"].casefold())), row) for row in rows]
                exact = [row for title, row in titles if name == title]
                partial = [row for title, row in titles if f" {name} " in f" {title} "]
                rows = exact or [row for row in partial if row["semester"] == current] or partial
                if len(rows) != 1:
                    return None
                course = rows[0]["course_code"]
            if not rows or (course and len(rows) != 1):
                return None
            historical = rows[0]["semester"] != current
            if historical and eligibility:
                return None
            citation = f"attendance:{course}" if course else "attendance"
            if historical and not course:
                citation = f"semester{target}:attendance_records"
            snippets = [
                (f"Semester {row['semester']} · " if historical else "")
                + f"{row['course_code']} {row['course_name']}: {row['classes_attended']}/{row['classes_held']} classes "
                f"({row['attendance_pct']:.2f}%)."
                for row in rows
            ]
            if re.search(r"\b(?:eligible|eligibility|condonation|exam|exams|enough)\b", text):
                sources = [_student_source(student_id, citation, "\n".join(snippets))]
                for section in ("sec2", "sec3", "sec4"):
                    source = _policy_source(db, section)
                    if source:
                        sources.append(source)
                if len(sources) != 4:
                    return None
                statuses = [
                    f"{line} Attendance status: {row['exam_eligibility']}."
                    for line, row in zip(snippets, rows, strict=True)
                ]
                return "**Course attendance against the exam policy**\n\n" + "\n".join(f"- {line}" for line in statuses), sources, "hybrid"
            overall = student["current_sem_attendance_pct"]
            answer = "\n".join(snippets)
            if not course and not historical and overall is not None:
                summary = f"Your current-semester attendance is **{overall:.2f}%**."
                if re.search(r"\bpercentage\b", text):
                    return summary, [_student_source(student_id, citation, summary)], "personal_sql"
                answer = f"{summary}\n\n{answer}"
                snippets.insert(0, f"Current-semester overall attendance: {overall:.2f}%.")
            return answer, [_student_source(student_id, citation, "\n".join(snippets))], "personal_sql"

        if re.search(r"\b(?:courses?|subjects?|classes|modules?)\b", text) and (
            re.search(r"\b(?:enrol(?:l)?(?:ed|ment)?|registered|taking)\b", text)
            or re.search(r"\bmy (?:current )?(?:courses|subjects)\b", text)
        ):
            if course or re.search(r"\b(?:previous|last|past|next|historical|all semesters)\b|\bsemester\s+\d+", text):
                return None
            rows = db.execute("""
                SELECT course_code, course_name, credits
                FROM v_current_attendance WHERE student_id = ? ORDER BY course_code
            """, (student_id,)).fetchall()
            return _list_answer(student_id, "courses", "Courses recorded this semester", [
                f"{row['course_code']} {row['course_name']}, {row['credits']} credits." for row in rows
            ])

        if re.search(r"\b(?:marks?|grades?|results?|grade points?)\b", text):
            if course is None:
                subject = re.search(r"\b(?:marks?|grades?|results?)\s+(?:in|for)\s+(?!the semester\b|sem(?:ester)?\b)([^?.!]+)", text)
                if subject:
                    name = " ".join(re.findall(r"\w+", subject[1]))
                    matches = [row[0] for row in db.execute("""
                        SELECT DISTINCT r.course_code, c.course_name
                        FROM results r JOIN courses c USING (course_code) WHERE r.student_id = ?
                    """, (student_id,)) if name and name in {" ".join(re.findall(r"\w+", part.casefold()))
                                                                for part in (row[1], row[1].rsplit(" - ", 1)[-1])}]
                    if len(matches) != 1:
                        return None
                    course = matches[0]
            attempt = re.search(r"\battempt\s+(\d+)\b", text)
            attempt_number = int(attempt[1]) if attempt else None
            rows = db.execute("""
                SELECT r.course_code, c.course_name, r.attempt_no, r.internal_marks, r.external_marks,
                       r.total_marks, r.grade, r.grade_point, r.result
                FROM results r JOIN courses c USING (course_code)
                WHERE r.student_id = ? AND (? IS NULL OR r.course_code = ?)
                AND (? IS NULL OR r.semester = ?)
                AND r.attempt_no = COALESCE(?, (SELECT MAX(r2.attempt_no) FROM results r2
                                    WHERE r2.student_id = r.student_id AND r2.course_code = r.course_code
                                      AND r2.semester = r.semester))
                ORDER BY r.semester DESC, r.course_code LIMIT ?
            """, (student_id, course, course, semester if sem else None, semester if sem else None,
                  attempt_number, -1 if sem else 12)).fetchall()
            projections = (
                ("internal_marks", r"\binternal\b", "Internal marks", "/40"),
                ("external_marks", r"\bexternal\b", "External marks", "/60"),
                ("total_marks", r"\btotal\b", "Total marks", "/100"),
                ("grade_point", r"\bgrade points?\b", "Grade points", ""),
            )
            requested = [field for field in projections if re.search(field[1], text)]
            lines = []
            for row in rows:
                heading = f"{row['course_code']} {row['course_name']}"
                if requested:
                    detail = ", ".join(f"{label}: {row[field]}{unit}" for field, _, label, unit in requested)
                else:
                    detail = f"{row['total_marks']}/100, grade {row['grade']}, {row['result']}"
                lines.append(f"{heading}: {detail} (attempt {row['attempt_no']}).")
            title = "Recorded results for the requested attempt" if attempt else "Latest recorded results"
            if sem:
                title = f"Semester {semester} results" + (f" · attempt {attempt_number}" if attempt else " · latest attempt per course")
                return _list_answer(student_id, f"results:semester{semester}", title, lines)
            return _list_answer(student_id, "results", title, lines)

        if "timetable" in text or "schedule" in text or re.search(r"\b(?:when|dates?|next|upcoming)\b.*\bexams?\b|\bmy exams\b", text):
            exams = "exam" in text
            if exams:
                rows = db.execute("""
                    SELECT course_code, exam_type, exam_date, start_time, end_time FROM v_student_exams
                    WHERE student_id = ? AND (? IS NULL OR course_code = ?) ORDER BY exam_date, start_time
                """, (student_id, course, course)).fetchall()
                lines = [f"{row['exam_date']} {row['start_time']}–{row['end_time']}: {row['course_code']} {row['exam_type']}." for row in rows]
                return _list_answer(student_id, "exam_schedule", "Recorded exam schedule", lines)
            days = re.findall(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", text)
            day = days[0] if days else None
            rows = db.execute("""
                SELECT day_of_week, start_time, end_time, activity, room FROM v_student_timetable
                WHERE student_id = ? AND (? IS NULL OR lower(day_of_week) = ?)
                ORDER BY CASE day_of_week WHEN 'Monday' THEN 1 WHEN 'Tuesday' THEN 2
                     WHEN 'Wednesday' THEN 3 WHEN 'Thursday' THEN 4 WHEN 'Friday' THEN 5 ELSE 6 END,
                     period_no
            """, (student_id, day, day)).fetchall()
            lines = [f"{row['day_of_week']} {row['start_time']}–{row['end_time']}: {row['activity']}, {row['room']}." for row in rows]
            return _list_answer(student_id, "timetable", "Recorded timetable", lines)

        if "offer" in text or "offers" in text:
            rows = db.execute("""
                SELECT offer_id, role_id, role_title, company_name, drive_date, offer_status, ctc_lpa
                FROM v_placement_outcomes WHERE student_id = ? ORDER BY offer_date DESC
            """, (student_id,)).fetchall()
            lines = [f"{row['offer_id']}: {row['company_name']} · {row['role_title']} ({row['role_id']}), {row['ctc_lpa']:g} LPA, {row['offer_status']}, drive {row['drive_date']}." for row in rows]
            if not lines:
                message = "No placement offers are recorded for your roll number."
                return message, [_student_source(student_id, "offers", message)], "personal_sql"
            return _list_answer(student_id, "offers", "Recorded placement offers", lines)

        if re.search(r"\bskills?\b", text):
            rows = db.execute("""
                SELECT skill_name, level, source FROM v_student_skill_matrix WHERE student_id = ?
                ORDER BY level DESC, skill_name
            """, (student_id,)).fetchall()
            return _list_answer(student_id, "skills", "Recorded skills", [
                f"{row['skill_name']}: level {row['level']}/3 ({row['source']})." for row in rows
            ])

        if sem:
            return None
        exact = text.rstrip("?.! ")
        matches = [field for field in STUDENT_FIELDS if field[0] == exact]
        if not matches:
            matches = [field for field in STUDENT_FIELDS if re.search(rf"\b(?:{field[2]})\b", text)]
        sources = []
        for column, label, _ in matches:
            value = student[column]
            if value is not None:
                unit = "%" if column == "current_sem_attendance_pct" else ""
                sources.append(_student_source(student_id, column, f"{label}: {value}{unit}."))
        if sources:
            return "\n".join(source.snippet for source in sources), sources, "personal_sql"
    return None



def _profile_overview(db, student):
    student_id = student["student_id"]
    profile = "\n".join(
        f"- {label}: {student[column]}{'%' if column.endswith('_pct') else ''}"
        for column, label, _ in STUDENT_FIELDS if column not in {"email", "data_source"} and student[column] is not None
    )
    profile += f"\n- 10th-grade percentage: {student['tenth_pct']:g}%\n- 12th-grade percentage: {student['twelfth_pct']:g}%"
    sources = [_student_source(student_id, "profile", profile)]
    last_semester = db.execute("""
        SELECT semester, sgpa, credits_earned FROM semester_summary
        WHERE student_id = ? AND sgpa IS NOT NULL ORDER BY semester DESC LIMIT 1
    """, (student_id,)).fetchone()
    if last_semester:
        number = last_semester["semester"]
        summary = f"Semester {number} · SGPA {last_semester['sgpa']:.2f}, credits earned {last_semester['credits_earned']}."
        sources.append(_student_source(student_id, f"sgpa:semester{number}", summary))
    for offer in db.execute("""
        SELECT offer_id, role_id, company_name, role_title, offer_status, ctc_lpa
        FROM v_placement_outcomes WHERE student_id = ? ORDER BY offer_date DESC
    """, (student_id,)):
        summary = f"{offer['company_name']} · {offer['role_title']} ({offer['role_id']}), {offer['offer_status']}, {offer['ctc_lpa']:g} LPA."
        sources.append(_student_source(student_id, f"offer:{offer['offer_id']}", summary))
        role = db.execute("SELECT doc_id, text FROM role_documents WHERE role_id = ?", (offer["role_id"],)).fetchone()
        if role:
            sources.append(Source(record_id=role["doc_id"], snippet=role["text"]))
    recorded = "\n\n".join(source.snippet for source in sources if source.record_id.startswith("student:"))
    policy_links = []
    for row in db.execute("""
        SELECT p.parent_id, p.title, p.heading, p.text
        FROM student_context_topics t JOIN policy_sections p ON p.parent_id = t.citation_id
        ORDER BY t.topic
    """):
        sources.append(Source(record_id=row["parent_id"], snippet=row["text"]))
        policy_links.append(f"- {row['title']} · {row['heading']}")
    if policy_links:
        recorded += "\n\n**Related policies**\n" + "\n".join(policy_links)
    return recorded, sources, "hybrid"


def _list_answer(student_id: str, kind: str, title: str, lines: list[str]):
    if not lines:
        return None
    evidence = "\n".join(lines)
    return f"**{title}**\n\n" + "\n".join(f"- {line}" for line in lines), [
        _student_source(student_id, kind, evidence),
    ], "personal_sql"


def public_role(root: Path, role_id: str) -> Source | None:
    with connect(root, "placement") as db:
        row = db.execute(
            "SELECT doc_id, text FROM role_documents WHERE role_id = ?", (role_id,),
        ).fetchone()
    return Source(record_id=row["doc_id"], snippet=row["text"]) if row else None


def recommend_roles(root: Path, student_id: str, limit: int):
    """Rank academically eligible roles by recorded required-skill coverage."""
    from app.student_context import connect_context

    with connect_context(root) as db:
        student = db.execute("SELECT full_name FROM student_profile WHERE student_id = ?", (student_id,)).fetchone()
        if student is None:
            return None
        roles = db.execute("""
            WITH eligible AS (
                SELECT r.role_id, r.role_title, r.company_name, r.ctc_min_lpa, r.ctc_max_lpa,
                       r.work_location, s.student_id, r.registration_deadline AS deadline
                FROM student_profile s
                JOIN v_role_overview r ON r.batch_year = s.batch_year
                WHERE s.student_id = ? AND s.cgpa >= r.min_cgpa
                    AND s.tenth_pct >= r.min_10th_pct AND s.twelfth_pct >= r.min_12th_pct
                    AND s.current_arrears <= r.max_current_arrears AND s.history_arrears <= r.max_history_arrears
                    AND s.education_gap_years <= r.max_education_gap_years
                    AND s.current_sem_attendance_pct >= r.min_attendance_pct
                    AND EXISTS (SELECT 1 FROM role_branches b
                                WHERE b.role_id = r.role_id AND b.branch = s.branch_code)
                    AND (SELECT COUNT(*) FROM v_placement_outcomes o WHERE o.student_id = s.student_id) < 2
                    AND NOT EXISTS (
                        SELECT 1 FROM v_placement_outcomes o WHERE o.student_id = s.student_id
                        AND CASE r.category WHEN 'Mass' THEN 1 WHEN 'Regular' THEN 2 WHEN 'Dream' THEN 3 ELSE 4 END
                            <= CASE o.category WHEN 'Mass' THEN 1 WHEN 'Regular' THEN 2 WHEN 'Dream' THEN 3 ELSE 4 END
                    )
            )
            SELECT eligible.*, COUNT(rs.skill_id) AS required_count,
                   SUM(CASE WHEN ss.level >= rs.min_level THEN 1 ELSE 0 END) AS matched_count
            FROM eligible
            LEFT JOIN role_requirements rs ON rs.role_id = eligible.role_id AND rs.importance = 'Required'
            LEFT JOIN v_student_skill_matrix ss ON ss.student_id = eligible.student_id AND ss.skill_id = rs.skill_id
            GROUP BY eligible.role_id
            ORDER BY 1.0 * matched_count / MAX(required_count, 1) DESC, ctc_min_lpa DESC, eligible.role_id
            LIMIT ?
        """, (student_id, max(1, min(limit, 25)))).fetchall()
        recommendations = []
        for role in roles:
            skills = db.execute("""
                SELECT rs.skill_name, rs.min_level, COALESCE(s.level, 0) AS student_level
                FROM role_requirements rs
                LEFT JOIN v_student_skill_matrix s ON s.skill_id = rs.skill_id AND s.student_id = ?
                WHERE rs.role_id = ? AND rs.importance = 'Required' ORDER BY rs.skill_name
            """, (student_id, role["role_id"])).fetchall()
            matched = [row["skill_name"] for row in skills if row["student_level"] >= row["min_level"]]
            missing = [row["skill_name"] for row in skills if row["student_level"] < row["min_level"]]
            recommendations.append({
                "opening_id": role["role_id"], "company_name": role["company_name"], "role_title": role["role_title"],
                "ctc": f"{role['ctc_min_lpa']:g}–{role['ctc_max_lpa']:g} LPA", "location": role["work_location"],
                "deadline": role["deadline"] or "Unrecorded", "required_skills": [row["skill_name"] for row in skills],
                "match_percentage": round(len(matched) * 100 / len(skills), 1) if skills else 100,
                "recommendation_tier": "Recorded comparison", "recommendation_badge": "Skill gaps" if missing else "Skills met",
                "is_fully_eligible": not missing, "eligibility_flags": [],
                "matched_skills": matched, "missing_skills": missing,
                "fit_rationale": "Academic, branch and offer rules passed. Match percentage is required-skill coverage.",
            })
        return {"student": {"student_id": student_id, "name": student["full_name"]},
                "recommended_openings": recommendations}


def list_openings(root: Path):
    """Return the role catalogue stored in placement.db."""
    with connect(root, "placement") as db:
        roles = db.execute("""
            SELECT r.*, c.company_name, e.min_cgpa, e.min_attendance_pct,
                   (SELECT MAX(d.registration_deadline) FROM placement_drives d
                    WHERE d.company_id = r.company_id) AS deadline
            FROM job_roles r JOIN companies c USING (company_id)
            JOIN eligibility_criteria e USING (role_id)
            ORDER BY r.role_id
        """).fetchall()
        skills = {}
        for row in db.execute("""
            SELECT role_id, importance, skill_name FROM role_skills JOIN skills USING (skill_id)
            ORDER BY skill_name
        """):
            skills.setdefault((row["role_id"], row["importance"]), []).append(row["skill_name"])
        branches = {}
        for row in db.execute("SELECT role_id, branch FROM criteria_branches ORDER BY branch"):
            branches.setdefault(row["role_id"], []).append(row["branch"])
    return [{
        "opening_id": row["role_id"], "company_name": row["company_name"], "role_title": row["role_title"],
        "ctc": f"{row['ctc_min_lpa']:g}–{row['ctc_max_lpa']:g} LPA", "location": row["work_location"],
        "required_skills": skills.get((row["role_id"], "Required"), []),
        "preferred_skills": skills.get((row["role_id"], "Preferred"), []),
        "eligible_departments": branches.get(row["role_id"], []),
        "min_cgpa": row["min_cgpa"], "min_attendance": row["min_attendance_pct"],
        "positions_open": row["openings"], "deadline": row["deadline"],
        "description": row["job_description"],
    } for row in roles]


def placement_eligibility(root: Path, student_id: str):
    result = recommend_roles(root, student_id, 5)
    if result is None:
        return None
    matches = result["recommended_openings"]
    from app.student_context import connect_context

    with connect_context(root) as db:
        row = db.execute("""
            SELECT cgpa, current_sem_attendance_pct, branch_code FROM student_profile WHERE student_id = ?
        """, (student_id,)).fetchone()
        policy = db.execute("""
            SELECT parent_id, text FROM policy_sections WHERE parent_id = 'policy:placement_policy:sec4'
        """).fetchone()
    profile = f"Recorded CGPA: {row['cgpa']}. Attendance: {row['current_sem_attendance_pct']}%. Branch: {row['branch_code']}."
    sources = [_student_source(student_id, "placement_profile", profile)]
    if policy:
        sources.append(Source(record_id=policy["parent_id"], snippet=policy["text"]))
    if not matches:
        summary = "No roles in the supplied placement database match your recorded academic, branch, and offer-history criteria."
    else:
        summary = "These roles match your recorded academic, branch, and offer-history criteria. Required skills vary by role."
        for match in matches:
            role = public_role(root, match["opening_id"])
            if role:
                sources.append(role)
        summary += "\n\n" + "\n".join(
            f"- {match['company_name']} · {match['role_title']} ({match['opening_id']})"
            for match in matches
        )
    return f"{summary}\n\n{profile}\n\nGive me a role ID for a check of its specific requirements.", sources, "hybrid"


def policy_deadline(root: Path, question: str):
    """Match the requested subject to a time limit in the active policy text."""
    from app.grounding import _terms

    text = question.casefold()
    if not re.search(r"\b(?:how many (?:working )?days|how long|deadline|time limit|last date|by when|within when)\b", text):
        return None
    text = re.sub(r"\bre[ -]?(?:evaluation|valuation|checking)\b", "revaluation", text)
    text = re.sub(
        r"\b(?:deadline|time limit|last date|working days|days|within|long|many|apply|applying|"
        r"application|submit|submission|need|take|time|allowed|must|should|want|request)\b", " ", text,
    )
    subject = _terms(text)
    if not subject:
        return None
    with connect(root, "knowledge") as db:
        rows = db.execute("""
            SELECT parent_id, heading, text FROM parents
            WHERE text LIKE '%within %' AND doc_id <> 'student_faq'
        """).fetchall()
    candidates = []
    for row in rows:
        heading = _terms(row["heading"])
        for sentence in re.split(r"(?<=[.!?])\s+", row["text"]):
            limit = re.search(r"\bwithin ([\w-]+ (?:working )?(?:days?|weeks?|months?))\b", sentence, re.I)
            if not limit or not subject <= heading | _terms(sentence):
                continue
            candidates.append((len(subject & heading), row, sentence, limit[1]))
    candidates.sort(key=lambda item: item[0], reverse=True)
    if not candidates or (len(candidates) > 1 and candidates[0][0] == candidates[1][0]):
        return None
    _, row, sentence, duration = candidates[0]
    answer = sentence.replace(duration, f"**{duration}**", 1)
    if sentence.startswith("A student can apply for revaluation of an end-semester answer script within "):
        answer = "Apply within " + answer.split(" within ", 1)[1] + " " + row["text"].removeprefix(sentence).strip()
    return answer, Source(record_id=row["parent_id"], snippet=row["text"])


def policy_requirements(root: Path, question: str, *, use_llm: bool):
    """Find full policy sections that cover the requested subject and conditions."""
    from difflib import get_close_matches
    from app.grounding import _terms
    from app.llm_engine import classify_student_intent

    text = question.casefold().strip(" ?!.")
    if ROLE_ID.search(text) or STUDENT_ID.search(text) or re.search(
        r"\b(?:my|mine|am i|do i qualify|can i apply|placement|job|roles?|company|companies)\b", text,
    ):
        return None
    intent_words = ("eligibility", "eligible", "criteria", "requirements", "requirement",
                    "conditions", "qualifications", "qualify", "required")
    for word in set(re.findall(r"\b[a-z]{6,}\b", text)):
        match = get_close_matches(word, intent_words, n=1, cutoff=0.88)
        if match:
            text = re.sub(rf"\b{word}\b", match[0], text)
    if not re.search(r"\b(?:" + "|".join(intent_words) + r"|how (?:can|do) (?:i|we) (?:get|earn|achieve)|what do i need)\b", text):
        return None
    subject = _terms(text) - set(intent_words) - {
        "can", "get", "earn", "achieve", "need", "meet", "receive", "obtain", "award",
    }
    if not subject:
        return None
    with connect(root, "knowledge") as db:
        sections = db.execute("""
            SELECT p.parent_id, p.heading, p.text, d.title
            FROM parents p JOIN documents d USING (doc_id) ORDER BY p.parent_id
        """).fetchall()
    candidates = []
    for section in sections:
        content = section["text"]
        if not subject <= _terms(section["heading"] + " " + content):
            continue
        if not re.search(r"\b(?:must|eligible|eligibility|awarded|requires?|only|at least|minimum|provided|qualify|can apply|may apply|above|below)\b", content, re.I):
            continue
        candidates.append(section)
    if not candidates:
        return None
    candidates.sort(key=lambda row: len(subject & _terms(row["heading"])), reverse=True)
    choices = {f"p{i}": row for i, row in enumerate(candidates[:4])}
    selected = None
    if use_llm:
        labels = {label: f"{row['heading']}: {row['text']}" for label, row in choices.items()}
        selected = choices.get(classify_student_intent(question, labels))
    if selected is None:
        if len(candidates) != 1:
            return None
        selected = candidates[0]
    return Source(record_id=selected["parent_id"], snippet=selected["text"])


def selection_rounds(root: Path, question: str):
    """Read each role's ordered hiring process, grouping identical sequences."""
    def words(value):
        return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))

    text = words(question)
    if not re.search(r"\b(?:rounds?|(?:selection|hiring|interview|recruitment) (?:process|stages?|steps?))\b", text):
        return None
    role_ids = ROLE_ID.findall(question.upper())
    with connect(root, "placement") as db:
        companies = db.execute("SELECT company_id, company_name FROM companies").fetchall()
        matches = [row for row in companies if f" {words(row['company_name'])} " in f" {text} "]
        if len(matches) > 1:
            # A subsidiary name can contain the full parent company name.
            longest = max(matches, key=lambda row: len(row["company_name"]))
            if all(words(row["company_name"]) in words(longest["company_name"]) for row in matches):
                matches = [longest]
        if not matches and not role_ids:
            tokens = set(text.split())
            matches = [row for row in companies if words(row["company_name"]).split()[0] in tokens
                       and len(words(row["company_name"]).split()[0]) >= 3]
        if len(matches) > 1 or len(role_ids) > 1 or not (matches or role_ids):
            return None
        company_id = matches[0]["company_id"] if matches else None
        requested_role = role_ids[0] if role_ids else None
        rows = db.execute("""
            SELECT c.company_name, j.role_id, j.role_title, s.round_no, s.round_type, s.description
            FROM job_roles j JOIN companies c USING (company_id)
            LEFT JOIN selection_rounds s USING (role_id)
            WHERE (? IS NULL OR j.company_id = ?) AND (? IS NULL OR j.role_id = ?)
            ORDER BY j.role_id, s.round_no
        """, (company_id, company_id, requested_role, requested_role)).fetchall()
    if not rows:
        return None
    roles = {}
    for row in rows:
        key = (row["role_id"], row["role_title"])
        rounds = roles.setdefault(key, [])
        if row["round_no"] is not None:
            rounds.append((row["round_no"], row["round_type"], row["description"]))
    named = [key for key in roles if f" {words(key[1].split(' (')[0])} " in f" {text} "]
    groups = {}
    sources = []
    company = rows[0]["company_name"]
    for role_id, title in named or roles:
        sequence = roles[role_id, title]
        groups.setdefault(tuple(sequence), []).append(title)
        details = "\n".join(f"{number}. {kind} — {description}" for number, kind, description in sequence)
        sources.append(Source(record_id=f"placement:{role_id}:selection_rounds",
                              snippet=f"{company} · {title} ({role_id})\n{details or 'No rounds recorded.'}"))
    sections = []
    for sequence, titles in groups.items():
        if not sequence:
            sections.append(f"{company} has no recorded rounds for {', '.join(titles)}.")
            continue
        count = len(sequence)
        heading = f"{company} has **{count} selection round{'s' if count != 1 else ''}** for {', '.join(titles)}."
        steps = [f"{number}. {kind} — {description}" for number, kind, description in sequence]
        sections.append("\n".join([heading, *steps]))
    return "\n\n".join(sections), sources
