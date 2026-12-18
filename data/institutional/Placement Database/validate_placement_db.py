#!/usr/bin/env python3
"""Sanity checks for placement.db. Exit code 1 if any check fails."""
import datetime as dt
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
db = sqlite3.connect(os.path.join(HERE, "placement.db"))
db.execute("PRAGMA foreign_keys = ON")
TODAY = dt.date(2026, 11, 4)

results = []


def q(sql, *args):
    return db.execute(sql, args).fetchall()


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS" if ok else "FAIL"), "-", name, f"[{detail}]" if detail != "" else "")


n_comp = q("SELECT COUNT(*) FROM companies")[0][0]
n_roles = q("SELECT COUNT(*) FROM job_roles")[0][0]
check("100 <= companies <= 150", 100 <= n_comp <= 150, n_comp)
check("integrity_check", q("PRAGMA integrity_check")[0][0] == "ok")
check("foreign_key_check is clean", q("PRAGMA foreign_key_check") == [])
check("every company has >=1 role", q("SELECT COUNT(*) FROM companies c WHERE NOT EXISTS "
      "(SELECT 1 FROM job_roles r WHERE r.company_id=c.company_id)")[0][0] == 0)
check("every company has exactly 1 drive", q("SELECT COUNT(*) FROM companies c WHERE "
      "(SELECT COUNT(*) FROM placement_drives d WHERE d.company_id=c.company_id) <> 1")[0][0] == 0)
check("every role has criteria, >=1 branch, >=2 required skills, >=3 rounds, 1 document",
      q("""SELECT COUNT(*) FROM job_roles r WHERE
          NOT EXISTS (SELECT 1 FROM eligibility_criteria e WHERE e.role_id=r.role_id)
       OR (SELECT COUNT(*) FROM criteria_branches b WHERE b.role_id=r.role_id) < 1
       OR (SELECT COUNT(*) FROM role_skills s WHERE s.role_id=r.role_id AND s.importance='Required') < 2
       OR (SELECT COUNT(*) FROM selection_rounds x WHERE x.role_id=r.role_id) < 3
       OR (SELECT COUNT(*) FROM role_documents d WHERE d.role_id=r.role_id) <> 1""")[0][0] == 0)
check("ctc_min <= ctc_max and all CTC > 0",
      q("SELECT COUNT(*) FROM job_roles WHERE ctc_min_lpa > ctc_max_lpa OR ctc_min_lpa <= 0")[0][0] == 0)
check("CGPA cut-offs within 5.0 to 9.0",
      q("SELECT COUNT(*) FROM eligibility_criteria WHERE min_cgpa < 5 OR min_cgpa > 9")[0][0] == 0)
check("10th/12th cut-offs within 40 to 95",
      q("SELECT COUNT(*) FROM eligibility_criteria WHERE min_10th_pct NOT BETWEEN 40 AND 95 "
        "OR min_12th_pct NOT BETWEEN 40 AND 95")[0][0] == 0)
check("no duplicate role title within a company",
      q("SELECT COUNT(*) FROM (SELECT company_id, role_title, COUNT(*) n FROM job_roles "
        "GROUP BY 1,2 HAVING n > 1)")[0][0] == 0)

# tier ordering sanity: stricter and better paid for higher categories
order = ["Super Dream", "Dream", "Regular", "Mass"]
cg = {c: q("SELECT AVG(min_cgpa) FROM eligibility_criteria e JOIN job_roles r USING(role_id) "
           "WHERE r.category=?", c)[0][0] for c in order}
ct = {c: q("SELECT AVG(ctc_min_lpa) FROM job_roles WHERE category=?", c)[0][0] for c in order}
check("average min CGPA falls from Super Dream to Mass",
      cg["Super Dream"] > cg["Dream"] > cg["Regular"] > cg["Mass"], {k: round(v, 2) for k, v in cg.items()})
check("average min CTC falls from Super Dream to Mass",
      ct["Super Dream"] > ct["Dream"] > ct["Regular"] > ct["Mass"], {k: round(v, 1) for k, v in ct.items()})

# drives
bad = 0
for d_id, d, dl, status in q("SELECT drive_id, drive_date, registration_deadline, status FROM placement_drives"):
    dd, dldt = dt.date.fromisoformat(d), dt.date.fromisoformat(dl)
    if dd.weekday() > 4 or dldt >= dd or (status == "Completed") != (dd < TODAY):
        bad += 1
check("drive dates are weekdays, deadlines precede drives, status matches 2026-11-04", bad == 0, f"bad={bad}")

# full-text search works and returns citable ids
fts = q("SELECT d.doc_id FROM role_documents_fts f JOIN role_documents d ON d.rowid=f.rowid "
        "WHERE role_documents_fts MATCH ? ORDER BY bm25(role_documents_fts) LIMIT 3", "attendance")
check("FTS5 'attendance' returns documents", len(fts) == 3, [r[0] for r in fts])

# eligibility query for a sample student must respect every rule
params = dict(branch="CSE", cgpa=7.4, tenth=88, twelfth=84, cur=0, hist=1, gap=0, att=82)
rows = q("""SELECT r.role_id, r.category FROM job_roles r
            JOIN eligibility_criteria e ON e.role_id = r.role_id
            JOIN criteria_branches b ON b.role_id = r.role_id AND b.branch = ?
            WHERE ? >= e.min_cgpa AND ? >= e.min_10th_pct AND ? >= e.min_12th_pct
              AND ? <= e.max_current_arrears AND ? <= e.max_history_arrears
              AND ? <= e.max_education_gap_years AND ? >= e.min_attendance_pct""",
         params["branch"], params["cgpa"], params["tenth"], params["twelfth"],
         params["cur"], params["hist"], params["gap"], params["att"])
strict = q("SELECT COUNT(*) FROM job_roles r JOIN eligibility_criteria e USING(role_id) "
           "WHERE r.category='Super Dream' AND e.min_cgpa > 7.4")[0][0]
ids = {r[0] for r in rows}
leak = q("SELECT COUNT(*) FROM eligibility_criteria WHERE role_id IN (%s) AND min_cgpa > 7.4"
         % ",".join("?" * len(ids)), *ids)[0][0] if ids else 0
check("sample student (CSE, 7.4 CGPA) matches some roles and none above their CGPA",
      len(rows) > 20 and leak == 0, f"matched={len(rows)} of {n_roles}, strict_super_dream_roles={strict}")

print()
print("companies:", n_comp, "| roles:", n_roles)
for t in ["skills", "role_skills", "criteria_branches", "selection_rounds", "placement_drives", "role_documents"]:
    print(f"{t}:", q(f"SELECT COUNT(*) FROM {t}")[0][0])
print("by tier:", q("SELECT tier, COUNT(*) FROM companies GROUP BY tier ORDER BY "
                    "CASE tier WHEN 'Super Dream' THEN 1 WHEN 'Dream' THEN 2 WHEN 'Regular' THEN 3 ELSE 4 END"))
print("drive status:", q("SELECT status, COUNT(*) FROM placement_drives GROUP BY status"))
print("db size KB:", round(os.path.getsize(os.path.join(HERE, "placement.db")) / 1024))
sys.exit(0 if all(results) else 1)
