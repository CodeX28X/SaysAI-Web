from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db.database import SessionLocal
from app.db.models import Assessment, AssessmentQuestion, AssessmentSession, ClassSection, Enrollment, SessionQuestion, StudentProfile, StudentResponse
from app.schemas.oral import ResponseWorkflowRead, SessionQuestionRead, SessionRead, StudentResponseRead
from app.services.audio_storage import AudioValidationError, StoredAudio, audio_file, remove_audio, store_audio
from app.services.groq_provider import ProviderFailure, generate_follow_up, transcribe_audio


class OralRequestError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


def _response_read(response: StudentResponse | None) -> StudentResponseRead | None:
    if response is None:
        return None
    return StudentResponseRead(
        id=response.id,
        session_question_id=response.session_question_id,
        transcription_status=response.transcription_status,
        transcript_original=response.transcript_original,
        transcription_language=response.transcription_language,
        duration_seconds=response.duration_seconds,
        transcription_error=response.transcription_error,
        advancement_status=response.advancement_status,
        advancement_error=response.advancement_error,
    )


def session_read(db: Session, session: AssessmentSession) -> SessionRead:
    assessment = db.scalar(select(Assessment).where(Assessment.id == session.assessment_id).options(selectinload(Assessment.class_section), selectinload(Assessment.questions)))
    student = db.get(StudentProfile, session.student_id)
    questions = db.scalars(select(SessionQuestion).where(SessionQuestion.session_id == session.id).order_by(SessionQuestion.sequence)).all()
    responses = db.scalars(select(StudentResponse).where(StudentResponse.session_id == session.id)).all()
    response_by_question = {response.session_question_id: response for response in responses}
    last_response = next((response_by_question[q.id] for q in reversed(questions) if q.id in response_by_question), None)
    current_question = None
    current_response = None
    if session.status != "submitted":
        current_question = next((q for q in questions if q.id not in response_by_question), None)
        if current_question is not None:
            current_response = response_by_question.get(current_question.id)
        if current_question is None and session.status == "processing_failed":
            failed_response = next((response_by_question[q.id] for q in reversed(questions) if q.id in response_by_question and (response_by_question[q.id].transcription_status == "failed" or response_by_question[q.id].advancement_status == "failed" or response_by_question[q.id].transcription_status == "processing" or response_by_question[q.id].advancement_status == "processing")), None)
            if failed_response:
                current_question = next(q for q in questions if q.id == failed_response.session_question_id)
                current_response = failed_response
        if current_question is None and session.status == "in_progress" and last_response and (last_response.transcription_status in {"processing", "failed"} or last_response.advancement_status in {"not_started", "processing", "failed"}):
            current_question = next(q for q in questions if q.id == last_response.session_question_id)
            current_response = last_response
    completed_initial = sum(
        1 for question in questions
        if question.question_type == "initial"
        and (response := response_by_question.get(question.id)) is not None
        and response.transcription_status == "complete"
    )
    return SessionRead(
        id=session.id,
        assessment_id=assessment.id,
        assessment_title=assessment.title,
        class_name=assessment.class_section.name,
        student_name=student.user.display_name,
        status=session.status,
        started_at=session.started_at,
        current_question=SessionQuestionRead(
            id=current_question.id,
            sequence=current_question.sequence,
            question_text=current_question.question_text,
            question_type=current_question.question_type,
            initial_question_sequence=next((item.sequence for item in assessment.questions if item.id == (current_question.source_question_id if current_question.question_type == "initial" else next((root.source_question_id for root in questions if root.id == current_question.parent_question_id), None))), None),
        ) if current_question else None,
        current_response=_response_read(current_response),
        last_response=_response_read(last_response),
        question_count=len(questions),
        completed_initial_questions=completed_initial,
        total_initial_questions=len(assessment.questions),
    )


def _current_presented_question(db: Session, session_id: int) -> SessionQuestion | None:
    return db.scalar(
        select(SessionQuestion)
        .outerjoin(StudentResponse, StudentResponse.session_question_id == SessionQuestion.id)
        .where(SessionQuestion.session_id == session_id, StudentResponse.id.is_(None))
        .order_by(SessionQuestion.sequence)
        .limit(1)
    )


def save_response_audio(session_id: int, student_id: int, question_id: int, data: bytes, duration_seconds: float) -> tuple[int, bool]:
    with SessionLocal() as db:
        session = db.scalar(select(AssessmentSession).join(Enrollment, Enrollment.student_id == AssessmentSession.student_id).join(Assessment, Assessment.id == AssessmentSession.assessment_id).where(AssessmentSession.id == session_id, AssessmentSession.student_id == student_id, Enrollment.class_id == Assessment.class_id, Enrollment.status == "active"))
        if session is None:
            raise OralRequestError(404, "Assessment session not found.")
        if session.id != db.scalar(select(SessionQuestion.session_id).where(SessionQuestion.id == question_id)):
            raise OralRequestError(404, "The current assessment question was not found in this session.")
        existing = db.scalar(select(StudentResponse).where(StudentResponse.session_question_id == question_id))
        if existing:
            return existing.id, False
        if session.status != "in_progress":
            raise OralRequestError(409, "This assessment session is not accepting responses.")
        current = _current_presented_question(db, session_id)
        if current is None or current.id != question_id:
            raise OralRequestError(409, "This is not the current unanswered question.")

    try:
        stored = store_audio(data, duration_seconds)
    except AudioValidationError as exc:
        raise OralRequestError(422, str(exc)) from exc

    with SessionLocal() as db:
        session = db.scalar(select(AssessmentSession).where(AssessmentSession.id == session_id, AssessmentSession.student_id == student_id))
        existing = db.scalar(select(StudentResponse).where(StudentResponse.session_question_id == question_id))
        if existing:
            remove_audio(stored.path)
            return existing.id, False
        if session is None or session.status != "in_progress" or _current_presented_question(db, session_id) is None or _current_presented_question(db, session_id).id != question_id:
            remove_audio(stored.path)
            raise OralRequestError(409, "The session changed while this recording was uploading. Refresh to continue.")
        question = db.get(SessionQuestion, question_id)
        response = StudentResponse(
            session_id=session_id,
            session_question_id=question_id,
            audio_path=stored.path,
            audio_mime_type=stored.mime_type,
            audio_size_bytes=stored.size_bytes,
            audio_sha256=stored.sha256,
            duration_seconds=round(stored.duration_seconds or duration_seconds),
            transcription_status="not_started",
            advancement_status="not_started",
        )
        db.add(response)
        db.flush()
        question.response = response
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = db.scalar(select(StudentResponse).where(StudentResponse.session_question_id == question_id))
            remove_audio(stored.path)
            if existing:
                return existing.id, False
            raise OralRequestError(409, "This question already has a response. Refresh to continue.")
        return response.id, True


def _provider_context(db: Session, response_id: int) -> tuple[dict, AssessmentSession, int, str]:
    response = db.scalar(select(StudentResponse).where(StudentResponse.id == response_id).options(selectinload(StudentResponse.session_question)))
    if response is None:
        raise OralRequestError(404, "Response not found.")
    session = db.scalar(select(AssessmentSession).where(AssessmentSession.id == response.session_id))
    assessment = db.scalar(select(Assessment).where(Assessment.id == session.assessment_id).options(selectinload(Assessment.questions), selectinload(Assessment.learning_materials)))
    question = response.session_question
    root_question = question if question.question_type == "initial" else db.get(SessionQuestion, question.parent_question_id)
    prior = db.scalars(select(SessionQuestion).where(SessionQuestion.session_id == session.id, SessionQuestion.sequence <= question.sequence).order_by(SessionQuestion.sequence.desc()).limit(6)).all()
    history = []
    for prior_question in reversed(prior):
        prior_response = db.scalar(select(StudentResponse).where(StudentResponse.session_question_id == prior_question.id))
        history.append({"question": prior_question.question_text, "type": prior_question.question_type, "student_response": prior_response.transcript_original if prior_response else None})
    root_followups = db.scalars(select(SessionQuestion).where(SessionQuestion.session_id == session.id, SessionQuestion.parent_question_id == root_question.id, SessionQuestion.question_type == "follow_up")).all()
    initial_presented = {item.source_question_id for item in db.scalars(select(SessionQuestion).where(SessionQuestion.session_id == session.id, SessionQuestion.question_type == "initial")).all()}
    next_initial = next((item for item in sorted(assessment.questions, key=lambda value: value.sequence) if item.id not in initial_presented), None)
    return ({
        "topic": assessment.topic,
        "learning_objectives": assessment.learning_objectives,
        "language": assessment.language,
        "teacher_reference_material": "\n".join(item.content for item in assessment.learning_materials)[:4000],
        "initial_question": root_question.question_text,
        "current_question": question.question_text,
        "preceding_student_response": response.transcript_original,
        "recent_conversation": history,
        "remaining_follow_ups": max(0, assessment.max_followups_per_question - len(root_followups)),
        "next_initial_question_available": next_initial is not None,
    }, session, root_question.id, next_initial)


def _mark_provider_failure(response_id: int, stage: str, failure: ProviderFailure) -> None:
    with SessionLocal() as db:
        response = db.get(StudentResponse, response_id)
        if response is None:
            return
        session = db.get(AssessmentSession, response.session_id)
        if stage == "transcription":
            response.transcription_status = "failed"
            response.transcription_error = failure.code
            response.transcription_started_at = datetime.now(timezone.utc)
        else:
            response.advancement_status = "failed"
            response.advancement_error = failure.code
            response.advancement_started_at = datetime.now(timezone.utc)
        session.status = "processing_failed"
        session.processing_error = failure.code
        db.commit()


def _claim_response_stage(response_id: int, stage: str) -> bool:
    now = datetime.now(timezone.utc)
    stale_before = now - timedelta(seconds=120)
    with SessionLocal() as db:
        response = db.get(StudentResponse, response_id)
        if response is None:
            raise OralRequestError(404, "Response not found.")
        if stage == "transcription":
            if response.transcription_status == "complete":
                return False
            column = StudentResponse.transcription_status
            started_column = StudentResponse.transcription_started_at
            values = {"transcription_status": "processing", "transcription_error": None, "transcription_started_at": now}
        else:
            if response.transcription_status != "complete":
                return False
            if response.advancement_status == "complete":
                return False
            column = StudentResponse.advancement_status
            started_column = StudentResponse.advancement_started_at
            values = {"advancement_status": "processing", "advancement_error": None, "advancement_started_at": now}
        claimed = db.execute(
            update(StudentResponse)
            .where(StudentResponse.id == response_id)
            .where((column.in_(["not_started", "failed"])) | ((column == "processing") & (started_column < stale_before)))
            .values(**values)
        )
        if claimed.rowcount == 1:
            session = db.get(AssessmentSession, response.session_id)
            if session.status == "processing_failed":
                session.status = "in_progress"
                session.processing_error = None
            db.commit()
            return True
        db.rollback()
        return False


def _run_transcription(response_id: int) -> None:
    if not _claim_response_stage(response_id, "transcription"):
        return
    with SessionLocal() as db:
        response = db.get(StudentResponse, response_id)
        if response is None or not response.audio_path:
            raise OralRequestError(409, "The original recording is not available for transcription retry.")
        path = audio_file(response.audio_path)
        audio_data = path.read_bytes()
        mime_type = response.audio_mime_type or "application/octet-stream"
        filename = path.name
    try:
        transcript, language, audio_duration, model = transcribe_audio(audio_data, filename, mime_type)
    except ProviderFailure as exc:
        _mark_provider_failure(response_id, "transcription", exc)
        return
    with SessionLocal() as db:
        response = db.get(StudentResponse, response_id)
        response.transcript_original = transcript
        response.transcription_language = language
        response.transcription_model = model
        response.transcription_status = "complete"
        response.transcription_error = None
        if audio_duration and audio_duration <= get_settings().max_recording_seconds:
            response.duration_seconds = round(audio_duration)
        db.commit()


def _advance_after_response(response_id: int) -> None:
    if not _claim_response_stage(response_id, "advancement"):
        return
    with SessionLocal() as db:
        context, session, root_question_id, _next_initial = _provider_context(db, response_id)
        assessment = db.get(Assessment, session.assessment_id)
        if context["remaining_follow_ups"] > 0:
            should_generate_follow_up = True
        else:
            should_generate_follow_up = False
        db.commit()

    decision = None
    model = None
    if should_generate_follow_up:
        try:
            decision, model = generate_follow_up(context)
        except ProviderFailure as exc:
            _mark_provider_failure(response_id, "advancement", exc)
            return

    with SessionLocal() as db:
        response = db.scalar(select(StudentResponse).where(StudentResponse.id == response_id).options(selectinload(StudentResponse.session_question)))
        session = db.get(AssessmentSession, response.session_id)
        assessment = db.scalar(select(Assessment).where(Assessment.id == session.assessment_id).options(selectinload(Assessment.questions)))
        # The unique generation key makes retries after a successful model call idempotent.
        generation_key = f"response:{response.id}"
        existing = db.scalar(select(SessionQuestion).where(SessionQuestion.generation_key == generation_key))
        if existing:
            response.advancement_status = "complete"
            session.status = "in_progress"
            session.processing_error = None
            db.commit()
            return
        question = response.session_question
        root_question = question if question.question_type == "initial" else db.get(SessionQuestion, question.parent_question_id)
        root_followups = db.scalars(select(SessionQuestion).where(SessionQuestion.session_id == session.id, SessionQuestion.parent_question_id == root_question.id, SessionQuestion.question_type == "follow_up")).all()
        allowed_follow_up = len(root_followups) < assessment.max_followups_per_question
        if decision and decision.decision == "ask_follow_up" and allowed_follow_up:
            following = SessionQuestion(
                session_id=session.id,
                source_question_id=None,
                parent_question_id=root_question.id,
                sequence=(db.scalar(select(func.max(SessionQuestion.sequence)).where(SessionQuestion.session_id == session.id)) or 0) + 1,
                question_text=decision.question.strip(),
                question_type="follow_up",
                generation_key=generation_key,
                generation_model=model,
                generation_rationale=decision.rationale.strip()[:1000],
            )
            db.add(following)
            session.status = "in_progress"
        else:
            already_presented = set(db.scalars(select(SessionQuestion.source_question_id).where(SessionQuestion.session_id == session.id, SessionQuestion.question_type == "initial")).all())
            next_question = next((item for item in sorted(assessment.questions, key=lambda value: value.sequence) if item.id not in already_presented), None)
            if next_question:
                following = SessionQuestion(
                    session_id=session.id,
                    source_question_id=next_question.id,
                    parent_question_id=None,
                    sequence=(db.scalar(select(func.max(SessionQuestion.sequence)).where(SessionQuestion.session_id == session.id)) or 0) + 1,
                    question_text=next_question.question_text,
                    question_type="initial",
                    generation_key=generation_key,
                )
                db.add(following)
                session.status = "in_progress"
            else:
                session.status = "submitted"
                session.submitted_at = datetime.now(timezone.utc)
        response.advancement_status = "complete"
        response.advancement_error = None
        session.processing_error = None
        db.commit()


def process_response(response_id: int) -> None:
    _run_transcription(response_id)
    with SessionLocal() as db:
        response = db.get(StudentResponse, response_id)
        if response is None or response.transcription_status != "complete":
            return
    _advance_after_response(response_id)


def workflow_result(response_id: int) -> ResponseWorkflowRead:
    with SessionLocal() as db:
        response = db.get(StudentResponse, response_id)
        session = db.get(AssessmentSession, response.session_id)
        return ResponseWorkflowRead(response=_response_read(response), session=session_read(db, session))


def retry_transcription(response_id: int, student_id: int, expected_session_id: int | None = None) -> ResponseWorkflowRead:
    with SessionLocal() as db:
        response = db.get(StudentResponse, response_id)
        if response is None or (expected_session_id is not None and response.session_id != expected_session_id) or db.scalar(select(AssessmentSession.id).where(AssessmentSession.id == response.session_id, AssessmentSession.student_id == student_id)) is None:
            raise OralRequestError(404, "Response not found.")
        if response.transcription_status == "complete":
            return workflow_result(response_id)
    process_response(response_id)
    return workflow_result(response_id)


def retry_advancement(session_id: int, student_id: int) -> ResponseWorkflowRead:
    with SessionLocal() as db:
        session = db.scalar(select(AssessmentSession).where(AssessmentSession.id == session_id, AssessmentSession.student_id == student_id))
        if session is None:
            raise OralRequestError(404, "Assessment session not found.")
        response = db.scalar(select(StudentResponse).where(StudentResponse.session_id == session_id, StudentResponse.transcription_status == "complete", StudentResponse.advancement_status != "complete").order_by(StudentResponse.created_at.desc()))
        if response is None:
            raise OralRequestError(409, "There is no completed response waiting for question processing.")
        response_id = response.id
    _advance_after_response(response_id)
    return workflow_result(response_id)


def submit_audio(session_id: int, student_id: int, question_id: int, data: bytes, duration_seconds: float) -> ResponseWorkflowRead:
    response_id, created = save_response_audio(session_id, student_id, question_id, data, duration_seconds)
    if created:
        process_response(response_id)
    return workflow_result(response_id)


def response_file_for_teacher(response_id: int, teacher_id: int) -> tuple[Path, str]:
    with SessionLocal() as db:
        response = db.get(StudentResponse, response_id)
        if response is None:
            raise OralRequestError(404, "Response not found.")
        owned = db.scalar(select(AssessmentSession.id).join(Assessment, Assessment.id == AssessmentSession.assessment_id).join(ClassSection, ClassSection.id == Assessment.class_id).where(AssessmentSession.id == response.session_id, ClassSection.teacher_id == teacher_id))
        if owned is None or not response.audio_path:
            raise OralRequestError(404, "Response recording not found.")
        try:
            return audio_file(response.audio_path), response.audio_mime_type or "application/octet-stream"
        except FileNotFoundError as exc:
            raise OralRequestError(404, "Response recording not found.") from exc
