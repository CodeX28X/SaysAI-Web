from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

class QuestionInput(BaseModel):
    question_text: str = Field(min_length=1, max_length=2000)
    objective_reference: str | None = Field(default=None, max_length=500)
    source: Literal["teacher", "ai_approved"] = "teacher"

    @field_validator("question_text")
    @classmethod
    def strip_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Question text cannot be blank.")
        return value

class ScoringDescriptorInput(BaseModel):
    points: int = Field(ge=0, le=1000)
    description: str = Field(min_length=1, max_length=1500)

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Descriptor text cannot be blank.")
        return value

class RubricCriterionInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=2000)
    max_points: int = Field(ge=1, le=100)
    scoring_descriptors: list[ScoringDescriptorInput] = Field(default_factory=list)

    @field_validator("name", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @model_validator(mode="after")
    def descriptor_points_are_valid(self):
        points = [item.points for item in self.scoring_descriptors]
        if len(points) != len(set(points)):
            raise ValueError("Scoring descriptor point values must be unique.")
        if any(point > self.max_points for point in points):
            raise ValueError("Descriptor points cannot exceed the criterion maximum.")
        return self

class AssessmentWrite(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    class_id: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=180)
    topic: str = Field(default="", max_length=180)
    description: str = Field(default="", max_length=5000)
    student_instructions: str = Field(default="", max_length=5000)
    learning_objectives: list[str] = Field(default_factory=list, max_length=12)
    reference_material: str = Field(default="", max_length=12000)
    language: str = Field(default="English", min_length=2, max_length=80)
    deadline: datetime | None = None
    time_limit_minutes: int = Field(default=10, ge=1, le=120)
    max_followups_per_question: int = Field(default=2, ge=0, le=5)
    questions: list[QuestionInput] = Field(default_factory=list, max_length=30)
    rubric_criteria: list[RubricCriterionInput] = Field(default_factory=list, max_length=12)

    @field_validator("title", "language")
    @classmethod
    def nonblank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("learning_objectives")
    @classmethod
    def clean_objectives(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if len(cleaned) != len(set(cleaned)):
            raise ValueError("Learning objectives must be unique.")
        return cleaned

class DescriptorRead(BaseModel):
    points: int
    description: str

class QuestionRead(BaseModel):
    id: int
    sequence: int
    question_text: str
    objective_reference: str | None
    source: str

class CriterionRead(BaseModel):
    id: int
    sequence: int
    name: str
    description: str
    max_points: int
    scoring_descriptors: list[DescriptorRead]

class AssessmentRead(BaseModel):
    id: int
    class_id: int
    class_name: str
    subject_name: str
    grade_level: int
    title: str
    topic: str
    description: str
    student_instructions: str
    learning_objectives: list[str]
    reference_material: str
    language: str
    deadline: datetime | None
    time_limit_minutes: int
    max_followups_per_question: int
    status: str
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None
    questions: list[QuestionRead]
    rubric_criteria: list[CriterionRead]
    total_points: int

class AssessmentSummary(BaseModel):
    id: int
    title: str
    topic: str
    class_id: int
    class_name: str
    subject_name: str
    grade_level: int
    status: str
    created_at: datetime
    deadline: datetime | None
    session_count: int = 0

class ClassSummary(BaseModel):
    id: int
    name: str
    code: str
    subject_name: str
    subject_language: str
    grade_level: int
    school_year: str
    student_count: int
    assessment_count: int

class RosterStudent(BaseModel):
    user_id: int
    display_name: str
    learner_code: str
    grade_level: int

class ClassDetail(ClassSummary):
    students: list[RosterStudent]
    assessments: list[AssessmentSummary]

class TeacherDashboard(BaseModel):
    teacher_name: str
    class_count: int
    student_count: int
    total_submissions: int
    pending_review: int
    pending_analysis: int = 0
    finalized_assessments: int = 0
    published_assessments: int
    recent_assessments: list[AssessmentSummary]

class AttemptSummary(BaseModel):
    session_id: int
    student_name: str
    grade_level: int
    status: str
    started_at: datetime
    evaluation_status: str | None = None
    final_score: int | None = None
    total_points: int | None = None

class StudentAssignedAssessment(BaseModel):
    id: int
    title: str
    topic: str
    class_name: str
    subject_name: str
    grade_level: int
    teacher_name: str
    instructions: str
    description: str
    learning_objectives: list[str]
    language: str
    time_limit_minutes: int
    deadline: datetime | None
    question_count: int
    status: str
    session_id: int | None

class StudentDashboard(BaseModel):
    student_name: str
    grade_level: int
    classes: list[str]
    assessments: list[StudentAssignedAssessment]

class SessionQuestionRead(BaseModel):
    id: int
    sequence: int
    question_text: str
    question_type: str

class SessionRead(BaseModel):
    id: int
    assessment_id: int
    assessment_title: str
    class_name: str
    student_name: str
    status: str
    started_at: datetime
    current_question: SessionQuestionRead | None
    question_count: int
    response_workflow_ready: bool = False
