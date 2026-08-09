import io
from PIL import Image

def test_security_headers(client):
    """Verify that security headers are applied to responses."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"
    assert response.headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains"
    assert response.headers.get("X-XSS-Protection") == "1; mode=block"

def test_invalid_file_rejection(client):
    """Verify that invalid files are rejected by the /api/analyze endpoint."""
    # Test with non-image file content
    response = client.post(
        "/api/analyze",
        files={"image": ("test.txt", io.BytesIO(b"Not an image"), "text/plain")},
        data={"declaredOrigin": "human", "medium": "oil"},
    )
    # The application validation should reject this (likely 400 Bad Request)
    assert response.status_code == 400
