from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    Assessment, AssessmentQuestion, AssessmentSession, ClassSection, Enrollment,
    LearningMaterial, RubricCriterion, SessionQuestion, StudentProfile, User,
)
from app.schemas.assessments import AssessmentRead, AssessmentSummary, ClassDetail, ClassSummary, RosterStudent


def teacher_class(db: Session, teacher_id: int, class_id: int) -> ClassSection:
    section = db.scalar(select(ClassSection).where(ClassSection.id == class_id, ClassSection.teacher_id == teacher_id).options(selectinload(ClassSection.subject)))
    if section is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    return section


def owned_assessment(db: Session, teacher_id: int, assessment_id: int) -> Assessment:
    assessment = db.scalar(
        select(Assessment)
        .join(ClassSection, Assessment.class_id == ClassSection.id)
        .where(Assessment.id == assessment_id, ClassSection.teacher_id == teacher_id)
        .options(selectinload(Assessment.class_section).selectinload(ClassSection.subject), selectinload(Assessment.questions), selectinload(Assessment.rubric_criteria), selectinload(Assessment.learning_materials))
    )
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found.")
    return assessment


def assessment_read(item: Assessment) -> AssessmentRead:
    section = item.class_section
    return AssessmentRead(
        id=item.id, class_id=item.class_id, class_name=section.name, subject_name=section.subject.name,
        grade_level=section.grade_level, title=item.title, topic=item.topic, description=item.description,
        student_instructions=item.student_instructions, learning_objectives=item.learning_objectives,
        reference_material="\n\n".join(material.content for material in item.learning_materials),
        language=item.language, deadline=item.deadline, time_limit_minutes=item.time_limit_minutes,
        max_followups_per_question=item.max_followups_per_question, status=item.status, created_at=item.created_at,
        updated_at=item.updated_at, published_at=item.published_at,
        questions=[{"id": q.id, "sequence": q.sequence, "question_text": q.question_text, "objective_reference": q.objective_reference, "source": q.source} for q in item.questions],
        rubric_criteria=[{"id": c.id, "sequence": c.sequence, "name": c.name, "description": c.description, "max_points": c.max_points, "scoring_descriptors": c.scoring_descriptors} for c in item.rubric_criteria],
        total_points=sum(c.max_points for c in item.rubric_criteria),
    )


def assessment_summary(item: Assessment, session_count: int = 0) -> AssessmentSummary:
    section = item.class_section
    return AssessmentSummary(id=item.id, title=item.title, topic=item.topic, class_id=section.id, class_name=section.name, subject_name=section.subject.name, grade_level=section.grade_level, status=item.status, created_at=item.created_at, deadline=item.deadline, session_count=session_count)


def class_summary(db: Session, section: ClassSection) -> ClassSummary:
    return ClassSummary(id=section.id, name=section.name, code=section.code, subject_name=section.subject.name, subject_language=section.subject.language, grade_level=section.grade_level, school_year=section.school_year, student_count=len([e for e in section.enrollments if e.status == "active"]), assessment_count=len(section.assessments))


def class_detail(db: Session, section: ClassSection) -> ClassDetail:
    summary = class_summary(db, section)
    students = []
    for enrollment in section.enrollments:
        if enrollment.status != "active":
            continue
        profile = enrollment.student
        students.append(RosterStudent(user_id=profile.user_id, display_name=profile.user.display_name, learner_code=profile.learner_code, grade_level=profile.grade_level))
    assessments = [assessment_summary(item, len(item.sessions)) for item in sorted(section.assessments, key=lambda a: a.created_at, reverse=True)]
    return ClassDetail(**summary.model_dump(), students=students, assessments=assessments)


def replace_configuration(db: Session, assessment: Assessment, data) -> Assessment:
    """Replace all draft configuration atomically; assessment IDs remain stable."""
    if assessment.status != "draft":
        raise HTTPException(status_code=409, detail="Published assessment configuration is locked. Create a separate draft to make changes.")
    section = teacher_class(db, assessment.class_section.teacher_id, data.class_id)
    assessment.class_section = section
    assessment.title = data.title
    assessment.topic = data.topic
    assessment.description = data.description
    assessment.student_instructions = data.student_instructions
    assessment.learning_objectives = data.learning_objectives
    assessment.language = data.language
    assessment.deadline = data.deadline
    assessment.time_limit_minutes = data.time_limit_minutes
    assessment.max_followups_per_question = data.max_followups_per_question
    assessment.updated_at = datetime.now(timezone.utc)
    assessment.questions.clear()
    assessment.rubric_criteria.clear()
    assessment.learning_materials.clear()
    db.flush()
    assessment.questions = [AssessmentQuestion(sequence=i, question_text=q.question_text, objective_reference=q.objective_reference, source=q.source) for i, q in enumerate(data.questions, start=1)]
    assessment.rubric_criteria = [RubricCriterion(sequence=i, name=c.name, description=c.description, max_points=c.max_points, scoring_descriptors=[d.model_dump() for d in c.scoring_descriptors]) for i, c in enumerate(data.rubric_criteria, start=1)]
    if data.reference_material.strip():
        assessment.learning_materials = [LearningMaterial(title="Reference material", content=data.reference_material.strip(), material_type="text")]
    db.flush()
    return assessment


def validate_for_publication(assessment: Assessment) -> None:
    missing = []
    if not assessment.title.strip(): missing.append("title")
    if not assessment.topic.strip(): missing.append("topic")
    if not assessment.description.strip(): missing.append("description")
    if not assessment.student_instructions.strip(): missing.append("student instructions")
    if not assessment.learning_objectives: missing.append("at least one learning objective")
    if not assessment.questions: missing.append("at least one initial question")
    if not assessment.rubric_criteria: missing.append("at least one rubric criterion")
    for criterion in assessment.rubric_criteria:
        descriptors = criterion.scoring_descriptors or []
        points = {int(d.get("points", -1)) for d in descriptors}
        if 0 not in points or criterion.max_points not in points or any(not str(d.get("description", "")).strip() for d in descriptors):
            missing.append(f"complete 0-point and {criterion.max_points}-point descriptors for {criterion.name}")
    objectives = set(assessment.learning_objectives or [])
    if any(question.objective_reference and question.objective_reference not in objectives for question in assessment.questions):
        missing.append("question objective references that match a learning objective")
    if assessment.deadline and assessment.deadline <= datetime.now(timezone.utc):
        missing.append("a future deadline")
    if missing:
        raise HTTPException(status_code=422, detail={"message": "Complete the required assessment details before publishing.", "missing": missing})


def student_can_access(db: Session, student_id: int, assessment: Assessment) -> bool:
    return db.scalar(select(Enrollment.id).where(Enrollment.student_id == student_id, Enrollment.class_id == assessment.class_id, Enrollment.status == "active")) is not None


def current_student_session(db: Session, assessment_id: int, student_id: int) -> AssessmentSession | None:
    return db.scalar(select(AssessmentSession).where(AssessmentSession.assessment_id == assessment_id, AssessmentSession.student_id == student_id, AssessmentSession.status.in_(["in_progress", "processing_failed"])).order_by(AssessmentSession.started_at.desc()))


def create_session(db: Session, assessment: Assessment, student: StudentProfile) -> tuple[AssessmentSession, bool]:
    question = db.scalar(select(AssessmentQuestion).where(AssessmentQuestion.assessment_id == assessment.id).order_by(AssessmentQuestion.sequence).limit(1))
    if question is None:
        raise HTTPException(status_code=409, detail="This published assessment has no initial question.")
    session = AssessmentSession(assessment_id=assessment.id, student_id=student.id, status="in_progress")
    try:
        db.add(session)
        db.flush()
        db.add(SessionQuestion(session_id=session.id, source_question_id=question.id, sequence=1, question_text=question.question_text, question_type="initial"))
        db.commit()
        db.refresh(session)
        return session, True
    except IntegrityError as exc:
        db.rollback()
        existing = current_student_session(db, assessment.id, student.id)
        if existing is not None:
            return existing, False
        raise HTTPException(status_code=409, detail="The assessment session could not be started.") from exc
