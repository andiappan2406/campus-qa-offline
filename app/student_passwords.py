"""Manage passwords separately from the read-only institutional student database."""

import argparse
from contextlib import closing
from getpass import getpass
from hashlib import scrypt
import os
from pathlib import Path
from secrets import compare_digest, token_bytes
import sqlite3

from app.institutional import bundle_path, connect


def _credential_path() -> Path:
    default = Path(__file__).resolve().parent.parent / "data" / "student_credentials.db"
    configured = os.getenv("PS7_STUDENT_CREDENTIALS")
    return Path(configured).expanduser() if configured else default


def _derive(password: str, salt: bytes) -> bytes:
    return scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)


def stored_password_matches(roll_number: str, password: str) -> bool | None:
    """Return None when this roll number has no provisioned password."""
    path = _credential_path()
    if not path.is_file():
        return None

    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("SELECT 1 FROM sqlite_schema WHERE name = 'student_credentials' AND type = 'table'").fetchone() is None:
            return None
        row = db.execute(
            "SELECT salt, password_hash FROM student_credentials WHERE student_id = ?", (roll_number,),
        ).fetchone()
    if row is None:
        return None

    return compare_digest(_derive(password, row[0]), row[1])


def set_password(roll_number: str, password: str):
    roll_number = roll_number.strip().upper()
    root = bundle_path()
    if root is None:
        raise ValueError("Install the linked student database before setting passwords.")
    if not 8 <= len(password) <= 64:
        raise ValueError("Use a password between 8 and 64 characters.")

    with connect(root, "student") as db:
        if db.execute("SELECT 1 FROM students WHERE student_id = ?", (roll_number,)).fetchone() is None:
            raise ValueError("The roll number was not found in the linked student database.")

    salt = token_bytes(16)
    digest = _derive(password, salt)
    path = _credential_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS student_credentials (
                student_id TEXT PRIMARY KEY,
                salt BLOB NOT NULL,
                password_hash BLOB NOT NULL
            )
        """)
        db.execute("""
            INSERT INTO student_credentials (student_id, salt, password_hash) VALUES (?, ?, ?)
            ON CONFLICT (student_id) DO UPDATE SET salt = excluded.salt, password_hash = excluded.password_hash
        """, (roll_number, salt, digest))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roll_number")
    args = parser.parse_args()
    password = getpass("New password: ")
    if password != getpass("Repeat password: "):
        parser.error("Passwords must match.")
    try:
        set_password(args.roll_number, password)
    except ValueError as error:
        parser.error(str(error))
    print(f"Password set for {args.roll_number.strip().upper()}.")


if __name__ == "__main__":
    main()
