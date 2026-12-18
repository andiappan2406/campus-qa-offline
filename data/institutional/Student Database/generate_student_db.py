#!/usr/bin/env python3
"""Build student.db: a SYNTHETIC student database for the AMYPO project.

It links to placement.db through:
  * skill IDs      (student_skills.skill_id  = placement.db skills.skill_id)
  * branch codes   (students.branch_code     = placement.db criteria_branches.branch)
  * eligibility    (cgpa, 10th/12th %, arrears, education gap, attendance)
  * placement      (placement_offers.role_id / company_id / drive_id)

Everything (names, marks, attendance, offers) is generated for illustration. The seed is
fixed, so re-running rebuilds the same database.

Usage:
    python3 generate_student_db.py [--placement-db PATH] [--scale 1.0] [--out student.db]
"""
import argparse
import collections
import copy
import datetime as dt
import math
import os
import random
import sqlite3
import sys

SEED = 20261112
TODAY = dt.date(2026, 11, 12)
HERE = os.path.dirname(os.path.abspath(__file__))

# batch (graduation year) -> admission year, current semester, semesters completed
BATCHES = {
    2027: dict(adm=2023, cur=7, done=6, factor=1.00),
    2028: dict(adm=2024, cur=5, done=4, factor=1.05),
    2029: dict(adm=2025, cur=3, done=2, factor=0.95),
}
SEM_PROGRESS = 0.81  # share of the current semester's classes held by TODAY
SECTION_SIZE = 60

# (code, name, stream, base intake per batch)
BRANCHES = [
    ("CSE", "Computer Science and Engineering", "Computing", 150),
    ("IT", "Information Technology", "Computing", 90),
    ("AIDS", "Artificial Intelligence and Data Science", "Computing", 120),
    ("AIML", "Artificial Intelligence and Machine Learning", "Computing", 60),
    ("CSBS", "Computer Science and Business Systems", "Computing", 60),
    ("ECE", "Electronics and Communication Engineering", "Electronics and Electrical", 120),
    ("EEE", "Electrical and Electronics Engineering", "Electronics and Electrical", 60),
    ("EIE", "Electronics and Instrumentation Engineering", "Electronics and Electrical", 30),
    ("MECH", "Mechanical Engineering", "Mechanical", 90),
    ("MECHATRONICS", "Mechatronics Engineering", "Mechanical", 30),
    ("AUTO", "Automobile Engineering", "Mechanical", 30),
    ("CIVIL", "Civil Engineering", "Civil", 60),
]
ABBR = {"CSE": "CSE", "IT": "IT", "AIDS": "AID", "AIML": "AIM", "CSBS": "CSB", "ECE": "ECE",
        "EEE": "EEE", "EIE": "EIE", "MECH": "MEC", "MECHATRONICS": "MCT", "AUTO": "AUT", "CIVIL": "CIV"}
BLOCK = {"Computing": "A", "Electronics and Electrical": "B", "Mechanical": "C", "Civil": "D"}

SCHEMA = """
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
"""

GRADES = [("O", 91, 100, 10, 1), ("A+", 81, 90, 9, 1), ("A", 71, 80, 8, 1), ("B+", 61, 70, 7, 1),
          ("B", 56, 60, 6, 1), ("C", 50, 55, 5, 1), ("U", 0, 49, 0, 0)]
RULES = [
    ("min_attendance_pct", "75", "Minimum attendance in a course to be eligible for its end-semester exam."),
    ("condonation_floor_pct", "65", "Attendance from this value up to the minimum can be condoned with approval; below it the student is detained in that course."),
    ("internal_max_marks", "40", "Internal assessment marks per course."),
    ("external_max_marks", "60", "End-semester marks per course."),
    ("pass_total_marks", "50", "Minimum total marks (out of 100) to pass a course."),
    ("pass_external_marks", "20", "Minimum end-semester marks (out of 60) to pass a course."),
    ("cgpa_basis", "passed courses, credit-weighted", "CGPA is the credit-weighted mean grade point of the latest passing attempt of each course. Current arrears are excluded until cleared."),
    ("arrear_attempts", "3", "A course can be attempted at most 3 times (1 regular + 2 arrear attempts) in this dataset."),
    ("history_arrears_definition", "courses ever failed (cleared or not)", "history_arrears counts every course that was failed at least once; current_arrears counts those still not cleared."),
    ("placement_offer_rule", "max 2 offers; a later offer must be in a higher category", "A student already holding an offer can only be selected again by a company in a strictly higher category (Mass < Regular < Dream < Super Dream)."),
]

T, L, P, TR = "Theory", "Lab", "Project", "Training"

COMMON = {
    1: [("Matrices and Calculus", 4, T, []), ("Engineering Physics", 3, T, []),
        ("Engineering Chemistry", 3, T, []),
        ("Problem Solving and Python Programming", 3, T, ["Python", "Problem Solving"]),
        ("Technical English", 3, T, ["Communication"]),
        ("Physics and Chemistry Laboratory", 2, L, []),
        ("Python Programming Laboratory", 2, L, ["Python"])],
    2: [("Statistics and Numerical Methods", 4, T, ["Statistics"]),
        ("Basic Electrical and Electronics Engineering", 3, T, []),
        ("Engineering Graphics", 4, T, ["AutoCAD"]),
        ("Programming in C", 3, T, ["C"]),
        ("Environmental Science and Sustainability", 2, T, []),
        ("Electrical and Electronics Laboratory", 2, L, []),
        ("C Programming Laboratory", 2, L, ["C", "Problem Solving"])],
}

TEMPLATES = {
    "Computing": {
        3: [("Discrete Mathematics", 4, T, []), ("Data Structures", 3, T, ["Data Structures"]),
            ("Digital Principles and Computer Organization", 3, T, ["Digital Electronics"]),
            ("Object Oriented Programming", 3, T, ["OOP", "Java"]),
            ("Database Management Systems", 3, T, ["SQL"]),
            ("Data Structures Laboratory", 2, L, ["Data Structures", "Python"]),
            ("Database Management Systems Laboratory", 2, L, ["SQL"])],
        4: [("Probability and Statistics", 4, T, ["Probability", "Statistics"]),
            ("Design and Analysis of Algorithms", 3, T, ["Algorithms"]),
            ("Operating Systems", 3, T, ["Operating Systems"]),
            ("Computer Networks", 3, T, ["Computer Networks"]),
            ("Software Engineering", 3, T, ["Git"]),
            ("Operating Systems Laboratory", 2, L, ["Linux"]),
            ("Computer Networks Laboratory", 2, L, ["Computer Networks"])],
        5: [("Theory of Computation", 3, T, []), ("Machine Learning", 3, T, ["Machine Learning"]),
            ("Web Technologies", 3, T, ["HTML/CSS", "JavaScript"]),
            ("Cloud Computing", 3, T, ["AWS"]),
            ("Professional Elective I - Software Testing", 3, T, ["Manual Testing"]),
            ("Machine Learning Laboratory", 2, L, ["Machine Learning", "Python"]),
            ("Web Technologies Laboratory", 2, L, ["JavaScript", "React"])],
        6: [("Compiler Design", 3, T, []), ("Artificial Intelligence", 3, T, ["Machine Learning"]),
            ("Cryptography and Network Security", 3, T, []),
            ("Professional Elective II - DevOps Practices", 3, T, ["Docker", "CI/CD"]),
            ("Open Elective I - Entrepreneurship Development", 3, T, []),
            ("Full Stack Development Laboratory", 2, L, ["Node.js", "REST APIs", "React"]),
            ("Mini Project", 2, P, ["Problem Solving", "Teamwork"])],
        7: [("Deep Learning", 3, T, ["Deep Learning"]),
            ("Professional Elective III - Natural Language Processing", 3, T, ["Machine Learning"]),
            ("Professional Elective IV - Cloud Security", 3, T, ["AWS"]),
            ("Open Elective II - Professional Ethics", 3, T, []),
            ("Software Architecture and Design Laboratory", 2, L, ["System Design", "Git"]),
            ("Project Phase I", 3, P, ["Problem Solving", "Teamwork"])],
    },
    "Electronics and Electrical": {
        3: [("Signals and Systems", 4, T, []),
            ("Electronic Devices and Circuits", 3, T, ["Analog Circuits"]),
            ("Digital Electronics", 3, T, ["Digital Electronics"]),
            ("Network Analysis", 3, T, []), ("Electromagnetic Fields", 3, T, []),
            ("Electronic Devices and Circuits Laboratory", 2, L, ["Analog Circuits"]),
            ("Digital Electronics Laboratory", 2, L, ["Digital Electronics", "Verilog"])],
        4: [("Probability and Random Processes", 4, T, ["Probability", "Statistics"]),
            ("Linear Integrated Circuits", 3, T, ["Analog Circuits"]),
            ("Communication Theory", 3, T, []),
            ("Microprocessors and Microcontrollers", 3, T, ["Microcontrollers"]),
            ("Control Systems", 3, T, ["Control Systems"]),
            ("Microcontrollers Laboratory", 2, L, ["Embedded C", "Microcontrollers"]),
            ("Integrated Circuits Laboratory", 2, L, ["Analog Circuits"])],
        5: [("Digital Signal Processing", 3, T, []),
            ("Embedded Systems", 3, T, ["Embedded C", "RTOS"]),
            ("VLSI Design", 3, T, ["Verilog", "Digital Electronics"]),
            ("Computer Networks", 3, T, ["Computer Networks"]),
            ("Professional Elective I - Internet of Things", 3, T, ["Communication Protocols"]),
            ("Digital Signal Processing Laboratory", 2, L, ["Python"]),
            ("Embedded Systems Laboratory", 2, L, ["Embedded C", "Communication Protocols"])],
        6: [("Wireless Communication", 3, T, []), ("Antennas and Wave Propagation", 3, T, []),
            ("Professional Elective II - Image Processing", 3, T, ["Python"]),
            ("Open Elective I - Entrepreneurship Development", 3, T, []),
            ("VLSI Laboratory", 2, L, ["Verilog"]),
            ("Communication Systems Laboratory", 2, L, ["Communication Protocols"]),
            ("Mini Project", 2, P, ["Problem Solving", "Teamwork"])],
        7: [("Optical Communication", 3, T, []),
            ("Professional Elective III - Embedded Linux", 3, T, ["Linux", "Embedded C"]),
            ("Professional Elective IV - Analog IC Design", 3, T, ["Analog Circuits"]),
            ("Open Elective II - Professional Ethics", 3, T, []),
            ("Project Phase I", 3, P, ["Problem Solving", "Teamwork"])],
    },
    "Mechanical": {
        3: [("Engineering Thermodynamics", 4, T, ["Thermodynamics"]),
            ("Fluid Mechanics and Machinery", 3, T, []),
            ("Manufacturing Processes I", 3, T, ["Manufacturing Processes"]),
            ("Strength of Materials", 3, T, []), ("Engineering Materials and Metallurgy", 3, T, []),
            ("Manufacturing Technology Laboratory", 2, L, ["Manufacturing Processes"]),
            ("Computer Aided Machine Drawing", 2, L, ["CAD"])],
        4: [("Kinematics of Machinery", 3, T, []),
            ("Applied Thermodynamics", 3, T, ["Thermodynamics"]),
            ("Manufacturing Processes II", 3, T, ["Manufacturing Processes"]),
            ("Fluid Machinery", 3, T, []),
            ("Probability and Statistics for Engineers", 4, T, ["Statistics"]),
            ("Thermal Engineering Laboratory", 2, L, ["Thermodynamics"]),
            ("Fluid Mechanics Laboratory", 2, L, [])],
        5: [("Design of Machine Elements", 3, T, ["CAD"]),
            ("Heat and Mass Transfer", 3, T, ["Thermodynamics"]),
            ("Metrology and Quality Control", 3, T, ["Quality and Six Sigma"]),
            ("CAD/CAM", 3, T, ["CAD"]),
            ("Professional Elective I - Industrial Engineering", 3, T, []),
            ("CAD/CAM Laboratory", 2, L, ["CAD"]),
            ("Metrology Laboratory", 2, L, ["Quality and Six Sigma"])],
        6: [("Dynamics of Machinery", 3, T, []), ("Finite Element Analysis", 3, T, ["CAD"]),
            ("Professional Elective II - Additive Manufacturing", 3, T, ["Manufacturing Processes"]),
            ("Open Elective I - Entrepreneurship Development", 3, T, []),
            ("Dynamics Laboratory", 2, L, []),
            ("Finite Element Analysis Laboratory", 2, L, ["CAD"]),
            ("Mini Project", 2, P, ["Problem Solving", "Teamwork"])],
        7: [("Power Plant Engineering", 3, T, ["Thermodynamics"]),
            ("Mechatronics", 3, T, ["PLC and SCADA"]),
            ("Professional Elective III - Operations Research", 3, T, []),
            ("Open Elective II - Professional Ethics", 3, T, []),
            ("Project Phase I", 3, P, ["Problem Solving", "Teamwork"])],
    },
    "Civil": {
        3: [("Strength of Materials", 4, T, []), ("Fluid Mechanics", 3, T, []),
            ("Surveying", 3, T, ["AutoCAD"]), ("Construction Materials and Technology", 3, T, []),
            ("Building Planning and Drawing", 3, T, ["AutoCAD"]),
            ("Surveying Laboratory", 2, L, ["AutoCAD"]),
            ("Strength of Materials Laboratory", 2, L, [])],
        4: [("Structural Analysis I", 3, T, ["Structural Analysis"]),
            ("Geotechnical Engineering", 3, T, []), ("Concrete Technology", 3, T, []),
            ("Hydrology and Water Resources", 3, T, []),
            ("Probability and Statistics for Engineers", 4, T, ["Statistics"]),
            ("Geotechnical Engineering Laboratory", 2, L, []),
            ("Concrete Technology Laboratory", 2, L, [])],
        5: [("Structural Analysis II", 3, T, ["Structural Analysis"]),
            ("Design of Reinforced Concrete Elements", 3, T, ["Structural Analysis"]),
            ("Estimation and Costing", 3, T, ["Estimating and Costing"]),
            ("Transportation Engineering", 3, T, []),
            ("Professional Elective I - Building Services", 3, T, []),
            ("Computer Aided Building Drawing Laboratory", 2, L, ["AutoCAD"]),
            ("Highway Engineering Laboratory", 2, L, [])],
        6: [("Design of Steel Structures", 3, T, ["Structural Analysis"]),
            ("Construction Management", 3, T, ["Project Planning"]),
            ("Environmental Engineering", 3, T, []),
            ("Open Elective I - Entrepreneurship Development", 3, T, []),
            ("Environmental Engineering Laboratory", 2, L, []),
            ("Estimation and Project Planning Laboratory", 2, L, ["Estimating and Costing", "Project Planning"]),
            ("Mini Project", 2, P, ["Problem Solving", "Teamwork"])],
        7: [("Foundation Engineering", 3, T, []),
            ("Professional Elective II - Pre-stressed Concrete", 3, T, ["Structural Analysis"]),
            ("Professional Elective III - Smart Cities", 3, T, []),
            ("Open Elective II - Professional Ethics", 3, T, []),
            ("Project Phase I", 3, P, ["Problem Solving", "Teamwork"])],
    },
}

# branch -> [(semester, old course name, new course tuple)]
SWAPS = {
    "IT": [(5, "Theory of Computation", ("Information Security", 3, T, [])),
           (6, "Compiler Design", ("Mobile Application Development", 3, T, ["JavaScript"]))],
    "AIDS": [(3, "Digital Principles and Computer Organization",
              ("Data Exploration and Visualization", 3, T, ["Data Visualization", "Python"])),
             (5, "Web Technologies", ("Big Data Analytics", 3, T, ["SQL"])),
             (6, "Cryptography and Network Security", ("Natural Language Processing", 3, T, ["Machine Learning"]))],
    "AIML": [(3, "Digital Principles and Computer Organization",
              ("Mathematics for Machine Learning", 3, T, ["Statistics"])),
             (5, "Cloud Computing", ("Neural Networks", 3, T, ["Deep Learning"])),
             (6, "Compiler Design", ("Computer Vision", 3, T, ["Deep Learning"]))],
    "CSBS": [(3, "Digital Principles and Computer Organization", ("Business Communication", 3, T, ["Communication"])),
             (4, "Software Engineering", ("Financial Accounting and Management", 3, T, ["Excel", "Banking Basics"])),
             (6, "Cryptography and Network Security", ("Business Analytics", 3, T, ["Data Visualization", "Excel"]))],
    "EEE": [(3, "Electromagnetic Fields", ("Electrical Machines I", 3, T, ["Electrical Machines"])),
            (3, "Network Analysis", ("Circuit Theory", 3, T, [])),
            (4, "Communication Theory", ("Power Systems I", 3, T, ["Power Systems"])),
            (4, "Linear Integrated Circuits", ("Electrical Machines II", 3, T, ["Electrical Machines"])),
            (5, "Digital Signal Processing", ("Power Electronics", 3, T, [])),
            (5, "VLSI Design", ("Power Systems II", 3, T, ["Power Systems"])),
            (5, "Computer Networks", ("Protection and Switchgear", 3, T, ["Power Systems"])),
            (5, "Digital Signal Processing Laboratory", ("Power Electronics Laboratory", 2, L, [])),
            (6, "Wireless Communication", ("Power System Operation and Control", 3, T, ["Power Systems"])),
            (6, "Antennas and Wave Propagation", ("Industrial Automation", 3, T, ["PLC and SCADA"])),
            (6, "VLSI Laboratory", ("Power Systems Simulation Laboratory", 2, L, ["Power Systems"])),
            (6, "Communication Systems Laboratory",
             ("Control and Instrumentation Laboratory", 2, L, ["Control Systems", "PLC and SCADA"])),
            (7, "Optical Communication", ("Electric Drives and Control", 3, T, ["Electrical Machines"]))],
    "EIE": [(3, "Electromagnetic Fields", ("Sensors and Transducers", 3, T, [])),
            (4, "Communication Theory", ("Industrial Instrumentation", 3, T, [])),
            (5, "Digital Signal Processing", ("Process Control", 3, T, ["Control Systems", "PLC and SCADA"])),
            (5, "VLSI Design", ("Virtual Instrumentation", 3, T, [])),
            (5, "Digital Signal Processing Laboratory", ("Process Control Laboratory", 2, L, ["PLC and SCADA"])),
            (6, "Wireless Communication", ("Industrial Automation", 3, T, ["PLC and SCADA"])),
            (6, "Antennas and Wave Propagation", ("Biomedical Instrumentation", 3, T, [])),
            (6, "VLSI Laboratory", ("Instrumentation Laboratory", 2, L, ["PLC and SCADA"])),
            (7, "Optical Communication", ("Analytical Instrumentation", 3, T, []))],
    "MECHATRONICS": [(3, "Fluid Mechanics and Machinery",
                      ("Electrical Machines and Drives", 3, T, ["Electrical Machines"])),
                     (3, "Engineering Materials and Metallurgy", ("Sensors and Actuators", 3, T, [])),
                     (4, "Kinematics of Machinery",
                      ("Microcontrollers and Applications", 3, T, ["Microcontrollers", "Embedded C"])),
                     (4, "Fluid Machinery", ("Control Systems", 3, T, ["Control Systems"])),
                     (5, "Heat and Mass Transfer", ("Programmable Logic Controllers", 3, T, ["PLC and SCADA"])),
                     (5, "Metrology Laboratory", ("PLC Laboratory", 2, L, ["PLC and SCADA"])),
                     (6, "Dynamics of Machinery", ("Robotics and Automation", 3, T, ["PLC and SCADA"])),
                     (6, "Dynamics Laboratory", ("Robotics Laboratory", 2, L, ["PLC and SCADA"])),
                     (7, "Power Plant Engineering", ("Industrial IoT", 3, T, ["Communication Protocols"]))],
    "AUTO": [(3, "Fluid Mechanics and Machinery", ("Automotive Engines", 3, T, [])),
             (4, "Kinematics of Machinery", ("Automotive Chassis and Suspension", 3, T, [])),
             (4, "Fluid Machinery", ("Automotive Electrical and Electronics", 3, T, [])),
             (5, "Heat and Mass Transfer", ("Vehicle Dynamics", 3, T, [])),
             (6, "Dynamics of Machinery", ("Automotive Transmission", 3, T, [])),
             (7, "Power Plant Engineering", ("Electric and Hybrid Vehicles", 3, T, []))],
}

CAREER = {5: ("Quantitative Aptitude and Reasoning", 1, TR, ["Aptitude"]),
          6: ("Soft Skills and Communication Practice", 1, TR, ["Communication", "Teamwork"])}

DIFF = [("Calculus", 5), ("Discrete Mathematics", 4), ("Mathematics", 3), ("Probability", 3),
        ("Theory of Computation", 5), ("Electromagnetic", 5), ("Signals", 4), ("Thermodynamics", 3),
        ("Strength of Materials", 3), ("Structural Analysis", 3), ("Compiler", 4), ("Algorithms", 3),
        ("VLSI", 3), ("Heat and Mass", 3), ("Finite Element", 3), ("Fluid", 2), ("Physics", 2),
        ("Chemistry", 2), ("Statistics", 3), ("English", -3)]
TYPE_BONUS = {"Theory": 0, "Lab": 7, "Project": 9, "Training": 8}

STREAM_POOLS = {
    "Computing": ["Python", "Java", "C++", "JavaScript", "React", "Node.js", "HTML/CSS", "REST APIs",
                  "Git", "Docker", "AWS", "Linux", "Kubernetes", "CI/CD", "Machine Learning",
                  "Deep Learning", "Statistics", "Excel", "Data Visualization", "Selenium",
                  "Manual Testing", "Problem Solving", "Teamwork", "System Design", "SQL"],
    "Electronics and Electrical": ["Embedded C", "Microcontrollers", "RTOS", "Verilog", "Analog Circuits",
                                   "Communication Protocols", "Digital Electronics", "Python", "C", "C++",
                                   "Linux", "PLC and SCADA", "Control Systems", "Git", "Problem Solving",
                                   "Teamwork", "Excel"],
    "Mechanical": ["CAD", "Quality and Six Sigma", "Manufacturing Processes", "Thermodynamics",
                   "PLC and SCADA", "AutoCAD", "Excel", "Python", "Problem Solving", "Teamwork",
                   "Control Systems"],
    "Civil": ["AutoCAD", "Estimating and Costing", "Project Planning", "Structural Analysis", "Excel",
              "Problem Solving", "Teamwork", "Python"],
}
EXTRA_FOR_BRANCH = {"CSBS": ["Banking Basics", "Excel", "Data Visualization", "SQL"]}
GRADE_LEVEL = {"O": 3, "A+": 3, "A": 2, "B+": 2, "B": 1, "C": 1}

FIRST = ("Aadhavan Aarthi Abinaya Adithya Akash Akshaya Aravind Archana Arjun Arun Ashwin Bala Bharath "
         "Bhavani Charan Darshini Deepak Dhanush Dharani Divya Elango Eswari Gayathri Gokul Harini Harish "
         "Hemanth Indhu Ishwarya Jagan Janani Jayashree Kavin Kavya Keerthana Kishore Lakshmi Logesh "
         "Madhavan Mahalakshmi Manoj Meena Mithra Mohan Nandhini Naveen Nithya Pavithra Prabhu Pradeep "
         "Praveen Priya Rahul Rajesh Ramya Ranjith Reshma Rithika Sanjay Saranya Sathish Selvam Shalini "
         "Sivaranjani Sneha Sowmiya Srinivasan Subash Sudharsan Sunitha Surya Swetha Tharun Thilagavathi "
         "Varun Vasanth Vignesh Vijay Vimal Vishnu Yamini Yogesh").split()
SECOND = ("Kumar Raj Krishnan Murugan Subramanian Ramesh Narayanan Sundaram Prakash Venkatesh Balaji "
          "Chandran Gopal Anand Ganesh Hari Iyer Jeyaraman Karthikeyan Lakshmanan Mani Natarajan Pandian "
          "Rajan Saravanan Shankar Thangaraj Velu Arumugam Nair Reddy Sharma Singh Verma Gupta Menon "
          "Pillai Das Bose Patel Khan Joseph Thomas George Fernando Devi Priya Mohan Shree Rani").split()

PERIODS = {1: ("09:00", "09:50"), 2: ("09:50", "10:40"), 3: ("10:55", "11:45"), 4: ("11:45", "12:35"),
           5: ("13:25", "14:15"), 6: ("14:15", "15:05"), 7: ("15:15", "16:05"), 8: ("16:05", "16:55")}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def session_label(adm, k):
    return f"Nov/Dec {adm + (k - 1) // 2}" if k % 2 else f"Apr/May {adm + k // 2}"


def academic_year(adm, k):
    y = adm + (k - 1) // 2 if k % 2 else adm + k // 2 - 1
    return f"{y}-{(y + 1) % 100:02d}"


def sem_end_date(adm, k):
    return dt.date(adm + (k - 1) // 2, 12, 10) if k % 2 else dt.date(adm + k // 2, 5, 10)


def grade_for(total):
    for g, lo, hi, gp, _ in GRADES:
        if lo <= total <= hi:
            return g, gp
    raise ValueError(total)


def course_shift(name, ctype):
    d = next((v for k, v in DIFF if k in name), 0)
    bonus = TYPE_BONUS[ctype] + (2 if "Elective" in name else 0)
    return bonus - d


def find_placement_db(arg):
    candidates = [arg] if arg else [
        os.path.join(HERE, "placement.db"),
        os.path.join(HERE, "..", "Placement Database", "placement.db"),
        os.path.join(HERE, "..", "placement-db", "placement.db"),
    ]
    for c in candidates:
        if c and os.path.exists(c):
            return os.path.abspath(c)
    sys.exit("Could not find placement.db. Put it next to this script or pass --placement-db PATH.")


def load_placement(path):
    pl = sqlite3.connect(path)
    pl.execute("PRAGMA query_only = ON")
    skills = pl.execute("SELECT skill_id, skill_name, category FROM skills ORDER BY skill_id").fetchall()
    roles = {}
    for rid, cid, title, cat, lo, hi, op in pl.execute(
            "SELECT role_id, company_id, role_title, category, ctc_min_lpa, ctc_max_lpa, openings FROM job_roles"):
        roles[rid] = dict(id=rid, company_id=cid, title=title, cat=cat, lo=lo, hi=hi, openings=op)
    crit = {}
    for rid, cg, p10, p12, cur, hist, gap, att in pl.execute(
            "SELECT role_id, min_cgpa, min_10th_pct, min_12th_pct, max_current_arrears, max_history_arrears, "
            "max_education_gap_years, min_attendance_pct FROM eligibility_criteria"):
        crit[rid] = dict(cgpa=cg, p10=p10, p12=p12, cur=cur, hist=hist, gap=gap, att=att)
    branches = collections.defaultdict(set)
    for rid, b in pl.execute("SELECT role_id, branch FROM criteria_branches"):
        branches[rid].add(b)
    req = collections.defaultdict(list)
    for rid, sid, lvl in pl.execute(
            "SELECT role_id, skill_id, min_level FROM role_skills WHERE importance = 'Required'"):
        req[rid].append((sid, lvl))
    companies = dict(pl.execute("SELECT company_id, company_name FROM companies"))
    drives = pl.execute("SELECT drive_id, company_id, drive_date FROM placement_drives "
                        "WHERE status = 'Completed' ORDER BY drive_date, drive_id").fetchall()
    pl.close()
    return dict(skills=skills, roles=roles, crit=crit, branches=branches, req=req,
                companies=companies, drives=drives)


def build_curriculum(skill_id):
    courses, by_bs = [], {}

    def add(code, name, branch, sem, credits, ctype, skills):
        for s in skills:
            if s not in skill_id:
                raise KeyError(f"course skill not in placement.db: {s}")
        c = dict(code=code, name=name, branch=branch, sem=sem, credits=credits, ctype=ctype,
                 skills=skills, shift=course_shift(name, ctype))
        courses.append(c)
        return c

    common = {}
    for sem, lst in COMMON.items():
        common[sem] = [add(f"COM{sem}{i:02d}", n, None, sem, cr, ct, sk)
                       for i, (n, cr, ct, sk) in enumerate(lst, start=1)]
    for br, _, stream, _ in BRANCHES:
        tpl = copy.deepcopy(TEMPLATES[stream])
        for sem, old, new in SWAPS.get(br, []):
            idx = next((i for i, c in enumerate(tpl[sem]) if c[0] == old), None)
            if idx is None:
                raise KeyError(f"swap target not found: {br} sem {sem} {old}")
            tpl[sem][idx] = new
        for sem in (5, 6):
            tpl[sem].append(CAREER[sem])
        for sem in (1, 2):
            by_bs[(br, sem)] = common[sem]
        for sem in range(3, 8):
            by_bs[(br, sem)] = [add(f"{ABBR[br]}{sem}{i:02d}", n, br, sem, cr, ct, sk)
                                for i, (n, cr, ct, sk) in enumerate(tpl[sem], start=1)]
    return courses, by_bs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--placement-db", default=None)
    ap.add_argument("--scale", type=float, default=1.0, help="multiply students per branch")
    ap.add_argument("--out", default=os.path.join(HERE, "student.db"))
    args = ap.parse_args()

    rng = random.Random(SEED)
    pdb_path = find_placement_db(args.placement_db)
    pdata = load_placement(pdb_path)
    skill_id = {name: sid for sid, name, _ in pdata["skills"]}
    skill_name = {sid: name for sid, name, _ in pdata["skills"]}
    courses, by_bs = build_curriculum(skill_id)
    for pool in list(STREAM_POOLS.values()) + list(EXTRA_FOR_BRANCH.values()):
        for s in pool:
            assert s in skill_id, s
    course_by_code = {c["code"]: c for c in courses}

    # ---------- students ----------
    students, used_names = [], set()
    stream_of = {b: s for b, _, s, _ in BRANCHES}
    for batch, bc in BATCHES.items():
        for br, _, stream, base in BRANCHES:
            n = max(4, round(base * args.scale * bc["factor"] * rng.uniform(0.95, 1.05)))
            nsec = math.ceil(n / SECTION_SIZE)
            for seq in range(1, n + 1):
                while True:
                    name = f"{rng.choice(FIRST)} {rng.choice(SECOND)}"
                    if name not in used_names:
                        used_names.add(name)
                        break
                theta = clamp(rng.gauss(0, 1), -3, 3)
                z10 = 0.6 * theta + 0.8 * rng.gauss(0, 1)
                z12 = 0.6 * theta + 0.8 * rng.gauss(0, 1)
                r = rng.random()
                sid = f"{bc['adm']}{ABBR[br]}{seq:03d}"
                students.append(dict(
                    id=sid, name=name, email=f"{sid.lower()}@students.college.example", branch=br,
                    stream=stream, adm=bc["adm"], batch=batch, cur_sem=bc["cur"], done=bc["done"],
                    section="ABCDEFGH"[(seq - 1) % nsec], theta=theta,
                    tenth=round(clamp(84 + 8 * z10, 58, 99.4), 1),
                    twelfth=round(clamp(82 + 9 * z12, 55, 99.2), 1),
                    gap=2 if r < 0.01 else 1 if r < 0.05 else 0,
                    att_base=clamp(rng.gauss(88 + 2 * theta, 8), 45, 100)))

    # ---------- course offering sizes (classes held) ----------
    final_held = {}
    for c in courses:
        if c["ctype"] == "Lab":
            final_held[c["code"]] = 30 + rng.randint(-2, 2)
        else:
            final_held[c["code"]] = c["credits"] * 15 + rng.randint(-2, 2)

    # ---------- results, attendance, summaries ----------
    result_rows, att_rows, sem_rows = [], [], []
    for st in students:
        adm, theta = st["adm"], st["theta"]
        latest, ever_failed = {}, set()
        sem_courses = {}
        for sem in range(1, st["done"] + 1):
            sem_courses[sem] = by_bs[(st["branch"], sem)]
            for c in sem_courses[sem]:
                shift = c["shift"]
                mean = 72.5 + 10.5 * theta + shift
                target = clamp(rng.gauss(mean, 7), 20, 100)
                ip = clamp(rng.gauss(0.74 + 0.05 * theta, 0.08), 0.40, 1.0)
                internal = int(round(40 * ip))
                external = int(round(clamp(target - internal + rng.gauss(0, 2), 0, 60)))
                total = internal + external
                ok = external >= 20 and total >= 50
                g, gp = grade_for(total) if ok else ("U", 0)
                row = (st["id"], c["code"], sem, academic_year(adm, sem), session_label(adm, sem), 1, "Regular",
                       internal, external, total, g, gp, "Pass" if ok else "Fail")
                result_rows.append(row)
                latest[c["code"]] = (g, gp, ok, sem)
                if not ok:
                    ever_failed.add(c["code"])
                    n_att = 1
                    for j in range(sem + 1, st["done"] + 1):
                        if n_att >= 3:
                            break
                        n_att += 1
                        passed = rng.random() < clamp(0.5 + 0.1 * theta, 0.25, 0.8)
                        if passed:
                            lo = max(20, 50 - internal)
                            ext = rng.randint(lo, min(60, lo + 12))
                        else:
                            ext = rng.randint(5, 19)
                        tot = internal + ext
                        g2, gp2 = grade_for(tot) if passed else ("U", 0)
                        result_rows.append((st["id"], c["code"], sem, academic_year(adm, j),
                                            session_label(adm, j), n_att, "Arrear", internal, ext, tot,
                                            g2, gp2, "Pass" if passed else "Fail"))
                        latest[c["code"]] = (g2, gp2, passed, sem)
                        if passed:
                            break

        # attendance for completed semesters and the current one
        for sem in range(1, st["cur_sem"] + 1):
            lst = by_bs[(st["branch"], sem)]
            cur = sem == st["cur_sem"]
            as_of = TODAY if cur else sem_end_date(adm, sem)
            for c in lst:
                held = final_held[c["code"]]
                if cur:
                    held = max(1, round(held * SEM_PROGRESS))
                pct = st["att_base"] + rng.gauss(0, 4) + (3 if c["ctype"] == "Lab" else 0)
                pct = clamp(pct, 30 if cur else 65, 100)
                attended = int(clamp(round(held * pct / 100), 0, held))
                if not cur:
                    attended = min(held, max(attended, math.ceil(held * 0.65)))
                att_rows.append((st["id"], c["code"], sem, held, attended,
                                 round(100 * attended / held, 2), as_of.isoformat()))

        # derived academic summary
        earned_cr = pts = 0
        cur_arr = 0
        for code, (g, gp, ok, sem) in latest.items():
            cr = course_by_code[code]["credits"]
            if ok:
                earned_cr += cr
                pts += cr * gp
            else:
                cur_arr += 1
        st["cgpa"] = round(pts / earned_cr, 2) if earned_cr else None
        st["credits_earned"] = earned_cr
        st["cur_arrears"] = cur_arr
        st["hist_arrears"] = len(ever_failed)
        st["latest"] = latest
        for sem in range(1, st["done"] + 1):
            reg = sum(c["credits"] for c in sem_courses[sem])
            e_cr = s_pts = pend = 0
            for c in sem_courses[sem]:
                g, gp, ok, _ = latest[c["code"]]
                if ok:
                    e_cr += c["credits"]
                    s_pts += c["credits"] * gp
                else:
                    pend += 1
            sem_rows.append((st["id"], sem, round(s_pts / e_cr, 2) if e_cr else None, reg, e_cr, pend))

    att_by_student = collections.defaultdict(lambda: [0, 0])
    cur_sem_of = {s["id"]: s["cur_sem"] for s in students}
    for sid, code, sem, held, att, pct, asof in att_rows:
        if sem == cur_sem_of[sid]:
            att_by_student[sid][0] += att
            att_by_student[sid][1] += held
    for st in students:
        a, h = att_by_student[st["id"]]
        st["att"] = round(100 * a / h, 2)

    # ---------- student skills ----------
    skill_rows = {}
    for st in students:
        mine = {}
        for code, (g, gp, ok, sem) in st["latest"].items():
            if not ok:
                continue
            c = course_by_code[code]
            for sk in c["skills"]:
                lvl = GRADE_LEVEL[g]
                if sk not in mine or lvl > mine[sk][0]:
                    mine[sk] = (lvl, "Coursework", f"{code} {c['name']} (grade {g})")
        years_bonus = {2027: 0.8, 2028: 0.2, 2029: -0.6}[st["batch"]]
        n_extra = int(clamp(round(rng.gauss(1.4 + 0.7 * st["theta"] + years_bonus, 1.2)), 0, 6))
        pool = STREAM_POOLS[st["stream"]] + EXTRA_FOR_BRANCH.get(st["branch"], [])
        for sk in rng.sample(pool, min(n_extra, len(pool))):
            source = rng.choices(["Certification", "Project", "Internship", "Hackathon"],
                                 weights=[45, 30, 15, 10])[0]
            base = {"Certification": 2, "Project": 2, "Internship": 3, "Hackathon": 2}[source]
            if source in ("Certification", "Internship") and rng.random() < 0.3:
                base = min(3, base + (1 if source == "Certification" else 0))
            if st["theta"] < -0.5:
                base = max(1, base - 1)
            ev = {"Certification": f"Online certification in {sk}",
                  "Project": f"Academic or personal project using {sk}",
                  "Internship": f"Internship experience with {sk}",
                  "Hackathon": f"Hackathon project using {sk}"}[source]
            if sk not in mine or base > mine[sk][0]:
                mine[sk] = (base, source, ev)
        st["skills"] = {skill_id[k]: v[0] for k, v in mine.items()}
        for k, (lvl, src, ev) in mine.items():
            skill_rows[(st["id"], skill_id[k])] = (st["id"], skill_id[k], lvl, src, ev)

    # ---------- placement simulation (2027 batch) ----------
    CAT_RANK = {"Mass": 0, "Regular": 1, "Dream": 2, "Super Dream": 3}
    APPLY = {"Super Dream": 0.9, "Dream": 0.8, "Regular": 0.55, "Mass": 0.45}
    RATE = {"Super Dream": 0.07, "Dream": 0.09, "Regular": 0.09, "Mass": 0.25}
    pool27 = [s for s in students if s["batch"] == 2027]
    for s in pool27:
        s["opted_out"] = rng.random() < 0.06
        s["offers"] = []
        s["best"] = -1
    roles_by_company = collections.defaultdict(list)
    for r in pdata["roles"].values():
        roles_by_company[r["company_id"]].append(r)

    def eligible(s, rid):
        c = pdata["crit"][rid]
        return (s["branch"] in pdata["branches"][rid] and s["cgpa"] >= c["cgpa"]
                and s["tenth"] >= c["p10"] and s["twelfth"] >= c["p12"]
                and s["cur_arrears"] <= c["cur"] and s["hist_arrears"] <= c["hist"]
                and s["gap"] <= c["gap"] and s["att"] >= c["att"])

    def skill_ratio(s, rid):
        req = pdata["req"][rid]
        met = sum(1 for sid, lvl in req if s["skills"].get(sid, 0) >= lvl)
        return met / len(req) if req else 0.0

    offers = []
    for drive_id, company_id, drive_date in pdata["drives"]:
        d0 = dt.date.fromisoformat(drive_date)
        for role in sorted(roles_by_company[company_id], key=lambda r: -CAT_RANK[r["cat"]]):
            applicants = [s for s in pool27
                          if not s["opted_out"] and len(s["offers"]) < 2
                          and s["best"] < CAT_RANK[role["cat"]]
                          and eligible(s, role["id"])
                          and rng.random() < APPLY[role["cat"]] * (0.12 if s["offers"] else 1.0)]
            k = min(role["openings"], int(len(applicants) * RATE[role["cat"]] + 0.5))
            scored = sorted(applicants, key=lambda s: -(0.5 * skill_ratio(s, role["id"])
                                                         + 0.35 * (s["cgpa"] - 5) / 5 + 0.15 * rng.random()))
            for s in scored[:k]:
                frac = rng.betavariate(2, 3)
                ctc = round(role["lo"] + frac * (role["hi"] - role["lo"]), 1)
                odate = min(TODAY, d0 + dt.timedelta(days=rng.randint(0, 5)))
                if s["offers"]:
                    odate = max(odate, s["offers"][-1]["date"] + dt.timedelta(days=1))
                    odate = min(odate, TODAY)
                rec = dict(student=s["id"], drive=drive_id, company=company_id, role=role["id"],
                           title=role["title"], cat=role["cat"], ctc=ctc, date=odate)
                s["offers"].append(rec)
                s["best"] = CAT_RANK[role["cat"]]
                offers.append(rec)
    offers.sort(key=lambda o: (o["date"], o["student"], CAT_RANK[o["cat"]], o["role"]))
    # status: the highest-category offer per student is Accepted, earlier ones Superseded
    best_offer = {}
    for s in pool27:
        if s["offers"]:
            best_offer[s["id"]] = max(s["offers"], key=lambda o: (CAT_RANK[o["cat"]], o["date"]))
    out_offer_rows = []
    for i, o in enumerate(offers, start=1):
        status = "Accepted" if best_offer[o["student"]] is o else "Superseded"
        out_offer_rows.append((f"OFR{i:04d}", o["student"], o["drive"], o["company"],
                               pdata["companies"][o["company"]], o["role"], o["title"], o["cat"],
                               o["ctc"], o["date"].isoformat(), status))

    for st in students:
        if st["batch"] != 2027:
            st["pstatus"] = "Not Yet Eligible"
        elif st["opted_out"]:
            st["pstatus"] = "Opted Out"
        elif st["offers"]:
            st["pstatus"] = "Placed"
        else:
            st["pstatus"] = "Registered"

    # ---------- timetable and exam schedule ----------
    tt_rows, exam_rows = [], []
    groups = sorted({(s["branch"], s["batch"], s["section"]) for s in students})
    for br, batch, sec in groups:
        cur = BATCHES[batch]["cur"]
        lst = by_bs[(br, cur)]
        stream = stream_of[br]
        blk = BLOCK[stream]
        theory_room = f"{blk}-{rng.randint(1, 4)}{rng.randint(1, 20):02d}"
        grid = {}

        def free_block(day, start):
            return all((day, p) not in grid for p in (start, start + 1, start + 2))

        blocks = [c for c in lst if c["ctype"] in ("Lab", "Project")]
        lab_no = 0
        for c in blocks:
            lab_no += 1
            options = [(d, s) for d in range(5) for s in (1, 5, 6)]
            rng.shuffle(options)
            used_days = {d for (d, _) in [k for k in grid.keys()]}
            options.sort(key=lambda o: o[0] in used_days)
            for d, s in options:
                if free_block(d, s):
                    room = f"{ABBR[br]} Lab {lab_no}" if c["ctype"] == "Lab" else "Project Room"
                    for p in (s, s + 1, s + 2):
                        grid[(d, p)] = (c["code"], c["name"], c["ctype"], room)
                    break
        grid[(2, 8)] = (None, "Sports and Club Activities", "Sports", "Ground")
        grid[(4, 8)] = (None, "Mentoring Hour", "Mentoring", theory_room)
        if cur >= 5:
            cells = [(d, p) for d in range(5) for p in range(1, 9) if (d, p) not in grid]
            rng.shuffle(cells)
            for d, p in cells[:3]:
                grid[(d, p)] = (None, "Placement Training", "Training", "Seminar Hall")
        need = {c["code"]: c["credits"] + 2 for c in lst if c["ctype"] in ("Theory", "Training")}
        name_of = {c["code"]: c["name"] for c in lst}
        type_of = {c["code"]: c["ctype"] for c in lst}
        free = [(d, p) for d in range(5) for p in range(1, 9) if (d, p) not in grid]
        rng.shuffle(free)
        per_day = collections.Counter()
        for d, p in free:
            cands = [c for c in need if need[c] > 0 and per_day[(c, d)] < 2]
            if cands:
                c = max(cands, key=lambda x: (need[x], rng.random()))
                need[c] -= 1
                per_day[(c, d)] += 1
                grid[(d, p)] = (c, name_of[c], type_of[c], theory_room)
            else:
                grid[(d, p)] = (None, "Library and Self Study", "Library", "Library")
        for (d, p), (code, act, stype, room) in sorted(grid.items()):
            tt_rows.append((br, batch, sec, DAYS[d], p, PERIODS[p][0], PERIODS[p][1], code, act, stype, room))

    exam_groups = sorted({(s["branch"], s["batch"]) for s in students})
    for br, batch in exam_groups:
        cur = BATCHES[batch]["cur"]
        lst = by_bs[(br, cur)]
        theory = [c for c in lst if c["ctype"] == "Theory"]
        labs = [c for c in lst if c["ctype"] == "Lab"]
        slots = [(dt.date(2026, 11, 16) + dt.timedelta(days=i), s) for i in range(5) for s in ("FN", "AN")]
        order = list(range(len(slots)))
        step = 1 if len(theory) > 5 else 2
        for i, c in enumerate(theory):
            d, s = slots[min(i * step if len(theory) <= 5 else i, len(slots) - 1)]
            t = ("10:00", "11:30") if s == "FN" else ("14:00", "15:30")
            exam_rows.append((br, batch, cur, c["code"], "Internal Assessment 2", d.isoformat(), s, t[0], t[1]))
        taken, offset = set(), 0
        for c in theory:
            d = dt.date(2026, 12, 7) + dt.timedelta(days=offset)
            while d.weekday() > 4 or d in taken:
                d += dt.timedelta(days=1)
            taken.add(d)
            offset = (d - dt.date(2026, 12, 7)).days + 2
            exam_rows.append((br, batch, cur, c["code"], "End Semester", d.isoformat(), "FN", "09:30", "12:30"))
        for i, c in enumerate(labs):
            d = dt.date(2026, 12, 1) + dt.timedelta(days=i)
            exam_rows.append((br, batch, cur, c["code"], "End Semester Practical", d.isoformat(), "FN", "09:30", "12:30"))

    # ---------- write database ----------
    if os.path.exists(args.out):
        os.remove(args.out)
    with open(os.path.join(os.path.dirname(os.path.abspath(args.out)), "schema.sql"), "w", encoding="utf-8") as f:
        f.write(SCHEMA.strip() + "\n")
    db = sqlite3.connect(args.out)
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO academic_rules VALUES (?,?,?)", RULES)
    db.executemany("INSERT INTO grade_scale VALUES (?,?,?,?,?)", GRADES)
    db.executemany("INSERT INTO branches VALUES (?,?,?)", [(c, n, s) for c, n, s, _ in BRANCHES])
    db.executemany("INSERT INTO skills VALUES (?,?,?)", pdata["skills"])
    db.executemany("INSERT INTO courses VALUES (?,?,?,?,?,?)",
                   [(c["code"], c["name"], c["branch"], c["sem"], c["credits"], c["ctype"]) for c in courses])
    db.executemany("INSERT INTO course_skills VALUES (?,?)",
                   sorted({(c["code"], skill_id[s]) for c in courses for s in c["skills"]}))
    db.executemany("INSERT INTO students VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   [(s["id"], s["name"], s["email"], s["branch"], s["adm"], s["batch"], s["cur_sem"],
                     s["section"], s["tenth"], s["twelfth"], s["gap"], s["cgpa"], s["credits_earned"],
                     s["cur_arrears"], s["hist_arrears"], s["att"], s["pstatus"], "synthetic-illustrative")
                    for s in students])
    db.executemany("INSERT INTO results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", result_rows)
    db.executemany("INSERT INTO semester_summary VALUES (?,?,?,?,?,?)", sem_rows)
    db.executemany("INSERT INTO attendance VALUES (?,?,?,?,?,?,?)", att_rows)
    db.executemany("INSERT INTO student_skills VALUES (?,?,?,?,?)", list(skill_rows.values()))
    db.executemany("INSERT INTO placement_offers VALUES (?,?,?,?,?,?,?,?,?,?,?)", out_offer_rows)
    db.executemany("INSERT INTO timetable VALUES (?,?,?,?,?,?,?,?,?,?,?)", tt_rows)
    db.executemany("INSERT INTO exam_schedule VALUES (?,?,?,?,?,?,?,?,?)", exam_rows)
    db.commit()
    db.execute("ANALYZE")
    db.commit()

    # ---------- summary ----------
    def avg(xs):
        xs = list(xs)
        return sum(xs) / len(xs)
    print(f"Built {args.out}")
    print("students:", len(students), "| courses:", len(courses), "| results:", len(result_rows),
          "| attendance:", len(att_rows), "| skills:", len(skill_rows), "| offers:", len(out_offer_rows))
    print("mean CGPA: %.2f | CGPA>=8.0: %.0f%% | >=7.0: %.0f%% | <6.0: %.0f%%" % (
        avg(s["cgpa"] for s in students),
        100 * avg(s["cgpa"] >= 8 for s in students), 100 * avg(s["cgpa"] >= 7 for s in students),
        100 * avg(s["cgpa"] < 6 for s in students)))
    print("current arrears>0: %.1f%% | history arrears>0: %.1f%%" % (
        100 * avg(s["cur_arrears"] > 0 for s in students), 100 * avg(s["hist_arrears"] > 0 for s in students)))
    print("overall attendance <75: %.1f%% | <65: %.1f%% | mean %.1f" % (
        100 * avg(s["att"] < 75 for s in students), 100 * avg(s["att"] < 65 for s in students),
        avg(s["att"] for s in students)))
    p27 = [s for s in students if s["batch"] == 2027]
    cnt = collections.Counter(s["pstatus"] for s in p27)
    reg = cnt["Registered"] + cnt["Placed"]
    print("2027 batch:", dict(cnt), "| placed of registered: %.0f%%" % (100 * cnt["Placed"] / reg))
    print("offers by category:", dict(collections.Counter(o["cat"] for o in offers)))
    print("students with 2 offers:", sum(1 for s in p27 if len(s["offers"]) == 2))


if __name__ == "__main__":
    main()
