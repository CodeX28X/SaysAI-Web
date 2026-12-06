from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.demo_session import Principal, require_teacher
from app.db.database import get_db
from app.db.models import AIEvaluation, Assessment, AssessmentSession, ClassSection, Enrollment, StudentProfile, TeacherReview, User
from app.schemas.assessments import AssessmentRead, AssessmentSummary, AssessmentWrite, AttemptSummary, ClassDetail, ClassSummary, TeacherDashboard
from app.services.assessments import assessment_read, assessment_summary, class_detail, class_summary, owned_assessment, replace_configuration, teacher_class, validate_for_publication

router = APIRouter(prefix="/teacher", tags=["teacher"])

@router.get("/dashboard", response_model=TeacherDashboard)
def dashboard(principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    teacher_id = principal.teacher.id
    classes = db.scalars(select(ClassSection).where(ClassSection.teacher_id == teacher_id).options(selectinload(ClassSection.subject), selectinload(ClassSection.enrollments).selectinload(Enrollment.student).selectinload(StudentProfile.user), selectinload(ClassSection.assessments).selectinload(Assessment.class_section).selectinload(ClassSection.subject), selectinload(ClassSection.assessments).selectinload(Assessment.sessions))).all()
    assessment_map = {item.id: item for section in classes for item in section.assessments}
    session_stmt = select(func.count(AssessmentSession.id)).join(Assessment, AssessmentSession.assessment_id == Assessment.id).join(ClassSection, Assessment.class_id == ClassSection.id).where(ClassSection.teacher_id == teacher_id)
    session_count = db.scalar(session_stmt) or 0
    pending_review_stmt = select(func.count(AssessmentSession.id)).join(Assessment, AssessmentSession.assessment_id == Assessment.id).join(ClassSection, Assessment.class_id == ClassSection.id).where(ClassSection.teacher_id == teacher_id, AssessmentSession.status == "awaiting_review")
    pending_review = db.scalar(pending_review_stmt) or 0
    analyzed = exists(select(AIEvaluation.id).where(AIEvaluation.session_id == AssessmentSession.id, AIEvaluation.status.in_(["processing", "draft"])))
    pending_analysis_stmt = select(func.count(AssessmentSession.id)).join(Assessment, AssessmentSession.assessment_id == Assessment.id).join(ClassSection, Assessment.class_id == ClassSection.id).where(ClassSection.teacher_id == teacher_id, AssessmentSession.status == "submitted", ~analyzed)
    pending_analysis = db.scalar(pending_analysis_stmt) or 0
    finalized_stmt = select(func.count(AssessmentSession.id)).join(Assessment, AssessmentSession.assessment_id == Assessment.id).join(ClassSection, Assessment.class_id == ClassSection.id).where(ClassSection.teacher_id == teacher_id, AssessmentSession.status == "finalized")
    finalized = db.scalar(finalized_stmt) or 0
    student_stmt = select(func.count(func.distinct(Enrollment.student_id))).join(ClassSection, Enrollment.class_id == ClassSection.id).where(ClassSection.teacher_id == teacher_id, Enrollment.status == "active")
    active_student_count = db.scalar(student_stmt) or 0
    published_stmt = select(func.count(Assessment.id)).join(ClassSection, Assessment.class_id == ClassSection.id).where(ClassSection.teacher_id == teacher_id, Assessment.status == "published")
    published_count = db.scalar(published_stmt) or 0
    recent =sorted(assessment_map.values(), key=lambda item: item.created_at, reverse=True)[:6]
    return TeacherDashboard(teacher_name=principal.user.display_name, class_count=len(classes), student_count=active_student_count, total_submissions=session_count, pending_review=pending_review, pending_analysis=pending_analysis, finalized_assessments=finalized, published_assessments=published_count, recent_assessments=[assessment_summary(item, len(item.sessions)) for item in recent])

@router.get("/classes", response_model=list[ClassSummary])
def list_classes(principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    sections = db.scalars(select(ClassSection).where(ClassSection.teacher_id == principal.teacher.id).options(selectinload(ClassSection.subject), selectinload(ClassSection.enrollments), selectinload(ClassSection.assessments))).all()
    return [class_summary(db, section) for section in sections]

@router.get("/classes/{class_id}", response_model=ClassDetail)
def class_info(class_id: int, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    section = db.scalar(select(ClassSection).where(ClassSection.id == class_id, ClassSection.teacher_id == principal.teacher.id).options(selectinload(ClassSection.subject), selectinload(ClassSection.enrollments).selectinload(Enrollment.student).selectinload(StudentProfile.user), selectinload(ClassSection.assessments).selectinload(Assessment.class_section).selectinload(ClassSection.subject), selectinload(ClassSection.assessments).selectinload(Assessment.sessions)))
    if section is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    return class_detail(db, section)

@router.get("/assessments", response_model=list[AssessmentSummary])
def list_assessments(q: str | None = Query(default=None, max_length=120), status: str | None = Query(default=None, pattern="^(draft|published)$"), class_id: int | None = Query(default=None, ge=1), principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    stmt = select(Assessment).join(ClassSection).where(ClassSection.teacher_id == principal.teacher.id).options(selectinload(Assessment.class_section).selectinload(ClassSection.subject), selectinload(Assessment.sessions)).order_by(Assessment.created_at.desc())
    if q and q.strip():
        term = f"%{q.strip()}%"
        stmt = stmt.where(Assessment.title.ilike(term) | Assessment.topic.ilike(term))
    if status: stmt = stmt.where(Assessment.status == status)
    if class_id: stmt = stmt.where(Assessment.class_id == class_id)
    return [assessment_summary(item, len(item.sessions)) for item in db.scalars(stmt).all()]

@router.post("/assessments", response_model=AssessmentRead, status_code=201)
def create_assessment(data: AssessmentWrite, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    teacher_class(db, principal.teacher.id, data.class_id)
    item = Assessment(class_id=data.class_id, title=data.title, topic=data.topic, description=data.description, student_instructions=data.student_instructions, learning_objectives=data.learning_objectives, language=data.language, deadline=data.deadline, time_limit_minutes=data.time_limit_minutes, max_followups_per_question=data.max_followups_per_question, status="draft")
    db.add(item)
    db.flush()
    replace_configuration(db, item, data)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The assessment could not be saved because it conflicts with existing configuration.") from exc
    return assessment_read(owned_assessment(db, principal.teacher.id, item.id))

@router.get("/assessments/{assessment_id}", response_model=AssessmentRead)
def get_assessment(assessment_id: int, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    return assessment_read(owned_assessment(db, principal.teacher.id, assessment_id))

@router.put("/assessments/{assessment_id}", response_model=AssessmentRead)
def update_assessment(assessment_id: int, data: AssessmentWrite, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    item = owned_assessment(db, principal.teacher.id, assessment_id)
    if item.status != "draft":
        raise HTTPException(status_code=409, detail="Published assessment configuration is locked. Create a separate draft to make changes.")
    try:
        replace_configuration(db, item, data)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The assessment could not be saved because it conflicts with existing configuration.") from exc
    return assessment_read(owned_assessment(db, principal.teacher.id, assessment_id))

@router.post("/assessments/{assessment_id}/publish", response_model=AssessmentRead)
def publish_assessment(assessment_id: int, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    item = owned_assessment(db, principal.teacher.id, assessment_id)
    if item.status == "published": return assessment_read(item)
    validate_for_publication(item)
    item.status = "published"
    item.published_at = datetime.now(timezone.utc)
    db.commit()
    return assessment_read(owned_assessment(db, principal.teacher.id, assessment_id))

@router.get("/assessments/{assessment_id}/attempts", response_model=list[AttemptSummary])
def assessment_attempts(assessment_id: int, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    item = owned_assessment(db, principal.teacher.id, assessment_id)
    rows = db.execute(select(AssessmentSession, StudentProfile, User).join(StudentProfile, AssessmentSession.student_id == StudentProfile.id).join(User, StudentProfile.user_id == User.id).where(AssessmentSession.assessment_id == item.id).order_by(AssessmentSession.started_at.desc())).all()
    results = []
    for session, student, user in rows:
        evaluation = db.scalar(select(AIEvaluation).where(AIEvaluation.session_id == session.id).order_by(AIEvaluation.attempt_number.desc()))
        review = session.teacher_review
        results.append(AttemptSummary(session_id=session.id, student_name=user.display_name, grade_level=student.grade_level, status=session.status, started_at=session.started_at, evaluation_status=evaluation.status if evaluation else None, final_score=review.final_score if review and session.status == "finalized" else None, total_points=review.total_points if review and session.status == "finalized" else None))
    return results
