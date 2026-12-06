import pytest
from sqlalchemy import inspect, text, select
from sqlalchemy.exc import IntegrityError
from app.db.models import AIEvaluation, Assessment, AssessmentQuestion, AssessmentSession, ClassSection, Enrollment, RubricCriterion, RubricScore, StudentProfile, TeacherProfile, TeacherReview, User
from app.db.seed import seed_demo

EXPECTED_TABLES = {"users", "teacher_profiles", "student_profiles", "subjects", "class_sections", "enrollments", "assessments", "assessment_questions", "learning_materials", "assessment_sessions", "session_questions", "student_responses", "rubric_criteria", "ai_evaluations", "rubric_scores", "teacher_reviews"}

def test_initial_migration_succeeds_against_an_empty_database(tmp_path):
    from app.db.database import make_engine
    path = tmp_path / "empty.sqlite"
    engine = make_engine(f"sqlite:///{path.as_posix()}")
    try:
        from conftest import migrate_test_database
        migrate_test_database(engine)
        assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT count(*) FROM users")) == 0
    finally:
        engine.dispose()

def test_migration_creates_all_entities_and_enables_foreign_keys(database):
    engine, _factory, _path = database
    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1

def test_seed_is_idempotent_and_preserves_user_records(database):
    _engine, factory, _path = database
    with factory() as db:
        baseline_users = db.query(User).count()
        baseline_assessments = db.query(Assessment).count()
        custom = Assessment(class_id=1, title="Teacher's own draft", status="draft", learning_objectives=[], time_limit_minutes=10, max_followups_per_question=1)
        db.add(custom)
        db.commit()
        custom_id = custom.id
        seed_demo(db)
        assert db.query(User).count() == baseline_users
        assert db.query(Assessment).count() == baseline_assessments + 1
        assert db.get(Assessment, custom_id).title == "Teacher's own draft"
        assert db.query(Assessment).filter(Assessment.seed_key.is_not(None)).count() == 2

def test_duplicate_enrollment_and_invalid_foreign_key_are_rejected(database):
    _engine, factory, _path = database
    with factory() as db:
        original = db.query(Enrollment).first()
        db.add(Enrollment(class_id=original.class_id, student_id=original.student_id, status="active"))
        with pytest.raises(IntegrityError): db.flush()
        db.rollback()
        db.add(Enrollment(class_id=99999, student_id=1, status="active"))
        with pytest.raises(IntegrityError): db.flush()
        db.rollback()

def test_database_trigger_locks_published_configuration(database):
    _engine, factory, _path = database
    with factory() as db:
        item = db.query(Assessment).filter(Assessment.status == "published").one()
        db.add(AssessmentQuestion(assessment_id=item.id, sequence=3, question_text="An extra question", source="teacher"))
        with pytest.raises(IntegrityError): db.flush()
        db.rollback()
        item = db.get(Assessment, item.id)
        item.title = "Changed after publication"
        with pytest.raises(IntegrityError): db.flush()
        db.rollback()

def test_database_survives_engine_reopen(database):
    engine, _factory, path = database
    engine.dispose()
    from app.db.database import make_engine
    reopened = make_engine(f"sqlite:///{path.as_posix()}")
    try:
        with reopened.connect() as connection:
            assert connection.scalar(text("SELECT count(*) FROM users")) == 6
            assert connection.scalar(text("SELECT count(*) FROM assessments")) == 2
    finally:
        reopened.dispose()

def test_score_and_response_bounds_are_enforced_by_database(database):
    _engine, factory, _path = database
    with factory() as db:
        published = db.query(Assessment).filter(Assessment.status == "published").one()
        student = db.query(StudentProfile).first()
        criterion = db.query(RubricCriterion).filter(RubricCriterion.assessment_id == published.id).first()
        session = AssessmentSession(assessment_id=published.id, student_id=student.id, status="in_progress")
        db.add(session)
        db.flush()
        db.add(AIEvaluation(session_id=session.id, status="draft", draft_score=0, total_points=4, explanation=""))
        db.flush()
        evaluation = db.query(AIEvaluation).filter(AIEvaluation.session_id == session.id).one()
        db.add(RubricScore(evaluation_id=evaluation.id, criterion_id=criterion.id, ai_recommended_points=5, explanation="", transcript_evidence=""))
        with pytest.raises(IntegrityError): db.flush()
        db.rollback()
