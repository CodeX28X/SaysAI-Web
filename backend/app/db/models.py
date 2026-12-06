from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('teacher', 'student')", name="role_valid"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    teacher_profile: Mapped["TeacherProfile | None"] = relationship(back_populates="user", cascade="all, delete-orphan", uselist=False)
    student_profile: Mapped["StudentProfile | None"] = relationship(back_populates="user", cascade="all, delete-orphan", uselist=False)


class TeacherProfile(Base):
    __tablename__ = "teacher_profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    employee_code: Mapped[str | None] = mapped_column(String(40), unique=True)
    user: Mapped[User] = relationship(back_populates="teacher_profile")
    classes: Mapped[list["ClassSection"]] = relationship(back_populates="teacher")


class StudentProfile(Base):
    __tablename__ = "student_profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    grade_level: Mapped[int] = mapped_column(Integer)
    learner_code: Mapped[str] = mapped_column(String(40), unique=True)
    user: Mapped[User] = relationship(back_populates="student_profile")
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="student")
    __table_args__ = (CheckConstraint("grade_level BETWEEN 7 AND 10", name="grade_7_to_10"),)


class Subject(Base):
    __tablename__ = "subjects"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    language: Mapped[str] = mapped_column(String(80))
    classes: Mapped[list["ClassSection"]] = relationship(back_populates="subject")


class ClassSection(Base):
    __tablename__ = "class_sections"
    __table_args__ = (
        CheckConstraint("grade_level BETWEEN 7 AND 10", name="grade_7_to_10"),
        Index("ix_class_sections_teacher_subject", "teacher_id", "subject_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teacher_profiles.id", ondelete="RESTRICT"), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="RESTRICT"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    code: Mapped[str] = mapped_column(String(30), unique=True)
    grade_level: Mapped[int] = mapped_column(Integer)
    school_year: Mapped[str] = mapped_column(String(20), default="2026–2027")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    teacher: Mapped[TeacherProfile] = relationship(back_populates="classes")
    subject: Mapped[Subject] = relationship(back_populates="classes")
    enrollments: Mapped[list["Enrollment"]] = relationship(back_populates="class_section", cascade="all, delete-orphan")
    assessments: Mapped[list["Assessment"]] = relationship(back_populates="class_section")


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("class_id", "student_id", name="uq_enrollments_class_student"),
        CheckConstraint("status IN ('active', 'withdrawn')", name="status_valid"),
        Index("ix_enrollments_student_status", "student_id", "status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("class_sections.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="active", server_default="active")
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    class_section: Mapped[ClassSection] = relationship(back_populates="enrollments")
    student: Mapped[StudentProfile] = relationship(back_populates="enrollments")


class Assessment(Base):
    __tablename__ = "assessments"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'published')", name="status_valid"),
        CheckConstraint("time_limit_minutes BETWEEN 1 AND 120", name="time_limit_valid"),
        CheckConstraint("max_followups_per_question BETWEEN 0 AND 5", name="followups_valid"),
        Index("ix_assessments_class_status_created", "class_id", "status", "created_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("class_sections.id", ondelete="RESTRICT"), index=True)
    seed_key: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    title: Mapped[str] = mapped_column(String(180))
    topic: Mapped[str] = mapped_column(String(180), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    student_instructions: Mapped[str] = mapped_column(Text, default="")
    learning_objectives: Mapped[list[str]] = mapped_column(JSON, default=list)
    language: Mapped[str] = mapped_column(String(80), default="English")
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_limit_minutes: Mapped[int] = mapped_column(Integer, default=10, server_default="10")
    max_followups_per_question: Mapped[int] = mapped_column(Integer, default=2, server_default="2")
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, server_default=func.current_timestamp())
    class_section: Mapped[ClassSection] = relationship(back_populates="assessments")
    questions: Mapped[list["AssessmentQuestion"]] = relationship(back_populates="assessment", cascade="all, delete-orphan", order_by="AssessmentQuestion.sequence")
    learning_materials: Mapped[list["LearningMaterial"]] = relationship(back_populates="assessment", cascade="all, delete-orphan")
    rubric_criteria: Mapped[list["RubricCriterion"]] = relationship(back_populates="assessment", cascade="all, delete-orphan", order_by="RubricCriterion.sequence")
    sessions: Mapped[list["AssessmentSession"]] = relationship(back_populates="assessment")


class AssessmentQuestion(Base):
    __tablename__ = "assessment_questions"
    __table_args__ = (
        UniqueConstraint("assessment_id", "sequence", name="uq_assessment_questions_assessment_sequence"),
        CheckConstraint("sequence >= 1", name="sequence_positive"),
        CheckConstraint("source IN ('teacher', 'ai_approved')", name="source_valid"),
        Index("ix_assessment_questions_assessment_sequence", "assessment_id", "sequence"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    question_text: Mapped[str] = mapped_column(Text)
    objective_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="teacher", server_default="teacher")
    assessment: Mapped[Assessment] = relationship(back_populates="questions")
    session_questions: Mapped[list["SessionQuestion"]] = relationship(back_populates="source_question")


class LearningMaterial(Base):
    __tablename__ = "learning_materials"
    __table_args__ = (CheckConstraint("material_type = 'text'", name="material_type_text_only"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(180), default="Reference material")
    content: Mapped[str] = mapped_column(Text)
    material_type: Mapped[str] = mapped_column(String(20), default="text", server_default="text")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    assessment: Mapped[Assessment] = relationship(back_populates="learning_materials")


class RubricCriterion(Base):
    __tablename__ = "rubric_criteria"
    __table_args__ = (
        UniqueConstraint("assessment_id", "sequence", name="uq_rubric_criteria_assessment_sequence"),
        CheckConstraint("sequence >= 1", name="sequence_positive"),
        CheckConstraint("max_points > 0", name="max_points_positive"),
        Index("ix_rubric_criteria_assessment_sequence", "assessment_id", "sequence"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    max_points: Mapped[int] = mapped_column(Integer)
    scoring_descriptors: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    assessment: Mapped[Assessment] = relationship(back_populates="rubric_criteria")
    rubric_scores: Mapped[list["RubricScore"]] = relationship(back_populates="criterion")


class AssessmentSession(Base):
    __tablename__ = "assessment_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('in_progress', 'submitted', 'awaiting_review', 'finalized', 'processing_failed')", name="status_valid"),
        Index("ix_sessions_assessment_status", "assessment_id", "status"),
        Index("ix_sessions_student_status", "student_id", "status"),
        Index("uq_sessions_one_active_student_assessment", "assessment_id", "student_id", unique=True, sqlite_where=text("status IN ('in_progress', 'processing_failed')")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="RESTRICT"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.id", ondelete="RESTRICT"), index=True)
    status: Mapped[str] = mapped_column(String(24), default="in_progress", server_default="in_progress")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    teacher_feedback_draft: Mapped[str | None] = mapped_column(Text, nullable=True)
    assessment: Mapped[Assessment] = relationship(back_populates="sessions")
    student: Mapped[StudentProfile] = relationship()
    questions: Mapped[list["SessionQuestion"]] = relationship(back_populates="session", cascade="all, delete-orphan", order_by="SessionQuestion.sequence")
    responses: Mapped[list["StudentResponse"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    evaluations: Mapped[list["AIEvaluation"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    teacher_review: Mapped["TeacherReview | None"] = relationship(back_populates="session", cascade="all, delete-orphan", uselist=False)


class SessionQuestion(Base):
    __tablename__ = "session_questions"
    __table_args__ = (
        UniqueConstraint("session_id", "sequence", name="uq_session_questions_session_sequence"),
        Index("uq_session_questions_generation_key", "generation_key", unique=True),
        CheckConstraint("sequence >= 1", name="sequence_positive"),
        CheckConstraint("question_type IN ('initial', 'follow_up')", name="question_type_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("assessment_sessions.id", ondelete="CASCADE"), index=True)
    source_question_id: Mapped[int | None] = mapped_column(ForeignKey("assessment_questions.id", ondelete="RESTRICT"), nullable=True, index=True)
    parent_question_id: Mapped[int | None] = mapped_column(ForeignKey("session_questions.id", ondelete="SET NULL"), nullable=True)
    sequence: Mapped[int] = mapped_column(Integer)
    question_text: Mapped[str] = mapped_column(Text)
    question_type: Mapped[str] = mapped_column(String(20), default="initial", server_default="initial")
    generation_key: Mapped[str | None] = mapped_column(String(180), nullable=True)
    generation_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    generation_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    session: Mapped[AssessmentSession] = relationship(back_populates="questions")
    source_question: Mapped[AssessmentQuestion | None] = relationship(back_populates="session_questions", foreign_keys=[source_question_id])
    parent_question: Mapped["SessionQuestion | None"] = relationship(remote_side="SessionQuestion.id")
    response: Mapped["StudentResponse | None"] = relationship(back_populates="session_question", foreign_keys="StudentResponse.session_question_id", uselist=False)


class StudentResponse(Base):
    __tablename__ = "student_responses"
    __table_args__ = (
        CheckConstraint("duration_seconds IS NULL OR duration_seconds >= 0", name="duration_nonnegative"),
        CheckConstraint("transcription_status IN ('not_started', 'processing', 'complete', 'failed')", name="transcription_status_valid"),
        CheckConstraint("advancement_status IN ('not_started', 'processing', 'complete', 'failed')", name="advancement_status_valid"),
        CheckConstraint("audio_size_bytes IS NULL OR audio_size_bytes BETWEEN 1 AND 15000000", name="audio_size_bounded"),
        UniqueConstraint("session_question_id", name="uq_student_responses_session_question"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("assessment_sessions.id", ondelete="CASCADE"), index=True)
    session_question_id: Mapped[int] = mapped_column(ForeignKey("session_questions.id", ondelete="RESTRICT"), index=True)
    audio_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    audio_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    audio_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    transcript_original: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcript_teacher_corrected: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcription_status: Mapped[str] = mapped_column(String(24), default="not_started", server_default="not_started")
    transcription_model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    transcription_language: Mapped[str | None] = mapped_column(String(80), nullable=True)
    transcription_error: Mapped[str | None] = mapped_column(String(300), nullable=True)
    transcription_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    transcript_corrected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    advancement_status: Mapped[str] = mapped_column(String(24), default="not_started", server_default="not_started")
    advancement_error: Mapped[str | None] = mapped_column(String(300), nullable=True)
    advancement_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    session: Mapped[AssessmentSession] = relationship(back_populates="responses")
    session_question: Mapped[SessionQuestion] = relationship(back_populates="response", foreign_keys=[session_question_id])


class AIEvaluation(Base):
    __tablename__ = "ai_evaluations"
    __table_args__ = (
        CheckConstraint("status IN ('processing', 'draft', 'failed')", name="status_valid"),
        CheckConstraint("total_points >= 0", name="total_nonnegative"),
        CheckConstraint("draft_score IS NULL OR draft_score BETWEEN 0 AND total_points", name="draft_score_bounded"),
        UniqueConstraint("session_id", "attempt_number"),
        Index("uq_ai_evaluations_one_processing", "session_id", unique=True, sqlite_where=text("status = 'processing'")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("assessment_sessions.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    draft_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_points: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    explanation: Mapped[str] = mapped_column(Text, default="")
    strengths: Mapped[list[str]] = mapped_column(JSON, default=list)
    areas_for_improvement: Mapped[list[str]] = mapped_column(JSON, default=list)
    model_identifier: Mapped[str | None] = mapped_column(String(120), nullable=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    source_transcript_version: Mapped[str] = mapped_column(String(30), default="original", server_default="original")
    insufficient_evidence: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    failure_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    session: Mapped[AssessmentSession] = relationship(back_populates="evaluations")
    rubric_scores: Mapped[list["RubricScore"]] = relationship(back_populates="evaluation", cascade="all, delete-orphan")


class RubricScore(Base):
    __tablename__ = "rubric_scores"
    __table_args__ = (
        UniqueConstraint("evaluation_id", "criterion_id", name="uq_rubric_scores_evaluation_criterion"),
        CheckConstraint("ai_recommended_points IS NULL OR ai_recommended_points >= 0", name="ai_score_nonnegative"),
        CheckConstraint("teacher_confirmed_points IS NULL OR teacher_confirmed_points >= 0", name="teacher_score_nonnegative"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    evaluation_id: Mapped[int] = mapped_column(ForeignKey("ai_evaluations.id", ondelete="CASCADE"), index=True)
    criterion_id: Mapped[int] = mapped_column(ForeignKey("rubric_criteria.id", ondelete="RESTRICT"), index=True)
    ai_recommended_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    explanation: Mapped[str] = mapped_column(Text)
    transcript_evidence: Mapped[str] = mapped_column(Text, default="")
    evidence_response_id: Mapped[int | None] = mapped_column(ForeignKey("student_responses.id", ondelete="RESTRICT"), nullable=True, index=True)
    insufficient_evidence: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    teacher_confirmed_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    teacher_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluation: Mapped[AIEvaluation] = relationship(back_populates="rubric_scores")
    criterion: Mapped[RubricCriterion] = relationship(back_populates="rubric_scores")


class TeacherReview(Base):
    __tablename__ = "teacher_reviews"
    __table_args__ = (
        CheckConstraint("decision IN ('confirmed', 'adjusted')", name="decision_valid"),
        CheckConstraint("total_points >= 0", name="total_points_nonnegative"),
        CheckConstraint("final_score BETWEEN 0 AND total_points", name="final_score_bounded"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("assessment_sessions.id", ondelete="CASCADE"), unique=True, index=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teacher_profiles.id", ondelete="RESTRICT"), index=True)
    decision: Mapped[str] = mapped_column(String(20))
    final_score: Mapped[int] = mapped_column(Integer)
    total_points: Mapped[int] = mapped_column(Integer)
    feedback: Mapped[str] = mapped_column(Text, default="")
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=func.current_timestamp())
    session: Mapped[AssessmentSession] = relationship(back_populates="teacher_review")
    teacher: Mapped[TeacherProfile] = relationship()
