from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_reports_operational_application():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"name": "SaysAI", "version": "0.1.0", "status": "operational", "environment": "development"}
