import pytest
from fastapi.testclient import TestClient
from app.main import app
import os

client = TestClient(app)

def test_security_headers():
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    assert response.headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains"
    assert response.headers.get("X-XSS-Protection") == "1; mode=block"

def test_invalid_file_rejection():
    # Create a dummy python file
    with open("dummy.py", "w") as f:
        f.write("print('hello')")

    with open("dummy.py", "rb") as f:
        response = client.post(
            "/api/analyze",
            data={"declaredOrigin": "human", "medium": "oil"},
            files={"image": ("dummy.py", f, "text/plain")}
        )

    os.remove("dummy.py")
    assert response.status_code == 400
