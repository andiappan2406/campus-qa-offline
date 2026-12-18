"""Local student roll-number and staff sign-in."""

import os
import re
import secrets
import time
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.institutional import STUDENT_ID, bundle_path, connect, demo_students
from app.student_passwords import stored_password_matches

COOKIE_NAME = "ps7_session"
SESSION_SECONDS = 8 * 60 * 60

router = APIRouter(prefix="/api/v1/auth", tags=["Demo login"])


class DemoAccount(BaseModel):
    username: str
    role: Literal["student", "staff"]
    record_id: str

    def owns_student(self, student_id: str) -> bool:
        return self.role == "student" and student_id.strip().upper() == self.record_id


class Credentials(BaseModel):
    username: str = Field(max_length=32)
    password: str = Field(max_length=64)


_sessions: dict[str, tuple[float, DemoAccount]] = {}
_lock = Lock()

def get_account(request: Request) -> DemoAccount | None:
    token = request.cookies.get(COOKIE_NAME, "")
    with _lock:
        entry = _sessions.get(token)
        if not entry:
            return None
        expiry, account = entry
        if expiry <= time.monotonic():
            _sessions.pop(token, None)
            return None
        return account


def _login_student(root: Path, roll_number: str, password: str) -> DemoAccount | None:
    with connect(root, "student") as db:
        row = db.execute(
            "SELECT student_id, data_source FROM students WHERE student_id = ?", (roll_number,),
        ).fetchone()
    if row is None:
        return None

    verified = stored_password_matches(roll_number, password)
    if verified is None and row["data_source"] == "synthetic-illustrative":
        if roll_number in demo_students(root):
            demo_password = f"p{roll_number[-3:]}"
            verified = secrets.compare_digest(password.encode(), demo_password.encode())

    if verified:
        return DemoAccount(username=roll_number, role="student", record_id=row["student_id"])
    return None


def _login_staff(username: str, password: str) -> DemoAccount | None:
    match = re.fullmatch(r"t(0[0-9]{2})", username)
    if not match or not 1 <= int(match[1]) <= 10:
        return None
    if not secrets.compare_digest(password.encode(), f"pt{match[1]}".encode()):
        return None
    return DemoAccount(username=username, role="staff", record_id=username)


@router.post("/login", response_model=DemoAccount)
def login(credentials: Credentials, request: Request, response: Response):
    if os.getenv("PS7_OPERATOR_PASSWORD"):
        raise HTTPException(403, "Demo accounts are disabled in operator mode.")

    username = credentials.username.strip()
    root = bundle_path()
    if STUDENT_ID.fullmatch(username):
        if root is None:
            raise HTTPException(503, "The final student database is unavailable.")
        account = _login_student(root, username.upper(), credentials.password)
    else:
        account = _login_staff(username.lower(), credentials.password)

    if account is None:
        raise HTTPException(401, "Invalid roll number, staff ID, or password.")

    token = secrets.token_urlsafe(32)
    now = time.monotonic()
    with _lock:
        for key, (expiry, _) in tuple(_sessions.items()):
            if expiry <= now:
                del _sessions[key]
        _sessions.pop(request.cookies.get(COOKIE_NAME, ""), None)
        if len(_sessions) >= 1024:
            del _sessions[next(iter(_sessions))]
        _sessions[token] = (now + SESSION_SECONDS, account)

    response.set_cookie(
        COOKIE_NAME, token, max_age=SESSION_SECONDS, httponly=True, samesite="lax",
        secure=os.getenv("PS7_SECURE_COOKIE") == "true",
    )
    response.headers["Cache-Control"] = "no-store"
    return account


@router.get("/session", response_model=DemoAccount)
def session(request: Request, response: Response):
    account = get_account(request)
    if account is None:
        raise HTTPException(401, "Sign in to continue.")
    response.headers["Cache-Control"] = "no-store"
    return account


@router.post("/logout")
def logout(request: Request, response: Response):
    with _lock:
        _sessions.pop(request.cookies.get(COOKIE_NAME, ""), None)
    response.delete_cookie(COOKIE_NAME, httponly=True, samesite="lax",
                           secure=os.getenv("PS7_SECURE_COOKIE") == "true")
    response.headers["Cache-Control"] = "no-store"
    return {"status": "ok"}


async def require_browser_session(request: Request, call_next):
    path = request.url.path.rstrip("/")
    browser_request = request.headers.get("X-PS7-Browser") == "1" or COOKIE_NAME in request.cookies
    if (not browser_request or not path.startswith("/api/v1/")
            or path.startswith("/api/v1/auth/") or path == "/api/v1/health"
            or request.method == "OPTIONS"):
        return await call_next(request)

    account = get_account(request)
    if account is None:
        return JSONResponse({"detail": "Sign in to continue."}, status_code=401)

    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response
