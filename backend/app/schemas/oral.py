from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class QuestionSuggestionRequest(BaseModel):
    class_id: int = Field(ge=1)
    topic: str = Field(min_length=1, max_length=180)
    learning_objectives: list[str] = Field(min_length=1, max_length=12)
    language: str = Field(min_length=2, max_length=80)
    student_instructions: str = Field(min_length=1, max_length=2000)
    reference_material: str = Field(default="", max_length=8000)
    existing_questions: list[str] = Field(default_factory=list, max_length=30)


class QuestionSuggestionRead(BaseModel):
    question_text: str
    model: str


class FollowUpDecision(BaseModel):
    decision: Literal["ask_follow_up", "next_initial", "complete"]
    question: str | None = Field(default=None, max_length=600)
    rationale: str = Field(default="", max_length=1000)


class StudentResponseRead(BaseModel):
    id: int
    session_question_id: int
    transcription_status: str
    transcript_original: str | None
    transcription_language: str | None
    duration_seconds: int | None
    transcription_error: str | None
    advancement_status: str
    advancement_error: str | None


class ResponseWorkflowRead(BaseModel):
    response: StudentResponseRead
    session: "SessionRead"


class SessionQuestionRead(BaseModel):
    id: int
    sequence: int
    question_text: str
    question_type: str
    initial_question_sequence: int | None


class SessionRead(BaseModel):
    id: int
    assessment_id: int
    assessment_title: str
    class_name: str
    student_name: str
    status: str
    started_at: datetime
    current_question: SessionQuestionRead | None
    current_response: StudentResponseRead | None
    last_response: StudentResponseRead | None
    question_count: int
    completed_initial_questions: int
    total_initial_questions: int


ResponseWorkflowRead.model_rebuild()
