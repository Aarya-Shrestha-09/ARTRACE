import io
import pytest
from PIL import Image

def test_security_headers(client):
    """Verify that all responses include necessary security headers."""
    response = client.get("/")
    assert response.status_code == 200

    headers = response.headers
    assert "X-Content-Type-Options" in headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert "X-Frame-Options" in headers
    assert headers["X-Frame-Options"] == "DENY"
    assert "Strict-Transport-Security" in headers
    assert headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
    assert "X-XSS-Protection" in headers
    assert headers["X-XSS-Protection"] == "1; mode=block"

def test_reject_invalid_file(client):
    """Verify that uploading an invalid file is rejected."""
    # Create a non-image file
    invalid_file = io.BytesIO(b"This is not an image.")

    response = client.post(
        "/api/analyze",
        files={"image": ("test.txt", invalid_file, "text/plain")},
        data={"declaredOrigin": "human", "medium": "oil"},
    )

    # Assert it returns a 400 Bad Request
    assert response.status_code == 400
    assert "Invalid file type" in response.json()["detail"]

def test_reject_executable_file(client):
    """Verify that an executable file is rejected."""
    # Create a mock executable file
    invalid_file = io.BytesIO(b"#!/bin/bash\necho 'hello'")

    response = client.post(
        "/api/analyze",
        files={"image": ("script.sh", invalid_file, "application/x-sh")},
        data={"declaredOrigin": "human", "medium": "oil"},
    )

    assert response.status_code == 400
    assert "Invalid file type" in response.json()["detail"]
