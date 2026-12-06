from datetime import datetime, timezone

import pytest

from app.db.models import (
    Assessment, AssessmentSession, RubricCriterion, SessionQuestion,
    StudentProfile, StudentResponse,
)
from app.services.groq_provider import ProviderFailure
from conftest import student_login, teacher_login


TRANSCRIPT = "Figurative language compares ideas. Her words were daggers means the words hurt someone emotionally."


def _completed_session(factory):
    with factory() as db:
        assessment = db.query(Assessment).filter(Assessment.status == "published").one()
        student = db.query(StudentProfile).first()
        session = AssessmentSession(
            assessment_id=assessment.id, student_id=student.id, status="submitted",
            submitted_at=datetime.now(timezone.utc),
        )
        db.add(session)
        db.flush()
        response_ids = []
        for question in assessment.questions:
            presented = SessionQuestion(
                session_id=session.id, source_question_id=question.id,
                sequence=question.sequence, question_text=question.question_text,
                question_type="initial",
            )
            db.add(presented)
            db.flush()
            response = StudentResponse(
                session_id=session.id, session_question_id=presented.id,
                transcript_original=TRANSCRIPT, transcription_status="complete",
                advancement_status="complete",
            )
            db.add(response)
            db.flush()
            response_ids.append(response.id)
        criterion_ids = [item.id for item in assessment.rubric_criteria]
        db.commit()
        return session.id, criterion_ids, response_ids[0], student.user_id


def _valid_output(criterion_ids, response_id):
    return {
        "summary": "The responses explain the concept and connect an interpretation to the expression.",
        "strengths": ["Provides a contextual interpretation."],
        "areas_for_improvement": ["Explain the comparison more directly."],
        "criteria": [
            {
                "criterion_id": criterion_id,
                "recommended_score": 3,
                "explanation": "The response gives a relevant interpretation supported by the example.",
                "evidence_excerpt": "Her words were daggers means the words hurt someone emotionally.",
                "response_id": response_id,
                "insufficient_evidence": False,
            }
            for criterion_id in criterion_ids
        ],
    }


def test_teacher_evaluation_is_bounded_and_student_result_waits_for_finalization(client, database, monkeypatch):
    _engine, factory, _path = database
    session_id, criterion_ids, response_id, student_user_id = _completed_session(factory)
    monkeypatch.setattr("app.services.review.generate_rubric_evaluation", lambda _context: (_valid_output(criterion_ids, response_id), "mock-model"))

    teacher_login(client)
    evaluated = client.post(f"/api/teacher/sessions/{session_id}/evaluation")
    assert evaluated.status_code == 200, evaluated.text
    result = evaluated.json()
    assert result["evaluation"]["status"] == "draft"
    assert result["evaluation"]["draft_score"] == 3 * len(criterion_ids)
    assert all(item["evidence_response_id"] == response_id for item in result["criteria"])

    student_login(client, student_user_id)
    with factory() as db:
        other_student_id = next(
            profile.user_id for profile in db.query(StudentProfile).all()
            if profile.user_id != student_user_id
        )
    student_login(client, other_student_id)
    assert client.get(f"/api/student/sessions/{session_id}/result").status_code == 404

    student_login(client, student_user_id)
    pending = client.get(f"/api/student/sessions/{session_id}/result")
    assert pending.status_code == 200
    assert pending.json()["finalized"] is False
    assert pending.json()["final_score"] is None

    teacher_login(client)
    decisions = [{"criterion_id": cid, "points": 4, "feedback": "Use the context clearly."} for cid in criterion_ids]
    corrected = client.put(
        f"/api/teacher/sessions/{session_id}/review",
        json={"criteria": decisions, "feedback": "Teacher review draft."},
    )
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["criteria"][0]["ai_recommended_points"] == 3
    assert corrected.json()["criteria"][0]["teacher_confirmed_points"] == 4

    final = client.post(
        f"/api/teacher/sessions/{session_id}/finalize",
        json={"criteria": decisions, "feedback": "Good contextual explanation."},
    )
    assert final.status_code == 200, final.text
    assert final.json()["final_review"]["final_score"] == 4 * len(criterion_ids)
    assert final.json()["evaluation"]["draft_score"] == 3 * len(criterion_ids)

    student_login(client, student_user_id)
    visible = client.get(f"/api/student/sessions/{session_id}/result")
    assert visible.status_code == 200
    assert visible.json()["finalized"] is True
    assert visible.json()["final_score"] == 4 * len(criterion_ids)
    assert client.post(f"/api/teacher/sessions/{session_id}/finalize", json={"criteria": decisions, "feedback": "Duplicate"}).status_code == 403
    client.delete("/api/demo/session")
    teacher_login(client)
    assert client.post(f"/api/teacher/sessions/{session_id}/finalize", json={"criteria": decisions, "feedback": "Duplicate"}).status_code == 409


def test_teacher_role_required_and_teacher_review_queue_is_owned(client, database):
    _engine, factory, _path = database
    session_id, _criterion_ids, _response_id, student_user_id = _completed_session(factory)
    student_login(client, student_user_id)
    denied = client.get(f"/api/teacher/sessions/{session_id}/review")
    assert denied.status_code == 403
    assert client.get("/api/teacher/reviews").status_code == 403

    teacher_login(client)
    assert client.get(f"/api/teacher/sessions/{session_id}/review").status_code == 200


def test_invalid_evidence_is_retried_once_then_preserved_as_failed_analysis(client, database, monkeypatch):
    _engine, factory, _path = database
    session_id, criterion_ids, response_id, _student_user_id = _completed_session(factory)
    malformed = _valid_output(criterion_ids, response_id)
    malformed["criteria"][0]["evidence_excerpt"] = "This sentence is not in the transcript."
    calls = []

    def fake_provider(_context):
        calls.append(True)
        return malformed, "mock-model"

    monkeypatch.setattr("app.services.review.generate_rubric_evaluation", fake_provider)
    teacher_login(client)
    response = client.post(f"/api/teacher/sessions/{session_id}/evaluation")
    assert response.status_code == 200
    assert len(calls) == 2
    assert response.json()["evaluation"]["status"] == "failed"
    assert response.json()["responses"][0]["transcript_original"] == TRANSCRIPT
    with database[1]() as db:
        assert db.query(RubricCriterion).count() >= len(criterion_ids)


def test_provider_failure_is_recoverable_without_overwriting_failed_attempt(client, database, monkeypatch):
    _engine, factory, _path = database
    session_id, criterion_ids, response_id, _student_user_id = _completed_session(factory)
    attempts = []

    def fail_then_succeed(context):
        attempts.append(True)
        if len(attempts) == 1:
            raise ProviderFailure("network_error", "The AI provider could not be reached. Retry when the connection is available.", True)
        return _valid_output(criterion_ids, response_id), "mock-model"

    monkeypatch.setattr("app.services.review.generate_rubric_evaluation", fail_then_succeed)
    teacher_login(client)
    failed = client.post(f"/api/teacher/sessions/{session_id}/evaluation")
    assert failed.status_code == 200
    assert failed.json()["evaluation"]["status"] == "failed"
    assert failed.json()["responses"][0]["transcript_original"] == TRANSCRIPT
    recovered = client.post(f"/api/teacher/sessions/{session_id}/evaluation")
    assert recovered.status_code == 200
    assert recovered.json()["evaluation"]["status"] == "draft"
    assert recovered.json()["evaluation"]["attempt_number"] == 2
    with factory() as db:
        from app.db.models import AIEvaluation
        stored = db.query(AIEvaluation).filter(AIEvaluation.session_id == session_id).order_by(AIEvaluation.attempt_number).all()
        assert [item.status for item in stored] == ["failed", "draft"]
        assert [item.attempt_number for item in stored] == [1, 2]


def test_evaluation_denies_students_and_unsubmitted_sessions(client, database):
    _engine, factory, _path = database
    with factory() as db:
        assessment = db.query(Assessment).filter(Assessment.status == "published").one()
        student = db.query(StudentProfile).first()
        session = AssessmentSession(assessment_id=assessment.id, student_id=student.id, status="in_progress")
        db.add(session)
        db.flush()
        session_id = session.id
        user_id = student.user_id
        db.commit()
    student_login(client, user_id)
    assert client.post(f"/api/teacher/sessions/{session_id}/evaluation").status_code == 403
    teacher_login(client)
    blocked = client.post(f"/api/teacher/sessions/{session_id}/evaluation")
    assert blocked.status_code == 409


def test_teacher_transcript_correction_preserves_original_and_draft_uses_original(client, database, monkeypatch):
    _engine, factory, _path = database
    session_id, criterion_ids, response_id, _student_user_id = _completed_session(factory)
    corrected = "A figurative expression uses words beyond their literal meaning. ‘Her words were daggers’ means the words hurt the listener because daggers are sharp."
    captured = []

    def fake_provider(context):
        captured.extend(item["transcript"] for item in context["conversation"])
        return _valid_output(criterion_ids, response_id), "mock-model"

    monkeypatch.setattr("app.services.review.generate_rubric_evaluation", fake_provider)
    teacher_login(client)
    saved = client.put(
        f"/api/teacher/sessions/{session_id}/responses/{response_id}/transcript",
        json={"transcript": corrected},
    )
    assert saved.status_code == 200, saved.text
    item = next(row for row in saved.json()["responses"] if row["id"] == response_id)
    assert item["transcript_original"] == TRANSCRIPT
    assert item["transcript_teacher_corrected"] == corrected
    assert item["transcript_corrected_at"] is not None

    analyzed = client.post(f"/api/teacher/sessions/{session_id}/evaluation")
    assert analyzed.status_code == 200, analyzed.text
    assert captured and all(text == TRANSCRIPT for text in captured)
    assert analyzed.json()["evaluation"]["source_transcript_version"] == "original"

    decisions = [{"criterion_id": cid, "points": 2} for cid in criterion_ids]
    finalized = client.post(
        f"/api/teacher/sessions/{session_id}/finalize",
        json={"criteria": decisions, "feedback": "Teacher-reviewed transcript and audio."},
    )
    assert finalized.status_code == 200, finalized.text
    rejected = client.put(
        f"/api/teacher/sessions/{session_id}/responses/{response_id}/transcript",
        json={"transcript": "Attempt to edit after finalization."},
    )
    assert rejected.status_code == 409
