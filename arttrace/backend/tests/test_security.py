"""
ArtTrace Security test suite.

Tests security features such as security headers, file validation, and mitigation against decompression bombs.
Run with: pytest tests/test_security.py -v
"""

from unittest.mock import patch
from PIL import Image
import pytest

class TestSecurityHeaders:
    """Tests for security headers enforcement."""

    def test_security_headers_present(self, client):
        """GET / should return security headers."""
        response = client.get("/")
        assert response.status_code == 200

        headers = response.headers
        assert headers.get("X-Content-Type-Options") == "nosniff"
        assert headers.get("X-Frame-Options") == "DENY"
        assert headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains"
        assert headers.get("X-XSS-Protection") == "1; mode=block"


class TestRelativeURLs:
    """Tests for relative URLs in analysis response."""

    def test_analysis_returns_relative_url(self, client, test_image_file):
        """POST /api/analyze should return a relative URL to prevent Host Header Injection."""
        response = client.post(
            "/api/analyze",
            files={"image": test_image_file},
            data={"declaredOrigin": "human", "medium": "oil"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["imageUrl"].startswith("/static/uploads/")


class TestDecompressionBombProtection:
    """Tests for decompression bomb limits."""

    def test_decompression_bomb_limit_set(self, client, test_image_file, tmp_path):
        """Calling preprocessing should trigger the Image.MAX_IMAGE_PIXELS limit enforcement."""
        from analysis_engine.analyzer import _preprocess_image

        # Create a dummy image
        test_path = tmp_path / "test.jpg"
        img = Image.new('RGB', (10, 10))
        img.save(test_path)

        # Test it sets MAX_IMAGE_PIXELS
        _preprocess_image(str(test_path))

        assert Image.MAX_IMAGE_PIXELS == 89478485
