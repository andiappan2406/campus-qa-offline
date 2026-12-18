"""Stage the PS7 handover ZIP and rebuild its local document index."""

import argparse
import json
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from app.institutional import DATABASES, connect
from app.placement_catalogue import write_catalogue


def extract_handover(archive: Path, root: Path):
    owners = {Path(path).parent.name for path in DATABASES.values()}
    with ZipFile(archive) as package:
        for member in package.infolist():
            name = Path(member.filename.replace("\\", "/"))
            allowed = len(name.parts) == 2 and name.parts[0] in owners and name.suffix in {
                ".db", ".md", ".sql", ".py",
            }
            if name.as_posix() == "Profile Database/profile.db":
                allowed = True
            if not allowed and name.as_posix() != "DATABASES_HANDOVER.md":
                continue
            if name.name in {".", ".."} or member.is_dir():
                continue
            target = root / name
            target.parent.mkdir(exist_ok=True)
            with package.open(member) as source, target.open("xb") as output:
                copyfileobj(source, output)


def validate_handover(root: Path):
    profile = root / "Profile Database/profile.db"
    if profile.is_file():
        with connect(root, "student") as db:
            db.execute("ATTACH DATABASE ? AS cards", (profile.resolve().as_uri() + "?mode=ro",))
            if db.execute("PRAGMA cards.quick_check").fetchone()[0] != "ok":
                raise ValueError("Profile database failed its integrity check")
            for left, right in (("students", "cards.student_profile"), ("cards.student_profile", "students")):
                if db.execute(f"SELECT student_id FROM {left} EXCEPT SELECT student_id FROM {right} LIMIT 1").fetchone():
                    raise ValueError("Student IDs differ between profile and academic records")
            db.execute("SELECT field, meaning FROM cards.field_dictionary LIMIT 1")
    for database in DATABASES:
        with connect(root, database) as db:
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError(f"{database} failed its SQLite integrity check")
            if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError(f"{database} contains broken foreign keys")
    with connect(root, "student", with_placement=True) as db:
        bad_offers = db.execute("""
            SELECT count(*) FROM placement_offers o
            LEFT JOIN placement.job_roles r ON r.role_id = o.role_id AND r.company_id = o.company_id
            LEFT JOIN placement.placement_drives d ON d.drive_id = o.drive_id AND d.company_id = o.company_id
            WHERE r.role_id IS NULL OR d.drive_id IS NULL
        """).fetchone()[0]
        missing_skills = db.execute("""
            SELECT count(*) FROM skills k LEFT JOIN placement.skills p USING (skill_id)
            WHERE p.skill_id IS NULL OR p.skill_name <> k.skill_name OR p.category <> k.category
        """).fetchone()[0]
        if bad_offers or missing_skills:
            raise ValueError("The placement offers or mirrored skill IDs do not match the placement database")


def rebuild_search_index(root: Path) -> int:
    from app.ingestion import ingest_documents

    records = []
    with connect(root, "knowledge") as db:
        for row in db.execute("""
            SELECT c.child_id, c.parent_id, d.title, p.heading, c.text
            FROM children c JOIN parents p USING (parent_id) JOIN documents d USING (doc_id)
            ORDER BY p.doc_id, p.position, c.seq
        """):
            records.append({"id": row["child_id"], "parent_id": row["parent_id"],
                            "source": f"{row['title']} · {row['heading']}", "text": row["text"]})
    with connect(root, "placement") as db:
        records.extend(dict(row) for row in db.execute(
            "SELECT doc_id AS id, title AS source, text FROM role_documents ORDER BY role_id"
        ))
    documents = root / "documents.json"
    documents.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ingest_documents(str(documents), str(root / "policy_index.faiss"), str(root / "policy_metadata.json"))
    return len(records)


def install(archive: Path, destination: Path):
    if destination.exists():
        raise FileExistsError(f"{destination} already exists. Use a fresh destination for a new bundle.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".institutional-") as temporary:
        root = Path(temporary) / "bundle"
        root.mkdir()
        extract_handover(archive, root)
        validate_handover(root)
        write_catalogue(root)
        count = rebuild_search_index(root)
        root.rename(destination)
        print(f"Linked {count} public source passages in {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--destination", type=Path, default=Path("data/institutional"))
    args = parser.parse_args()
    install(args.archive, args.destination)


if __name__ == "__main__":
    main()
