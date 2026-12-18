PRAGMA foreign_keys = ON;

-- Rules the data was generated with. The policy knowledge base must state the same values.
CREATE TABLE academic_rules (
  rule_key    TEXT PRIMARY KEY,
  rule_value  TEXT NOT NULL,
  description TEXT NOT NULL
);

CREATE TABLE grade_scale (
  grade       TEXT PRIMARY KEY,
  min_total   INTEGER NOT NULL,
  max_total   INTEGER NOT NULL,
  grade_point INTEGER NOT NULL,
  is_pass     INTEGER NOT NULL CHECK (is_pass IN (0,1))
);

CREATE TABLE branches (
  branch_code TEXT PRIMARY KEY,   -- same codes as placement.db criteria_branches.branch
  branch_name TEXT NOT NULL,
  stream      TEXT NOT NULL
);

CREATE TABLE students (
  student_id                 TEXT PRIMARY KEY,   -- also the API user_id, e.g. 2023CSE001
  full_name                  TEXT NOT NULL,
  email                      TEXT NOT NULL UNIQUE,
  branch_code                TEXT NOT NULL REFERENCES branches(branch_code),
  admission_year             INTEGER NOT NULL,
  batch_year                 INTEGER NOT NULL,   -- graduation year
  current_semester           INTEGER NOT NULL CHECK (current_semester BETWEEN 1 AND 8),
  section                    TEXT NOT NULL,
  tenth_pct                  REAL NOT NULL,
  twelfth_pct                REAL NOT NULL,
  education_gap_years        INTEGER NOT NULL DEFAULT 0,
  cgpa                       REAL,               -- derived from results (passed courses)
  credits_earned             INTEGER,            -- derived
  current_arrears            INTEGER NOT NULL DEFAULT 0,  -- derived: courses whose latest attempt failed
  history_arrears            INTEGER NOT NULL DEFAULT 0,  -- derived: courses ever failed, cleared or not
  current_sem_attendance_pct REAL,               -- derived: overall, current semester so far
  placement_status           TEXT NOT NULL CHECK (placement_status IN
                             ('Not Yet Eligible','Registered','Placed','Opted Out')),
  data_source                TEXT NOT NULL DEFAULT 'synthetic-illustrative'
);

CREATE TABLE skills (   -- mirror of placement.db skills; same IDs, keep in sync
  skill_id   TEXT PRIMARY KEY,
  skill_name TEXT NOT NULL UNIQUE,
  category   TEXT NOT NULL
);

CREATE TABLE courses (
  course_code TEXT PRIMARY KEY,
  course_name TEXT NOT NULL,
  branch_code TEXT REFERENCES branches(branch_code),   -- NULL = common to all branches
  semester    INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 8),
  credits     INTEGER NOT NULL CHECK (credits > 0),
  course_type TEXT NOT NULL CHECK (course_type IN ('Theory','Lab','Project','Training'))
);

CREATE TABLE course_skills (   -- which placement skills a course builds
  course_code TEXT NOT NULL REFERENCES courses(course_code),
  skill_id    TEXT NOT NULL REFERENCES skills(skill_id),
  PRIMARY KEY (course_code, skill_id)
);

CREATE TABLE results (
  student_id     TEXT NOT NULL REFERENCES students(student_id),
  course_code    TEXT NOT NULL REFERENCES courses(course_code),
  semester       INTEGER NOT NULL,
  academic_year  TEXT NOT NULL,
  exam_session   TEXT NOT NULL,
  attempt_no     INTEGER NOT NULL CHECK (attempt_no BETWEEN 1 AND 3),
  attempt_type   TEXT NOT NULL CHECK (attempt_type IN ('Regular','Arrear')),
  internal_marks INTEGER NOT NULL CHECK (internal_marks BETWEEN 0 AND 40),
  external_marks INTEGER NOT NULL CHECK (external_marks BETWEEN 0 AND 60),
  total_marks    INTEGER NOT NULL CHECK (total_marks BETWEEN 0 AND 100),
  grade          TEXT NOT NULL REFERENCES grade_scale(grade),
  grade_point    INTEGER NOT NULL,
  result         TEXT NOT NULL CHECK (result IN ('Pass','Fail')),
  PRIMARY KEY (student_id, course_code, attempt_no)
);

CREATE TABLE semester_summary (
  student_id         TEXT NOT NULL REFERENCES students(student_id),
  semester           INTEGER NOT NULL,
  sgpa               REAL,
  credits_registered INTEGER NOT NULL,
  credits_earned     INTEGER NOT NULL,
  pending_arrears    INTEGER NOT NULL,
  PRIMARY KEY (student_id, semester)
);

CREATE TABLE attendance (
  student_id       TEXT NOT NULL REFERENCES students(student_id),
  course_code      TEXT NOT NULL REFERENCES courses(course_code),
  semester         INTEGER NOT NULL,
  classes_held     INTEGER NOT NULL CHECK (classes_held > 0),
  classes_attended INTEGER NOT NULL,
  attendance_pct   REAL NOT NULL,
  as_of_date       TEXT NOT NULL,
  PRIMARY KEY (student_id, course_code, semester),
  CHECK (classes_attended BETWEEN 0 AND classes_held)
);

CREATE TABLE student_skills (
  student_id TEXT NOT NULL REFERENCES students(student_id),
  skill_id   TEXT NOT NULL REFERENCES skills(skill_id),
  level      INTEGER NOT NULL CHECK (level BETWEEN 1 AND 3),   -- 1 basic, 2 working, 3 strong
  source     TEXT NOT NULL CHECK (source IN ('Coursework','Certification','Project','Internship','Hackathon')),
  evidence   TEXT NOT NULL,
  PRIMARY KEY (student_id, skill_id)
);

-- Offers from placement.db drives. role_id / company_id / drive_id point into placement.db.
CREATE TABLE placement_offers (
  offer_id     TEXT PRIMARY KEY,
  student_id   TEXT NOT NULL REFERENCES students(student_id),
  drive_id     TEXT NOT NULL,
  company_id   TEXT NOT NULL,
  company_name TEXT NOT NULL,
  role_id      TEXT NOT NULL,
  role_title   TEXT NOT NULL,
  category     TEXT NOT NULL,
  ctc_lpa      REAL NOT NULL,
  offer_date   TEXT NOT NULL,
  offer_status TEXT NOT NULL CHECK (offer_status IN ('Accepted','Superseded'))
);

CREATE TABLE timetable (   -- current semester, one grid per branch + batch + section
  branch_code TEXT NOT NULL REFERENCES branches(branch_code),
  batch_year  INTEGER NOT NULL,
  section     TEXT NOT NULL,
  day_of_week TEXT NOT NULL,
  period_no   INTEGER NOT NULL CHECK (period_no BETWEEN 1 AND 8),
  start_time  TEXT NOT NULL,
  end_time    TEXT NOT NULL,
  course_code TEXT REFERENCES courses(course_code),
  activity    TEXT NOT NULL,
  slot_type   TEXT NOT NULL,
  room        TEXT NOT NULL,
  PRIMARY KEY (branch_code, batch_year, section, day_of_week, period_no)
);

CREATE TABLE exam_schedule (   -- upcoming exams for the current semester
  branch_code TEXT NOT NULL REFERENCES branches(branch_code),
  batch_year  INTEGER NOT NULL,
  semester    INTEGER NOT NULL,
  course_code TEXT NOT NULL REFERENCES courses(course_code),
  exam_type   TEXT NOT NULL CHECK (exam_type IN ('Internal Assessment 2','End Semester','End Semester Practical')),
  exam_date   TEXT NOT NULL,
  session     TEXT NOT NULL CHECK (session IN ('FN','AN')),
  start_time  TEXT NOT NULL,
  end_time    TEXT NOT NULL,
  PRIMARY KEY (branch_code, batch_year, semester, course_code, exam_type)
);

CREATE INDEX idx_students_branch_batch ON students(branch_code, batch_year);
CREATE INDEX idx_students_status       ON students(placement_status);
CREATE INDEX idx_courses_branch_sem    ON courses(branch_code, semester);
CREATE INDEX idx_results_student       ON results(student_id, semester);
CREATE INDEX idx_results_course        ON results(course_code);
CREATE INDEX idx_attendance_student    ON attendance(student_id, semester);
CREATE INDEX idx_studentskills_skill   ON student_skills(skill_id);
CREATE INDEX idx_offers_student        ON placement_offers(student_id);
CREATE INDEX idx_offers_company        ON placement_offers(company_id);
CREATE INDEX idx_exams_group           ON exam_schedule(branch_code, batch_year, semester);

CREATE VIEW v_student_profile AS
SELECT s.student_id, s.full_name, s.email, s.branch_code, b.branch_name, s.batch_year,
       s.current_semester, s.section, s.cgpa, s.credits_earned, s.current_arrears, s.history_arrears,
       s.current_sem_attendance_pct, s.tenth_pct, s.twelfth_pct, s.education_gap_years, s.placement_status
FROM students s JOIN branches b ON b.branch_code = s.branch_code;

CREATE VIEW v_current_attendance AS
SELECT a.student_id, a.course_code, c.course_name, c.course_type,
       a.classes_held, a.classes_attended, a.attendance_pct, a.as_of_date,
       CASE
         WHEN a.attendance_pct >= (SELECT CAST(rule_value AS REAL) FROM academic_rules WHERE rule_key = 'min_attendance_pct')
           THEN 'Eligible'
         WHEN a.attendance_pct >= (SELECT CAST(rule_value AS REAL) FROM academic_rules WHERE rule_key = 'condonation_floor_pct')
           THEN 'Condonation Required'
         ELSE 'Detained'
       END AS exam_eligibility
FROM attendance a
JOIN students s ON s.student_id = a.student_id AND s.current_semester = a.semester
JOIN courses  c ON c.course_code = a.course_code;

CREATE VIEW v_student_timetable AS
SELECT s.student_id, t.day_of_week, t.period_no, t.start_time, t.end_time,
       t.activity, t.course_code, t.slot_type, t.room
FROM students s
JOIN timetable t ON t.branch_code = s.branch_code AND t.batch_year = s.batch_year AND t.section = s.section;

CREATE VIEW v_student_skill_matrix AS
SELECT ss.student_id, sk.skill_name, sk.category, ss.level, ss.source, ss.evidence
FROM student_skills ss JOIN skills sk ON sk.skill_id = ss.skill_id;

CREATE VIEW v_placement_outcomes AS
SELECT o.offer_id, o.student_id, s.full_name, s.branch_code, s.cgpa,
       o.company_name, o.role_title, o.category, o.ctc_lpa, o.offer_date, o.offer_status
FROM placement_offers o JOIN students s ON s.student_id = o.student_id;
