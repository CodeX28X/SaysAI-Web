import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import get_db
from app.db.models import StudentProfile, TeacherProfile, User

COOKIE_NAME = "saysai_demo_session"
COOKIE_MAX_AGE = 8 * 60 * 60


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def issue_token(user_id: int) -> str:
    payload = _b64(json.dumps({"uid": user_id, "exp": int(time.time()) + COOKIE_MAX_AGE}, separators=(",", ":")).encode())
    signature = _b64(hmac.new(get_settings().demo_session_secret.encode(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{signature}"


def verify_token(token: str) -> int | None:
    try:
        payload, signature = token.split(".", 1)
        expected = _b64(hmac.new(get_settings().demo_session_secret.encode(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            return None
        data = json.loads(_unb64(payload))
        if int(data["exp"]) < int(time.time()):
            return None
        return int(data["uid"])
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None

@dataclass(frozen=True)
class Principal:
    user: User
    teacher: TeacherProfile | None
    student: StudentProfile | None

    @property
    def role(self) -> str:
        return self.user.role


def get_principal(request: Request, db: Session = Depends(get_db)) -> Principal:
    token = request.cookies.get(COOKIE_NAME, "")
    user_id = verify_token(token)
    user = db.get(User, user_id) if user_id else None
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Choose a demo identity to continue.")
    if user.role == "teacher" and user.teacher_profile:
        return Principal(user=user, teacher=user.teacher_profile, student=None)
    if user.role == "student" and user.student_profile:
        return Principal(user=user, teacher=None, student=user.student_profile)
    raise HTTPException(status_code=403, detail="This demo identity is not fully configured.")


def require_teacher(principal: Principal = Depends(get_principal)) -> Principal:
    if principal.role != "teacher" or principal.teacher is None:
        raise HTTPException(status_code=403, detail="Teacher access is required.")
    return principal


def require_student(principal: Principal = Depends(get_principal)) -> Principal:
    if principal.role != "student" or principal.student is None:
        raise HTTPException(status_code=403, detail="Student access is required.")
    return principal
