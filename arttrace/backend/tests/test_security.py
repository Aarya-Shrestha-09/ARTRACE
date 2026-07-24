import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

def test_security_headers():
    response = client.get("/")
    assert response.status_code == 200

    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    assert "default-src 'self'" in response.headers.get("Content-Security-Policy", "")

def test_reject_invalid_file_types():
    response = client.post(
        "/api/analyze",
        files={"image": ("test.txt", b"this is a text file", "text/plain")},
        data={"declaredOrigin": "human", "medium": "oil"}
    )
    # The application currently rejects invalid mime types with 400 or 422
    assert response.status_code in (400, 422)
