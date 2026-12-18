# student.db: student data for the AMYPO project

SQLite database, **2,691 students** (batches 2027, 2028, 2029) across the same 12 branches as `placement.db`.
About 28 MB. All data is **synthetic** (`students.data_source = 'synthetic-illustrative'`).

Put `student.db` and `placement.db` in the same folder. Rebuild: `python3 generate_student_db.py`, check: `python3 validate_student_db.py` (all checks pass).

## Tables
| Table | Rows | Holds |
|---|---|---|
| students | 2,691 | profile, 10th/12th %, education gap, CGPA, arrears, attendance, placement status |
| branches | 12 | codes match placement.db |
| courses / course_skills | 439 / 443 | syllabus per branch and semester; which skills each course builds |
| results | 80,805 | internal (40) + external (60) marks, grade, pass/fail, every attempt incl. arrear attempts |
| semester_summary | 10,868 | SGPA, credits, pending arrears per semester |
| attendance | 96,334 | per student, per course, per semester (current semester is "so far") |
| student_skills | 40,454 | skill_id + level 1-3 + source + evidence |
| placement_offers | 697 | offers from placement.db drives (592 students placed) |
| timetable / exam_schedule | 2,560 / 389 | current-semester weekly grid and upcoming exams |
| academic_rules / grade_scale | 10 / 7 | pass mark, attendance rules; write the policy docs to match these |

Views: `v_student_profile`, `v_current_attendance` (shows Eligible / Condonation Required / Detained), `v_student_timetable`, `v_student_skill_matrix`, `v_placement_outcomes`.

## How it links to placement.db
| Link | Student side | Placement side |
|---|---|---|
| Skills | `student_skills.skill_id` | `skills.skill_id`, `role_skills` |
| Branch | `students.branch_code` | `criteria_branches.branch` |
| Eligibility | cgpa, tenth_pct, twelfth_pct, arrears, gap, attendance | `eligibility_criteria` |
| Outcome | `placement_offers.role_id/company_id/drive_id` | `job_roles`, `companies`, `placement_drives` |

```sql
ATTACH DATABASE 'placement.db' AS pl;
-- roles student 2023CSE001 is eligible for
SELECT c.company_name, r.role_title, r.category, r.ctc_max_lpa
FROM students s
JOIN pl.criteria_branches b ON b.branch = s.branch_code
JOIN pl.eligibility_criteria e ON e.role_id = b.role_id
JOIN pl.job_roles r ON r.role_id = b.role_id
JOIN pl.companies c ON c.company_id = r.company_id
WHERE s.student_id = :id
  AND s.cgpa >= e.min_cgpa AND s.tenth_pct >= e.min_10th_pct AND s.twelfth_pct >= e.min_12th_pct
  AND s.current_arrears <= e.max_current_arrears AND s.history_arrears <= e.max_history_arrears
  AND s.education_gap_years <= e.max_education_gap_years
  AND s.current_sem_attendance_pct >= e.min_attendance_pct
ORDER BY r.ctc_max_lpa DESC;
```

## Rules baked into the data (policy documents must say the same)
- Course total = internal /40 + external /60. Pass = external >= 20 and total >= 50.
- Attendance: >= 75% eligible, 65-75% needs condonation, < 65% detained (in that course).
- CGPA = credit-weighted grade points of the latest passing attempt of each course; unpassed courses are excluded.
- `current_arrears` = courses still failed; `history_arrears` = courses ever failed (includes cleared ones).
- A student holding an offer can only get another from a higher category. Max 2 offers.
- Student ID = admission year + branch code + number, e.g. `2023CSE001`. Use it as the API `user_id`.
- "Today" in the data is 2026-11-12. Current semester: 2027 batch = 7, 2028 = 5, 2029 = 3.

## Notes
- IDs for citations: `sql:attendance:2023CSE001:CSE701`, `sql:results:2023CSE001:CSE601`, `sql:placement_offers:OFR0001`.
- Open the database read-only (`file:student.db?mode=ro`) in the API, and always force `student_id` from `user_id` in code.
- Student-level tables hold personal-style data. It is fake, but treat the access pattern as real: one student must never read another's rows.
