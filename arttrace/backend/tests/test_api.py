"""
ArtTrace API test suite.

Tests all API endpoints, input validation, and error handling.
Run with: pytest tests/ -v
"""

import io

from PIL import Image


class TestHealthCheck:
    """Tests for the health check endpoint."""

    def test_health_check(self, client):
        """GET / should return status ok."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "ArtTrace API"


class TestAnalyzeEndpoint:
    """Tests for POST /api/analyze."""

    def test_analyze_valid_image(self, client, test_image_file):
        """POST /api/analyze with a valid PNG should return a full report."""
        response = client.post(
            "/api/analyze",
            files={"image": test_image_file},
            data={
                "declaredOrigin": "human",
                "medium": "oil",
                "style": "impressionism",
                "subject": "landscape",
            },
        )
        assert response.status_code == 200
        data = response.json()

        # Check top-level fields
        assert "reportId" in data
        assert "imageUrl" in data
        assert data["declaredOrigin"] == "human"
        assert data["medium"] == "oil"
        assert data["style"] == "impressionism"
        assert data["subject"] == "landscape"
        assert "createdAt" in data

        # Check scores
        scores = data["scores"]
        assert "humanConsistency" in scores
        assert "aiConsistency" in scores
        assert "uncertainty" in scores
        assert "confidence" in scores
        assert scores["overallAssessment"] in [
            "structurally_consistent_with_human",
            "structurally_consistent_with_ai",
            "mixed_or_uncertain",
        ]
        assert 0 <= scores["humanConsistency"] <= 100
        assert 0 <= scores["aiConsistency"] <= 100

        # Check metrics
        metrics = data["metrics"]
        expected_metrics = [
            "fractalDimension",
            "shannonEntropy",
            "lacunarity",
            "edgeDensity",
            "localEntropyVariance",
            "fourierSpectralSlope",
            "waveletEnergy",
            "patchComplexityVariance",
            "localGlobalMismatch",
            "scalePersistence",
        ]
        for m in expected_metrics:
            assert m in metrics, f"Missing metric: {m}"
            assert isinstance(metrics[m], (int, float)), f"Metric {m} should be numeric"

        # Check explanation
        explanation = data["explanation"]
        assert "summary" in explanation
        assert isinstance(explanation["keyFindings"], list)
        assert isinstance(explanation["limitations"], list)
        assert "humanReviewRecommendation" in explanation

    def test_analyze_minimal_fields(self, client, test_image_file):
        """POST /api/analyze with only required fields should succeed."""
        response = client.post(
            "/api/analyze",
            files={"image": test_image_file},
            data={
                "declaredOrigin": "unknown",
                "medium": "unknown",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["declaredOrigin"] == "unknown"
        assert data["medium"] == "unknown"
        assert data["style"] is None
        assert data["subject"] is None

    def test_analyze_jpeg_image(self, client):
        """POST /api/analyze with a JPEG image should succeed."""
        img = Image.new("RGB", (100, 100), color=(200, 100, 50))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        buf.seek(0)

        response = client.post(
            "/api/analyze",
            files={"image": ("artwork.jpg", buf, "image/jpeg")},
            data={"declaredOrigin": "ai_generated", "medium": "digital_art"},
        )
        assert response.status_code == 200

    def test_analyze_webp_image(self, client):
        """POST /api/analyze with a WebP image should succeed."""
        img = Image.new("RGB", (100, 100), color=(50, 200, 100))
        buf = io.BytesIO()
        img.save(buf, format="WEBP")
        buf.seek(0)

        response = client.post(
            "/api/analyze",
            files={"image": ("artwork.webp", buf, "image/webp")},
            data={"declaredOrigin": "ai_assisted", "medium": "mixed_media"},
        )
        assert response.status_code == 200

    def test_analyze_rgba_image(self, client):
        """POST /api/analyze with an RGBA image should handle alpha correctly."""
        img = Image.new("RGBA", (100, 100), color=(200, 100, 50, 128))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        response = client.post(
            "/api/analyze",
            files={"image": ("artwork.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "watercolor"},
        )
        assert response.status_code == 200

    def test_reject_invalid_extension(self, client):
        """POST /api/analyze with a .gif should return 400."""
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

    def test_reject_invalid_mime_type(self, client):
        """POST /api/analyze with wrong MIME type should return 400."""
        buf = io.BytesIO(b"not an image at all")

        response = client.post(
            "/api/analyze",
            files={"image": ("artwork.png", buf, "text/plain")},
            data={"declaredOrigin": "human", "medium": "oil"},
        )
        assert response.status_code == 400

    def test_reject_empty_file(self, client):
        """POST /api/analyze with an empty file should return 400."""
        response = client.post(
            "/api/analyze",
            files={"image": ("artwork.png", io.BytesIO(b""), "image/png")},
            data={"declaredOrigin": "human", "medium": "oil"},
        )
        assert response.status_code == 400
        assert "empty" in response.json()["detail"].lower()

    def test_reject_invalid_declared_origin(self, client, test_image_file):
        """POST /api/analyze with invalid declaredOrigin should return 422."""
        response = client.post(
            "/api/analyze",
            files={"image": test_image_file},
            data={"declaredOrigin": "alien", "medium": "oil"},
        )
        assert response.status_code == 422

    def test_reject_invalid_medium(self, client, test_image_file):
        """POST /api/analyze with invalid medium should return 422."""
        response = client.post(
            "/api/analyze",
            files={"image": test_image_file},
            data={"declaredOrigin": "human", "medium": "marble"},
        )
        assert response.status_code == 422


class TestReportsEndpoints:
    """Tests for the reports listing, detail, and deletion endpoints."""

    def _create_report(self, client):
        """Helper to create a report and return its ID."""
        img = Image.new("RGB", (80, 80), color=(100, 150, 200))
        pixels = img.load()
        assert pixels is not None
        for x in range(80):
            for y in range(80):
                pixels[x, y] = ((x * 3) % 256, (y * 5) % 256, (x + y) % 256)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        response = client.post(
            "/api/analyze",
            files={"image": ("test.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "pencil"},
        )
        assert response.status_code == 200
        return response.json()["reportId"]

    def test_list_reports_empty(self, client):
        """GET /api/reports with no reports should return an empty list."""
        response = client.get("/api/reports")
        assert response.status_code == 200
        assert response.json() == []

    def test_list_reports(self, client):
        """GET /api/reports should return saved reports."""
        report_id = self._create_report(client)

        response = client.get("/api/reports")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["reportId"] == report_id
        assert "imageUrl" in data[0]
        assert "medium" in data[0]
        assert "declaredOrigin" in data[0]
        assert "overallAssessment" in data[0]
        assert "confidence" in data[0]
        assert "createdAt" in data[0]

    def test_list_reports_reverse_chronological(self, client):
        """GET /api/reports should return reports newest-first."""
        id1 = self._create_report(client)
        id2 = self._create_report(client)

        response = client.get("/api/reports")
        data = response.json()
        assert len(data) == 2
        # Second created should be first in list (newest first)
        assert data[0]["reportId"] == id2
        assert data[1]["reportId"] == id1

    def test_get_report(self, client):
        """GET /api/reports/{id} should return the full report."""
        report_id = self._create_report(client)

        response = client.get(f"/api/reports/{report_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["reportId"] == report_id
        assert "scores" in data
        assert "metrics" in data
        assert "explanation" in data

    def test_get_report_not_found(self, client):
        """GET /api/reports/{id} with invalid ID should return 404."""
        response = client.get("/api/reports/nonexistent-id")
        assert response.status_code == 404

    def test_delete_report(self, client):
        """DELETE /api/reports/{id} should delete the report."""
        report_id = self._create_report(client)

        # Verify it exists
        response = client.get(f"/api/reports/{report_id}")
        assert response.status_code == 200

        # Delete it
        response = client.delete(f"/api/reports/{report_id}")
        assert response.status_code == 200

        # Verify it's gone
        response = client.get(f"/api/reports/{report_id}")
        assert response.status_code == 404

        # Verify the list is empty
        response = client.get("/api/reports")
        assert response.json() == []

    def test_delete_report_not_found(self, client):
        """DELETE /api/reports/{id} with invalid ID should return 404."""
        response = client.delete("/api/reports/nonexistent-id")
        assert response.status_code == 404


class TestImageUrl:
    """Tests that imageUrl in responses is usable."""

    def test_image_url_format(self, client):
        """imageUrl should be a valid URL path."""
        img = Image.new("RGB", (50, 50), color=(100, 100, 100))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        response = client.post(
            "/api/analyze",
            files={"image": ("test.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "ink"},
        )
        data = response.json()
        image_url = data["imageUrl"]

        # Should contain the static uploads path
        assert "/static/uploads/" in image_url
        # Should end with a valid extension
        assert image_url.endswith(".png")
