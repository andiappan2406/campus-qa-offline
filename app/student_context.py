"""App entry point for the portable profile database."""

from contextlib import contextmanager
import os
from pathlib import Path

from app.profile_cards import context_path, ensure_context as build_context, open_profile


def ensure_context(root: Path) -> Path:
    configured = os.getenv("PS7_PROFILE_DB")
    packaged = Path(__file__).resolve().parent.parent / "Profile Database" / "profile.db"
    if configured:
        return build_context(root, Path(configured))
    if packaged.is_file() and root.resolve() == (packaged.parent.parent / "data" / "institutional").resolve():
        return build_context(root, packaged)
    return build_context(root)


@contextmanager
def connect_context(root: Path):
    with open_profile(ensure_context(root)) as db:
        yield db
