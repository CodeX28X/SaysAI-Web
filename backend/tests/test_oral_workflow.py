import io
import wave

from app.db.models import AssessmentSession, SessionQuestion, StudentResponse
from app.schemas.oral import FollowUpDecision
from app.services.groq_provider import ProviderFailure
from app.services import audio_storage, oral_assessment
from conftest import student_login, teacher_login


def wav_fixture(seconds=2, sample_rate=8000):
    output = io.BytesIO()
    with wave.open(output, "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(sample_rate)
        target.writeframes(b"\0\0" * int(seconds * sample_rate))
    return output.getvalue()


def start_demo_session(client):
    student_login(client)
    assessment_id = client.get("/api/student/dashboard").json()["assessments"][0]["id"]
    session = client.post(f"/api/student/assessments/{assessment_id}/sessions")
    return session.json()


def test_response_is_saved_transcribed_and_advances_with_a_bounded_followup(client, database, monkeypatch, tmp_path):
    _engine, factory, _path = database
    monkeypatch.setattr(audio_storage, "storage_root", lambda: tmp_path / "protected-audio")
    calls = {"transcription": 0, "follow_up": 0}

    def transcribe(*_args):
        calls["transcription"] += 1
        return "The words caused emotional pain because daggers are sharp.", "English", 2.0, "whisper-large-v3-turbo"

    def follow_up(_context):
        calls["follow_up"] += 1
        return FollowUpDecision(decision="ask_follow_up", question="Which words in the story support your interpretation?", rationale="Requests contextual evidence."), "openai/gpt-oss-120b"

    monkeypatch.setattr(oral_assessment, "transcribe_audio", transcribe)
    monkeypatch.setattr(oral_assessment, "generate_follow_up", follow_up)
    session = start_demo_session(client)
    question_id = session["current_question"]["id"]
    audio = wav_fixture()
    submitted = client.post(
        f"/api/student/sessions/{session['id']}/responses",
        data={"session_question_id": str(question_id), "duration_seconds": "2"},
        files={"audio": ("../../unsafe-name.txt", audio, "text/plain")},
    )
    assert submitted.status_code == 200
    payload = submitted.json()
    assert payload["response"]["transcription_status"] == "complete"
    assert payload["response"]["transcript_original"].startswith("The words caused")
    assert payload["response"]["transcription_language"] == "English"
    assert payload["session"]["current_question"]["question_type"] == "follow_up"
    assert payload["session"]["current_question"]["question_text"].startswith("Which words")
    assert calls == {"transcription": 1, "follow_up": 1}

    with factory() as db:
        response = db.get(StudentResponse, payload["response"]["id"])
        assert response.audio_path != "../../unsafe-name.txt"
        assert response.audio_size_bytes == len(audio)
        assert len(response.audio_sha256) == 64
        stored_path = audio_storage.audio_file(response.audio_path)
        assert stored_path.read_bytes() == audio
        questions = db.query(SessionQuestion).filter_by(session_id=session["id"]).order_by(SessionQuestion.sequence).all()
        assert [item.question_type for item in questions] == ["initial", "follow_up"]
        assert questions[1].parent_question_id == questions[0].id
        assert questions[1].generation_model == "openai/gpt-oss-120b"

    # Repeated submission cannot replace the original file or repeat provider calls.
    duplicate = client.post(
        f"/api/student/sessions/{session['id']}/responses",
        data={"session_question_id": str(question_id), "duration_seconds": "2"},
        files={"audio": ("different.wav", wav_fixture(3), "audio/wav")},
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["response"]["id"] == payload["response"]["id"]
    assert calls == {"transcription": 1, "follow_up": 1}

    client.delete("/api/demo/session")
    teacher_login(client)
    retrieval = client.get(f"/api/teacher/responses/{payload['response']['id']}/audio")
    assert retrieval.status_code == 200 and retrieval.content == audio


def test_audio_submission_rejects_unauthorized_and_invalid_audio(client, monkeypatch, tmp_path):
    monkeypatch.setattr(audio_storage, "storage_root", lambda: tmp_path / "protected-audio")
    session = start_demo_session(client)
    question_id = session["current_question"]["id"]
    payload = {"session_question_id": str(question_id), "duration_seconds": "2"}
    invalid = client.post(f"/api/student/sessions/{session['id']}/responses", data=payload, files={"audio": ("voice.webm", b"not audio", "audio/webm")})
    assert invalid.status_code == 415
    client.delete("/api/demo/session")
    student_login(client, user_id=4)
    denied = client.post(f"/api/student/sessions/{session['id']}/responses", data=payload, files={"audio": ("voice.wav", wav_fixture(), "audio/wav")})
    assert denied.status_code == 404
    assert list((tmp_path / "protected-audio").glob("*")) == [] if (tmp_path / "protected-audio").exists() else True


def test_transcription_failure_preserves_audio_and_retry_recovers(client, database, monkeypatch, tmp_path):
    _engine, factory, _path = database
    monkeypatch.setattr(audio_storage, "storage_root", lambda: tmp_path / "protected-audio")
    monkeypatch.setattr(oral_assessment, "transcribe_audio", lambda *_: (_ for _ in ()).throw(ProviderFailure("network_error", "Retry transcription.", True)))
    monkeypatch.setattr(oral_assessment, "generate_follow_up", lambda _ctx: (FollowUpDecision(decision="next_initial", rationale="No follow-up needed."), "openai/gpt-oss-120b"))
    session = start_demo_session(client)
    question_id = session["current_question"]["id"]
    submitted = client.post(f"/api/student/sessions/{session['id']}/responses", data={"session_question_id": str(question_id), "duration_seconds": "2"}, files={"audio": ("answer.wav", wav_fixture(), "audio/wav")})
    assert submitted.status_code == 200
    response_id = submitted.json()["response"]["id"]
    assert submitted.json()["response"]["transcription_status"] == "failed"
    assert submitted.json()["session"]["status"] == "processing_failed"
    with factory() as db:
        saved = db.get(StudentResponse, response_id)
        path = audio_storage.audio_file(saved.audio_path)
        assert path.exists()
        assert saved.transcript_original is None

    monkeypatch.setattr(oral_assessment, "transcribe_audio", lambda *_: ("A dagger is a sharp object, so the phrase means hurtful words.", "English", 2.0, "whisper-large-v3-turbo"))
    retried = client.post(f"/api/student/sessions/{session['id']}/responses/{response_id}/retry-transcription")
    assert retried.status_code == 200
    assert retried.json()["response"]["id"] == response_id
    assert retried.json()["response"]["transcription_status"] == "complete"
    assert retried.json()["session"]["current_question"]["sequence"] == 2


def test_followup_limit_advances_to_next_initial_and_final_question_submits(client, monkeypatch, tmp_path):
    monkeypatch.setattr(audio_storage, "storage_root", lambda: tmp_path / "protected-audio")
    monkeypatch.setattr(oral_assessment, "transcribe_audio", lambda *_: ("The expression compares words to daggers.", "English", 2.0, "whisper-large-v3-turbo"))
    decisions = iter([
        FollowUpDecision(decision="ask_follow_up", question="Why might the speaker choose that comparison?", rationale="Clarifies reasoning."),
        FollowUpDecision(decision="next_initial", rationale="The follow-up allowance is exhausted."),
        FollowUpDecision(decision="complete", rationale="No more prompts are needed."),
    ])
    monkeypatch.setattr(oral_assessment, "generate_follow_up", lambda _ctx: (next(decisions), "openai/gpt-oss-120b"))
    session = start_demo_session(client)

    def answer_current(session_data):
        question_id = session_data["current_question"]["id"]
        return client.post(f"/api/student/sessions/{session_data['id']}/responses", data={"session_question_id": str(question_id), "duration_seconds": "2"}, files={"audio": ("answer.wav", wav_fixture(), "audio/wav")}).json()

    first = answer_current(session)
    assert first["session"]["current_question"]["question_type"] == "follow_up"
    second = answer_current(first["session"])
    assert second["session"]["current_question"]["sequence"] == 3
    assert second["session"]["current_question"]["question_type"] == "initial"
    third = answer_current(second["session"])
    assert third["session"]["status"] == "submitted"
    assert third["session"]["current_question"] is None
    assert third["session"]["question_count"] == 3


def test_ai_question_generation_requires_owned_teacher_and_returns_suggestion(client, sample_assessment_payload, monkeypatch):
    monkeypatch.setattr("app.api.oral.generate_initial_question", lambda _context: ("How does a metaphor help readers understand an idea?", "openai/gpt-oss-120b"))
    body = {"class_id": 1, "topic": sample_assessment_payload["topic"], "learning_objectives": sample_assessment_payload["learning_objectives"], "language": "English", "student_instructions": sample_assessment_payload["student_instructions"], "reference_material": sample_assessment_payload["reference_material"], "existing_questions": [item["question_text"] for item in sample_assessment_payload["questions"]]}
    teacher_login(client)
    result = client.post("/api/teacher/question-suggestions", json=body)
    assert result.status_code == 200
    assert result.json()["question_text"].startswith("How does a metaphor")
    assert result.json()["model"] == "openai/gpt-oss-120b"
    client.delete("/api/demo/session")
    student_login(client)
    assert client.post("/api/teacher/question-suggestions", json=body).status_code == 403
