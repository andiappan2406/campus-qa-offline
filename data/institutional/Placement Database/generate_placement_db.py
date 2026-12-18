#!/usr/bin/env python3
"""Build placement.db: a SYNTHETIC placement database for the AMYPO project.

Company names are real recruiters, but every figure (CTC, eligibility cut-offs,
openings, selection rounds, drive dates) is generated for illustration only.
The seed is fixed, so re-running rebuilds the same database.

Usage:  python3 generate_placement_db.py
"""
import datetime as dt
import os
import random
import sqlite3

SEED = 20261104
BATCH_YEAR = 2027
TODAY = dt.date(2026, 11, 4)  # drive status is computed against this date
HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "placement.db")
SCHEMA_PATH = os.path.join(HERE, "schema.sql")
rng = random.Random(SEED)

SCHEMA = """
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
"""

CITIES = ["Bengaluru", "Chennai", "Hyderabad", "Pune", "Mumbai", "Gurugram", "Noida", "Coimbatore"]
SW = ["CSE", "IT", "AIDS", "AIML", "CSBS"]
ELEC3 = ["ECE", "EEE", "EIE"]
ALL_BRANCHES = SW + ELEC3 + ["MECH", "MECHATRONICS", "AUTO", "CIVIL"]

# (name, sector, type, tier, hq_city, "family[:CategoryOverride],family,...")
COMPANIES = [
    # ---- Super Dream ----
    ("Google India", "Technology", "Product", "Super Dream", "Bengaluru", "sde,ds"),
    ("Microsoft India", "Technology", "Product", "Super Dream", "Hyderabad", "sde,ds"),
    ("Amazon Development Centre India", "E-commerce and Cloud", "Product", "Super Dream", "Bengaluru", "sde,ba"),
    ("Goldman Sachs", "Investment Banking", "BFSI", "Super Dream", "Bengaluru", "sde,quant"),
    ("Adobe India", "Software", "Product", "Super Dream", "Noida", "sde,ds"),
    ("Atlassian", "Software", "Product", "Super Dream", "Bengaluru", "sde"),
    ("Uber India", "Mobility Technology", "Product", "Super Dream", "Bengaluru", "sde,ds"),
    ("Intuit India", "Fintech Software", "Product", "Super Dream", "Bengaluru", "sde,da"),
    ("Salesforce India", "Cloud Software", "Product", "Super Dream", "Hyderabad", "sde,ba"),
    ("NVIDIA India", "Semiconductor", "Product", "Super Dream", "Bengaluru", "sde,vlsi"),
    ("Qualcomm India", "Semiconductor", "Product", "Super Dream", "Hyderabad", "vlsi,emb,sde"),
    ("Morgan Stanley", "Investment Banking", "BFSI", "Super Dream", "Mumbai", "sde,quant"),
    ("JPMorgan Chase", "Banking and Finance", "BFSI", "Super Dream", "Mumbai", "sde,tech_analyst"),
    ("Flipkart", "E-commerce", "Product", "Super Dream", "Bengaluru", "sde,da"),
    # ---- Dream ----
    ("Walmart Global Tech", "Retail Technology", "Product", "Dream", "Bengaluru", "sde,ds"),
    ("Cisco India", "Networking", "Product", "Dream", "Bengaluru", "sde,net"),
    ("Oracle India", "Software", "Product", "Dream", "Bengaluru", "sde,fs"),
    ("Texas Instruments India", "Semiconductor", "Product", "Dream", "Bengaluru", "vlsi,emb"),
    ("Samsung R&D Institute India", "Consumer Electronics", "Product", "Dream", "Bengaluru", "sde,emb"),
    ("Razorpay", "Fintech", "Startup/Scaleup", "Dream", "Bengaluru", "sde,fs"),
    ("PhonePe", "Fintech", "Startup/Scaleup", "Dream", "Bengaluru", "sde,da"),
    ("CRED", "Fintech", "Startup/Scaleup", "Dream", "Bengaluru", "sde"),
    ("Swiggy", "Consumer Technology", "Startup/Scaleup", "Dream", "Bengaluru", "sde,ds"),
    ("Zomato", "Consumer Technology", "Startup/Scaleup", "Dream", "Gurugram", "sde,da"),
    ("Meesho", "E-commerce", "Startup/Scaleup", "Dream", "Bengaluru", "sde,ds"),
    ("Zoho Corporation", "Software", "Product", "Dream", "Chennai", "sde,fs"),
    ("Freshworks", "SaaS", "Product", "Dream", "Chennai", "sde,qa"),
    ("Chargebee", "SaaS", "Product", "Dream", "Chennai", "sde,fs"),
    ("Kissflow", "SaaS", "Product", "Dream", "Chennai", "sde,fs"),
    ("SAP Labs India", "Enterprise Software", "Product", "Dream", "Bengaluru", "sde,qa"),
    ("VMware by Broadcom", "Cloud Software", "Product", "Dream", "Bengaluru", "sde,devops"),
    ("Dell Technologies", "Hardware and Software", "Product", "Dream", "Bengaluru", "sde,qa"),
    ("HP India", "Hardware", "Product", "Dream", "Bengaluru", "sde,emb"),
    ("Intel India", "Semiconductor", "Product", "Dream", "Bengaluru", "vlsi,emb"),
    ("Siemens Technology and Services", "Industrial Technology", "Core Engineering", "Dream", "Bengaluru", "sde,ctrl"),
    ("Bosch Global Software Technologies", "Automotive Software", "Core Engineering", "Dream", "Bengaluru", "sde,emb"),
    ("Thoughtworks", "Software Consulting", "Consulting", "Dream", "Bengaluru", "sde,qa"),
    ("Publicis Sapient", "Digital Consulting", "Consulting", "Dream", "Gurugram", "sde,cons"),
    ("EPAM Systems", "IT Services", "IT Services", "Dream", "Hyderabad", "sde,devops"),
    ("Barclays", "Banking and Finance", "BFSI", "Dream", "Pune", "tech_analyst,ba"),
    ("Deutsche Bank", "Banking and Finance", "BFSI", "Dream", "Pune", "tech_analyst,ba"),
    ("Wells Fargo", "Banking and Finance", "BFSI", "Dream", "Hyderabad", "tech_analyst,da"),
    ("American Express", "Payments and Finance", "BFSI", "Dream", "Gurugram", "sde,da"),
    ("Visa", "Payments", "BFSI", "Dream", "Bengaluru", "sde,da"),
    ("Mastercard", "Payments", "BFSI", "Dream", "Pune", "sde,ds"),
    ("Citi", "Banking and Finance", "BFSI", "Dream", "Pune", "tech_analyst,ba"),
    ("Fractal Analytics", "Analytics and AI", "Consulting", "Dream", "Mumbai", "ds,da"),
    ("Tiger Analytics", "Analytics and AI", "Consulting", "Dream", "Chennai", "ds,da"),
    ("ZS Associates", "Management Consulting", "Consulting", "Dream", "Pune", "cons,da"),
    ("Juspay", "Fintech", "Startup/Scaleup", "Dream", "Bengaluru", "sde"),
    ("Postman", "SaaS", "Startup/Scaleup", "Dream", "Bengaluru", "sde,qa"),
    ("Groww", "Fintech", "Startup/Scaleup", "Dream", "Bengaluru", "sde,da"),
    ("Zerodha", "Fintech", "Startup/Scaleup", "Dream", "Bengaluru", "sde"),
    ("Ericsson India", "Telecom", "Product", "Dream", "Chennai", "sde,net"),
    ("Nokia India", "Telecom", "Product", "Dream", "Chennai", "sde,net"),
    ("Honeywell", "Industrial Technology", "Core Engineering", "Dream", "Bengaluru", "sde,ctrl"),
    ("Schneider Electric", "Electrical and Automation", "Core Engineering", "Dream", "Bengaluru", "ctrl,elec"),
    ("ABB India", "Electrical and Automation", "Core Engineering", "Dream", "Bengaluru", "ctrl,elec"),
    ("GE Vernova", "Energy Technology", "Core Engineering", "Dream", "Bengaluru", "elec,mech"),
    ("Philips Innovation Campus", "Healthcare Technology", "Product", "Dream", "Bengaluru", "sde,emb"),
    ("Renault Nissan Technology and Business Centre", "Automotive", "Core Engineering", "Dream", "Chennai", "emb,sde"),
    ("Kovai.co", "Software", "Product", "Dream", "Coimbatore", "sde,fs"),
    # ---- Regular ----
    ("Tata Consultancy Services", "IT Services", "IT Services", "Regular", "Mumbai", "ase,ase_plus"),
    ("Infosys", "IT Services", "IT Services", "Regular", "Bengaluru", "ase,ase_plus"),
    ("Wipro", "IT Services", "IT Services", "Regular", "Bengaluru", "ase,ase_plus"),
    ("HCLTech", "IT Services", "IT Services", "Regular", "Noida", "ase,da"),
    ("Tech Mahindra", "IT Services", "IT Services", "Regular", "Pune", "ase,net"),
    ("Cognizant", "IT Services", "IT Services", "Regular", "Chennai", "ase,ase_plus"),
    ("Capgemini", "IT Services", "IT Services", "Regular", "Mumbai", "ase,ase_plus"),
    ("Accenture", "IT Services", "IT Services", "Regular", "Bengaluru", "ase,ba"),
    ("LTIMindtree", "IT Services", "IT Services", "Regular", "Mumbai", "ase,qa"),
    ("Mphasis", "IT Services", "IT Services", "Regular", "Bengaluru", "ase,qa"),
    ("Hexaware Technologies", "IT Services", "IT Services", "Regular", "Mumbai", "ase,qa"),
    ("Persistent Systems", "IT Services", "IT Services", "Regular", "Pune", "ase,sde:Dream"),
    ("Coforge", "IT Services", "IT Services", "Regular", "Noida", "ase,qa"),
    ("Zensar Technologies", "IT Services", "IT Services", "Regular", "Pune", "ase,qa"),
    ("Birlasoft", "IT Services", "IT Services", "Regular", "Noida", "ase,da"),
    ("Sonata Software", "IT Services", "IT Services", "Regular", "Bengaluru", "ase,fs"),
    ("Mastek", "IT Services", "IT Services", "Regular", "Mumbai", "ase,qa"),
    ("Virtusa", "IT Services", "IT Services", "Regular", "Chennai", "ase,devops"),
    ("Happiest Minds Technologies", "IT Services", "IT Services", "Regular", "Bengaluru", "ase,devops"),
    ("DXC Technology", "IT Services", "IT Services", "Regular", "Bengaluru", "ase,net"),
    ("IBM India", "IT Services", "IT Services", "Regular", "Bengaluru", "ase,ba"),
    ("Nagarro", "IT Services", "IT Services", "Regular", "Gurugram", "ase,qa"),
    ("Ramco Systems", "Enterprise Software", "Product", "Regular", "Chennai", "ase,fs"),
    ("Aspire Systems", "IT Services", "IT Services", "Regular", "Chennai", "ase,qa"),
    ("Sify Technologies", "IT and Telecom", "IT Services", "Regular", "Chennai", "ase,net"),
    ("Genpact", "Business Process and Analytics", "BPM", "Regular", "Gurugram", "proc,da"),
    ("Deloitte USI", "Consulting", "Consulting", "Regular", "Hyderabad", "cons,tech_analyst"),
    ("EY GDS", "Consulting", "Consulting", "Regular", "Bengaluru", "cons,tech_analyst"),
    ("KPMG Global Services", "Consulting", "Consulting", "Regular", "Bengaluru", "cons,da"),
    ("PwC Acceleration Center", "Consulting", "Consulting", "Regular", "Bengaluru", "cons,tech_analyst"),
    ("Mu Sigma", "Analytics", "Consulting", "Regular", "Bengaluru", "da,ds"),
    ("Cyient", "Engineering Services", "Core Engineering", "Regular", "Hyderabad", "emb,mech"),
    ("KPIT Technologies", "Automotive Software", "Core Engineering", "Regular", "Pune", "emb,sde"),
    ("Tata Elxsi", "Engineering Services", "Core Engineering", "Regular", "Bengaluru", "emb,sde"),
    ("L&T Technology Services", "Engineering Services", "Core Engineering", "Regular", "Mumbai", "emb,mech"),
    ("Tessolve Semiconductor", "Semiconductor Services", "Core Engineering", "Regular", "Bengaluru", "vlsi,emb"),
    ("Ford Global Business Services", "Automotive", "Core Engineering", "Regular", "Chennai", "da,ase"),
    ("Hyundai Motor India", "Automotive", "Core Engineering", "Regular", "Chennai", "mech,elec"),
    ("Tata Motors", "Automotive", "Core Engineering", "Regular", "Mumbai", "mech,elec"),
    ("Mahindra and Mahindra", "Automotive", "Core Engineering", "Regular", "Mumbai", "mech,elec"),
    ("Ashok Leyland", "Automotive", "Core Engineering", "Regular", "Chennai", "mech,elec"),
    ("TVS Motor Company", "Automotive", "Core Engineering", "Regular", "Chennai", "mech,elec"),
    ("Royal Enfield", "Automotive", "Core Engineering", "Regular", "Chennai", "mech,elec"),
    ("Daimler India Commercial Vehicles", "Automotive", "Core Engineering", "Regular", "Chennai", "mech,emb"),
    ("ZF Group India", "Automotive Components", "Core Engineering", "Regular", "Chennai", "mech,emb"),
    ("Caterpillar India", "Heavy Machinery", "Core Engineering", "Regular", "Chennai", "mech,elec"),
    ("Larsen and Toubro", "Engineering and Construction", "Core Engineering", "Regular", "Chennai", "civil,elec,mech"),
    ("Tata Steel", "Metals", "Core Engineering", "Regular", "Jamshedpur", "mech,elec"),
    ("Reliance Industries", "Conglomerate", "Core Engineering", "Regular", "Mumbai", "mech,elec"),
    ("Tube Investments of India", "Engineering", "Core Engineering", "Regular", "Chennai", "mech,elec"),
    ("Saint-Gobain India", "Materials", "Core Engineering", "Regular", "Chennai", "mech,elec"),
    ("Pricol", "Automotive Components", "Core Engineering", "Regular", "Coimbatore", "mech,elec"),
    ("LMW", "Textile Machinery", "Core Engineering", "Regular", "Coimbatore", "mech,elec"),
    ("ELGi Equipments", "Industrial Equipment", "Core Engineering", "Regular", "Coimbatore", "mech,elec"),
    ("HDFC Bank", "Banking", "BFSI", "Regular", "Mumbai", "mt,tech_analyst"),
    ("ICICI Bank", "Banking", "BFSI", "Regular", "Mumbai", "mt,tech_analyst"),
    ("Axis Bank", "Banking", "BFSI", "Regular", "Mumbai", "mt,tech_analyst"),
    ("Kotak Mahindra Bank", "Banking", "BFSI", "Regular", "Mumbai", "mt,tech_analyst"),
    ("Bajaj Finserv", "Financial Services", "BFSI", "Regular", "Pune", "mt,tech_analyst"),
    # ---- Mass ----
    ("Infosys BPM", "Business Process Management", "BPM", "Mass", "Bengaluru", "proc"),
    ("Firstsource", "Business Process Management", "BPM", "Mass", "Mumbai", "proc"),
    ("Concentrix", "Customer Experience", "BPM", "Mass", "Gurugram", "proc"),
    ("WNS", "Business Process Management", "BPM", "Mass", "Mumbai", "proc"),
    ("Teleperformance", "Customer Experience", "BPM", "Mass", "Hyderabad", "proc"),
    ("Sutherland Global", "Business Process Management", "BPM", "Mass", "Chennai", "proc"),
    ("Muthoot Finance", "Financial Services", "BFSI", "Mass", "Kochi", "mt"),
    ("Manappuram Finance", "Financial Services", "BFSI", "Mass", "Thrissur", "mt"),
    ("Cholamandalam Investment and Finance", "Financial Services", "BFSI", "Mass", "Chennai", "mt"),
    ("Shriram Finance", "Financial Services", "BFSI", "Mass", "Chennai", "mt"),
]

SKILLS = [
    ("Python", "Programming"), ("Java", "Programming"), ("C++", "Programming"),
    ("C", "Programming"), ("JavaScript", "Programming"),
    ("Data Structures", "Computer Science"), ("Algorithms", "Computer Science"),
    ("OOP", "Computer Science"), ("SQL", "Computer Science"),
    ("Operating Systems", "Computer Science"), ("Computer Networks", "Computer Science"),
    ("System Design", "Computer Science"), ("Git", "Computer Science"),
    ("REST APIs", "Computer Science"),
    ("HTML/CSS", "Web"), ("React", "Web"), ("Node.js", "Web"),
    ("Statistics", "Data"), ("Probability", "Data"), ("Machine Learning", "Data"),
    ("Deep Learning", "Data"), ("Data Visualization", "Data"), ("Excel", "Data"),
    ("Linux", "Cloud and DevOps"), ("Docker", "Cloud and DevOps"),
    ("Kubernetes", "Cloud and DevOps"), ("AWS", "Cloud and DevOps"),
    ("CI/CD", "Cloud and DevOps"),
    ("Manual Testing", "Testing"), ("Selenium", "Testing"),
    ("Digital Electronics", "Electronics"), ("Embedded C", "Electronics"),
    ("Microcontrollers", "Electronics"), ("RTOS", "Electronics"),
    ("Verilog", "Electronics"), ("Analog Circuits", "Electronics"),
    ("Communication Protocols", "Electronics"),
    ("Electrical Machines", "Electrical"), ("Power Systems", "Electrical"),
    ("Control Systems", "Electrical"), ("PLC and SCADA", "Electrical"),
    ("CAD", "Mechanical"), ("Thermodynamics", "Mechanical"),
    ("Manufacturing Processes", "Mechanical"), ("Quality and Six Sigma", "Mechanical"),
    ("Structural Analysis", "Civil"), ("Estimating and Costing", "Civil"),
    ("AutoCAD", "Civil"), ("Project Planning", "Civil"),
    ("Communication", "Professional"), ("Aptitude", "Professional"),
    ("Problem Solving", "Professional"), ("Teamwork", "Professional"),
    ("Banking Basics", "Professional"),
]
SKILL_ID = {name: f"SKL{i:03d}" for i, (name, _) in enumerate(SKILLS, start=1)}

# family code -> (label, title, blurb, required [(skill, base)], preferred [(skill, base)])
# base 2 = core skill, 1 = secondary. LANG is replaced by Python, Java or C++ per role.
FAMILIES = {
    "sde": ("Software Development", "Software Engineer",
            "Design, build and test software features, and work with senior engineers on code reviews and releases.",
            [("Data Structures", 2), ("Algorithms", 2), ("LANG", 2), ("OOP", 1)],
            [("SQL", 1), ("Git", 1), ("Operating Systems", 1), ("System Design", 1)]),
    "ds": ("Data Science", "Data Scientist",
           "Build and evaluate machine learning models on large datasets and present findings to stakeholders.",
           [("Python", 2), ("Machine Learning", 2), ("Statistics", 2), ("SQL", 1)],
           [("Deep Learning", 1), ("Data Visualization", 1)]),
    "da": ("Data Analytics", "Data Analyst",
           "Analyse business data with SQL and spreadsheets, build dashboards and report insights.",
           [("SQL", 2), ("Excel", 2), ("Statistics", 1), ("Data Visualization", 2)],
           [("Python", 1)]),
    "qa": ("Quality Engineering", "Quality Engineer",
           "Plan and run manual and automated tests, log defects and help improve release quality.",
           [("Manual Testing", 2), ("SQL", 1), ("LANG", 1)],
           [("Selenium", 2), ("CI/CD", 1)]),
    "devops": ("Cloud and DevOps", "Cloud and DevOps Engineer",
               "Maintain build pipelines, containers and cloud infrastructure, and monitor services.",
               [("Linux", 2), ("Docker", 2), ("CI/CD", 2), ("AWS", 1)],
               [("Kubernetes", 1), ("Python", 1)]),
    "ase": ("Software Services", "Associate Software Engineer",
            "Join a delivery team as a trainee, learn the project stack through training and work on development and support tasks.",
            [("LANG", 2), ("SQL", 1), ("Data Structures", 1), ("Aptitude", 2)],
            [("Communication", 1)]),
    "ase_plus": ("Software Services", "Associate Software Engineer (Advanced)",
                 "Take an advanced trainee role with a stronger focus on programming and problem solving, after a training programme.",
                 [("Data Structures", 2), ("Algorithms", 1), ("LANG", 2), ("SQL", 1), ("Aptitude", 2)],
                 [("Problem Solving", 2)]),
    "ba": ("Business Analysis", "Business Analyst",
           "Gather requirements, analyse processes and data, and coordinate between business and technical teams.",
           [("SQL", 1), ("Excel", 2), ("Communication", 2), ("Data Visualization", 1)],
           [("Statistics", 1)]),
    "fs": ("Full Stack Development", "Full Stack Developer",
           "Build web applications across front end and back end, including APIs and databases.",
           [("JavaScript", 2), ("HTML/CSS", 2), ("React", 2), ("Node.js", 1), ("SQL", 1)],
           [("REST APIs", 1), ("Git", 1)]),
    "emb": ("Embedded Systems", "Embedded Software Engineer",
            "Develop and test firmware for microcontroller-based products and work on hardware-software integration.",
            [("Embedded C", 2), ("Microcontrollers", 2), ("Digital Electronics", 2)],
            [("RTOS", 1), ("Communication Protocols", 1)]),
    "vlsi": ("VLSI Design", "VLSI Design Engineer",
             "Work on digital design, verification and physical design flows for chips.",
             [("Digital Electronics", 2), ("Verilog", 2), ("Analog Circuits", 1)],
             [("Linux", 1), ("Python", 1)]),
    "mech": ("Mechanical Engineering", "Graduate Engineer Trainee (Mechanical)",
             "Work in design, manufacturing or quality teams as a graduate engineer trainee.",
             [("Thermodynamics", 2), ("Manufacturing Processes", 2), ("CAD", 2)],
             [("Quality and Six Sigma", 1), ("Communication", 1)]),
    "elec": ("Electrical Engineering", "Graduate Engineer Trainee (Electrical)",
             "Work in electrical design, maintenance or projects as a graduate engineer trainee.",
             [("Electrical Machines", 2), ("Power Systems", 2), ("Control Systems", 1)],
             [("PLC and SCADA", 1), ("Communication", 1)]),
    "civil": ("Civil Engineering", "Graduate Engineer Trainee (Civil)",
              "Support site execution, planning, estimation and quality checks on construction projects.",
              [("Structural Analysis", 2), ("Estimating and Costing", 1), ("AutoCAD", 2)],
              [("Project Planning", 1), ("Communication", 1)]),
    "ctrl": ("Automation and Controls", "Automation and Controls Engineer",
             "Work on industrial automation, PLC programming and control panels.",
             [("PLC and SCADA", 2), ("Control Systems", 2), ("Electrical Machines", 1)],
             [("Embedded C", 1)]),
    "quant": ("Quantitative Analysis", "Quantitative Analyst",
              "Research and implement quantitative models and trading or risk tools using probability, statistics and code.",
              [("Probability", 3), ("Statistics", 2), ("Data Structures", 2), ("Python", 2)],
              [("Machine Learning", 1)]),
    "tech_analyst": ("Technology Analysis", "Technology Analyst",
                     "Build and maintain internal technology applications in a technology analyst role.",
                     [("LANG", 2), ("SQL", 2), ("Data Structures", 1), ("Aptitude", 2)],
                     [("Communication", 1), ("Banking Basics", 1)]),
    "mt": ("Management Trainee", "Management Trainee",
           "Complete a structured trainee programme across branches, customer service and operations.",
           [("Communication", 2), ("Aptitude", 2), ("Problem Solving", 1)],
           [("Excel", 1), ("Banking Basics", 1)]),
    "proc": ("Process and Operations", "Process Associate",
             "Handle customer or back-office processes, with training in communication and systems.",
             [("Communication", 2), ("Aptitude", 1), ("Teamwork", 1)],
             [("Excel", 1)]),
    "cons": ("Consulting", "Associate Consultant",
             "Support client projects through research, analysis, documentation and presentations.",
             [("Communication", 2), ("Excel", 2), ("Problem Solving", 2), ("Aptitude", 2)],
             [("SQL", 1), ("Data Visualization", 1)]),
    "net": ("Networking", "Network Engineer",
            "Configure, monitor and troubleshoot network infrastructure and related services.",
            [("Computer Networks", 2), ("Linux", 1), ("Python", 1)],
            [("AWS", 1)]),
}

DEFAULT_CATEGORY = {"ase_plus": "Dream", "proc": "Mass"}


def level(base, cat):
    adj = {"Mass": -1, "Regular": 0, "Dream": 1 if base >= 2 else 0, "Super Dream": 1}[cat]
    return max(1, min(3, base + adj))


def ctc_for(cat, family):
    if family == "ase_plus":
        lo = rng.choice([6.5, 7, 7.5, 8, 9])
        hi = lo + rng.choice([0.5, 1, 1.5, 2])
    elif cat == "Super Dream":
        lo = rng.choice([20, 22, 24, 26, 28, 30, 32])
        hi = lo + rng.choice([4, 6, 8, 10, 12, 15, 20])
    elif cat == "Dream":
        lo = rng.choice([8, 9, 10, 11, 12, 14, 16])
        hi = lo + rng.choice([1, 2, 3, 4, 5, 6])
    elif cat == "Regular":
        lo = rng.choice([3.5, 3.6, 4, 4.5, 5, 5.5, 6])
        hi = lo + rng.choice([0, 0.5, 1, 1.5, 2])
    else:
        lo = rng.choice([2.4, 2.8, 3, 3.2, 3.5])
        hi = lo + rng.choice([0, 0.3, 0.5, 0.8])
    return round(lo, 2), round(hi, 2)


def openings_for(cat):
    lo, hi = {"Super Dream": (2, 10), "Dream": (5, 25), "Regular": (20, 150), "Mass": (30, 200)}[cat]
    return rng.randint(lo, hi)


def eligibility_for(cat):
    if cat == "Super Dream":
        return dict(cgpa=rng.choice([7.5, 8.0, 8.0, 8.5]), p10=rng.choice([75, 80, 85]),
                    p12=rng.choice([75, 80, 85]), cur=0, hist=0, gap=0, att=75)
    if cat == "Dream":
        return dict(cgpa=rng.choice([7.0, 7.0, 7.5, 8.0]), p10=rng.choice([70, 75, 75, 80]),
                    p12=rng.choice([70, 75, 75, 80]), cur=0, hist=rng.choice([0, 0, 1]),
                    gap=rng.choice([0, 0, 1]), att=75)
    if cat == "Regular":
        return dict(cgpa=rng.choice([6.0, 6.5, 6.5, 7.0]), p10=rng.choice([60, 65, 70]),
                    p12=rng.choice([60, 65, 70]), cur=0, hist=rng.choice([0, 1, 2]),
                    gap=rng.choice([0, 1, 2]), att=rng.choice([70, 75, 75]))
    return dict(cgpa=rng.choice([5.0, 5.5, 6.0]), p10=rng.choice([50, 55, 60]),
                p12=rng.choice([50, 55, 60]), cur=rng.choice([0, 1]), hist=rng.choice([1, 2, 3]),
                gap=rng.choice([1, 2, 3]), att=rng.choice([65, 70, 75]))


def branches_for(family, cat):
    if family in ("ds", "da"):
        return list(SW)
    if family == "emb":
        return ELEC3 + (["CSE", "IT"] if cat in ("Super Dream", "Dream") else [])
    if family == "vlsi":
        return list(ELEC3)
    if family == "mech":
        return ["MECH", "AUTO", "MECHATRONICS"]
    if family == "elec":
        return list(ELEC3)
    if family == "ctrl":
        return ["EEE", "ECE", "EIE", "MECHATRONICS", "MECH"]
    if family == "civil":
        return ["CIVIL"]
    if family == "net":
        return ["ECE", "EEE", "EIE", "CSE", "IT"]
    if family == "quant":
        return SW + ["ECE"]
    if family in ("mt", "proc") or cat == "Mass":
        return list(ALL_BRANCHES)
    if family in ("ase", "ase_plus", "ba", "cons") and cat == "Regular":
        return list(ALL_BRANCHES)
    if cat == "Super Dream":
        return SW + ["ECE"]
    return SW + ELEC3


def rounds_for(family, cat, ctype):
    sd = [("Online Assessment", "Two timed coding problems on data structures and algorithms."),
          ("Technical Interview 1", "Data structures and algorithms with live coding."),
          ("Technical Interview 2", "Problem solving, design discussion and project deep-dive."),
          ("Hiring Manager Interview", "Behavioural questions and role fit.")]
    dream = [("Online Assessment", "Aptitude and coding sections."),
             ("Technical Interview", "Core computer science fundamentals, coding and projects."),
             ("HR Interview", "Communication, motivation and relocation.")]
    regular = [("Online Aptitude Test", "Quantitative, logical and verbal sections."),
               ("Coding Assessment", "One or two basic coding problems."),
               ("Technical Interview", "Programming basics, databases and projects."),
               ("HR Interview", "Communication and willingness to relocate.")]
    mass = [("Aptitude Test", "Quantitative, logical and verbal sections."),
            ("Group Discussion and Interview", "Communication assessment."),
            ("HR Interview", "Final fit and document verification.")]
    core = [("Technical Aptitude Test", "Core branch fundamentals and aptitude."),
            ("Technical Interview", "Branch subjects and projects."),
            ("HR Interview", "Communication and relocation.")]
    semi = [("Online Assessment", "Digital electronics, aptitude and C programming."),
            ("Technical Interview 1", "Digital design or embedded fundamentals."),
            ("Technical Interview 2", "Project deep-dive and problem solving."),
            ("HR Interview", "Role fit and relocation.")]
    bfsi = [("Online Assessment", "Aptitude, logical reasoning and verbal ability."),
            ("Group Discussion", "Current affairs and business topics."),
            ("Interview", "Role fit and basic banking awareness.")]
    quant = [("Online Assessment", "Probability, puzzles and coding."),
             ("Technical Interview 1", "Probability and statistics."),
             ("Technical Interview 2", "Coding and problem solving."),
             ("Hiring Manager Interview", "Behavioural questions and role fit.")]
    consulting = [("Online Assessment", "Aptitude and logical reasoning."),
                  ("Case and Group Discussion", "Structured problem solving."),
                  ("Interview", "Business thinking and communication."),
                  ("HR Interview", "Motivation and relocation.")]
    if family == "quant":
        return quant
    if family in ("vlsi", "emb"):
        return semi
    if family in ("mech", "elec", "civil", "ctrl"):
        return core
    if family == "mt":
        return bfsi
    if family == "proc":
        return mass
    if family in ("cons", "ba") and ctype == "Consulting":
        return consulting
    return {"Super Dream": sd, "Dream": dream, "Regular": regular, "Mass": mass}[cat]


def pick_locations(hq, ctype):
    locs = [hq]
    if hq in CITIES:
        k = rng.choice([0, 0, 1]) if ctype in ("Core Engineering", "BPM") else rng.choice([0, 1, 1, 2])
        locs += rng.sample([c for c in CITIES if c != hq], k)
    return " / ".join(locs)


def weekday_between(start, end):
    span = (end - start).days
    while True:
        d = start + dt.timedelta(days=rng.randint(0, span))
        if d.weekday() < 5:
            return d


def main():
    for p in (DB_PATH,):
        if os.path.exists(p):
            os.remove(p)
    with open(SCHEMA_PATH, "w", encoding="utf-8") as f:
        f.write(SCHEMA.strip() + "\n")

    db = sqlite3.connect(DB_PATH)
    db.executescript(SCHEMA)

    db.executemany("INSERT INTO skills VALUES (?,?,?)",
                   [(SKILL_ID[n], n, c) for n, c in SKILLS])

    role_no = 0
    drive_no = 0
    start, end = dt.date(2026, 8, 3), dt.date(2027, 2, 26)

    for idx, (name, sector, ctype, tier, hq, fams) in enumerate(COMPANIES, start=1):
        cid = f"CMP{idx:03d}"
        db.execute("INSERT INTO companies (company_id, company_name, sector, company_type, tier, hq_city) "
                   "VALUES (?,?,?,?,?,?)", (cid, name, sector, ctype, tier, hq))

        location = pick_locations(hq, ctype)

        # one placement drive per company
        drive_no += 1
        d = weekday_between(start, end)
        deadline = d - dt.timedelta(days=rng.randint(3, 7))
        mode = rng.choices(["On-campus", "Virtual", "Pool campus"], weights=[60, 25, 15])[0]
        status = "Completed" if d < TODAY else "Upcoming"
        db.execute("INSERT INTO placement_drives VALUES (?,?,?,?,?,?)",
                   (f"DRV{drive_no:03d}", cid, d.isoformat(), deadline.isoformat(), mode, status))

        for spec in fams.split(","):
            fam, _, override = spec.partition(":")
            label, title, blurb, req, pref = FAMILIES[fam]
            cat = override or DEFAULT_CATEGORY.get(fam, tier)
            role_no += 1
            rid = f"ROL{role_no:04d}"

            job_type, stipend = "Full-time", None
            if cat == "Super Dream" and fam in ("sde", "ds") and rng.random() < 0.3:
                job_type = "Internship + PPO"
                stipend = rng.choice([40000, 50000, 60000, 70000, 80000, 100000])
                title_final = f"{title} Intern (PPO)"
            else:
                title_final = title

            ctc_lo, ctc_hi = ctc_for(cat, fam)
            openings = openings_for(cat)

            # skills
            lang = rng.choice(["Python", "Java", "C++"])
            role_skills = {}
            for sk, base in req:
                sk = lang if sk == "LANG" else sk
                role_skills.setdefault(sk, ("Required", level(base, cat)))
            for sk, base in pref:
                if sk == "System Design" and cat not in ("Dream", "Super Dream"):
                    continue
                sk = lang if sk == "LANG" else sk
                role_skills.setdefault(sk, ("Preferred", level(base, cat)))
            req_names = [s for s, (imp, _) in role_skills.items() if imp == "Required"]

            # eligibility
            e = eligibility_for(cat)
            branches = branches_for(fam, cat)
            btxt = "all engineering branches" if set(branches) == set(ALL_BRANCHES) else ", ".join(branches)
            cur_txt = "no current arrears" if e["cur"] == 0 else f"at most {e['cur']} current arrear(s)"
            hist_txt = "no history of arrears" if e["hist"] == 0 else f"at most {e['hist']} history of arrears"
            gap_txt = "no education gap" if e["gap"] == 0 else f"an education gap of up to {e['gap']} year(s)"
            notes = (f"Minimum CGPA {e['cgpa']:.1f}; at least {e['p10']}% in 10th and {e['p12']}% in 12th; "
                     f"{cur_txt}; {hist_txt}; {gap_txt}; minimum {e['att']}% college attendance. "
                     f"Open to {btxt}.")

            description = (f"{name} is hiring {title_final} for the {BATCH_YEAR} graduating batch, "
                           f"with work locations in {location}. {blurb} "
                           f"Key skills: {', '.join(req_names[:3])}.")

            db.execute("INSERT INTO job_roles VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       (rid, cid, title_final, label, cat, job_type, ctc_lo, ctc_hi, stipend,
                        location, openings, description))
            db.execute("INSERT INTO eligibility_criteria VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (rid, BATCH_YEAR, e["cgpa"], e["p10"], e["p12"], e["cur"], e["hist"],
                        e["gap"], e["att"], notes))
            db.executemany("INSERT INTO criteria_branches VALUES (?,?)", [(rid, b) for b in branches])
            db.executemany("INSERT INTO role_skills VALUES (?,?,?,?)",
                           [(rid, SKILL_ID[s], imp, lv) for s, (imp, lv) in role_skills.items()])

            rounds = rounds_for(fam, cat, ctype)
            db.executemany("INSERT INTO selection_rounds VALUES (?,?,?,?)",
                           [(rid, i, t, desc) for i, (t, desc) in enumerate(rounds, start=1)])

            if job_type == "Internship + PPO":
                pay = (f"Stipend of INR {stipend:,} per month during the internship, converting to "
                       f"{ctc_lo:g} to {ctc_hi:g} LPA on a full-time offer.")
            else:
                pay = f"CTC range of {ctc_lo:g} to {ctc_hi:g} LPA."
            doc_text = (f"{description} Eligibility: {notes} "
                        f"Selection process: {', '.join(t for t, _ in rounds)}. {pay} "
                        f"Openings: {openings}. Drive: {mode} on {d.isoformat()} "
                        f"(registration closes {deadline.isoformat()}).")
            db.execute("INSERT INTO role_documents VALUES (?,?,?,?)",
                       (f"placement:{rid}", rid, f"{name} - {title_final}", doc_text))

    db.execute("INSERT INTO role_documents_fts(role_documents_fts) VALUES ('rebuild')")
    db.commit()
    db.execute("ANALYZE")
    db.commit()
    db.close()
    print(f"Built {DB_PATH}")


if __name__ == "__main__":
    main()
