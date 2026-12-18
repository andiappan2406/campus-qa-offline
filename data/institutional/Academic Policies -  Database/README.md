# knowledge.db: Academic Policies knowledge base (unstructured text)

SQLite, about 160 KB: **13 policy documents, 79 sections, 84 chunks**. Synthetic and illustrative
(`documents.data_source`), written so every number equals `student.db` `academic_rules`.

Rebuild: `python3 generate_policy_db.py`. Check: `python3 validate_policy_db.py` (put `student.db` next to it for the rule-match checks).

## Parent-child layout
| Table | Role |
|---|---|
| `documents` | one row per policy (title, category, version, effective date) |
| `parents` | one policy section; this is what the answer step reads. `parent_id` = `policy:attendance_policy:sec3` |
| `children` | 1-3 sentence chunks of a parent; this is what BM25 and the vector index search. `child_id` = `...:sec3#c1` |
| `children_fts` | FTS5 (BM25, porter stemming) over children text and heading; `rowid` = `children.rowid` |

In the API: `record_id` = the parent id, `snippet` = the matching child text.

## Documents
Attendance, Examination Regulations, Internal Assessment, Grading and CGPA, Arrear, Placement, Academic Calendar and Timetable,
Project and Internship, Leave and Condonation, Code of Conduct, Library and Facilities, Scholarship and Fee, Student FAQ.

## Search example (BM25, OR-joined terms)
```sql
SELECT c.parent_id, c.child_id, snippet(children_fts, 0, '[', ']', '...', 20)
FROM children_fts f JOIN children c ON c.rowid = f.rowid
WHERE children_fts MATCH 'attendance OR condonation'
ORDER BY bm25(children_fts) LIMIT 5;
```
Build the MATCH string from user words in code (remove punctuation, join with OR); never paste raw user text into it.

## Next
Embed `children.text` with the dense model and store the vectors in a FAISS file; the row order is `ORDER BY children.rowid`.
