# placement.db: placement data for the AMYPO project

SQLite database with **131 companies, 250 roles** for the 2027 graduating batch.

> **Synthetic data.** Company names are real recruiters, but every figure in this database
> (CTC, eligibility cut-offs, openings, selection rounds, drive dates) was generated for
> illustration. It is **not** any company's actual hiring criteria. `companies.data_source`
> says `synthetic-illustrative` on every row. Replace rows with real figures before using
> it for anything beyond the demo.

## Files

| File | Purpose |
|---|---|
| `placement.db` | The database (about 1 MB) |
| `schema.sql` | The table, index and view definitions |
| `generate_placement_db.py` | Rebuilds the same database (fixed seed) |
| `validate_placement_db.py` | 15 integrity checks (all pass) |

Rebuild: `python3 generate_placement_db.py` then `python3 validate_placement_db.py`.

## Tables

| Table | Rows | What it holds |
|---|---|---|
| `companies` | 131 | Name, sector, type, tier (Super Dream / Dream / Regular / Mass), HQ city |
| `job_roles` | 250 | Role title, family, category, CTC range in LPA, openings, locations, description |
| `eligibility_criteria` | 250 | One row per role: min CGPA, 10th and 12th %, arrears, education gap, attendance, batch year, notes |
| `criteria_branches` | 1759 | Which branches may apply to each role |
| `skills` | 54 | Skill catalogue with categories |
| `role_skills` | 1445 | Skills per role, `Required` or `Preferred`, with `min_level` (1 basic, 2 working, 3 strong) |
| `selection_rounds` | 861 | Ordered rounds per role |
| `placement_drives` | 131 | One drive per company: date, registration deadline, mode, status |
| `role_documents` | 250 | One prose document per role for keyword and semantic search |
| `role_documents_fts` | n/a | FTS5 (BM25) index over `role_documents` |
| `v_role_overview` | view | Role + company + eligibility + drive in one row |

Branches used: CSE, IT, AIDS, AIML, CSBS, ECE, EEE, EIE, MECH, MECHATRONICS, AUTO, CIVIL.

## IDs (for citations)

- Companies `CMP001`, roles `ROL0001`, drives `DRV001`, skills `SKL001`
- `role_documents.doc_id` is `placement:ROL0001`. Use it as the `record_id` in the API's `sources`.

## Notes

- `drive_status` is computed against **2026-11-04**. It will not update by itself.
- `Internship + PPO` roles (7) carry a `stipend_per_month`. For them the CTC range is the full-time conversion.
- `max_education_gap_years` and the attendance column let the system answer eligibility questions
  that combine a student's record with a company rule.

## Sample queries

Roles a student is eligible for (academic criteria):

```sql
SELECT c.company_name, r.role_title, r.category, r.ctc_min_lpa, r.ctc_max_lpa
FROM job_roles r
JOIN companies c            ON c.company_id = r.company_id
JOIN eligibility_criteria e ON e.role_id = r.role_id
JOIN criteria_branches b    ON b.role_id = r.role_id AND b.branch = :branch
WHERE :cgpa >= e.min_cgpa AND :tenth >= e.min_10th_pct AND :twelfth >= e.min_12th_pct
  AND :current_arrears <= e.max_current_arrears
  AND :history_arrears <= e.max_history_arrears
  AND :gap_years <= e.max_education_gap_years
  AND :attendance >= e.min_attendance_pct
ORDER BY r.ctc_max_lpa DESC;
```

Skill match per role (the caller supplies `student_skills(skill_id, level)`, for example as a temp table):

```sql
SELECT rs.role_id,
       SUM(rs.importance = 'Required') AS required_total,
       SUM(rs.importance = 'Required' AND COALESCE(ss.level, 0) >= rs.min_level) AS required_met,
       GROUP_CONCAT(CASE WHEN rs.importance = 'Required' AND COALESCE(ss.level, 0) < rs.min_level
                         THEN sk.skill_name END, ', ') AS missing_skills
FROM role_skills rs
JOIN skills sk ON sk.skill_id = rs.skill_id
LEFT JOIN student_skills ss ON ss.skill_id = rs.skill_id
GROUP BY rs.role_id;
```

Keyword search with a citable ID:

```sql
SELECT d.doc_id, d.title, snippet(role_documents_fts, 1, '[', ']', '...', 20) AS snippet
FROM role_documents_fts
JOIN role_documents d ON d.rowid = role_documents_fts.rowid
WHERE role_documents_fts MATCH 'attendance'
ORDER BY bm25(role_documents_fts)
LIMIT 5;
```

Always pass user values as bound parameters (`:name` or `?`), never by pasting text into SQL.
