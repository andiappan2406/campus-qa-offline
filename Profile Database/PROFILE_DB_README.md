# Profile Database

`profile.db` is the app’s first read layer for the supplied institutional snapshot. It consolidates the Academic Policies, Student, and Placement databases while keeping their original record IDs and citations. It includes all student profiles, so keep the file within the intended sharing scope. The supplied records are labelled synthetic-illustrative.

## Build and validate

The package runs with Python 3.11 or newer and the standard library. Extract `Databases.zip` with its directory names intact. From this folder, run:

```bash
python build_profile_db.py --bundle "/path/to/extracted Databases"
python validate_profile_db.py --bundle "/path/to/extracted Databases"
```

The builder also detects a nearby extracted bundle, including the app’s `data/institutional` folder. Run it again when a source changes. The builder reads original databases in SQLite read-only mode, creates a complete temporary snapshot, and atomically replaces `profile.db`. `--output` changes the output file. The validator accepts `--db` to check a different snapshot. Its optional `--bundle` compares all three source SHA-256 digests. Source paths are relative to the extracted bundle and can move with it.

## Read one signed-in student

```python
from pathlib import Path
from profile_cards import read_profile

card = read_profile(
    Path("profile.db"),
    authenticated_roll,
    sections=("profile", "semesters", "current_courses", "attendance",
              "results", "skills", "offers", "timetable", "exams"),
)
```

Pass the roll number from the **authenticated session** as `authenticated_roll`. The reader filters every personal section by that roll. `sections` defaults to `("profile",)` so callers can read only the sections they need. An unknown roll returns `None`. The return value includes basic policy excerpts, source paths, and, if offers were requested, the linked role metadata for that student’s offers. Timetable and exam rows follow the recorded group and semester. Dates are snapshot records and may be in the past.

The app uses the local `Profile Database/profile.db` for its installed handover. For a different deployment path, set `PS7_PROFILE_DB`. The application still uses the original bundle for sign-in and indexed policy retrieval.

## Qwen 2.5

`build_prompt(question, facts)` accepts a question and a mapping of original citation IDs to relevant, authorized evidence text. `check_answer(completion, facts, required_ids=())` accepts the JSON completion, validates its citations, and returns the corresponding original evidence. Pass `required_ids` when the planner knows which records or measures the answer must cover. Only send relevant rows to the model. Use SQL to compute grades, filters, rankings and totals first.

## Tables and views

### `student_profile`

One row per roll number. Identity, contact, academic profile, school percentages, attendance and placement status.

Fields: `student_id`, `full_name`, `email`, `branch_code`, `branch_name`, `batch_year`, `current_semester`, `section`, `cgpa`, `credits_earned`, `current_arrears`, `history_arrears`, `current_sem_attendance_pct`, `tenth_pct`, `twelfth_pct`, `education_gap_years`, `placement_status`, `admission_year`, `data_source`.

### `semester_summary`

SGPA, credits registered and earned, and pending arrears per student and semester.

Fields: `student_id`, `semester`, `sgpa`, `credits_registered`, `credits_earned`, `pending_arrears`.

### `v_current_attendance`

Current course enrolment, attendance counts and percentage, exam attendance category, and course credits.

Fields: `student_id`, `course_code`, `course_name`, `course_type`, `classes_held`, `classes_attended`, `attendance_pct`, `as_of_date`, `exam_eligibility`, `credits`.

### `v_student_skill_matrix`

Recorded student skill levels with evidence and category linked to the placement skill vocabulary.

Fields: `student_id`, `skill_id`, `skill_name`, `category`, `level`, `source`, `evidence`.

### `v_placement_outcomes`

Recorded student offers joined to the canonical placement role, company and drive.

Fields: `student_id`, `offer_id`, `role_id`, `company_id`, `drive_id`, `company_name`, `role_title`, `category`, `ctc_lpa`, `offer_date`, `offer_status`, `drive_date`.

### `v_role_overview`

Role catalogue joined to company, eligibility thresholds, and the recorded drive.

Fields: `role_id`, `company_name`, `sector`, `company_type`, `company_tier`, `role_title`, `role_family`, `category`, `job_type`, `ctc_min_lpa`, `ctc_max_lpa`, `work_location`, `openings`, `min_cgpa`, `min_10th_pct`, `min_12th_pct`, `max_current_arrears`, `max_history_arrears`, `max_education_gap_years`, `min_attendance_pct`, `drive_date`, `registration_deadline`, `drive_mode`, `drive_status`, `batch_year`.

### `role_requirements`

Each role’s required or preferred skills and minimum proficiency.

Fields: `role_id`, `skill_id`, `skill_name`, `importance`, `min_level`.

### `role_branches`

Allowed branches for each role.

Fields: `role_id`, `branch`.

### `role_documents`

Placement reference text and original role citation IDs.

Fields: `doc_id`, `role_id`, `title`, `text`.

### `policy_sections`

Policy titles, headings, categories, text and original section citation IDs.

Fields: `parent_id`, `doc_id`, `title`, `category`, `section_no`, `heading`, `text`.

### `student_context_topics`

Links from common student questions to applicable policy sections.

Fields: `topic`, `citation_id`.

### `source_manifest`

Build signature used to refresh the local context when source files change.

Fields: `signature`.

### `source_paths`

Source file identity, relative path and SHA-256 checksum.

Fields: `source_key`, `relative_path`, `sha256`.

### `results`

Every recorded exam attempt, including marks, grade, points and pass or fail status.

Fields: `student_id`, `course_code`, `semester`, `academic_year`, `exam_session`, `attempt_no`, `attempt_type`, `internal_marks`, `external_marks`, `total_marks`, `grade`, `grade_point`, `result`.

### `attendance`

Historical and current attendance per student, course and semester.

Fields: `student_id`, `course_code`, `semester`, `classes_held`, `classes_attended`, `attendance_pct`, `as_of_date`.

### `courses`

Course code, title, type and credits.

Fields: `course_code`, `course_name`, `branch_code`, `semester`, `credits`, `course_type`.

### `course_skills`

Links courses to placement skill IDs.

Fields: `course_code`, `skill_id`.

### `academic_rules`

Named academic thresholds and their stored values.

Fields: `rule_key`, `rule_value`, `description`.

### `grade_scale`

Recorded letter grades and equivalent grade points.

Fields: `grade`, `min_total`, `max_total`, `grade_point`, `is_pass`.

### `branches`

Branch codes and names.

Fields: `branch_code`, `branch_name`, `stream`.

### `timetable`

Shared weekly timetable by branch, batch and section.

Fields: `branch_code`, `batch_year`, `section`, `day_of_week`, `period_no`, `start_time`, `end_time`, `course_code`, `activity`, `slot_type`, `room`.

### `exam_schedule`

Shared exam dates and times by branch, batch and semester.

Fields: `branch_code`, `batch_year`, `semester`, `course_code`, `exam_type`, `exam_date`, `session`, `start_time`, `end_time`.

### `placement_offers`

Original student offer records, including role, company and drive IDs.

Fields: `offer_id`, `student_id`, `drive_id`, `company_id`, `company_name`, `role_id`, `role_title`, `category`, `ctc_lpa`, `offer_date`, `offer_status`.

### `companies`

Company names, sectors, tiers and headquarters.

Fields: `company_id`, `company_name`, `sector`, `company_type`, `tier`, `hq_city`, `data_source`.

### `placement_skills`

Canonical placement skills and categories.

Fields: `skill_id`, `skill_name`, `category`.

### `selection_rounds`

Role selection stages and their order.

Fields: `role_id`, `round_no`, `round_type`, `description`.

### `placement_drives`

Drive date, registration deadline, mode and recorded status.

Fields: `drive_id`, `company_id`, `drive_date`, `registration_deadline`, `mode`, `status`.

### `job_roles`

Role title, job type, category, pay range, openings and job description.

Fields: `role_id`, `company_id`, `role_title`, `role_family`, `category`, `job_type`, `ctc_min_lpa`, `ctc_max_lpa`, `stipend_per_month`, `work_location`, `openings`, `job_description`.

### `eligibility_criteria`

Recorded academic and attendance thresholds per role.

Fields: `role_id`, `batch_year`, `min_cgpa`, `min_10th_pct`, `min_12th_pct`, `max_current_arrears`, `max_history_arrears`, `max_education_gap_years`, `min_attendance_pct`, `eligibility_notes`.

### `documents`

Policy document catalogue with the effective date, version, category and summary.

Fields: `doc_id`, `title`, `category`, `version`, `effective_date`, `summary`, `data_source`.

### `policy_chunks`

Small retrieval passages with their original parent section IDs.

Fields: `child_id`, `parent_id`, `seq`, `text`.

### `v_student_timetable`

Read view that applies the student’s group to the shared timetable.

Fields: `student_id`, `day_of_week`, `period_no`, `start_time`, `end_time`, `activity`, `course_code`, `slot_type`, `room`.

### `v_student_exams`

Read view that applies the student’s branch, batch and current semester to exam events.

Fields: `student_id`, `course_code`, `semester`, `exam_type`, `exam_date`, `session`, `start_time`, `end_time`.

## Interpreting the fields

- `student_id` is the roll number and the personal access key. `role_id`, `company_id`, `drive_id`, `offer_id`, `course_code`, and `skill_id` link the corresponding rows across sections. Policy `doc_id`, `parent_id`, and `child_id` refer to the original policy document, section and passage.
- `batch_year` is the expected graduation year. `admission_year` is the year the student joined. `semester` is the recorded semester number.
- `tenth_pct`, `twelfth_pct`, and attendance fields ending in `pct` are percentages on a 0–100 scale. SGPA and CGPA are grade-point averages. Marks use the maximum specified by the original result field, with total marks out of 100.
- `current_arrears` counts courses whose latest attempt failed. `history_arrears` counts courses ever failed. `pending_arrears` is the count recorded for the particular semester.
- `ctc_lpa` and CTC ranges use lakhs per annum. `level` and `min_level` use the recorded skill proficiency scale from 1 to 3.
- Dates use ISO format and times use local academic schedule values. A status field describes the handover snapshot. SQLite NULL means the value was unrecorded.
