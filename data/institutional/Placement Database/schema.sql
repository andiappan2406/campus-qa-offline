PRAGMA foreign_keys = ON;

CREATE TABLE companies (
  company_id   TEXT PRIMARY KEY,
  company_name TEXT NOT NULL UNIQUE,
  sector       TEXT NOT NULL,
  company_type TEXT NOT NULL CHECK (company_type IN
               ('Product','IT Services','Consulting','BFSI','Core Engineering','Startup/Scaleup','BPM')),
  tier         TEXT NOT NULL CHECK (tier IN ('Super Dream','Dream','Regular','Mass')),
  hq_city      TEXT NOT NULL,
  data_source  TEXT NOT NULL DEFAULT 'synthetic-illustrative'
);

CREATE TABLE job_roles (
  role_id           TEXT PRIMARY KEY,
  company_id        TEXT NOT NULL REFERENCES companies(company_id),
  role_title        TEXT NOT NULL,
  role_family       TEXT NOT NULL,
  category          TEXT NOT NULL CHECK (category IN ('Super Dream','Dream','Regular','Mass')),
  job_type          TEXT NOT NULL CHECK (job_type IN ('Full-time','Internship + PPO')),
  ctc_min_lpa       REAL NOT NULL,
  ctc_max_lpa       REAL NOT NULL,
  stipend_per_month INTEGER,
  work_location     TEXT NOT NULL,
  openings          INTEGER NOT NULL CHECK (openings > 0),
  job_description   TEXT NOT NULL,
  CHECK (ctc_max_lpa >= ctc_min_lpa)
);

CREATE TABLE eligibility_criteria (
  role_id                  TEXT PRIMARY KEY REFERENCES job_roles(role_id),
  batch_year               INTEGER NOT NULL,
  min_cgpa                 REAL NOT NULL CHECK (min_cgpa BETWEEN 0 AND 10),
  min_10th_pct             REAL NOT NULL CHECK (min_10th_pct BETWEEN 0 AND 100),
  min_12th_pct             REAL NOT NULL CHECK (min_12th_pct BETWEEN 0 AND 100),
  max_current_arrears      INTEGER NOT NULL CHECK (max_current_arrears >= 0),
  max_history_arrears      INTEGER NOT NULL CHECK (max_history_arrears >= 0),
  max_education_gap_years  INTEGER NOT NULL CHECK (max_education_gap_years >= 0),
  min_attendance_pct       REAL NOT NULL CHECK (min_attendance_pct BETWEEN 0 AND 100),
  eligibility_notes        TEXT NOT NULL
);

CREATE TABLE criteria_branches (
  role_id TEXT NOT NULL REFERENCES job_roles(role_id),
  branch  TEXT NOT NULL,
  PRIMARY KEY (role_id, branch)
);

CREATE TABLE skills (
  skill_id   TEXT PRIMARY KEY,
  skill_name TEXT NOT NULL UNIQUE,
  category   TEXT NOT NULL
);

CREATE TABLE role_skills (
  role_id    TEXT NOT NULL REFERENCES job_roles(role_id),
  skill_id   TEXT NOT NULL REFERENCES skills(skill_id),
  importance TEXT NOT NULL CHECK (importance IN ('Required','Preferred')),
  min_level  INTEGER NOT NULL CHECK (min_level BETWEEN 1 AND 3),  -- 1 basic, 2 working, 3 strong
  PRIMARY KEY (role_id, skill_id)
);

CREATE TABLE selection_rounds (
  role_id     TEXT NOT NULL REFERENCES job_roles(role_id),
  round_no    INTEGER NOT NULL,
  round_type  TEXT NOT NULL,
  description TEXT NOT NULL,
  PRIMARY KEY (role_id, round_no)
);

CREATE TABLE placement_drives (
  drive_id              TEXT PRIMARY KEY,
  company_id            TEXT NOT NULL REFERENCES companies(company_id),
  drive_date            TEXT NOT NULL,  -- ISO date
  registration_deadline TEXT NOT NULL,  -- ISO date
  mode                  TEXT NOT NULL CHECK (mode IN ('On-campus','Virtual','Pool campus')),
  status                TEXT NOT NULL CHECK (status IN ('Completed','Upcoming'))
);

-- One prose document per role, used for keyword (BM25) and semantic search with citations.
CREATE TABLE role_documents (
  doc_id  TEXT PRIMARY KEY,                       -- e.g. placement:ROL0001
  role_id TEXT NOT NULL UNIQUE REFERENCES job_roles(role_id),
  title   TEXT NOT NULL,
  text    TEXT NOT NULL
);
CREATE VIRTUAL TABLE role_documents_fts USING fts5(
  title, text, content='role_documents', content_rowid='rowid'
);

CREATE INDEX idx_roles_company   ON job_roles(company_id);
CREATE INDEX idx_roles_category  ON job_roles(category);
CREATE INDEX idx_branch_branch   ON criteria_branches(branch);
CREATE INDEX idx_roleskills_skill ON role_skills(skill_id);
CREATE INDEX idx_drives_company  ON placement_drives(company_id);
CREATE INDEX idx_drives_date     ON placement_drives(drive_date);

CREATE VIEW v_role_overview AS
SELECT r.role_id, c.company_name, c.sector, c.company_type, c.tier AS company_tier,
       r.role_title, r.role_family, r.category, r.job_type,
       r.ctc_min_lpa, r.ctc_max_lpa, r.work_location, r.openings,
       e.min_cgpa, e.min_10th_pct, e.min_12th_pct,
       e.max_current_arrears, e.max_history_arrears,
       e.max_education_gap_years, e.min_attendance_pct,
       d.drive_date, d.registration_deadline, d.mode AS drive_mode, d.status AS drive_status
FROM job_roles r
JOIN companies c            ON c.company_id = r.company_id
JOIN eligibility_criteria e ON e.role_id = r.role_id
LEFT JOIN placement_drives d ON d.company_id = c.company_id;
