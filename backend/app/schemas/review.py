from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class AIResultItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    criterion_id: int = Field(strict=True, ge=1)
    recommended_score: int | None = Field(default=None, strict=True, ge=0, le=1000)
    explanation: str = Field(min_length=1, max_length=2000)
    evidence_excerpt: str = Field(default="", max_length=800)
    response_id: int | None = Field(default=None, strict=True, ge=1)
    insufficient_evidence: bool


class AIEvaluationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=3000)
    strengths: list[str] = Field(max_length=8)
    areas_for_improvement: list[str] = Field(max_length=8)
    criteria: list[AIResultItem] = Field(min_length=1, max_length=12)


class ReviewCriterion(BaseModel):
    criterion_id: int
    name: str
    description: str
    max_points: int
    scoring_descriptors: list[dict[str, object]]
    ai_recommended_points: int | None = None
    explanation: str | None = None
    transcript_evidence: str | None = None
    evidence_response_id: int | None = None
    insufficient_evidence: bool = False
    teacher_confirmed_points: int | None = None
    teacher_feedback: str | None = None


class ReviewQuestion(BaseModel):
    id: int
    sequence: int
    question_text: str
    question_type: str
    created_at: datetime


class ReviewResponse(BaseModel):
    id: int
    session_question_id: int
    transcript_original: str | None
    transcript_teacher_corrected: str | None
    transcript_corrected_at: datetime | None
    transcription_status: str
    transcription_language: str | None
    duration_seconds: int | None
    created_at: datetime
    audio_available: bool
    audio_url: str


class EvaluationRead(BaseModel):
    id: int
    status: str
    model_identifier: str | None
    attempt_number: int
    explanation: str
    strengths: list[str]
    areas_for_improvement: list[str]
    draft_score: int | None
    total_points: int
    percentage: float | None
    insufficient_evidence: bool
    source_transcript_version: str
    failure_code: str | None
    created_at: datetime
    completed_at: datetime | None


class FinalReviewRead(BaseModel):
    decision: str
    final_score: int
    total_points: int
    percentage: float
    feedback: str
    reviewed_at: datetime
    teacher_name: str


class ReviewDetail(BaseModel):
    session_id: int
    assessment_id: int
    assessment_title: str
    topic: str
    class_name: str
    subject_name: str
    student_name: str
    grade_level: int
    session_status: str
    started_at: datetime
    submitted_at: datetime | None
    duration_seconds: int | None
    learning_objectives: list[str]
    instructions: str
    reference_material: str
    questions: list[ReviewQuestion]
    responses: list[ReviewResponse]
    criteria: list[ReviewCriterion]
    evaluation: EvaluationRead | None
    teacher_feedback_draft: str | None
    final_review: FinalReviewRead | None


class ReviewSessionSummary(BaseModel):
    session_id: int
    assessment_id: int
    assessment_title: str
    class_name: str
    subject_name: str
    student_name: str
    grade_level: int
    session_status: str
    evaluation_status: str | None
    submitted_at: datetime | None
    started_at: datetime


class CriterionTeacherDecision(BaseModel):
    criterion_id: int = Field(ge=1)
    points: int | None = Field(default=None, ge=0, le=1000)
    feedback: str | None = Field(default=None, max_length=1500)


class ReviewDraftWrite(BaseModel):
    feedback: str = Field(default="", max_length=5000)
    criteria: list[CriterionTeacherDecision] = Field(min_length=1, max_length=12)


class FinalizeReviewWrite(BaseModel):
    feedback: str = Field(default="", max_length=5000)
    criteria: list[CriterionTeacherDecision] = Field(min_length=1, max_length=12)


class TranscriptCorrectionWrite(BaseModel):
    transcript: str = Field(min_length=1, max_length=12000)


class StudentFinalResult(BaseModel):
    session_id: int
    assessment_title: str
    status: str
    finalized: bool
    final_score: int | None
    total_points: int | None
    percentage: float | None
    feedback: str | None
    finalized_at: datetime | None
