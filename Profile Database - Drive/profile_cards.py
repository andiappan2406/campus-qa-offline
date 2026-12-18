"""Builds and reads the PROFILE LAYER: one compact, labelled fact card per student that combines the Student, Placement
and Academic-Policy databases, so a language model (or any program) can answer from ONE small, complete record.

profile.db tables
  student_profile(student_id, sections_json)    the student's card, split into named sections (each section starts with a [tag])
  student_role_match(student_id, role_id, ...)  the student against EVERY role: eligible, failed checks, skill gaps, offer rule
  role_card(role_id, ...)                       one text card per role (company, pay, rules, skills, rounds, drive)
  course_card(course_code, ...)                 one text card per course (name, semester, credits, skills it builds)
  rule_card(rule_key, text)                     the college rules as short sentences
  field_dictionary(field, meaning, ...)         what every parameter in the cards means
Every fact line carries a tag such as [sql:results:2023CSE127:CSE603]; a model must quote tags, so every answer can be traced.
"""
import json
import os
import re
import sqlite3

CAT_RANK = {"Mass": 0, "Regular": 1, "Dream": 2, "Super Dream": 3}
LEVEL = {0: "none", 1: "basic", 2: "working", 3: "strong"}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
SECTION_ORDER = ["identity", "academic", "sgpa", "arrears", "courses", "attendance", "timetable", "exams", "skills", "placement", "best_roles", "rules"]

FIELD_DICTIONARY = [
    ("cgpa", "Cumulative grade point average of passed courses (latest passing attempt of each course, credit-weighted). Courses still failed are left out.", "0-10", "student.db students.cgpa"),
    ("sgpa", "Semester grade point average of one semester.", "0-10", "student.db semester_summary.sgpa"),
    ("credits_earned", "Credits of the courses the student has passed.", "number", "student.db students.credits_earned"),
    ("current_arrears", "Courses whose LATEST attempt is a fail (not cleared yet).", "count", "student.db students.current_arrears"),
    ("history_arrears", "Courses the student has EVER failed, even if cleared later. Always >= current_arrears.", "count", "student.db students.history_arrears"),
    ("tenth_pct / twelfth_pct", "Marks percentage in class 10 / class 12.", "percent", "student.db students"),
    ("education_gap_years", "Years of gap in education.", "years", "student.db students"),
    ("attendance", "Classes attended divided by classes held, per course, current semester so far.", "percent", "student.db attendance"),
    ("attendance_status", "eligible = 75% or more; condonable = 65% up to 75% (needs HOD approval); detained = below 65%.", "label", "academic_rules"),
    ("grade / result", "Grade O, A+, A, B+, B, C pass; U is fail. Pass needs external >= 20/60 and total >= 50/100.", "label", "student.db results"),
    ("attempt", "Attempt number of a course. A failed course may be attempted at most 3 times (1 regular + 2 arrear).", "1-3", "student.db results"),
    ("skill level", "1 basic, 2 working, 3 strong. A role asks for a minimum level per skill.", "1-3", "student.db student_skills / placement.db role_skills"),
    ("Required / Preferred", "Required skills must be met to qualify; Preferred skills only help.", "label", "placement.db role_skills"),
    ("category (tier)", "Company tier: Mass < Regular < Dream < Super Dream.", "label", "placement.db job_roles"),
    ("ctc", "Yearly pay in LPA (lakhs per annum). Interns may also get a monthly stipend.", "LPA", "placement.db job_roles"),
    ("eligible", "Yes only if ALL 8 checks pass: branch, CGPA, 10th %, 12th %, current arrears, history arrears, education gap, attendance.", "Yes/No", "placement.db eligibility_criteria"),
    ("offer rule", "A student can hold at most 2 offers and a later offer must be from a strictly higher category.", "rule", "knowledge.db placement_policy"),
    ("placement_status", "Not Yet Eligible, Registered, Placed or Opted Out.", "label", "student.db students"),
]


def connect(student_path, placement_path):
    db = sqlite3.connect(f"file:{student_path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("ATTACH DATABASE ? AS pl", (f"file:{placement_path}?mode=ro",))
    return db


def g(x):
    return f"{x:g}" if isinstance(x, float) else str(x)


def att_status(pct, rules):
    return "eligible" if pct >= float(rules["min_attendance_pct"]) else "condonable" if pct >= float(rules["condonation_floor_pct"]) else "detained"


# ------------------------------------------------------------------ build
def build(student_path, placement_path, out_path, policy_path=None, log=print):
    db = connect(student_path, placement_path)
    rules = dict(db.execute("SELECT rule_key, rule_value FROM academic_rules").fetchall())
    asof = db.execute("SELECT MAX(as_of_date) FROM attendance").fetchone()[0]
    if os.path.exists(out_path):
        os.remove(out_path)
    out = sqlite3.connect(out_path)
    out.executescript("""
    CREATE TABLE student_profile(student_id TEXT PRIMARY KEY, sections_json TEXT NOT NULL);
    CREATE TABLE student_role_match(student_id TEXT NOT NULL, role_id TEXT NOT NULL, eligible INTEGER NOT NULL, failed TEXT NOT NULL,
        req_met INTEGER NOT NULL, req_total INTEGER NOT NULL, gaps TEXT NOT NULL, offer_ok INTEGER NOT NULL, PRIMARY KEY(student_id, role_id));
    CREATE INDEX idx_match_role ON student_role_match(role_id, eligible, offer_ok);
    CREATE TABLE role_card(role_id TEXT PRIMARY KEY, company_id TEXT, company_name TEXT, title TEXT, category TEXT, text TEXT NOT NULL);
    CREATE TABLE course_card(course_code TEXT PRIMARY KEY, course_name TEXT, text TEXT NOT NULL);
    CREATE TABLE rule_card(rule_key TEXT PRIMARY KEY, text TEXT NOT NULL);
    CREATE TABLE field_dictionary(field TEXT PRIMARY KEY, meaning TEXT, unit_or_range TEXT, source TEXT);
    CREATE TABLE profile_meta(key TEXT PRIMARY KEY, value TEXT);
    """)
    out.executemany("INSERT INTO field_dictionary VALUES (?,?,?,?)", FIELD_DICTIONARY)

    # ---- placement side: roles ----
    crit = {r["role_id"]: r for r in db.execute("SELECT * FROM pl.eligibility_criteria")}
    brs, rskills, rounds = {}, {}, {}
    for r in db.execute("SELECT role_id, branch FROM pl.criteria_branches ORDER BY branch"):
        brs.setdefault(r[0], []).append(r[1])
    for r in db.execute("""SELECT rs.role_id, rs.skill_id, sk.skill_name, sk.category, rs.min_level, rs.importance FROM pl.role_skills rs
                           JOIN pl.skills sk USING(skill_id) ORDER BY rs.importance DESC, sk.skill_name"""):
        rskills.setdefault(r["role_id"], []).append(r)
    for r in db.execute("SELECT role_id, round_no, round_type FROM pl.selection_rounds ORDER BY role_id, round_no"):
        rounds.setdefault(r["role_id"], []).append(r["round_type"])
    drives = {r["company_id"]: r for r in db.execute("SELECT * FROM pl.placement_drives")}
    roles = {}
    for r in db.execute("SELECT r.*, c.company_name FROM pl.job_roles r JOIN pl.companies c USING(company_id)"):
        roles[r["role_id"]] = r
        c, d = crit[r["role_id"]], drives.get(r["company_id"])
        req = [f"{x['skill_name']} (level {x['min_level']})" for x in rskills.get(r["role_id"], []) if x["importance"] == "Required"]
        pref = [f"{x['skill_name']} (level {x['min_level']})" for x in rskills.get(r["role_id"], []) if x["importance"] != "Required"]
        lines = [f"[placement:{r['role_id']}] role_id={r['role_id']} | {r['role_title']} at {r['company_name']} | category={r['category']} | ctc={g(r['ctc_min_lpa'])}-{g(r['ctc_max_lpa'])} LPA"
                 + (f" | stipend=INR {r['stipend_per_month']}/month" if r["stipend_per_month"] else "") + (f" | openings={r['openings']}" if "openings" in r.keys() else ""),
                 f"  eligibility: branches={','.join(brs.get(r['role_id'], []))}; min_cgpa={g(c['min_cgpa'])}; min_10th={g(c['min_10th_pct'])}%; min_12th={g(c['min_12th_pct'])}%; "
                 f"max_current_arrears={c['max_current_arrears']}; max_history_arrears={c['max_history_arrears']}; max_education_gap_years={c['max_education_gap_years']}; min_attendance={g(c['min_attendance_pct'])}%",
                 f"  required_skills: {', '.join(req) or 'none'}", f"  preferred_skills: {', '.join(pref) or 'none'}",
                 f"  rounds: {' > '.join(rounds.get(r['role_id'], [])) or 'n/a'}"]
        if d:
            lines.append(f"  drive: date={d['drive_date']}; registration_deadline={d['registration_deadline']}; mode={d['mode']}; status={d['status']}")
        out.execute("INSERT INTO role_card VALUES (?,?,?,?,?,?)", (r["role_id"], r["company_id"], r["company_name"], r["role_title"], r["category"], "\n".join(lines)))
    log(f"roles: {len(roles)}")

    # ---- courses ----
    cskills = {}
    for r in db.execute("SELECT cs.course_code, sk.skill_name FROM course_skills cs JOIN skills sk USING(skill_id) ORDER BY sk.skill_name"):
        cskills.setdefault(r[0], []).append(r[1])
    courses = {}
    for r in db.execute("SELECT * FROM courses"):
        courses[r["course_code"]] = r
        out.execute("INSERT INTO course_card VALUES (?,?,?)", (r["course_code"], r["course_name"],
                    f"[sql:courses:{r['course_code']}] {r['course_code']} {r['course_name']} | semester {r['semester']} | {r['credits']} credits | {r['course_type']} | "
                    f"branch={r['branch_code'] or 'all'} | builds skills: {', '.join(cskills.get(r['course_code'], [])) or 'none'}"))

    # ---- rules ----
    lo, hi = g(float(rules["condonation_floor_pct"])), g(float(rules["min_attendance_pct"]))
    sentences = {
        "attendance": f"Attendance per course: {hi}% or more is eligible for the end-semester exam; {lo}% up to below {hi}% can be condoned with HOD approval; below {lo}% is detained in that course.",
        "pass": f"A course is passed with at least {rules['pass_external_marks']} of {rules['external_max_marks']} in the end-semester exam and at least {rules['pass_total_marks']} of 100 in total.",
        "attempts": f"A course can be attempted at most {rules['arrear_attempts']} times (1 regular + {int(rules['arrear_attempts']) - 1} arrear attempts); after that special permission is needed.",
        "offers": "A student can hold at most 2 offers; a later offer must be from a strictly higher category (Mass < Regular < Dream < Super Dream).",
        "cgpa": "CGPA is the credit-weighted average grade point of the latest passing attempt of each course; failed courses are excluded until cleared.",
    }
    for k, v in sentences.items():
        out.execute("INSERT INTO rule_card VALUES (?,?)", (k, v))

    # ---- bulk loads (student side) ----
    students = db.execute("SELECT * FROM students ORDER BY student_id").fetchall()
    sgpa, results, attend, skills, offers = {}, {}, {}, {}, {}
    for r in db.execute("SELECT * FROM semester_summary ORDER BY student_id, semester"):
        sgpa.setdefault(r["student_id"], []).append(r)
    for r in db.execute("""SELECT r.student_id, r.course_code, r.semester, r.attempt_no, r.grade, r.result, r.total_marks, c.course_name, c.credits
                           FROM results r JOIN courses c USING(course_code)
                           WHERE r.attempt_no = (SELECT MAX(attempt_no) FROM results x WHERE x.student_id=r.student_id AND x.course_code=r.course_code)
                           ORDER BY r.student_id, r.semester, r.course_code"""):
        results.setdefault(r["student_id"], []).append(r)
    for r in db.execute("""SELECT a.*, c.course_name FROM attendance a JOIN students s USING(student_id) JOIN courses c USING(course_code)
                           WHERE a.semester = s.current_semester ORDER BY a.student_id, a.course_code"""):
        attend.setdefault(r["student_id"], []).append(r)
    for r in db.execute("SELECT ss.*, sk.skill_name, sk.category FROM student_skills ss JOIN skills sk USING(skill_id) ORDER BY ss.student_id, ss.level DESC, sk.skill_name"):
        skills.setdefault(r["student_id"], []).append(r)
    for r in db.execute("SELECT * FROM placement_offers ORDER BY student_id, offer_date"):
        offers.setdefault(r["student_id"], []).append(r)
    tt = {}
    for r in db.execute("""SELECT t.*, c.course_name FROM timetable t LEFT JOIN courses c USING(course_code) ORDER BY branch_code, batch_year, section, period_no"""):
        tt.setdefault((r["branch_code"], r["batch_year"], r["section"]), []).append(r)
    ex = {}
    for r in db.execute("SELECT e.*, c.course_name FROM exam_schedule e JOIN courses c USING(course_code) ORDER BY exam_date, course_code"):
        ex.setdefault((r["branch_code"], r["batch_year"], r["semester"]), []).append(r)
    log(f"students: {len(students)}")

    # ---- match every student against every role, and build the cards ----
    match_rows, n_cards = [], 0
    for s in students:
        sid = s["student_id"]
        have = {x["skill_id"]: x["level"] for x in skills.get(sid, [])}
        offs = offers.get(sid, [])
        n_off, top_rank = len(offs), max([CAT_RANK[o["category"]] for o in offs], default=-1)
        cgpa = s["cgpa"] or 0
        att = s["current_sem_attendance_pct"] or 0
        best = []
        for rid, r in roles.items():
            c = crit[rid]
            f = []
            if s["branch_code"] not in brs.get(rid, []): f.append("branch")
            if cgpa < c["min_cgpa"]: f.append("CGPA")
            if s["tenth_pct"] < c["min_10th_pct"]: f.append("10th percentage")
            if s["twelfth_pct"] < c["min_12th_pct"]: f.append("12th percentage")
            if s["current_arrears"] > c["max_current_arrears"]: f.append("current arrears")
            if s["history_arrears"] > c["max_history_arrears"]: f.append("history of arrears")
            if s["education_gap_years"] > c["max_education_gap_years"]: f.append("education gap")
            if att < c["min_attendance_pct"]: f.append("attendance")
            req = [x for x in rskills.get(rid, []) if x["importance"] == "Required"]
            gaps = [x for x in req if have.get(x["skill_id"], 0) < x["min_level"]]
            offer_ok = 1 if (n_off < 2 and (n_off == 0 or CAT_RANK[r["category"]] > top_rank)) else 0
            match_rows.append((sid, rid, 0 if f else 1, ",".join(f), len(req) - len(gaps), len(req),
                               "; ".join(f"{x['skill_name']} (needs {LEVEL[x['min_level']]}, has {LEVEL[have.get(x['skill_id'], 0)]})" for x in gaps), offer_ok))
            if not f:
                best.append((len(gaps), -CAT_RANK[r["category"]], -r["ctc_max_lpa"], rid, offer_ok))
        best.sort()
        sections = _student_sections(s, rules, asof, sgpa.get(sid, []), results.get(sid, []), attend.get(sid, []), skills.get(sid, []), offs,
                                     tt.get((s["branch_code"], s["batch_year"], s["section"]), []), ex.get((s["branch_code"], s["batch_year"], s["current_semester"]), []),
                                     best, roles, sentences)
        out.execute("INSERT INTO student_profile VALUES (?,?)", (sid, json.dumps(sections, ensure_ascii=False)))
        n_cards += 1
        if len(match_rows) >= 100000:
            out.executemany("INSERT INTO student_role_match VALUES (?,?,?,?,?,?,?,?)", match_rows)
            match_rows = []
    out.executemany("INSERT INTO student_role_match VALUES (?,?,?,?,?,?,?,?)", match_rows)
    out.executemany("INSERT INTO profile_meta VALUES (?,?)", [("as_of_date", asof or ""), ("students", str(n_cards)), ("roles", str(len(roles))), ("version", "1")])
    n_pol = _copy_policy(out, policy_path, log)
    out.execute("INSERT INTO profile_meta VALUES ('policy_chunks', ?)", (str(n_pol),))
    out.commit()
    log(f"profile cards: {n_cards}")
    out.close()


def _student_sections(s, rules, asof, sg, res, att, sk, offs, tt, ex, best, roles, sentences):
    sid = s["student_id"]
    sec = {}
    sec["identity"] = (f"[sql:students:{sid}] student_id={sid} | name={s['full_name']} | branch={s['branch_code']} | batch_year={s['batch_year']} (graduation) | "
                       f"admission_year={s['admission_year']} | current_semester={s['current_semester']} | section={s['section']} | placement_status={s['placement_status']}")
    sec["academic"] = (f"[sql:students:{sid}] cgpa={g(round(s['cgpa'], 2)) if s['cgpa'] is not None else 'n/a'} | credits_earned={s['credits_earned']} | current_arrears={s['current_arrears']} | "
                       f"history_arrears={s['history_arrears']} | tenth_pct={g(s['tenth_pct'])} | twelfth_pct={g(s['twelfth_pct'])} | education_gap_years={s['education_gap_years']} | "
                       f"overall_attendance_this_semester={g(round(s['current_sem_attendance_pct'], 2)) if s['current_sem_attendance_pct'] is not None else 'n/a'}% (as of {asof})")
    sec["sgpa"] = (f"[sql:semester_summary:{sid}] SGPA by semester: " + "; ".join(
        f"semester {x['semester']}: sgpa={g(round(x['sgpa'], 2)) if x['sgpa'] is not None else 'n/a'}, credits_earned={x['credits_earned']}/{x['credits_registered']}, pending_arrears={x['pending_arrears']}" for x in sg)) if sg else ""
    fails = [x for x in res if x["result"] == "Fail"]
    m = int(rules["arrear_attempts"])
    sec["arrears"] = (f"[sql:results:{sid}] current arrears (latest attempt failed): " + "; ".join(
        f"{x['course_code']} {x['course_name']} (semester {x['semester']}, attempts used {x['attempt_no']}, left {max(0, m - x['attempt_no'])})" for x in fails)) if fails else f"[sql:students:{sid}] no current arrears"
    by_sem = {}
    for x in res:
        by_sem.setdefault(x["semester"], []).append(x)
    lines = [f"[sql:results:{sid}] latest attempt per course (code name | credits | grade | result | total marks | attempt):"]
    for k in sorted(by_sem):
        lines.append(f"  semester {k}: " + "; ".join(f"{x['course_code']} {x['course_name']} | {x['credits']}cr | {x['grade']} | {x['result']} | {x['total_marks']} | attempt {x['attempt_no']}" for x in by_sem[k]))
    sec["courses"] = "\n".join(lines)
    sec["attendance"] = (f"[sql:attendance:{sid}] attendance per course, semester {s['current_semester']}, as of {asof}: " + "; ".join(
        f"{x['course_code']} {x['course_name']} {g(round(x['attendance_pct'], 2))}% ({x['classes_attended']}/{x['classes_held']}, {att_status(x['attendance_pct'], rules)})" for x in att)) if att else ""
    if tt:
        byday = {}
        for x in tt:
            byday.setdefault(x["day_of_week"], []).append(x)
        sec["timetable"] = f"[sql:timetable:{s['branch_code']}:{s['batch_year']}:{s['section']}] timetable (P=period): " + " | ".join(
            f"{d}: " + ", ".join(f"P{x['period_no']} {x['start_time']} {x['course_name'] or x['activity']}" for x in byday[d]) for d in DAYS if d in byday)
    else:
        sec["timetable"] = ""
    up = [x for x in ex if (asof is None or x["exam_date"] >= asof)]
    sec["exams"] = (f"[sql:exam_schedule:{s['branch_code']}:{s['batch_year']}:{s['current_semester']}] upcoming exams: " + "; ".join(
        f"{x['exam_date']} {x['exam_type']} {x['course_code']} {x['course_name']}" + (f" ({x['session']})" if x["session"] else "") for x in up)) if up else f"[sql:exam_schedule:{s['branch_code']}:{s['batch_year']}:{s['current_semester']}] no upcoming exams"
    sec["skills"] = (f"[sql:student_skills:{sid}] skills (level 1 basic, 2 working, 3 strong): " + "; ".join(
        f"{x['skill_name']} ({x['category']}) L{x['level']} via {x['source']}" for x in sk)) if sk else f"[sql:student_skills:{sid}] no skills recorded"
    o = "; ".join(f"{x['company_name']} - {x['role_title']} ({x['category']}, {g(x['ctc_lpa'])} LPA, {x['offer_status']}, {x['offer_date']})" for x in offs)
    sec["placement"] = f"[sql:placement_offers:{sid}] placement_status={s['placement_status']}; offers held: {len(offs)}" + (f" -> {o}" if o else "")
    elig_n = len(best)
    full = sum(1 for b in best if b[0] == 0)
    top = [b for b in best if b[4]][:8]
    sec["best_roles"] = (f"[sql:match:{sid}] academically eligible roles: {elig_n}; with all required skills too: {full}. Best fits (role_id company - title, tier, max ctc, skills short): " +
                         "; ".join(f"{b[3]} {roles[b[3]]['company_name']} - {roles[b[3]]['role_title']} ({roles[b[3]]['category']}, {g(roles[b[3]]['ctc_max_lpa'])} LPA, {b[0]} short)" for b in top)) if elig_n else \
        f"[sql:match:{sid}] academically eligible roles: 0"
    sec["rules"] = " ".join(sentences[k] for k in ("attendance", "pass", "attempts", "offers"))
    return sec


# ------------------------------------------------------------------ read
KEYS = [
    ("sgpa", r"\b(sgpa|gpa|cgpa|grade point|semester (result|performance)|credits?)\b"),
    ("courses", r"\b(grade|marks?|result|subjects?|courses?|papers?|fail\w*|pass\w*|score|[A-Z]{2,4}\d{3}|sem(ester)? ?\d)\b"),
    ("arrears", r"\b(arrears?|backlogs?|fail\w*|attempts?)\b"),
    ("attendance", r"\b(attendance|present|absent|classes|detain\w*|condon\w*)\b"),
    ("timetable", r"\b(timetable|time table|periods?|lectures?|monday|tuesday|wednesday|thursday|friday|schedule|classes)\b"),
    ("exams", r"\b(exams?|tests?|hall ticket|internal assessment|end.?sem\w*)\b"),
    ("skills", r"\b(skills?|learn|study|improve|upskill|languages?|frameworks?|tools?|technolog\w+|prepare|roadmap)\b"),
    ("placement", r"\b(offers?|placed|placement|company|companies|package|ctc|salary|hired|selected)\b"),
    ("best_roles", r"\b(roles?|jobs?|companies|eligible|eligibility|apply|qualif\w+|suit\w*|fit|match\w*|openings?)\b"),
]


def _copy_policy(out, policy_path, log=print):
    """Copies the policy text (knowledge.db chunks) into profile.db so one file holds everything the LLM needs."""
    out.execute("CREATE TABLE IF NOT EXISTS policy_chunks(record_id TEXT PRIMARY KEY, title TEXT, text TEXT)")
    if not policy_path or not os.path.exists(policy_path):
        log("policy: knowledge.db not found, policy text not copied")
        return 0
    k = sqlite3.connect(policy_path)
    k.row_factory = sqlite3.Row
    n = 0
    for r in k.execute("""SELECT p.doc_id, p.section_no, p.heading, p.text, d.title AS doc_title
                          FROM parents p LEFT JOIN documents d USING(doc_id) ORDER BY p.doc_id, p.position"""):
        rid = f"policy:{r['doc_id']}:sec{r['section_no']}"
        title = f"{r['doc_title'] or r['doc_id']} - {r['heading'] or ''}".strip(" -")
        out.execute("INSERT OR REPLACE INTO policy_chunks VALUES (?,?,?)", (rid, title, r["text"]))
        n += 1
    log(f"policy chunks: {n}")
    return n


def pick_sections(question):
    """Which parts of the card this question needs. identity and academic are always included. The rest keeps the prompt short."""
    chosen = {"identity", "academic"}
    for name, rx in KEYS:
        if re.search(rx, question, re.I):
            chosen.add(name)
    if len(chosen) == 2:  # nothing specific: the most useful general parts
        chosen |= {"sgpa", "arrears", "attendance", "placement"}
    if re.search(r"\b(eligib\w+|apply|qualif\w+|skills?|learn|gap|lack|missing)\b", question, re.I):
        chosen |= {"skills"}
    chosen.add("rules")
    return [k for k in SECTION_ORDER if k in chosen]


class Profiles:
    def __init__(self, path):
        self.db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self.db.row_factory = sqlite3.Row

    def has(self, student_id):
        return self.db.execute("SELECT 1 FROM student_profile WHERE student_id=?", (student_id,)).fetchone() is not None

    def sections(self, student_id):
        r = self.db.execute("SELECT sections_json FROM student_profile WHERE student_id=?", (student_id,)).fetchone()
        return json.loads(r[0]) if r else None

    def card(self, student_id, question=None, sections=None, max_chars=3200):
        sec = self.sections(student_id)
        if sec is None:
            return None
        names = sections or (pick_sections(question) if question else SECTION_ORDER)
        out, used = [], 0
        for n in names:
            t = sec.get(n, "")
            if t and used + len(t) <= max_chars:
                out.append(t)
                used += len(t)
        return "\n".join(out)

    def role_card(self, role_id):
        r = self.db.execute("SELECT text FROM role_card WHERE role_id=?", (role_id,)).fetchone()
        return r[0] if r else None

    def course_card(self, code):
        r = self.db.execute("SELECT text FROM course_card WHERE course_code=?", (code.upper(),)).fetchone()
        return r[0] if r else None

    def match_text(self, student_id, role_id):
        r = self.db.execute("SELECT * FROM student_role_match WHERE student_id=? AND role_id=?", (student_id, role_id)).fetchone()
        if not r:
            return None
        return (f"[sql:match:{student_id}:{role_id}] eligible={'Yes' if r['eligible'] else 'No'}"
                + (f"; failed checks: {r['failed']}" if r["failed"] else "") + f"; required skills met {r['req_met']} of {r['req_total']}"
                + (f"; skill gaps: {r['gaps']}" if r["gaps"] else "") + f"; offer rule {'allows' if r['offer_ok'] else 'blocks'} a new offer from this category")

    def policy_text(self, question, k=3, max_chars=1800):
        """The policy chunks that share the most words with the question (simple keyword score; the engine's hybrid search is better)."""
        words = {w for w in re.findall(r"[a-z]{4,}", question.lower())} - {"what", "when", "does", "this", "that", "with", "from", "have", "about", "tell"}
        scored = []
        for rid, title, text in self.db.execute("SELECT record_id, title, text FROM policy_chunks"):
            low = (title + " " + text).lower()
            sc = sum(1 for w in words if w in low)
            if sc:
                scored.append((sc, rid, text))
        scored.sort(key=lambda x: -x[0])
        out, used = [], 0
        for _sc, rid, text in scored[:k]:
            piece = f"[{rid}] {text}"
            if used + len(piece) > max_chars:
                break
            out.append(piece)
            used += len(piece)
        return "\n".join(out)

    def rule_text(self):
        return " ".join(x[0] for x in self.db.execute("SELECT text FROM rule_card ORDER BY rule_key"))

    def dictionary(self):
        return [tuple(r) for r in self.db.execute("SELECT field, meaning, unit_or_range FROM field_dictionary")]
