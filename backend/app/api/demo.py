from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.demo_session import COOKIE_MAX_AGE, COOKIE_NAME, Principal, get_principal, issue_token
from app.db.database import get_db
from app.db.models import StudentProfile, TeacherProfile, User
from app.schemas.auth import DemoIdentity, DemoSessionRequest, DemoSessionResponse

router = APIRouter(prefix="/demo", tags=["demo identity"])


def identity_response(user: User) -> DemoSessionResponse:
    grade = user.student_profile.grade_level if user.student_profile else None
    return DemoSessionResponse(user_id=user.id, display_name=user.display_name, role=user.role, grade_level=grade)

@router.get("/identities", response_model=list[DemoIdentity])
def demo_identities(db: Session = Depends(get_db)):
    users = db.scalars(select(User).where(User.is_demo.is_(True), User.is_active.is_(True)).options(selectinload(User.student_profile)).order_by(User.role, User.display_name)).all()
    return [DemoIdentity(user_id=user.id, display_name=user.display_name, role=user.role, grade_level=user.student_profile.grade_level if user.student_profile else None) for user in users]

@router.post("/session", response_model=DemoSessionResponse)
def choose_demo_session(data: DemoSessionRequest, response: Response, db: Session = Depends(get_db)):
    if data.role == "teacher":
        query = select(User).join(TeacherProfile).where(User.is_demo.is_(True), User.is_active.is_(True), User.role == "teacher").options(selectinload(User.student_profile))
        if data.user_id is not None:
            query = query.where(User.id == data.user_id)
        user = db.scalar(query.order_by(User.id).limit(1))
    else:
        query = select(User).join(StudentProfile).where(User.is_demo.is_(True), User.is_active.is_(True), User.role == "student").options(selectinload(User.student_profile))
        if data.user_id is not None:
            query = query.where(User.id == data.user_id)
        user = db.scalar(query.order_by(User.id).limit(1))
    if user is None:
        raise HTTPException(status_code=404, detail="That seeded demo identity is unavailable. Run the demo seed command.")
    response.set_cookie(COOKIE_NAME, issue_token(user.id), max_age=COOKIE_MAX_AGE, httponly=True, samesite="lax", secure=False, path="/")
    response.headers["Cache-Control"] = "no-store"
    return identity_response(user)

@router.get("/me", response_model=DemoSessionResponse)
def current_demo_session(principal: Principal = Depends(get_principal)):
    return identity_response(principal.user)

@router.delete("/session", status_code=204)
def end_demo_session(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/")
