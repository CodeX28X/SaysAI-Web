"""Add one immutable, idempotent pitch assessment without touching prior records."""
import json
from datetime import datetime, timezone

from alembic import command
from alembic.config import Config
from sqlalchemy import select

from app.core.config import BACKEND_ROOT
from app.db.database import SessionLocal
from app.db.models import (
    Assessment, AssessmentQuestion, ClassSection, LearningMaterial,
    RubricCriterion, TeacherProfile,
)
from app.db.seed import seed_demo


PITCH_SEED_KEY = "pitch-demo-2026-figurative-language-one-question"
PITCH_TITLE = "PITCH DEMO — Understanding Figurative Language"

OBJECTIVES = [
    "Explain figurative language in one's own words.",
    "Interpret a figurative expression.",
    "Justify an interpretation using an example.",
]

REFERENCE = (
    "Figurative language uses words or expressions beyond their literal meanings. "
    "Metaphors describe one thing as another to communicate a deeper meaning. "
    "Understanding figurative language requires interpreting the intended meaning in context."
)

CRITERIA = [
    (
        "Conceptual understanding",
        "Accurately explains figurative language and distinguishes intended meaning from literal meaning.",
        [
            "Provides assessable evidence that does not meet the criterion.",
            "Demonstrates limited understanding of figurative language.",
            "Demonstrates partial understanding with significant omissions.",
            "Demonstrates generally correct understanding with minor omissions.",
            "Accurately explains figurative language and distinguishes intended meaning from literal meaning.",
        ],
    ),
    (
        "Clarity of explanation",
        "Explains ideas clearly, coherently, and understandably.",
        [
            "Provides assessable evidence that does not meet the criterion.",
            "Provides a difficult-to-understand explanation.",
            "Provides a partially clear explanation.",
            "Provides a mostly clear explanation with minor gaps.",
            "Explains ideas clearly, coherently, and understandably.",
        ],
    ),
    (
        "Reasoning and justification",
        "Provides a relevant example and clearly justifies its figurative meaning.",
        [
            "Provides assessable evidence that does not meet the criterion.",
            "Provides weak or substantially incorrect justification.",
            "Provides an example with limited justification.",
            "Provides a relevant example with generally adequate justification.",
            "Provides a relevant example and clearly justifies its figurative meaning.",
        ],
    ),
]


def _configuration() -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    return config


def prepare_pitch_assessment() -> dict[str, object]:
    """Migrate and add the pitch assessment only if its stable seed key is absent."""
    command.upgrade(_configuration(), "head")
    with SessionLocal() as db:
        seed_demo(db)
        existing = db.scalar(select(Assessment).where(Assessment.seed_key == PITCH_SEED_KEY))
        if existing is not None:
            if existing.status != "published":
                raise RuntimeError(
                    "The pitch assessment seed key already exists but is not published; "
                    "it was left unchanged. Inspect it manually before the presentation."
                )
            section = db.get(ClassSection, existing.class_id)
            return {
                "created": False,
                "assessment_id": existing.id,
                "title": existing.title,
                "status": existing.status,
                "class_name": section.name if section else None,
            }

        section = db.scalar(select(ClassSection).where(ClassSection.code == "ENG9-A"))
        if section is None:
            raise RuntimeError("The seeded English 9 demo section is unavailable.")
        if db.get(TeacherProfile, section.teacher_id) is None:
            raise RuntimeError("The English 9 section has no seeded demo teacher.")

        assessment = Assessment(
            class_id=section.id,
            seed_key=PITCH_SEED_KEY,
            title=PITCH_TITLE,
            topic="Figurative language and meaning in context",
            description="A short, fictional Grade 9 demonstration of explaining and justifying figurative meaning.",
            student_instructions=(
                "Answer in your own words. Explain what figurative language means, give one example, "
                "and explain why the example means more than its literal words."
            ),
            learning_objectives=OBJECTIVES,
            language="English",
            time_limit_minutes=6,
            max_followups_per_question=1,
            status="draft",
            questions=[AssessmentQuestion(
                sequence=1,
                question_text="What is figurative language? Explain it in your own words and give an example.",
                objective_reference="Explain figurative language and justify an interpretation using an example.",
                source="teacher",
            )],
            learning_materials=[LearningMaterial(title="Figurative language reference", content=REFERENCE, material_type="text")],
            rubric_criteria=[
                RubricCriterion(
                    sequence=sequence,
                    name=name,
                    description=description,
                    max_points=4,
                    scoring_descriptors=[
                        {"points": points, "description": descriptor}
                        for points, descriptor in enumerate(descriptors)
                    ],
                )
                for sequence, (name, description, descriptors) in enumerate(CRITERIA, start=1)
            ],
        )
        db.add(assessment)
        db.flush()
        assessment.status = "published"
        assessment.published_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "created": True,
            "assessment_id": assessment.id,
            "title": assessment.title,
            "status": assessment.status,
            "class_name": section.name,
            "initial_questions": len(assessment.questions),
            "rubric_criteria": len(assessment.rubric_criteria),
            "maximum_points": sum(item.max_points for item in assessment.rubric_criteria),
            "follow_up_limit": assessment.max_followups_per_question,
        }


if __name__ == "__main__":
    print(json.dumps(prepare_pitch_assessment(), ensure_ascii=False))
