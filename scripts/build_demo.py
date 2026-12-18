"""Generate a fresh synthetic handover locally from the included generators."""
from pathlib import Path
from shutil import copy2
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from app.institutional import DATABASES
from scripts.update_institutional_databases import publish


def main():
    directory = Path("data/institutional")
    if (directory / ".active-revision").exists() or any((directory / p).exists() for p in DATABASES.values()):
        raise SystemExit("An installation already exists. Use the revision updater.")
    with TemporaryDirectory() as work:
        root = Path(work)
        for name in ("placement", "student", "knowledge"):
            folder = Path(DATABASES[name]).parent
            (root / folder).mkdir()
            generator = next((directory / folder).glob("generate_*.py"))
            script = copy2(generator, root / folder)
            run([sys.executable, script], check=True)
        profile = root / "Profile Database/profile.db"
        profile.parent.mkdir()
        for name in ("build_profile_db.py", "profile_cards.py"):
            copy2(Path("Profile Database - Drive") / name, profile.parent)
        run([sys.executable, profile.parent / "build_profile_db.py"], check=True)
        archive = root / "demo.zip"
        with ZipFile(archive, "w") as package:
            for member in [*DATABASES.values(), "Profile Database/profile.db"]:
                package.write(root / member, member)
        print("Activated", publish(directory, archive=archive, hybrid_index="--hybrid-index" in sys.argv))


if __name__ == "__main__":
    main()
