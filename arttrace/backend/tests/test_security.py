import io
from PIL import Image

def test_security_headers(client):
    """Test that security headers are present in responses."""
    response = client.get("/")
    assert response.status_code == 200
    headers = response.headers
    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("X-Frame-Options") == "DENY"
    assert "max-age=" in headers.get("Strict-Transport-Security", "")

def test_reject_invalid_files(client):
    """Test that invalid files are rejected for analysis."""
    # Test invalid extension
    img = Image.new("RGB", (10, 10), color=(255, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="GIF")
    buf.seek(0)

    response = client.post(
        "/api/analyze",
        files={"image": ("artwork.gif", buf, "image/gif")},
        data={"declaredOrigin": "human", "medium": "oil"},
    )
    assert response.status_code == 400
    assert "Invalid file type" in response.json()["detail"]
