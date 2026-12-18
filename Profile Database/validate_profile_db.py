"""Validate the unified snapshot. Pass --bundle to also check the source files."""

import argparse
from pathlib import Path
import sqlite3

from profile_cards import DATABASES, DETAIL_TABLES, file_sha256, open_profile, read_profile


def validate(path: Path, bundle: Path | None = None):
    with open_profile(path) as db:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("SQLite integrity check failed")
        if dict(db.execute("SELECT source_key, relative_path FROM source_paths")) != DATABASES:
            raise ValueError("Source paths do not match the handover")
        checks = {
            "profiles": "SELECT COUNT(*) FROM student_profile",
            "semester records": "SELECT COUNT(*) FROM semester_summary",
            "exam events": "SELECT COUNT(*) FROM exam_schedule",
            "policy sections": "SELECT COUNT(*) FROM policy_sections",
            "placement roles": "SELECT COUNT(*) FROM v_role_overview",
        }
        for label, sql in checks.items():
            count = db.execute(sql).fetchone()[0]
            if count == 0:
                raise ValueError(f"No {label} found")
            print(f"PASS {label} ({count})")

        for table in (*DETAIL_TABLES, "student_profile", "semester_summary"):
            if db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?", (table,)).fetchone() is None:
                raise ValueError(f"Missing table {table}")
        for table in ("semester_summary", "results", "attendance", "v_student_skill_matrix", "v_placement_outcomes"):
            query = f"SELECT 1 FROM {table} c LEFT JOIN student_profile p USING (student_id) WHERE p.student_id IS NULL LIMIT 1"
            if db.execute(query).fetchone():
                raise ValueError(f"Orphaned student records in {table}")
        if db.execute("""
            SELECT 1 FROM v_placement_outcomes o LEFT JOIN v_role_overview r USING (role_id)
            WHERE r.role_id IS NULL LIMIT 1
        """).fetchone():
            raise ValueError("Offer has no matching placement role")
        try:
            db.execute("UPDATE student_profile SET current_semester=current_semester WHERE 0")
        except sqlite3.OperationalError:
            pass
        else:
            raise ValueError("Reader allowed a write")
        roll = db.execute("SELECT student_id FROM student_profile ORDER BY student_id LIMIT 1").fetchone()[0]
    card = read_profile(path, roll, sections=("profile", "semesters", "results", "attendance", "skills", "offers", "timetable", "exams"))
    if any(row["student_id"] != roll for section, rows in card.items()
           if section in {"profile", "semesters", "results", "attendance", "skills", "offers", "timetable", "exams"}
           for row in rows):
        raise ValueError("Profile card contains a different student's record")
    if bundle:
        with open_profile(path) as db:
            for source in db.execute("SELECT relative_path, sha256 FROM source_paths"):
                if file_sha256(bundle / source["relative_path"]) != source["sha256"]:
                    raise ValueError(f"Source changed: {source['relative_path']}. Rebuild profile.db.")
    print("PASS source paths, original IDs, roll isolation and read-only mode")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path(__file__).resolve().parent / "profile.db")
    parser.add_argument("--bundle", type=Path)
    args = parser.parse_args()
    try:
        validate(args.db, args.bundle)
    except (ValueError, sqlite3.Error, OSError) as error:
        parser.exit(1, f"FAIL {error}\n")


if __name__ == "__main__":
    main()
