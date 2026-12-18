"""Publish or roll back a validated local institutional database revision."""

import argparse
from contextlib import closing
from fcntl import LOCK_EX, flock
from pathlib import Path
from shutil import copy2
import sqlite3
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import BadZipFile

from app.institutional import (
    ACTIVE_REVISION, DATABASES, REVISIONS, active_revision, bundle_directory,
    index_available, revision_path,
)
from app.profile_cards import ensure_context, file_sha256
from app.placement_catalogue import write_catalogue
from scripts.link_institutional_databases import extract_handover, rebuild_search_index, validate_handover


def copy_database(source: Path, destination: Path):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        with closing(sqlite3.connect(destination)) as snapshot:
            db.backup(snapshot)
            snapshot.execute("PRAGMA journal_mode = DELETE")


def rebuild_keyword_indexes(root: Path):
    with closing(sqlite3.connect(root / DATABASES["placement"])) as db, db:
        db.execute("INSERT INTO role_documents_fts(role_documents_fts) VALUES ('rebuild')")
    with closing(sqlite3.connect(root / DATABASES["knowledge"])) as db, db:
        db.execute("DELETE FROM children_fts")
        db.execute("""
            INSERT INTO children_fts(rowid, text, heading)
            SELECT c.rowid, c.text, p.heading FROM children c JOIN parents p USING (parent_id)
        """)


def activate(directory: Path, revision: str):
    if revision_path(directory, revision) is None:
        raise ValueError(f"No complete bundle for revision {revision}")
    with TemporaryDirectory(dir=directory, prefix=".activate-") as temporary:
        marker = Path(temporary) / ACTIVE_REVISION
        marker.write_text(revision + "\n", encoding="ascii")
        marker.replace(directory / ACTIVE_REVISION)


def publish(directory: Path, *, archive=None, replacements=None, hybrid_index=False) -> str:
    replacements = replacements or {}
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".update-lock").open("a") as lock:
        flock(lock, LOCK_EX)
        current = revision_path(directory, active_revision(directory))
        if current is None and not archive and replacements.keys() != DATABASES.keys():
            raise ValueError("Supply a complete ZIP or all three databases for the first revision.")

        revisions = directory / REVISIONS
        revisions.mkdir(exist_ok=True)
        revision = uuid4().hex
        with TemporaryDirectory(dir=revisions, prefix=".stage-") as temporary:
            stage = Path(temporary)
            root = stage / "bundle"
            root.mkdir()
            if archive:
                extract_handover(archive, root)
            else:
                for name, relative in DATABASES.items():
                    source = replacements[name] if name in replacements else current / relative
                    copy_database(source, root / relative)

            validate_handover(root)
            write_catalogue(root)
            public_changed = archive or replacements.keys() & {"placement", "knowledge"}
            if current and public_changed and index_available(current):
                public_changed = any(
                    file_sha256(root / DATABASES[key]) != file_sha256(current / DATABASES[key])
                    for key in ("knowledge", "placement")
                )
            if public_changed:
                rebuild_keyword_indexes(root)
            # Exercise the same joins and required tables the chat uses.
            ensure_context(root, stage / "validation-context.db")
            if hybrid_index:
                rebuild_search_index(root)
            elif not public_changed and current and index_available(current):
                for name in ("policy_index.faiss", "policy_metadata.json"):
                    copy2(current / name, root / name)
            root.rename(revisions / revision)
        activate(directory, revision)
        return revision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=bundle_directory(), help="Database bundle directory")
    commands = parser.add_subparsers(dest="command", required=True)
    apply = commands.add_parser("apply", help="Validate and activate updated databases")
    apply.add_argument("--archive", type=Path, help="Complete handover ZIP")
    for database in DATABASES:
        apply.add_argument("--" + database, type=Path, help=f"Replacement {database}.db")
    apply.add_argument("--hybrid-index", action="store_true", help="Build the embedding index using the local model")
    commands.add_parser("status", help="Show active and available revisions")
    rollback = commands.add_parser("activate", help="Switch to a saved revision or the base bundle")
    rollback.add_argument("revision")
    args = parser.parse_args()

    directory = args.bundle
    if directory is None:
        parser.error("Set --bundle to the directory used by the app.")
    try:
        if args.command == "status":
            revision = active_revision(directory)
            print(f"Active: {revision}" if revision_path(directory, revision) else "No complete active bundle")
            revisions = ["base"] + sorted(path.name for path in (directory / REVISIONS).glob("*"))
            for saved in revisions:
                if revision_path(directory, saved):
                    print(f"  {saved}")
        elif args.command == "activate":
            with (directory / ".update-lock").open("a") as lock:
                flock(lock, LOCK_EX)
                activate(directory, args.revision)
            print(f"Active: {args.revision}")
        else:
            replacements = {key: vars(args)[key] for key in DATABASES if vars(args)[key]}
            if bool(args.archive) == bool(replacements):
                apply.error("Supply either --archive or one or more replacement database files.")
            revision = publish(directory, archive=args.archive, replacements=replacements, hybrid_index=args.hybrid_index)
            print(f"Active: {revision}")
    except (OSError, ValueError, sqlite3.Error, BadZipFile) as error:
        parser.exit(1, f"Database update failed: {error}\n")


if __name__ == "__main__":
    main()
