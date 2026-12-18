"""Run python build_profile_db.py [--bundle PATH] [--output PATH]."""

import argparse
import os
from pathlib import Path

from profile_cards import DATABASES, ensure_context

HERE = Path(__file__).resolve().parent


def find_bundle(configured: Path | None) -> Path:
    candidates = (configured,) if configured else (
        HERE, HERE.parent, HERE / "Databases", HERE.parent / "Databases",
        HERE.parent / "data" / "institutional",
    )
    for root in candidates:
        if all((root / member).is_file() for member in DATABASES.values()):
            return root
    raise ValueError("Extract Databases.zip and point --bundle to the directory containing the three database folders.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=os.getenv("PS7_DATABASE_BUNDLE"))
    parser.add_argument("--output", type=Path, default=HERE / "profile.db")
    args = parser.parse_args()
    try:
        print(ensure_context(find_bundle(args.bundle), args.output))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
