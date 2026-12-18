# Profile Database (profile.db) - handover note

One file that joins the **Student**, **Placement** and **Academic Policy** databases per student, written so a small LLM (Qwen 2.5) and the rule engine can read it quickly and never miss a parameter.

## Build and check (two commands)
```
python build_profile_db.py      # creates profile.db next to the scripts
python validate_profile_db.py   # compares the cards with the source databases; must end with ALL PASS
```
Needs: `Student Database/student.db`, `Placement Database/placement.db`, `Academic Policies*/knowledge.db` in the project folder. Python standard library only.

## What is inside profile.db
| Table | What it holds |
|---|---|
| `student_profile` | one row per student; `sections_json` = ordered sections (identity, academic, sgpa, arrears, courses, attendance, timetable, exams, skills, placement, best_roles, rules). Every line starts with a source tag such as `[sql:results:2023CSE127]` |
| `student_role_match` | every student x every role: eligible (0/1), failed checks, required skills met, skill gaps, whether the 2-offer rule still allows the role |
| `role_card` | one text card per role: company, category, CTC, 8 eligibility limits, required and preferred skills, rounds, drive |
| `course_card` | one text card per course code: name, semester, credits, skills it builds |
| `rule_card` | attendance, pass, attempt and offer rules in plain sentences |
| `policy_chunks` | the policy document text (same chunk ids as the retrieval index), so policy questions can be answered from this file too |
| `field_dictionary` | meaning, range and source of each parameter (below) |
| `profile_meta` | as-of date, counts, version |

## Parameters the LLM is told about
| Field | Meaning | Range | Source |
|---|---|---|---|
| `cgpa` | Cumulative grade point average of passed courses (latest passing attempt of each course, credit-weighted). Courses still failed are left out. | 0-10 | student.db students.cgpa |
| `sgpa` | Semester grade point average of one semester. | 0-10 | student.db semester_summary.sgpa |
| `credits_earned` | Credits of the courses the student has passed. | number | student.db students.credits_earned |
| `current_arrears` | Courses whose LATEST attempt is a fail (not cleared yet). | count | student.db students.current_arrears |
| `history_arrears` | Courses the student has EVER failed, even if cleared later. Always >= current_arrears. | count | student.db students.history_arrears |
| `tenth_pct / twelfth_pct` | Marks percentage in class 10 / class 12. | percent | student.db students |
| `education_gap_years` | Years of gap in education. | years | student.db students |
| `attendance` | Classes attended divided by classes held, per course, current semester so far. | percent | student.db attendance |
| `attendance_status` | eligible = 75% or more; condonable = 65% up to 75% (needs HOD approval); detained = below 65%. | label | academic_rules |
| `grade / result` | Grade O, A+, A, B+, B, C pass; U is fail. Pass needs external >= 20/60 and total >= 50/100. | label | student.db results |
| `attempt` | Attempt number of a course. A failed course may be attempted at most 3 times (1 regular + 2 arrear). | 1-3 | student.db results |
| `skill level` | 1 basic, 2 working, 3 strong. A role asks for a minimum level per skill. | 1-3 | student.db student_skills / placement.db role_skills |
| `Required / Preferred` | Required skills must be met to qualify; Preferred skills only help. | label | placement.db role_skills |
| `category (tier)` | Company tier: Mass < Regular < Dream < Super Dream. | label | placement.db job_roles |
| `ctc` | Yearly pay in LPA (lakhs per annum). Interns may also get a monthly stipend. | LPA | placement.db job_roles |
| `eligible` | Yes only if ALL 8 checks pass: branch, CGPA, 10th %, 12th %, current arrears, history arrears, education gap, attendance. | Yes/No | placement.db eligibility_criteria |
| `offer rule` | A student can hold at most 2 offers and a later offer must be from a strictly higher category. | rule | knowledge.db placement_policy |
| `placement_status` | Not Yet Eligible, Registered, Placed or Opted Out. | label | student.db students |

## Questions this layer covers
- Own record: CGPA, SGPA by semester, credits, arrears (current, history, which courses), marks and grade of any course (by name or code), attendance per course and overall, attendance status (eligible / condonable / detained), timetable, exam dates, attempts left, placement status and offers.
- Placement: eligibility for any role or company (8 checks with the failed ones named), roles that suit the student, skill gaps, what to learn, the 2-offer rule.
- Policy: attendance, grading, arrears, exams, placement rules (from `policy_chunks`).
- Staff only (user id starting with STAFF): ranked students for a role (uses `student_role_match`).

## How it is used
1. The rule engine answers first (exact, about 1-2 ms).
2. If no rule fits, `llm_prompt.py` picks only the relevant sections of the student's card (about 300 tokens), adds role/course/policy text if the question names them, and asks Qwen 2.5.
3. `verify()` rejects the answer if it has a number or source tag that is not in the context.

## Limits (be honest in the report)
- A student only ever gets their own card. Other students' data is refused by the engine guards.
- Data is a snapshot (attendance as of the date in `profile_meta`). Rebuild after any source database changes.
- Qwen runs on CPU, so fallback answers take seconds, not milliseconds.
