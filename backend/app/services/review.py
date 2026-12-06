import re
from datetime import datetime, timedelta, timezone

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db.models import (
    AIEvaluation, Assessment, AssessmentSession, ClassSection, RubricCriterion,
    RubricScore, SessionQuestion, StudentProfile, StudentResponse, TeacherProfile,
    TeacherReview, User,
)
from app.schemas.review import (
    AIEvaluationOutput, EvaluationRead, FinalReviewRead, FinalizeReviewWrite,
    ReviewCriterion, ReviewDetail, ReviewDraftWrite, ReviewQuestion,
    ReviewResponse, ReviewSessionSummary, StudentFinalResult,
)
from app.services.audio_storage import audio_file
from app.services.groq_provider import ProviderFailure, generate_rubric_evaluation


class ReviewServiceError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


def _owned_session(db: Session, teacher_id: int, session_id: int) -> AssessmentSession:
    item = db.scalar(
        select(AssessmentSession)
        .join(Assessment, Assessment.id == AssessmentSession.assessment_id)
        .join(ClassSection, ClassSection.id == Assessment.class_id)
        .where(AssessmentSession.id == session_id, ClassSection.teacher_id == teacher_id)
        .options(
            selectinload(AssessmentSession.assessment).selectinload(Assessment.class_section).selectinload(ClassSection.subject),
            selectinload(AssessmentSession.assessment).selectinload(Assessment.questions),
            selectinload(AssessmentSession.assessment).selectinload(Assessment.learning_materials),
            selectinload(AssessmentSession.assessment).selectinload(Assessment.rubric_criteria),
            selectinload(AssessmentSession.student).selectinload(StudentProfile.user),
            selectinload(AssessmentSession.questions),
            selectinload(AssessmentSession.responses),
            selectinload(AssessmentSession.evaluations).selectinload(AIEvaluation.rubric_scores),
            selectinload(AssessmentSession.teacher_review).selectinload(TeacherReview.teacher).selectinload(TeacherProfile.user),
        )
    )
    if item is None:
        raise ReviewServiceError(404, "Assessment session not found.")
    return item


def _latest_evaluation(db: Session, session_id: int) -> AIEvaluation | None:
    return db.scalar(select(AIEvaluation).where(AIEvaluation.session_id == session_id).order_by(AIEvaluation.attempt_number.desc()))


def _evaluation_read(evaluation: AIEvaluation | None) -> EvaluationRead | None:
    if evaluation is None:
        return None
    percentage = round(evaluation.draft_score / evaluation.total_points * 100, 2) if evaluation.draft_score is not None and evaluation.total_points else None
    return EvaluationRead(
        id=evaluation.id,
        status="processing" if evaluation.status == "processing" else evaluation.status,
        model_identifier=evaluation.model_identifier,
        attempt_number=evaluation.attempt_number,
        explanation=evaluation.explanation,
        strengths=evaluation.strengths or [],
        areas_for_improvement=evaluation.areas_for_improvement or [],
        draft_score=evaluation.draft_score,
        total_points=evaluation.total_points,
        percentage=percentage,
        insufficient_evidence=evaluation.insufficient_evidence,
        source_transcript_version=evaluation.source_transcript_version,
        failure_code=evaluation.failure_code,
        created_at=evaluation.created_at,
        completed_at=evaluation.completed_at,
    )


def _final_review_read(session: AssessmentSession) -> FinalReviewRead | None:
    review = session.teacher_review
    if review is None:
        return None
    teacher_name = review.teacher.user.display_name if review.teacher and review.teacher.user else "Teacher"
    return FinalReviewRead(
        decision=review.decision,
        final_score=review.final_score,
        total_points=review.total_points,
        percentage=round(review.final_score / review.total_points * 100, 2) if review.total_points else 0.0,
        feedback=review.feedback,
        reviewed_at=review.reviewed_at,
        teacher_name=teacher_name,
    )


def review_detail(db: Session, teacher_id: int, session_id: int) -> ReviewDetail:
    session = _owned_session(db, teacher_id, session_id)
    assessment = session.assessment
    latest = max(session.evaluations, key=lambda item: item.attempt_number, default=None)
    score_by_criterion = {item.criterion_id: item for item in latest.rubric_scores} if latest else {}
    questions = sorted(session.questions, key=lambda item: item.sequence)
    question_by_id = {item.id: item for item in questions}
    duration = None
    if session.submitted_at:
        duration = max(0, round((session.submitted_at - session.started_at).total_seconds()))
    response_items = []
    for response in sorted(session.responses, key=lambda item: question_by_id[item.session_question_id].sequence):
        try:
            has_audio = bool(response.audio_path and audio_file(response.audio_path).is_file())
        except (OSError, ValueError):
            has_audio = False
        response_items.append(ReviewResponse(
            id=response.id,
            session_question_id=response.session_question_id,
            transcript_original=response.transcript_original,
            transcript_teacher_corrected=response.transcript_teacher_corrected,
            transcript_corrected_at=response.transcript_corrected_at,
            transcription_status=response.transcription_status,
            transcription_language=response.transcription_language,
            duration_seconds=response.duration_seconds,
            created_at=response.created_at,
            audio_available=has_audio,
            audio_url=f"/api/teacher/responses/{response.id}/audio",
        ))
    return ReviewDetail(
        session_id=session.id,
        assessment_id=assessment.id,
        assessment_title=assessment.title,
        topic=assessment.topic,
        class_name=assessment.class_section.name,
        subject_name=assessment.class_section.subject.name,
        student_name=session.student.user.display_name,
        grade_level=session.student.grade_level,
        session_status=session.status,
        started_at=session.started_at,
        submitted_at=session.submitted_at,
        duration_seconds=duration,
        learning_objectives=assessment.learning_objectives,
        instructions=assessment.student_instructions,
        reference_material="\n\n".join(material.content for material in assessment.learning_materials),
        questions=[ReviewQuestion(id=item.id, sequence=item.sequence, question_text=item.question_text, question_type=item.question_type, created_at=item.created_at) for item in questions],
        responses=response_items,
        criteria=[ReviewCriterion(
            criterion_id=criterion.id,
            name=criterion.name,
            description=criterion.description,
            max_points=criterion.max_points,
            scoring_descriptors=criterion.scoring_descriptors,
            ai_recommended_points=score_by_criterion[criterion.id].ai_recommended_points if criterion.id in score_by_criterion else None,
            explanation=score_by_criterion[criterion.id].explanation if criterion.id in score_by_criterion else None,
            transcript_evidence=score_by_criterion[criterion.id].transcript_evidence if criterion.id in score_by_criterion else None,
            evidence_response_id=score_by_criterion[criterion.id].evidence_response_id if criterion.id in score_by_criterion else None,
            insufficient_evidence=score_by_criterion[criterion.id].insufficient_evidence if criterion.id in score_by_criterion else False,
            teacher_confirmed_points=score_by_criterion[criterion.id].teacher_confirmed_points if criterion.id in score_by_criterion else None,
            teacher_feedback=score_by_criterion[criterion.id].teacher_feedback if criterion.id in score_by_criterion else None,
        ) for criterion in assessment.rubric_criteria],
        evaluation=_evaluation_read(latest),
        teacher_feedback_draft=session.teacher_feedback_draft,
        final_review=_final_review_read(session),
    )


def list_review_sessions(db: Session, teacher_id: int) -> list[ReviewSessionSummary]:
    rows = db.execute(
        select(AssessmentSession, Assessment, ClassSection, StudentProfile, User)
        .join(Assessment, AssessmentSession.assessment_id == Assessment.id)
        .join(ClassSection, Assessment.class_id == ClassSection.id)
        .join(StudentProfile, AssessmentSession.student_id == StudentProfile.id)
        .join(User, StudentProfile.user_id == User.id)
        .where(ClassSection.teacher_id == teacher_id, AssessmentSession.status.in_(["submitted", "awaiting_review", "finalized"]))
        .order_by(AssessmentSession.submitted_at.desc(), AssessmentSession.started_at.desc())
    ).all()
    result = []
    for session, assessment, section, student, user in rows:
        latest = _latest_evaluation(db, session.id)
        status = "processing" if latest and latest.status == "processing" else latest.status if latest else None
        result.append(ReviewSessionSummary(
            session_id=session.id,
            assessment_id=assessment.id,
            assessment_title=assessment.title,
            class_name=section.name,
            subject_name=section.subject.name,
            student_name=user.display_name,
            grade_level=student.grade_level,
            session_status=session.status,
            evaluation_status=status,
            submitted_at=session.submitted_at,
            started_at=session.started_at,
        ))
    return result


def _context_from_session(session: AssessmentSession) -> tuple[dict, dict[int, str], list[RubricCriterion]]:
    assessment = session.assessment
    questions_by_id = {item.id: item for item in session.questions}
    response_by_question = {item.session_question_id: item for item in session.responses}
    transcripts: dict[int, str] = {}
    conversation = []
    for question in sorted(session.questions, key=lambda item: item.sequence):
        response = response_by_question.get(question.id)
        if response is None or response.transcription_status != "complete" or response.advancement_status != "complete" or not (response.transcript_original or "").strip():
            raise ReviewServiceError(409, "Every response must have a completed transcript and question-processing result before analysis.")
        transcript = response.transcript_original.strip()
        transcripts[response.id] = transcript
        conversation.append({
            "response_id": response.id,
            "question_type": question.question_type,
            "question": question.question_text,
            "transcript": transcript,
        })
    if not conversation:
        raise ReviewServiceError(409, "This submitted session has no processed spoken responses to analyze.")
    criteria = sorted(assessment.rubric_criteria, key=lambda item: item.sequence)
    if not criteria or any(not criterion.scoring_descriptors for criterion in criteria):
        raise ReviewServiceError(409, "The published assessment does not have a complete analytic rubric.")
    context = {
        "topic": assessment.topic,
        "learning_objectives": assessment.learning_objectives,
        "teacher_reference_material": "\n\n".join(item.content for item in assessment.learning_materials)[:8000],
        "teacher_instructions": assessment.student_instructions,
        "approved_rubric": [{
            "criterion_id": criterion.id,
            "name": criterion.name,
            "description": criterion.description,
            "maximum_points": criterion.max_points,
            "scoring_descriptors": criterion.scoring_descriptors,
        } for criterion in criteria],
        "conversation": conversation,
    }
    return context, transcripts, criteria


def _validate_ai_output(raw: dict, criteria: list[RubricCriterion], transcripts: dict[int, str]) -> tuple[AIEvaluationOutput, bool, int | None]:
    try:
        output = AIEvaluationOutput.model_validate(raw)
    except ValidationError as exc:
        raise ValueError("The structured evaluation did not match the required response format.") from exc
    expected = {criterion.id: criterion for criterion in criteria}
    found = [item.criterion_id for item in output.criteria]
    if len(found) != len(set(found)):
        raise ValueError("The evaluation repeated a rubric criterion.")
    if set(found) != set(expected):
        raise ValueError("The evaluation must contain exactly one result for each approved criterion.")
    insufficient_any = False
    for item in output.criteria:
        if not item.explanation.strip():
            raise ValueError("Each criterion requires a scoring explanation.")
        if item.insufficient_evidence:
            insufficient_any = True
            if item.recommended_score is not None or item.response_id is not None or item.evidence_excerpt.strip():
                raise ValueError("Insufficient evidence must not be converted into a score or unsupported quote.")
            continue
        criterion = expected[item.criterion_id]
        if item.recommended_score is None or item.recommended_score > criterion.max_points:
            raise ValueError("A recommended score is outside the approved criterion bounds.")
        if item.response_id not in transcripts:
            raise ValueError("The evaluation cited a response outside this assessment session.")
        excerpt = " ".join(item.evidence_excerpt.casefold().split())
        transcript = " ".join(transcripts[item.response_id].casefold().split())
        if not excerpt or excerpt not in transcript:
            raise ValueError("The cited transcript excerpt could not be verified against the original response.")
    for value in [output.summary, *output.strengths, *output.areas_for_improvement]:
        if not value.strip():
            raise ValueError("AI summary and list items cannot be blank.")
    total = None if insufficient_any else sum(item.recommended_score or 0 for item in output.criteria)
    return output, insufficient_any, total


def generate_evaluation(db: Session, teacher_id: int, session_id: int) -> ReviewDetail:
    session = _owned_session(db, teacher_id, session_id)
    if session.status == "finalized":
        raise ReviewServiceError(409, "This assessment is finalized and cannot be analyzed again.")
    latest = max(session.evaluations, key=lambda item: item.attempt_number, default=None)
    now = datetime.now(timezone.utc)
    if latest and latest.status == "processing":
        if latest.started_at.replace(tzinfo=timezone.utc) > now - timedelta(seconds=180):
            return review_detail(db, teacher_id, session_id)
        latest.status = "failed"
        latest.failure_code = "interrupted"
        latest.completed_at = now
        latest.explanation = "Analysis was interrupted before it completed. Retry to create a new draft."
        db.commit()
        earlier_draft = max((item for item in session.evaluations if item.status == "draft"), key=lambda item: item.attempt_number, default=None)
        if earlier_draft:
            return review_detail(db, teacher_id, session_id)
    elif latest and latest.status == "draft":
        return review_detail(db, teacher_id, session_id)

    if session.status not in {"submitted", "awaiting_review"}:
        raise ReviewServiceError(409, "AI analysis is available only after the student submits the assessment.")
    context, transcripts, criteria = _context_from_session(session)
    attempt_number = max((item.attempt_number for item in session.evaluations), default=0) + 1
    evaluation = AIEvaluation(
        session_id=session.id,
        status="processing",
        draft_score=None,
        total_points=sum(item.max_points for item in criteria),
        explanation="Analysis is in progress.",
        model_identifier=get_settings().groq_chat_model,
        attempt_number=attempt_number,
        source_transcript_version="original",
        insufficient_evidence=False,
        started_at=now,
    )
    db.add(evaluation)
    session.evaluations.append(evaluation)
    db.flush()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return review_detail(db, teacher_id, session_id)

    raw = None
    model = get_settings().groq_chat_model
    failure: ProviderFailure | None = None
    validated = None
    last_validation_error = ""
    for attempt in range(2):
        try:
            request_context = dict(context)
            if last_validation_error:
                request_context["validation_feedback"] = last_validation_error
            raw, model = generate_rubric_evaluation(request_context)
            validated = _validate_ai_output(raw, criteria, transcripts)
            break
        except ValueError as exc:
            last_validation_error = str(exc)
        except ProviderFailure as exc:
            failure = exc
            break

    evaluation = db.get(AIEvaluation, evaluation.id)
    session = db.get(AssessmentSession, session_id)
    if validated is None:
        code = failure.code if failure else "malformed_evaluation"
        message = failure.message if failure else "The AI evaluation could not be validated after a bounded retry. Retry analysis or review the response evidence manually."
        evaluation.status = "failed"
        evaluation.failure_code = code
        evaluation.explanation = message
        evaluation.model_identifier = model
        evaluation.completed_at = datetime.now(timezone.utc)
        db.commit()
        return review_detail(db, teacher_id, session_id)

    output, insufficient_any, total = validated
    evaluation.status = "draft"
    evaluation.failure_code = None
    evaluation.model_identifier = model
    evaluation.explanation = output.summary.strip()
    evaluation.strengths = [value.strip() for value in output.strengths]
    evaluation.areas_for_improvement = [value.strip() for value in output.areas_for_improvement]
    evaluation.draft_score = total
    evaluation.total_points = sum(item.max_points for item in criteria)
    evaluation.insufficient_evidence = insufficient_any
    evaluation.completed_at = datetime.now(timezone.utc)
    for result in output.criteria:
        score = RubricScore(
            evaluation_id=evaluation.id,
            criterion_id=result.criterion_id,
            ai_recommended_points=result.recommended_score,
            explanation=result.explanation.strip(),
            transcript_evidence=result.evidence_excerpt.strip(),
            evidence_response_id=result.response_id,
            insufficient_evidence=result.insufficient_evidence,
        )
        evaluation.rubric_scores.append(score)
    session.status = "awaiting_review"
    session.processing_error = None
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ReviewServiceError(409, "The evaluation could not be saved because the session changed. Refresh before retrying.") from exc
    return review_detail(db, teacher_id, session_id)


def save_transcript_correction(db: Session, teacher_id: int, session_id: int, response_id: int, transcript: str) -> ReviewDetail:
    session = _owned_session(db, teacher_id, session_id)
    if session.status == "finalized":
        raise ReviewServiceError(409, "Finalized assessment records are locked.")
    response = next((item for item in session.responses if item.id == response_id), None)
    if response is None:
        raise ReviewServiceError(404, "Response not found in this assessment session.")
    value = transcript.strip()
    if not value or len(value) > 12000:
        raise ReviewServiceError(422, "A corrected transcript must contain between 1 and 12,000 characters.")
    response.transcript_teacher_corrected = value
    response.transcript_corrected_at = datetime.now(timezone.utc)
    db.commit()
    return review_detail(db, teacher_id, session_id)


def _apply_decisions(db: Session, teacher_id: int, session_id: int, criteria_data) -> tuple[AssessmentSession, AIEvaluation, dict[int, RubricScore], int]:
    session = _owned_session(db, teacher_id, session_id)
    if session.status != "awaiting_review":
        raise ReviewServiceError(409, "Teacher score changes are available while the session awaits review.")
    evaluation = max((item for item in session.evaluations if item.status == "draft"), key=lambda item: item.attempt_number, default=None)
    if evaluation is None:
        raise ReviewServiceError(409, "Generate a valid AI analysis before editing teacher scores.")
    criterion_map = {item.id: item for item in session.assessment.rubric_criteria}
    decisions = {item.criterion_id: item for item in criteria_data}
    if len(decisions) != len(criteria_data) or not set(decisions).issubset(criterion_map):
        raise ReviewServiceError(422, "The review contains duplicate or unknown rubric criteria.")
    score_map = {item.criterion_id: item for item in evaluation.rubric_scores}
    for criterion_id, decision in decisions.items():
        criterion = criterion_map[criterion_id]
        if decision.points is not None and decision.points > criterion.max_points:
            raise ReviewServiceError(422, f"The score for {criterion.name} cannot exceed {criterion.max_points} points.")
        score = score_map.get(criterion_id)
        if score is None:
            raise ReviewServiceError(409, "The AI draft is missing a rubric criterion result.")
        score.teacher_confirmed_points = decision.points
        score.teacher_feedback = decision.feedback.strip() if decision.feedback and decision.feedback.strip() else None
    if sum(item.max_points for item in criterion_map.values()) != evaluation.total_points:
        raise ReviewServiceError(409, "The rubric configuration no longer matches this AI evaluation.")
    db.flush()
    return session, evaluation, score_map, evaluation.total_points


def save_review_draft(db: Session, teacher_id: int, session_id: int, payload: ReviewDraftWrite) -> ReviewDetail:
    session, _evaluation, _scores, _total = _apply_decisions(db, teacher_id, session_id, payload.criteria)
    session.teacher_feedback_draft = payload.feedback.strip()
    db.commit()
    return review_detail(db, teacher_id, session_id)


def finalize_review(db: Session, teacher_id: int, session_id: int, payload: FinalizeReviewWrite) -> ReviewDetail:
    session, evaluation, score_map, total_points = _apply_decisions(db, teacher_id, session_id, payload.criteria)
    criterion_ids = {item.id for item in session.assessment.rubric_criteria}
    if {item.criterion_id for item in payload.criteria} != criterion_ids:
        raise ReviewServiceError(422, "Review every rubric criterion before finalizing.")
    points = [score_map[item.id].teacher_confirmed_points for item in session.assessment.rubric_criteria]
    if any(value is None for value in points):
        raise ReviewServiceError(422, "Choose an explicit teacher score for every criterion before finalizing.")
    final_score = sum(value for value in points if value is not None)
    adjusted = any(score_map[item.id].ai_recommended_points != score_map[item.id].teacher_confirmed_points for item in session.assessment.rubric_criteria)
    review = TeacherReview(
        session_id=session.id,
        teacher_id=teacher_id,
        decision="adjusted" if adjusted or evaluation.insufficient_evidence else "confirmed",
        final_score=final_score,
        total_points=total_points,
        feedback=payload.feedback.strip(),
        reviewed_at=datetime.now(timezone.utc),
    )
    session.teacher_review = review
    session.status = "finalized"
    session.finalized_at = review.reviewed_at
    session.teacher_feedback_draft = None
    db.add(review)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ReviewServiceError(409, "This session was finalized by another request. Refresh its result.") from exc
    return review_detail(db, teacher_id, session_id)


def student_final_result(db: Session, student_id: int, session_id: int) -> StudentFinalResult:
    session = db.scalar(select(AssessmentSession).where(AssessmentSession.id == session_id, AssessmentSession.student_id == student_id).options(selectinload(AssessmentSession.assessment), selectinload(AssessmentSession.teacher_review)))
    if session is None:
        raise ReviewServiceError(404, "Assessment result not found.")
    review = session.teacher_review
    finalized = session.status == "finalized" and review is not None
    return StudentFinalResult(
        session_id=session.id,
        assessment_title=session.assessment.title,
        status=session.status,
        finalized=finalized,
        final_score=review.final_score if finalized else None,
        total_points=review.total_points if finalized else None,
        percentage=round(review.final_score / review.total_points * 100, 2) if finalized and review.total_points else None,
        feedback=review.feedback if finalized else None,
        finalized_at=session.finalized_at if finalized else None,
    )
