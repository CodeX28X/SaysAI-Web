from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.demo_session import Principal, require_student, require_teacher
from app.core.config import get_settings
from app.db.database import get_db
from app.db.models import Assessment, AssessmentQuestion, ClassSection, StudentProfile, TeacherProfile
from app.schemas.oral import QuestionSuggestionRead, QuestionSuggestionRequest, ResponseWorkflowRead
from app.services.assessments import teacher_class
from app.services.audio_storage import AudioValidationError, identify_audio
from app.services.groq_provider import ProviderFailure, generate_initial_question
from app.services.oral_assessment import OralRequestError, response_file_for_teacher, retry_advancement, retry_transcription, session_read, submit_audio, workflow_result

router = APIRouter(tags=["oral assessment"])


@router.post("/teacher/question-suggestions", response_model=QuestionSuggestionRead)
def question_suggestion(payload: QuestionSuggestionRequest, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    teacher_class(db, principal.teacher.id, payload.class_id)
    questions = [value.strip() for value in payload.existing_questions if value.strip()]
    try:
        question, model = generate_initial_question({
            "topic": payload.topic.strip(),
            "learning_objectives": [value.strip() for value in payload.learning_objectives if value.strip()],
            "language": payload.language,
            "student_instructions": payload.student_instructions.strip(),
            "teacher_reference_material": payload.reference_material.strip()[:8000],
            "existing_questions": questions,
        })
    except ProviderFailure as exc:
        raise HTTPException(status_code=503, detail={"code": exc.code, "message": exc.message}) from exc
    return QuestionSuggestionRead(question_text=question, model=model)


@router.post("/student/sessions/{session_id}/responses", response_model=ResponseWorkflowRead)
async def submit_response(
    session_id: int,
    session_question_id: int = Form(...),
    duration_seconds: float = Form(..., gt=0),
    audio: UploadFile = File(...),
    principal: Principal = Depends(require_student),
):
    settings = get_settings()
    if duration_seconds > settings.max_recording_seconds:
        raise HTTPException(status_code=422, detail=f"Recordings must be {settings.max_recording_seconds} seconds or shorter.")
    data = await audio.read(settings.max_audio_upload_bytes + 1)
    await audio.close()
    if not data:
        raise HTTPException(status_code=422, detail="The recording is empty. Record an answer before submitting.")
    if len(data) > settings.max_audio_upload_bytes:
        raise HTTPException(status_code=413, detail=f"The recording exceeds the {settings.max_audio_upload_bytes // 1_000_000} MB upload limit.")
    try:
        identify_audio(data)
        return submit_audio(session_id, principal.student.id, session_question_id, data, duration_seconds)
    except AudioValidationError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except OralRequestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/student/sessions/{session_id}/responses/{response_id}/retry-transcription", response_model=ResponseWorkflowRead)
def retry_response_transcription(session_id: int, response_id: int, principal: Principal = Depends(require_student)):
    try:
        result = retry_transcription(response_id, principal.student.id, session_id)
    except OralRequestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return result


@router.post("/student/sessions/{session_id}/retry-question-processing", response_model=ResponseWorkflowRead)
def retry_question_processing(session_id: int, principal: Principal = Depends(require_student)):
    try:
        return retry_advancement(session_id, principal.student.id)
    except OralRequestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/teacher/responses/{response_id}/audio")
def teacher_response_audio(response_id: int, principal: Principal = Depends(require_teacher)):
    try:
        path, mime_type = response_file_for_teacher(response_id, principal.teacher.id)
    except OralRequestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return FileResponse(path, media_type=mime_type, filename=path.name, content_disposition_type="inline")
