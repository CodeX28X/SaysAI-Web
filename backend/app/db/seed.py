from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.db.models import (
    Assessment, AssessmentQuestion, ClassSection, Enrollment, LearningMaterial,
    RubricCriterion, StudentProfile, Subject, TeacherProfile, User,
)

TEACHER_EMAIL = "mara.cruz@saysai.demo"
STUDENT_EMAILS = ["jamie.reyes@saysai.demo", "ana.dela.cruz@saysai.demo", "miguel.santos@saysai.demo", "liza.bautista@saysai.demo", "noah.flores@saysai.demo"]


def seed_demo(db: Session) -> dict[str, int]:
    """Insert fictional demo records once. Existing records are never rewritten."""
    teacher_user = db.scalar(select(User).where(User.email == TEACHER_EMAIL))
    if teacher_user is None:
        teacher_user = User(email=TEACHER_EMAIL, display_name="Mara Cruz", role="teacher", is_demo=True)
        db.add(teacher_user)
        db.flush()
        teacher_profile = TeacherProfile(user_id=teacher_user.id, employee_code="DEMO-T-01")
        db.add(teacher_profile)
        db.flush()
    else:
        if teacher_user.role != "teacher" or not teacher_user.is_demo or teacher_user.teacher_profile is None:
            raise RuntimeError("The seeded teacher email is occupied by an incompatible account.")
        teacher_profile = teacher_user.teacher_profile

    subjects_by_code: dict[str, Subject] = {}
    for code, name, language in [("ENG", "English", "English"), ("FIL", "Filipino", "Filipino")]:
        subject = db.scalar(select(Subject).where(Subject.code == code))
        if subject is None:
            subject = Subject(code=code, name=name, language=language)
            db.add(subject)
            db.flush()
        subjects_by_code[code] = subject

    students: list[tuple[User, StudentProfile]] = []
    student_details = [("Jamie Reyes", 9, "DEMO-S-01"), ("Ana Dela Cruz", 9, "DEMO-S-02"), ("Miguel Santos", 9, "DEMO-S-03"), ("Liza Bautista", 10, "DEMO-S-04"), ("Noah Flores", 10, "DEMO-S-05")]
    for email, (name, grade, learner_code) in zip(STUDENT_EMAILS, student_details, strict=True):
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(email=email, display_name=name, role="student", is_demo=True)
            db.add(user)
            db.flush()
            profile = StudentProfile(user_id=user.id, grade_level=grade, learner_code=learner_code)
            db.add(profile)
            db.flush()
        else:
            if user.role != "student" or not user.is_demo or user.student_profile is None:
                raise RuntimeError(f"The seeded student email {email} is occupied by an incompatible account.")
            profile = user.student_profile
        students.append((user, profile))

    sections: dict[str, ClassSection] = {}
    section_details = [("ENG9-A", "English 9 · Sampaguita", "ENG", 9, range(0, 3)), ("FIL10-A", "Filipino 10 · Mahogany", "FIL", 10, range(3, 5))]
    for code, name, subject_code, grade, roster in section_details:
        section = db.scalar(select(ClassSection).where(ClassSection.code == code))
        if section is None:
            section = ClassSection(teacher_id=teacher_profile.id, subject_id=subjects_by_code[subject_code].id, name=name, code=code, grade_level=grade, school_year="2026–2027")
            db.add(section)
            db.flush()
        elif section.teacher_id != teacher_profile.id or section.subject_id != subjects_by_code[subject_code].id or section.grade_level != grade:
            raise RuntimeError(f"The seeded class code {code} belongs to an incompatible class.")
        sections[code] = section
        for index in roster:
            student = students[index][1]
            enrollment = db.scalar(select(Enrollment).where(Enrollment.class_id == section.id, Enrollment.student_id == student.id))
            if enrollment is None:
                db.add(Enrollment(class_id=section.id, student_id=student.id, status="active"))

    db.flush()
    published = db.scalar(select(Assessment).where(Assessment.seed_key == "demo-english9-figurative-language"))
    if published is None:
        published = Assessment(class_id=sections["ENG9-A"].id, seed_key="demo-english9-figurative-language", title="Understanding Figurative Language", topic="Figurative language in context", description="Explore how figurative expressions communicate meaning beyond their literal words.", student_instructions="Answer each question in your own words. Explain your interpretation and point to context that supports your thinking.", learning_objectives=["Differentiate literal and figurative language.", "Explain the meaning of a figurative expression.", "Justify an interpretation using contextual evidence."], language="English", time_limit_minutes=12, max_followups_per_question=2, status="draft")
        published.questions = [AssessmentQuestion(sequence=1, question_text="What is figurative language? Explain it in your own words.", objective_reference="Differentiate literal and figurative language.", source="teacher"), AssessmentQuestion(sequence=2, question_text="What does the expression ‘Her words were daggers’ mean in a story? Explain what context might support your interpretation.", objective_reference="Explain and justify an interpretation using contextual evidence.", source="teacher")]
        published.learning_materials = [LearningMaterial(title="Figurative language reference", content="Figurative language uses words or expressions in ways that communicate an idea beyond a literal definition. Similes make comparisons using words such as like or as. Metaphors describe one thing as another. Context helps readers interpret a figure of speech.", material_type="text")]
        published.rubric_criteria = [
            RubricCriterion(sequence=1, name="Conceptual understanding", description="Explains the difference between literal and figurative meaning.", max_points=4, scoring_descriptors=[{"points": 0, "description": "Does not distinguish literal from figurative meaning."}, {"points": 2, "description": "Shows a partial distinction but leaves important ideas unclear."}, {"points": 4, "description": "Clearly and accurately distinguishes literal and figurative meaning."}]),
            RubricCriterion(sequence=2, name="Clarity of explanation", description="Communicates an interpretation in a clear, organized explanation.", max_points=4, scoring_descriptors=[{"points": 0, "description": "Provides no understandable explanation."}, {"points": 2, "description": "Provides an understandable idea with gaps or unclear connections."}, {"points": 4, "description": "Presents a clear, coherent explanation in the student's own words."}]),
            RubricCriterion(sequence=3, name="Reasoning and justification", description="Uses relevant context to support an interpretation.", max_points=4, scoring_descriptors=[{"points": 0, "description": "Provides no reason or contextual support."}, {"points": 2, "description": "Provides a reason but little connection to relevant context."}, {"points": 4, "description": "Connects relevant contextual evidence to a well-reasoned interpretation."}]),
        ]
        db.add(published)
        db.flush()
        from datetime import datetime, timezone
        published.status = "published"
        published.published_at = datetime.now(timezone.utc)

    draft = db.scalar(select(Assessment).where(Assessment.seed_key == "demo-filipino10-pagpapakahulugan"))
    if draft is None:
        draft = Assessment(class_id=sections["FIL10-A"].id, seed_key="demo-filipino10-pagpapakahulugan", title="Pagpapakahulugan sa Pahayag", topic="Tayutay sa tula", description="Draft sample for the Filipino 10 section.", student_instructions="Draft assessment: instructions to be completed by the teacher before publishing.", learning_objectives=["Naipaliliwanag ang kahulugan ng tayutay batay sa konteksto."], language="Filipino", time_limit_minutes=10, max_followups_per_question=1, status="draft")
        draft.questions = [AssessmentQuestion(sequence=1, question_text="Ano ang ipinahihiwatig ng pahayag na ‘Ang pag-asa ay ilaw sa dilim’?", objective_reference="Naipaliliwanag ang kahulugan ng tayutay batay sa konteksto.", source="teacher")]
        db.add(draft)

    db.commit()
    return {"teachers": 1, "students": len(students), "subjects": 2, "classes": 2, "published_assessments": 1, "draft_assessments": 1}


def run_seed() -> dict[str, int]:
    from alembic import command
    from alembic.config import Config
    from app.core.config import BACKEND_ROOT

    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    command.upgrade(config, "head")
    with SessionLocal() as db:
        return seed_demo(db)


if __name__ == "__main__":
    print(run_seed())
