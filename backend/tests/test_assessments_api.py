from app.db.models import Assessment, AssessmentSession, ClassSection, Subject, TeacherProfile, User
from app.db.seed import seed_demo
from conftest import student_login, teacher_login

def test_demo_auth_is_server_validated_and_role_scoped(client):
    assert client.get("/api/teacher/dashboard").status_code == 401
    teacher_login(client)
    assert client.get("/api/student/dashboard").status_code == 403
    client.delete("/api/demo/session")
    student = student_login(client)
    assert student["role"] == "student"
    assert client.get("/api/teacher/dashboard").status_code == 403
    assert client.post("/api/demo/session", json={"role": "teacher", "user_id": student["user_id"]}).status_code == 404
    assert client.post("/api/teacher/assessments", json={"class_id": 1, "title": "No permission"}).status_code == 403

def test_teacher_dashboard_and_class_roster_are_database_backed(client):
    teacher_login(client)
    summary = client.get("/api/teacher/dashboard")
    assert summary.status_code == 200
    assert summary.json()["class_count"] == 2
    assert summary.json()["student_count"] == 5
    assert summary.json()["published_assessments"] == 1
    sections = client.get("/api/teacher/classes").json()
    assert [row["student_count"] for row in sections] == [3, 2]
    detail = client.get(f"/api/teacher/classes/{sections[0]['id']}")
    assert detail.status_code == 200
    assert len(detail.json()["students"]) == 3

def test_teacher_creates_edits_and_publishes_assessment(client, sample_assessment_payload):
    teacher_login(client)
    created = client.post("/api/teacher/assessments", json={"class_id": 1, "title": "My draft"})
    assert created.status_code == 201
    assessment_id = created.json()["id"]
    assert client.post(f"/api/teacher/assessments/{assessment_id}/publish").status_code == 422
    updated = client.put(f"/api/teacher/assessments/{assessment_id}", json={**sample_assessment_payload, "title": "Teacher-authored metaphor"})
    assert updated.status_code == 200
    assert updated.json()["reference_material"].startswith("A metaphor")
    assert updated.json()["total_points"] == 4
    assert len(updated.json()["questions"]) == 1
    published = client.post(f"/api/teacher/assessments/{assessment_id}/publish")
    assert published.status_code == 200 and published.json()["status"] == "published"
    assert client.put(f"/api/teacher/assessments/{assessment_id}", json=sample_assessment_payload).status_code == 409

def test_teacher_cannot_access_another_teachers_class(client, sample_assessment_payload, database):
    _engine, factory, _path = database
    with factory() as db:
        other_user = User(email="another.teacher@saysai.demo", display_name="Tomas Lim", role="teacher", is_demo=True)
        db.add(other_user)
        db.flush()
        other_profile = TeacherProfile(user_id=other_user.id, employee_code="DEMO-T-02")
        db.add(other_profile)
        db.flush()
        subject = db.query(Subject).filter(Subject.code == "ENG").one()
        section = ClassSection(teacher_id=other_profile.id, subject_id=subject.id, name="English 9 · Acacia", code="OTHER-ENG9", grade_level=9)
        db.add(section)
        db.commit()
        other_class_id = section.id
    teacher_login(client)
    assert client.get(f"/api/teacher/classes/{other_class_id}").status_code == 404
    assert client.post("/api/teacher/assessments", json={**sample_assessment_payload, "class_id": other_class_id}).status_code == 404
    assert client.get("/api/teacher/classes/99999").status_code == 404

def test_student_sees_only_published_assigned_assessments_and_starts_once(client):
    student_login(client)
    dashboard = client.get("/api/student/dashboard")
    assert dashboard.status_code == 200
    items = dashboard.json()["assessments"]
    assert len(items) == 1
    assert "reference_material" not in items[0]
    assessment_id = items[0]["id"]
    first = client.post(f"/api/student/assessments/{assessment_id}/sessions")
    assert first.status_code == 201
    data = first.json()
    assert data["status"] == "in_progress"
    assert data["current_question"]["sequence"] == 1
    assert data["current_question"]["question_text"].startswith("What is figurative language?")
    second = client.post(f"/api/student/assessments/{assessment_id}/sessions")
    assert second.status_code == 200 and second.json()["id"] == data["id"]
    refreshed = client.get(f"/api/student/sessions/{data['id']}")
    assert refreshed.status_code == 200
    assert refreshed.json()["current_question"]["id"] == data["current_question"]["id"]
    assert refreshed.json()["current_response"] is None
    assert refreshed.json()["total_initial_questions"] == 2
    assert client.get("/api/student/assessments/2").status_code == 404

def test_student_cannot_access_another_students_session(client):
    student = student_login(client)
    dashboard = client.get("/api/student/dashboard").json()
    session = client.post(f"/api/student/assessments/{dashboard['assessments'][0]['id']}/sessions").json()
    identities = client.get("/api/demo/identities").json()
    another = next(row for row in identities if row["role"] == "student" and row["user_id"] != student["user_id"] and row["grade_level"] == 9)
    student_login(client, another["user_id"])
    assert client.get(f"/api/student/sessions/{session['id']}").status_code == 404

def test_seed_does_not_create_fake_session_results(database):
    _engine, factory, _path = database
    with factory() as db:
        assert db.query(AssessmentSession).count() == 0
        seed_demo(db)
        assert db.query(AssessmentSession).count() == 0
        assert db.query(Assessment).filter(Assessment.seed_key.is_not(None)).count() == 2
