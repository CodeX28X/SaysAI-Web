import sys
from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
from app.db.database import make_engine, get_db
from app.db.seed import seed_demo
from app.main import app


def migrate_test_database(engine):
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")

@pytest.fixture
def database(tmp_path):
    path = tmp_path / "saysai-test.sqlite"
    engine = make_engine(f"sqlite:///{path.as_posix()}")
    migrate_test_database(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as db:
        seed_demo(db)
    try:
        yield engine, factory, path
    finally:
        engine.dispose()

@pytest.fixture
def client(database, monkeypatch):
    _engine, factory, _path = database
    # The oral orchestrator owns short-lived sessions across provider calls;
    # point those sessions at the same isolated test database as API requests.
    from app.services import oral_assessment
    monkeypatch.setattr(oral_assessment, "SessionLocal", factory)
    def override_db():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

def teacher_login(client):
    response = client.post("/api/demo/session", json={"role": "teacher"})
    assert response.status_code == 200
    return response.json()

def student_login(client, user_id=None):
    payload = {"role": "student"}
    if user_id is not None:
        payload["user_id"] = user_id
    response = client.post("/api/demo/session", json=payload)
    assert response.status_code == 200
    return response.json()

@pytest.fixture
def sample_assessment_payload():
    return {
        "class_id": 1, "title": "Metaphor in Context", "topic": "Understanding figurative language",
        "description": "Explain a figurative expression and the context that supports your interpretation.",
        "student_instructions": "Answer each question in your own words and explain your reasoning.",
        "learning_objectives": ["Explain figurative language.", "Use context to justify an interpretation."],
        "reference_material": "A metaphor describes one thing as another to communicate an idea.",
        "language": "English", "time_limit_minutes": 12, "max_followups_per_question": 2,
        "questions": [{"question_text": "What does ‘Her words were daggers’ suggest?", "objective_reference": "Use context to justify an interpretation.", "source": "teacher"}],
        "rubric_criteria": [{"name": "Interpretation", "description": "Explains the figurative meaning accurately.", "max_points": 4, "scoring_descriptors": [
            {"points": 0, "description": "Does not explain the expression."},
            {"points": 2, "description": "Offers a partly correct interpretation."},
            {"points": 4, "description": "Explains the figurative meaning accurately."},
        ]}],
    }
