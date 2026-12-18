"""Checks profile.db against student.db and placement.db. Prints PASS or FAIL for each check."""
import os, random, re, sqlite3, sys
import profile_cards as pc
from build_profile_db import find

st = find(["Student Database/student.db", "student.db"])
pl = find(["Placement Database/placement.db", "placement.db"])
HERE = os.path.dirname(os.path.abspath(__file__))
P = pc.Profiles(os.path.join(HERE, "profile.db"))
db = pc.connect(st, pl)
fails = 0


def check(name, ok, extra=""):
    global fails
    fails += 0 if ok else 1
    print(("PASS  " if ok else "FAIL  ") + name + (("  " + extra) if extra else ""))


n_students = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
n_cards = sqlite3.connect(os.path.join(HERE, "profile.db")).execute("SELECT COUNT(*) FROM student_profile").fetchone()[0]
check("one card per student", n_students == n_cards, f"{n_cards}/{n_students}")

ids = [r[0] for r in db.execute("SELECT student_id FROM students")]
random.seed(7)
sample = random.sample(ids, min(200, len(ids)))
bad = 0
sizes = []
for sid in sample:
    s = db.execute("SELECT * FROM students WHERE student_id=?", (sid,)).fetchone()
    card = P.card(sid, "show everything about me", sections=None, max_chars=100000)
    sizes.append(len(card))
    need = [f"cgpa={s['cgpa']:.2f}".rstrip("0").rstrip("."), str(s["student_id"]), f"current_arrears={s['current_arrears']}"]
    if not all(n in card for n in need[:1]) or need[1] not in card or need[2] not in card:
        bad += 1
check("identity and academic numbers match students table", bad == 0, f"{bad} bad of {len(sample)}")

bad = 0
for sid in sample:
    card = P.card(sid, "sgpa by semester", max_chars=100000)
    for r in db.execute("SELECT semester, sgpa FROM semester_summary WHERE student_id=?", (sid,)):
        if f"semester {r['semester']}: sgpa={r['sgpa']:g}" not in card and f"semester {r['semester']}: sgpa={r['sgpa']:.2f}" not in card:
            bad += 1
            break
check("every SGPA is in the card", bad == 0, f"{bad} bad")

bad = 0
for sid in sample:
    card = P.card(sid, "attendance in every course", max_chars=100000)
    for r in db.execute("SELECT course_code FROM attendance WHERE student_id=? AND semester=(SELECT current_semester FROM students WHERE student_id=?)", (sid, sid)):
        if r["course_code"] not in card:
            bad += 1
            break
check("every current-semester course code is in the attendance section", bad == 0, f"{bad} bad")

n_roles = db.execute("SELECT COUNT(*) FROM pl.job_roles").fetchone()[0]
pdb = sqlite3.connect(os.path.join(HERE, "profile.db"))
n_match = pdb.execute("SELECT COUNT(*) FROM student_role_match").fetchone()[0]
check("student x role match table is complete", n_match == n_students * n_roles, f"{n_match} rows, expected {n_students * n_roles}")

check("role cards", pdb.execute("SELECT COUNT(*) FROM role_card").fetchone()[0] == n_roles)
check("course cards", pdb.execute("SELECT COUNT(*) FROM course_card").fetchone()[0] == db.execute("SELECT COUNT(*) FROM courses").fetchone()[0])
check("policy chunks copied", int(dict(pdb.execute("SELECT key,value FROM profile_meta").fetchall()).get("policy_chunks", 0)) > 0)
check("rule card present", len(P.rule_text()) > 100)

# default (question-sized) cards must stay small for the LLM
small = [len(P.card(sid, "what is my cgpa")) for sid in sample]
check("question-sized card is small", max(small) <= 3200, f"max {max(small)} chars (about {max(small)//4} tokens)")
sizes.sort()
print(f"\nfull card size: median {sizes[len(sizes)//2]} chars, max {sizes[-1]} chars")
print("ALL PASS" if not fails else f"{fails} CHECK(S) FAILED")
sys.exit(1 if fails else 0)
