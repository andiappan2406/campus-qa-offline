"""Build an indexed, read-only context database from the three supplied snapshots."""

from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from tempfile import mkstemp
from threading import Lock

DATABASES = {
    "student": "Student Database/student.db",
    "placement": "Placement Database/placement.db",
    "knowledge": "Academic Policies -  Database/knowledge.db",
}


def _uri(path: Path) -> str:
    return path.resolve().as_uri() + "?mode=ro"


SCHEMA_VERSION = 4
_BUILD_LOCK = Lock()

# Keep reusable facts in related tables. Policy text and placement requirements
# are stored once and linked by the original citation and role identifiers.
_MATERIALIZE = """
    CREATE TABLE student_profile AS
    SELECT p.*, s.admission_year, s.data_source
    FROM academic.v_student_profile p JOIN academic.students s USING (student_id);
    CREATE UNIQUE INDEX profile_by_student ON student_profile(student_id);

    CREATE TABLE semester_summary AS SELECT * FROM academic.semester_summary;
    CREATE UNIQUE INDEX semester_by_student ON semester_summary(student_id, semester);

    CREATE TABLE v_current_attendance AS
    SELECT a.*, c.credits FROM academic.v_current_attendance a JOIN academic.courses c USING (course_code);
    CREATE UNIQUE INDEX current_attendance_by_student ON v_current_attendance(student_id, course_code);

    CREATE TABLE v_student_skill_matrix AS
    SELECT s.student_id, s.skill_id, k.skill_name, k.category, s.level, s.source, s.evidence
    FROM academic.student_skills s JOIN placement.skills k USING (skill_id);
    CREATE UNIQUE INDEX skills_by_student ON v_student_skill_matrix(student_id, skill_id);

    CREATE TABLE v_placement_outcomes AS
    SELECT o.student_id, o.offer_id, o.role_id, o.company_id, o.drive_id,
           c.company_name, r.role_title, o.category, o.ctc_lpa, o.offer_date, o.offer_status,
           d.drive_date
    FROM academic.placement_offers o
    JOIN placement.job_roles r ON r.role_id = o.role_id AND r.company_id = o.company_id
    JOIN placement.companies c ON c.company_id = o.company_id
    JOIN placement.placement_drives d ON d.drive_id = o.drive_id AND d.company_id = o.company_id;
    CREATE INDEX offers_by_student ON v_placement_outcomes(student_id, offer_date DESC);

    CREATE TABLE v_role_overview AS
    SELECT r.*, e.batch_year FROM placement.v_role_overview r
    JOIN placement.eligibility_criteria e USING (role_id);
    CREATE UNIQUE INDEX role_by_id ON v_role_overview(role_id);

    CREATE TABLE role_requirements AS
    SELECT r.role_id, r.skill_id, k.skill_name, r.importance, r.min_level
    FROM placement.role_skills r JOIN placement.skills k USING (skill_id);
    CREATE UNIQUE INDEX requirements_by_role ON role_requirements(role_id, skill_id);

    CREATE TABLE role_branches AS SELECT role_id, branch FROM placement.criteria_branches;
    CREATE UNIQUE INDEX branches_by_role ON role_branches(role_id, branch);

    CREATE TABLE role_documents AS SELECT * FROM placement.role_documents;
    CREATE UNIQUE INDEX role_document_by_id ON role_documents(role_id);

    CREATE TABLE policy_sections AS SELECT * FROM knowledge.v_policy_sections;
    CREATE UNIQUE INDEX policy_by_citation ON policy_sections(parent_id);

    CREATE TABLE student_context_topics (
        topic TEXT PRIMARY KEY, citation_id TEXT NOT NULL
    );
    INSERT INTO student_context_topics VALUES
        ('exam_attendance', 'policy:attendance_policy:sec2'),
        ('placement_offers', 'policy:placement_policy:sec4');

    CREATE TABLE source_manifest (signature TEXT NOT NULL);
"""

# Store personal history and shared reference records without copying a policy
# or course definition for every student.
DETAIL_TABLES = {
    "results": ("academic", "results", "student_id, semester, course_code, attempt_no"),
    "attendance": ("academic", "attendance", "student_id, semester, course_code"),
    "courses": ("academic", "courses", "course_code"),
    "course_skills": ("academic", "course_skills", "course_code, skill_id"),
    "academic_rules": ("academic", "academic_rules", "rule_key"),
    "grade_scale": ("academic", "grade_scale", "grade"),
    "branches": ("academic", "branches", "branch_code"),
    "timetable": ("academic", "timetable", "branch_code, batch_year, section, day_of_week, period_no"),
    "exam_schedule": ("academic", "exam_schedule", "branch_code, batch_year, semester, exam_date"),
    "placement_offers": ("academic", "placement_offers", "student_id, offer_date"),
    "companies": ("placement", "companies", "company_id"),
    "placement_skills": ("placement", "skills", "skill_id"),
    "selection_rounds": ("placement", "selection_rounds", "role_id"),
    "placement_drives": ("placement", "placement_drives", "company_id"),
    "job_roles": ("placement", "job_roles", "role_id"),
    "eligibility_criteria": ("placement", "eligibility_criteria", "role_id"),
    "documents": ("knowledge", "documents", "doc_id"),
    "policy_chunks": ("knowledge", "children", "parent_id"),
}

_READ_VIEWS = """
    CREATE VIEW v_student_timetable AS
    SELECT s.student_id, t.day_of_week, t.period_no, t.start_time, t.end_time,
           t.activity, t.course_code, t.slot_type, t.room
    FROM student_profile s
    JOIN timetable t USING (branch_code, batch_year, section);

    CREATE VIEW v_student_exams AS
    SELECT s.student_id, e.course_code, e.semester, e.exam_type, e.exam_date,
           e.session, e.start_time, e.end_time
    FROM student_profile s
    JOIN exam_schedule e ON e.branch_code = s.branch_code AND e.batch_year = s.batch_year
                         AND e.semester = s.current_semester;
"""


def context_path(root: Path) -> Path:
    directory = Path(os.getenv("PS7_CONTEXT_DIRECTORY", Path(__file__).resolve().parent.parent / "data" / "context"))
    identity = hashlib.sha256(os.fsencode(root.resolve())).hexdigest()[:16]
    return directory / f"student-context-{identity}.db"


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _signature(root: Path) -> str:
    sources = {}
    for name, relative_path in DATABASES.items():
        st = (root / relative_path).stat()
        sources[name] = [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]
    return json.dumps([SCHEMA_VERSION, sources], sort_keys=True)


def _is_current(path: Path, signature: str) -> bool:
    if not path.is_file():
        return False
    try:
        with closing(sqlite3.connect(_uri(path), uri=True)) as db:
            return db.execute("SELECT signature FROM source_manifest").fetchone() == (signature,)
    except sqlite3.Error:
        return False


def ensure_context(root: Path, output: Path | None = None) -> Path:
    """Rebuild when the source files change. Readers see only complete snapshots."""
    path = output if output is not None else context_path(root)
    if path.resolve() in {(root / member).resolve() for member in DATABASES.values()}:
        raise ValueError("The output must be separate from the source databases")
    with _BUILD_LOCK:
        signature = _signature(root)
        if _is_current(path, signature):
            return path
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, name = mkstemp(prefix=".student-context-", suffix=".db", dir=path.parent)
        os.close(fd)
        temporary = Path(name)
        try:
            with closing(sqlite3.connect(temporary)) as db:
                for alias, source in (("academic", "student"), ("placement", "placement"), ("knowledge", "knowledge")):
                    db.execute(f"ATTACH DATABASE ? AS {alias}", (_uri(root / DATABASES[source]),))
                db.executescript("BEGIN;\n" + _MATERIALIZE)
                for name, (database, table, index) in DETAIL_TABLES.items():
                    db.execute(f"CREATE TABLE {name} AS SELECT * FROM {database}.{table}")
                    db.execute(f"CREATE INDEX lookup_{name} ON {name}({index})")
                for statement in _READ_VIEWS.strip().rstrip(";").split(";"):
                    db.execute(statement)
                db.execute("""
                    CREATE TABLE source_paths (
                        source_key TEXT PRIMARY KEY, relative_path TEXT NOT NULL, sha256 TEXT NOT NULL
                    )
                """)
                db.executemany("INSERT INTO source_paths VALUES (?, ?, ?)", (
                    (key, member, file_sha256(root / member)) for key, member in DATABASES.items()
                ))
                for target, source_table in (
                    ("student_profile", "academic.students"),
                    ("v_student_skill_matrix", "academic.student_skills"),
                    ("v_placement_outcomes", "academic.placement_offers"),
                    ("v_role_overview", "placement.job_roles"),
                ):
                    if db.execute(f"SELECT COUNT(*) FROM {target}").fetchone() != db.execute(
                        f"SELECT COUNT(*) FROM {source_table}"
                    ).fetchone():
                        raise sqlite3.IntegrityError(f"Context row count mismatch: {target}")
                db.execute("INSERT INTO source_manifest VALUES (?)", (signature,))
                db.commit()
            if _signature(root) != signature:
                raise sqlite3.OperationalError("The handover changed while rebuilding student context")
            os.replace(temporary, path)
            return path
        finally:
            temporary.unlink(missing_ok=True)


@contextmanager
def open_profile(path: Path):
    with closing(sqlite3.connect(_uri(path), uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only = ON")
        yield db


PERSONAL_SECTIONS = {
    "profile": ("student_profile", "student_id"),
    "semesters": ("semester_summary", "semester"),
    "current_courses": ("v_current_attendance", "course_code"),
    "attendance": ("attendance", "semester, course_code"),
    "results": ("results", "semester, course_code, attempt_no"),
    "skills": ("v_student_skill_matrix", "skill_name"),
    "offers": ("v_placement_outcomes", "offer_date DESC, offer_id"),
    "timetable": ("v_student_timetable", "day_of_week, period_no"),
    "exams": ("v_student_exams", "exam_date, start_time"),
}


def read_profile(path: Path, authenticated_roll: str, *, sections: tuple[str, ...] = ("profile",)):
    """The caller supplies the authenticated session roll, never a chat parameter."""
    roll = authenticated_roll.strip().upper()
    with open_profile(path) as db:
        if not db.execute("SELECT 1 FROM student_profile WHERE student_id = ?", (roll,)).fetchone():
            return None
        card = {}
        for section in sections:
            table, order = PERSONAL_SECTIONS[section]
            card[section] = [dict(row) for row in db.execute(
                f"SELECT * FROM {table} WHERE student_id = ? ORDER BY {order}", (roll,),
            )]
        if "offers" in sections:
            card["offer_roles"] = [dict(row) for row in db.execute("""
                SELECT r.*, d.doc_id AS citation_id FROM v_role_overview r
                JOIN role_documents d USING (role_id)
                WHERE EXISTS (SELECT 1 FROM v_placement_outcomes o WHERE o.role_id = r.role_id AND o.student_id = ?)
                ORDER BY r.role_id
            """, (roll,))]
        card["basic_policies"] = [dict(row) for row in db.execute("""
            SELECT p.parent_id AS citation_id, p.title, p.heading, p.text FROM policy_sections p
            WHERE p.parent_id IN (SELECT citation_id FROM student_context_topics)
               OR p.doc_id IN ('academic_calendar_and_timetable', 'examination_regulations')
            ORDER BY p.doc_id, p.section_no
        """)]
        card["source_paths"] = dict(db.execute("SELECT source_key, relative_path FROM source_paths"))
        return card
