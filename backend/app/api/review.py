from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.demo_session import Principal, require_teacher
from app.db.database import get_db
from app.schemas.review import (
    EvaluationRead, FinalizeReviewWrite, ReviewDetail, ReviewDraftWrite,
    ReviewSessionSummary, TranscriptCorrectionWrite,
)
from app.services.review import (
    ReviewServiceError, finalize_review, generate_evaluation,
    list_review_sessions, review_detail, save_review_draft,
    save_transcript_correction,
)


router = APIRouter(prefix="/teacher", tags=["teacher review"])


def _handle(error: ReviewServiceError) -> HTTPException:
    return HTTPException(status_code=error.status_code, detail=str(error))


@router.get("/reviews", response_model=list[ReviewSessionSummary])
def reviews(principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    return list_review_sessions(db, principal.teacher.id)


@router.get("/sessions/{session_id}/review", response_model=ReviewDetail)
def get_review(session_id: int, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    try:
        return review_detail(db, principal.teacher.id, session_id)
    except ReviewServiceError as exc:
        raise _handle(exc) from exc


@router.post("/sessions/{session_id}/evaluation", response_model=ReviewDetail)
def analyze_session(session_id: int, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    try:
        return generate_evaluation(db, principal.teacher.id, session_id)
    except ReviewServiceError as exc:
        raise _handle(exc) from exc


@router.put("/sessions/{session_id}/responses/{response_id}/transcript", response_model=ReviewDetail)
def correct_transcript(session_id: int, response_id: int, payload: TranscriptCorrectionWrite, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    try:
        return save_transcript_correction(db, principal.teacher.id, session_id, response_id, payload.transcript)
    except ReviewServiceError as exc:
        raise _handle(exc) from exc


@router.put("/sessions/{session_id}/review", response_model=ReviewDetail)
def save_review(session_id: int, payload: ReviewDraftWrite, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    try:
        return save_review_draft(db, principal.teacher.id, session_id, payload)
    except ReviewServiceError as exc:
        raise _handle(exc) from exc


@router.post("/sessions/{session_id}/finalize", response_model=ReviewDetail)
def finalize_session_review(session_id: int, payload: FinalizeReviewWrite, principal: Principal = Depends(require_teacher), db: Session = Depends(get_db)):
    try:
        return finalize_review(db, principal.teacher.id, session_id, payload)
    except ReviewServiceError as exc:
        raise _handle(exc) from exc
