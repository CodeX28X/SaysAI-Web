# Import models here so Alembic can discover the complete operational metadata.
from app.db.models import (  # noqa: F401
    AIEvaluation, Assessment, AssessmentQuestion, AssessmentSession, ClassSection,
    Enrollment, LearningMaterial, RubricCriterion, RubricScore, SessionQuestion,
    StudentProfile, StudentResponse, Subject, TeacherProfile, TeacherReview, User,
)
