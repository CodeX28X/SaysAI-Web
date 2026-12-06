from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.demo_session import Principal, require_student
from app.db.database import get_db
from app.db.models import Assessment, AssessmentSession, ClassSection, Enrollment, SessionQuestion, StudentProfile, TeacherProfile, User
from app.schemas.assessments import StudentAssignedAssessment, StudentDashboard
from app.schemas.oral import SessionRead
from app.schemas.review import StudentFinalResult
from app.services.assessments import create_session, current_student_session, student_can_access
from app.services.oral_assessment import session_read as oral_session_read
from app.services.review import ReviewServiceError, student_final_result

router = APIRouter(prefix="/student", tags=["student"])


def assigned_assessment(db: Session, student: StudentProfile, assessment_id: int) -> Assessment:
    item = db.scalar(select(Assessment).join(ClassSection, Assessment.class_id == ClassSection.id).join(Enrollment, Enrollment.class_id == ClassSection.id).where(Assessment.id == assessment_id, Assessment.status == "published", Enrollment.student_id == student.id, Enrollment.status == "active").options(selectinload(Assessment.class_section).selectinload(ClassSection.subject), selectinload(Assessment.class_section).selectinload(ClassSection.teacher).selectinload(TeacherProfile.user), selectinload(Assessment.questions), selectinload(Assessment.sessions)))
    if item is None:
        raise HTTPException(status_code=404, detail="Published assessment not found for this student.")
    return item


def student_assessment_read(db: Session, item: Assessment, student: StudentProfile) -> StudentAssignedAssessment:
    section = item.class_section
    session = current_student_session(db, item.id, student.id)
    if session is None:
        session = db.scalar(select(AssessmentSession).where(AssessmentSession.assessment_id == item.id, AssessmentSession.student_id == student.id).order_by(AssessmentSession.started_at.desc()).limit(1))
    status = session.status if session else ("closed" if item.deadline and item.deadline <= datetime.now(timezone.utc) else "available")
    return StudentAssignedAssessment(id=item.id, title=item.title, topic=item.topic, class_name=section.name, subject_name=section.subject.name, grade_level=section.grade_level, teacher_name=section.teacher.user.display_name, instructions=item.student_instructions, description=item.description, learning_objectives=item.learning_objectives, language=item.language, time_limit_minutes=item.time_limit_minutes, deadline=item.deadline, question_count=len(item.questions), status=status, session_id=session.id if session else None)

@router.get("/dashboard", response_model=StudentDashboard)
def dashboard(principal: Principal = Depends(require_student), db: Session = Depends(get_db)):
    student = principal.student
    enrollment_rows = db.scalars(select(Enrollment).where(Enrollment.student_id == student.id, Enrollment.status == "active").options(selectinload(Enrollment.class_section).selectinload(ClassSection.subject))).all()
    sections = [row.class_section for row in enrollment_rows]
    section_ids = [section.id for section in sections]
    assessments = db.scalars(select(Assessment).where(Assessment.class_id.in_(section_ids), Assessment.status == "published").options(selectinload(Assessment.class_section).selectinload(ClassSection.subject), selectinload(Assessment.class_section).selectinload(ClassSection.teacher).selectinload(TeacherProfile.user), selectinload(Assessment.questions)).order_by(Assessment.created_at.desc())).all() if section_ids else []
    return StudentDashboard(student_name=principal.user.display_name, grade_level=student.grade_level, classes=[section.name for section in sections], assessments=[student_assessment_read(db, item, student) for item in assessments])

@router.get("/assessments/{assessment_id}", response_model=StudentAssignedAssessment)
def get_assessment(assessment_id: int, principal: Principal = Depends(require_student), db: Session = Depends(get_db)):
    item = assigned_assessment(db, principal.student, assessment_id)
    return student_assessment_read(db, item, principal.student)

@router.post("/assessments/{assessment_id}/sessions", response_model=SessionRead, status_code=201)
def start_or_resume(assessment_id: int, response: Response, principal: Principal = Depends(require_student), db: Session = Depends(get_db)):
    student = principal.student
    item = assigned_assessment(db, student, assessment_id)
    if item.deadline and item.deadline <= datetime.now(timezone.utc):
        raise HTTPException(status_code=409, detail="This assessment deadline has passed.")
    existing = current_student_session(db, item.id, student.id)
    if existing:
        response.status_code = 200
        return session_read(db, existing)
    session, created = create_session(db, item, student)
    if not created:
        response.status_code = 200
    return session_read(db, session)


def session_read(db: Session, session: AssessmentSession) -> SessionRead:
    return oral_session_read(db, session)

@router.get("/sessions/{session_id}", response_model=SessionRead)
def get_session(session_id: int, principal: Principal = Depends(require_student), db: Session = Depends(get_db)):
    session = db.scalar(select(AssessmentSession).where(AssessmentSession.id == session_id, AssessmentSession.student_id == principal.student.id).options(selectinload(AssessmentSession.questions)))
    if session is None:
        raise HTTPException(status_code=404, detail="Assessment session not found.")
    item = db.get(Assessment, session.assessment_id)
    if item is None or not student_can_access(db, principal.student.id, item):
        raise HTTPException(status_code=404, detail="Assessment session not found.")
    return session_read(db, session)


@router.get("/sessions/{session_id}/result", response_model=StudentFinalResult)
def get_session_result(session_id: int, principal: Principal = Depends(require_student), db: Session = Depends(get_db)):
    try:
        return student_final_result(db, principal.student.id, session_id)
    except ReviewServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
