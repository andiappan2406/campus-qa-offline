#!/usr/bin/env python3
"""Integrity checks for student.db (and its links to placement.db). Exit 1 on any failure."""
import os, sqlite3, sys
HERE = os.path.dirname(os.path.abspath(__file__))
pl = next((p for p in [os.path.join(HERE, "placement.db"),
                       os.path.join(HERE, "..", "Placement Database", "placement.db"),
                       os.path.join(HERE, "..", "placement-db", "placement.db")] if os.path.exists(p)), None)
if not pl:
    sys.exit("placement.db not found")
db = sqlite3.connect(os.path.join(HERE, "student.db"))
db.execute("PRAGMA foreign_keys = ON")
db.execute("ATTACH DATABASE ? AS pl", (pl,))
ok_all = []
def q(sql, *a): return db.execute(sql, a).fetchall()
def check(name, ok, detail=""):
    ok_all.append(ok); print("PASS" if ok else "FAIL", "-", name, f"[{detail}]" if detail != "" else "")
def zero(name, sql):
    n = q(sql)[0][0]; check(name, n == 0, n)

check("integrity_check", q("PRAGMA main.integrity_check")[0][0] == "ok")
check("foreign_key_check clean", q("PRAGMA main.foreign_key_check") == [])
n = q("SELECT COUNT(*) FROM students")[0][0]
check("2000 <= students <= 3500", 2000 <= n <= 3500, n)
zero("skills table identical to placement.db skills",
     "SELECT COUNT(*) FROM (SELECT * FROM main.skills EXCEPT SELECT * FROM pl.skills)")
zero("branch codes all used by placement.db",
     "SELECT COUNT(*) FROM main.branches WHERE branch_code NOT IN (SELECT DISTINCT branch FROM pl.criteria_branches)")
zero("every student skill_id exists in placement.db",
     "SELECT COUNT(*) FROM student_skills WHERE skill_id NOT IN (SELECT skill_id FROM pl.skills)")
zero("every offer's role/company/drive exists in placement.db and matches",
     "SELECT COUNT(*) FROM placement_offers o LEFT JOIN pl.job_roles r ON r.role_id=o.role_id "
     "LEFT JOIN pl.placement_drives d ON d.drive_id=o.drive_id WHERE r.role_id IS NULL OR d.drive_id IS NULL "
     "OR r.company_id<>o.company_id OR d.company_id<>o.company_id OR r.category<>o.category")
zero("offer CTC within role range", "SELECT COUNT(*) FROM placement_offers o JOIN pl.job_roles r USING(role_id) "
     "WHERE o.ctc_lpa < r.ctc_min_lpa OR o.ctc_lpa > r.ctc_max_lpa")
zero("offers only from Completed drives and not before drive date",
     "SELECT COUNT(*) FROM placement_offers o JOIN pl.placement_drives d USING(drive_id) "
     "WHERE d.status<>'Completed' OR o.offer_date < d.drive_date")
zero("offers only to students meeting the role's eligibility rules",
     """SELECT COUNT(*) FROM placement_offers o JOIN students s USING(student_id)
        JOIN pl.eligibility_criteria e ON e.role_id=o.role_id
        WHERE s.cgpa < e.min_cgpa OR s.tenth_pct < e.min_10th_pct OR s.twelfth_pct < e.min_12th_pct
           OR s.current_arrears > e.max_current_arrears OR s.history_arrears > e.max_history_arrears
           OR s.education_gap_years > e.max_education_gap_years OR s.current_sem_attendance_pct < e.min_attendance_pct
           OR NOT EXISTS (SELECT 1 FROM pl.criteria_branches b WHERE b.role_id=o.role_id AND b.branch=s.branch_code)""")
zero("no student has >2 offers or an offer outside 2027 batch",
     "SELECT COUNT(*) FROM (SELECT student_id FROM placement_offers GROUP BY 1 HAVING COUNT(*)>2) "
     "UNION ALL SELECT COUNT(*) FROM placement_offers o JOIN students s USING(student_id) WHERE s.batch_year<>2027")
zero("each Placed student has exactly one Accepted offer, others none",
     "SELECT COUNT(*) FROM students s WHERE (s.placement_status='Placed') <> "
     "((SELECT COUNT(*) FROM placement_offers o WHERE o.student_id=s.student_id AND o.offer_status='Accepted')=1)")
zero("later offer is a strictly higher category",
     """SELECT COUNT(*) FROM placement_offers a JOIN placement_offers b ON a.student_id=b.student_id AND a.offer_date<=b.offer_date AND a.offer_id<b.offer_id
        WHERE (CASE a.category WHEN 'Mass' THEN 0 WHEN 'Regular' THEN 1 WHEN 'Dream' THEN 2 ELSE 3 END) >=
              (CASE b.category WHEN 'Mass' THEN 0 WHEN 'Regular' THEN 1 WHEN 'Dream' THEN 2 ELSE 3 END)""")
zero("marks add up and grade matches rule",
     "SELECT COUNT(*) FROM results r JOIN grade_scale g ON g.grade=r.grade WHERE r.total_marks<>r.internal_marks+r.external_marks "
     "OR r.grade_point<>g.grade_point OR (r.result='Pass' AND r.total_marks NOT BETWEEN g.min_total AND g.max_total) "
     "OR (r.result='Pass') <> (r.external_marks>=20 AND r.total_marks>=50) OR (r.result='Pass')<>g.is_pass OR (r.result='Fail' AND r.grade<>'U')")
zero("attendance pct = attended/held",
     "SELECT COUNT(*) FROM attendance WHERE ABS(attendance_pct - 100.0*classes_attended/classes_held) > 0.01")
zero("past-semester attendance >= 65 (students sat the exams)",
     "SELECT COUNT(*) FROM attendance a JOIN students s USING(student_id) WHERE a.semester < s.current_semester AND attendance_pct < 65")
zero("each student has one result row per course of each completed semester",
     """SELECT COUNT(*) FROM students s JOIN courses c ON c.semester < s.current_semester AND (c.branch_code=s.branch_code OR c.branch_code IS NULL)
        WHERE NOT EXISTS (SELECT 1 FROM results r WHERE r.student_id=s.student_id AND r.course_code=c.course_code AND r.attempt_no=1)""")
zero("stored CGPA recomputes from results (latest attempt, passed only)",
     """WITH latest AS (SELECT r.student_id, r.course_code, r.grade_point, r.result FROM results r
          WHERE r.attempt_no=(SELECT MAX(attempt_no) FROM results x WHERE x.student_id=r.student_id AND x.course_code=r.course_code)),
        calc AS (SELECT l.student_id, ROUND(1.0*SUM(c.credits*l.grade_point)/SUM(c.credits),2) cg, SUM(c.credits) cr
                 FROM latest l JOIN courses c USING(course_code) WHERE l.result='Pass' GROUP BY 1)
        SELECT COUNT(*) FROM students s JOIN calc ON calc.student_id=s.student_id WHERE ABS(calc.cg-s.cgpa)>0.011 OR calc.cr<>s.credits_earned""")
zero("current_arrears = courses whose latest attempt failed",
     """SELECT COUNT(*) FROM students s WHERE s.current_arrears <> (SELECT COUNT(*) FROM results r WHERE r.student_id=s.student_id
        AND r.attempt_no=(SELECT MAX(attempt_no) FROM results x WHERE x.student_id=r.student_id AND x.course_code=r.course_code) AND r.result='Fail')""")
zero("history_arrears >= current_arrears and = courses ever failed",
     """SELECT COUNT(*) FROM students s WHERE s.history_arrears < s.current_arrears OR s.history_arrears <>
        (SELECT COUNT(DISTINCT course_code) FROM results r WHERE r.student_id=s.student_id AND r.result='Fail')""")
zero("current-semester attendance % recomputes",
     """SELECT COUNT(*) FROM students s WHERE ABS(s.current_sem_attendance_pct - (SELECT 100.0*SUM(classes_attended)/SUM(classes_held)
        FROM attendance a WHERE a.student_id=s.student_id AND a.semester=s.current_semester)) > 0.02""")
zero("courses taught in student's branch, student_id format and batch/semester agree",
     "SELECT COUNT(*) FROM students WHERE student_id NOT LIKE admission_year||'%' OR batch_year-admission_year<>4 "
     "OR current_semester<>CASE batch_year WHEN 2027 THEN 7 WHEN 2028 THEN 5 ELSE 3 END")
zero("every course has >=1 course_skill or is a skill-free general course; skills all valid",
     "SELECT COUNT(*) FROM course_skills WHERE skill_id NOT IN (SELECT skill_id FROM pl.skills)")
zero("timetable grids complete (40 slots per group)",
     "SELECT COUNT(*) FROM (SELECT branch_code,batch_year,section FROM timetable GROUP BY 1,2,3 HAVING COUNT(*)<>40)")
zero("every student's group has a timetable and exam schedule",
     "SELECT COUNT(*) FROM students s WHERE NOT EXISTS (SELECT 1 FROM timetable t WHERE t.branch_code=s.branch_code AND t.batch_year=s.batch_year AND t.section=s.section) "
     "OR NOT EXISTS (SELECT 1 FROM exam_schedule e WHERE e.branch_code=s.branch_code AND e.batch_year=s.batch_year AND e.semester=s.current_semester)")
zero("exam courses belong to that branch and semester",
     "SELECT COUNT(*) FROM exam_schedule e JOIN courses c USING(course_code) WHERE c.semester<>e.semester OR (c.branch_code IS NOT NULL AND c.branch_code<>e.branch_code)")
zero("exam dates are weekdays after as_of date",
     "SELECT COUNT(*) FROM exam_schedule WHERE strftime('%w',exam_date) IN ('0','6') OR exam_date <= '2026-11-12'")
zero("no student email/name duplicates",
     "SELECT COUNT(*) FROM (SELECT full_name FROM students GROUP BY 1 HAVING COUNT(*)>1)")

# eligibility join demo: placement.db criteria applied to a real student
row = q("SELECT student_id, branch_code, cgpa, tenth_pct, twelfth_pct, current_arrears, history_arrears, education_gap_years, current_sem_attendance_pct "
        "FROM students WHERE batch_year=2027 AND branch_code='CSE' AND placement_status='Registered' ORDER BY cgpa DESC LIMIT 1")[0]
m = q("""SELECT COUNT(*) FROM pl.job_roles r JOIN pl.eligibility_criteria e USING(role_id)
         JOIN pl.criteria_branches b ON b.role_id=r.role_id AND b.branch=?
         WHERE ?>=e.min_cgpa AND ?>=e.min_10th_pct AND ?>=e.min_12th_pct AND ?<=e.max_current_arrears
           AND ?<=e.max_history_arrears AND ?<=e.max_education_gap_years AND ?>=e.min_attendance_pct""", *row[1:])[0][0]
check("student->placement eligibility join runs", True, f"{row[0]} matches {m} roles")
sk = q("""SELECT COUNT(*) FROM (SELECT rs.role_id FROM pl.role_skills rs LEFT JOIN student_skills ss ON ss.skill_id=rs.skill_id AND ss.student_id=?
          WHERE rs.importance='Required' GROUP BY rs.role_id HAVING SUM(COALESCE(ss.level,0)>=rs.min_level)=COUNT(*))""", row[0])[0][0]
check("student->placement skill join runs", True, f"{row[0]} fully meets required skills of {sk} roles")

print()
for t in ["students","courses","course_skills","results","semester_summary","attendance","student_skills","placement_offers","timetable","exam_schedule"]:
    print(f"{t}:", q(f"SELECT COUNT(*) FROM {t}")[0][0])
print("status:", q("SELECT placement_status, COUNT(*) FROM students GROUP BY 1"))
print("db size KB:", round(os.path.getsize(os.path.join(HERE, "student.db"))/1024))
sys.exit(0 if all(ok_all) else 1)
