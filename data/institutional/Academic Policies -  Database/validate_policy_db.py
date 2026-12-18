#!/usr/bin/env python3
"""Checks for knowledge.db. If student.db is next to it, also checks the rules match academic_rules."""
import os, re, sqlite3, sys
HERE = os.path.dirname(os.path.abspath(__file__))
db = sqlite3.connect(os.path.join(HERE, "knowledge.db"))
db.execute("PRAGMA foreign_keys = ON")
res = []
def q(sql, *a): return db.execute(sql, a).fetchall()
def check(name, ok, detail=""):
    res.append(ok); print("PASS" if ok else "FAIL", "-", name, f"[{detail}]" if detail != "" else "")

check("integrity_check", q("PRAGMA integrity_check")[0][0] == "ok")
check("foreign_key_check clean", q("PRAGMA foreign_key_check") == [])
check(">= 10 documents, >= 60 sections", q("SELECT COUNT(*) FROM documents")[0][0] >= 10 and q("SELECT COUNT(*) FROM parents")[0][0] >= 60)
check("every document has >= 4 sections",
      q("SELECT COUNT(*) FROM documents d WHERE (SELECT COUNT(*) FROM parents p WHERE p.doc_id=d.doc_id) < 4")[0][0] == 0)
check("every parent has >= 1 child", q("SELECT COUNT(*) FROM parents p WHERE NOT EXISTS (SELECT 1 FROM children c WHERE c.parent_id=p.parent_id)")[0][0] == 0)
bad = 0
for pid, text in q("SELECT parent_id, text FROM parents"):
    joined = " ".join(r[0] for r in q("SELECT text FROM children WHERE parent_id=? ORDER BY seq", pid))
    if joined != text: bad += 1
check("children joined in order equal their parent text exactly", bad == 0, f"bad={bad}")
sizes = [len(re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", t)) for (t,) in q("SELECT text FROM children")]
check("chunk size is 1-4 sentences", max(sizes) <= 4, f"max={max(sizes)}")
check("FTS row count equals children", q("SELECT COUNT(*) FROM children_fts")[0][0] == q("SELECT COUNT(*) FROM children")[0][0])
check("citation ids look right", q("SELECT COUNT(*) FROM parents WHERE parent_id NOT LIKE 'policy:%:sec%'")[0][0] == 0)

def top(query, k=5):
    query = " OR ".join(query.split())
    return [r[0] for r in q("SELECT c.parent_id FROM children_fts f JOIN children c ON c.rowid=f.rowid "
                            "WHERE children_fts MATCH ? ORDER BY bm25(children_fts) LIMIT ?", query, k)]
tests = {
 "attendance condonation": "policy:attendance_policy:sec3",
 "pass marks external 20": "policy:examination_regulations:sec2",
 "grade point CGPA calculated": "policy:grading_and_cgpa_policy:sec4",
 "two offers higher category": "policy:placement_policy:sec4",
 "revaluation answer script": "policy:examination_regulations:sec8",
}
for qq, want in tests.items():
    got = top(qq)
    check(f"BM25 '{qq}' finds {want}", want in got, got)

# rules must match student.db
sp = os.path.join(HERE, "student.db")
if not os.path.exists(sp): sp = os.path.join(HERE, "..", "student-db", "student.db")
if os.path.exists(sp):
    r = dict(sqlite3.connect(sp).execute("SELECT rule_key, rule_value FROM academic_rules").fetchall())
    def has(doc, sec, s): return s in q("SELECT text FROM parents WHERE parent_id=?", f"policy:{doc}:sec{sec}")[0][0]
    check("minimum attendance matches", has("attendance_policy", 2, f"at least {r['min_attendance_pct']}%"))
    check("condonation floor matches", has("attendance_policy", 3, f"from {r['condonation_floor_pct']}%") and has("attendance_policy", 4, f"below {r['condonation_floor_pct']}%"))
    check("marks split matches", has("examination_regulations", 1, f"carries {r['internal_max_marks']} marks") and has("examination_regulations", 1, f"carries {r['external_max_marks']} marks"))
    check("pass rule matches", has("examination_regulations", 2, f"at least {r['pass_external_marks']} marks out of {r['external_max_marks']}") and has("examination_regulations", 2, f"at least {r['pass_total_marks']} marks out of 100"))
    check("arrear attempts match", has("arrear_policy", 2, f"at most {r['arrear_attempts']} times"))
    gs = sqlite3.connect(sp).execute("SELECT grade, min_total, max_total, grade_point FROM grade_scale WHERE grade<>'U'").fetchall()
    txt = q("SELECT text FROM parents WHERE parent_id='policy:grading_and_cgpa_policy:sec1'")[0][0]
    check("grade scale matches", all(f"{g} is {lo} to {hi} with grade point {gp}" in txt for g, lo, hi, gp in gs))
else:
    print("SKIP - student.db not found; rule-consistency checks not run")

print(); print("documents:", q("SELECT COUNT(*) FROM documents")[0][0], "| sections:", q("SELECT COUNT(*) FROM parents")[0][0], "| chunks:", q("SELECT COUNT(*) FROM children")[0][0])
print("db size KB:", round(os.path.getsize(os.path.join(HERE, "knowledge.db")) / 1024))
sys.exit(0 if all(res) else 1)
