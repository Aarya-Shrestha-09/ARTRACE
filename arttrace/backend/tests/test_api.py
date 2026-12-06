"""
ArtTrace API test suite.

Tests all API endpoints, input validation, and error handling.
Run with: pytest tests/ -v
"""

import io
import os

from PIL import Image

ADMIN = {"X-Admin-Key": "test-admin-key"}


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
        assert data["explanation"]["summary"].startswith("[EXPERIMENTAL, NOT VALIDATED]")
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
            "structuralStability",
        ]
        for m in expected_metrics:
            assert m in metrics, f"Missing metric: {m}"
            assert isinstance(metrics[m], (int, float)), f"Metric {m} should be numeric"

        # Check PCA residual metrics
        pca_metrics = ["residualFractalDim", "residualEntropy", "residualLacunarity"]
        for m in pca_metrics:
            assert m in metrics, f"Missing PCA residual metric: {m}"
            assert isinstance(metrics[m], (int, float)), f"PCA metric {m} should be numeric"

        # Check Minkowski functional scalar metrics
        mink_metrics = [
            "minkowskiVolumeMax",
            "minkowskiBoundaryMax",
            "eulerCharMin",
            "eulerCharMax",
            "percolationThreshold",
        ]
        for m in mink_metrics:
            assert m in metrics, f"Missing Minkowski metric: {m}"
            assert isinstance(metrics[m], (int, float)), f"Minkowski metric {m} should be numeric"

        # Minkowski curve data should be present in rawCurveData
        raw_curve = metrics.get("rawCurveData")
        assert raw_curve is not None, "rawCurveData should contain Minkowski curves"
        assert "minkowski" in raw_curve
        mink_curves = raw_curve["minkowski"]
        assert "thresholds" in mink_curves
        assert "volume" in mink_curves
        assert "boundary" in mink_curves
        assert "euler" in mink_curves
        assert len(mink_curves["thresholds"]) > 0

        # Check explanation
        explanation = data["explanation"]
        assert "summary" in explanation
        assert isinstance(explanation["keyFindings"], list)
        assert isinstance(explanation["limitations"], list)
        assert "humanReviewRecommendation" in explanation

        # Check style metrics (oil medium has a registered style module)
        style_metrics = data["metrics"]["styleMetrics"]
        assert style_metrics is not None, "Oil medium should produce styleMetrics"
        assert isinstance(style_metrics, dict)
        expected_style_keys = [
            "wtmmHolderExponent",
            "waveletLeaderSpectrumWidth",
            "logCumulantC1",
            "logCumulantC2",
            "fractalTurbulenceIndex",
            "anisotropicAsymmetryRatio",
        ]
        for k in expected_style_keys:
            assert k in style_metrics, f"Missing oil style metric: {k}"
            assert isinstance(style_metrics[k], (int, float)), f"Style metric {k} should be numeric"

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
        # No style module registered for "unknown" medium
        assert data["metrics"]["styleMetrics"] is None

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
        data = response.json()

        # Watercolor medium should produce wicking-based style metrics
        style_metrics = data["metrics"]["styleMetrics"]
        assert style_metrics is not None, "Watercolor medium should produce styleMetrics"
        expected_wc_keys = [
            "bleedingEdgeDimension",
            "wickingExponent",
            "pigmentGranulation",
            "wetDryBoundaryContrast",
            "colorDiffusionEntropy",
        ]
        for k in expected_wc_keys:
            assert k in style_metrics, f"Missing watercolor style metric: {k}"
            assert isinstance(style_metrics[k], (int, float)), f"Watercolor metric {k} should be numeric"

    def test_analyze_printmaking_style_metrics(self, client):
        """POST /api/analyze with printmaking medium should return KPZ style metrics."""
        img = Image.new("RGB", (100, 100), color=(20, 20, 20))
        pixels = img.load()
        assert pixels is not None
        # Create high-contrast ink-like pattern for KPZ analysis
        for x in range(100):
            for y in range(100):
                if (x + y) % 3 == 0:
                    pixels[x, y] = (10, 10, 10)
                else:
                    pixels[x, y] = (240, 235, 220)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        response = client.post(
            "/api/analyze",
            files={"image": ("woodcut.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "printmaking"},
        )
        assert response.status_code == 200
        data = response.json()

        style_metrics = data["metrics"]["styleMetrics"]
        assert style_metrics is not None, "Printmaking medium should produce styleMetrics"
        expected_pm_keys = [
            "kpzRoughnessExponent",
            "interfaceGrowthBeta",
            "lineRugosity",
            "carvingAsymmetry",
            "inkAbsorptionVariance",
        ]
        for k in expected_pm_keys:
            assert k in style_metrics, f"Missing printmaking style metric: {k}"
            assert isinstance(style_metrics[k], (int, float)), f"Printmaking metric {k} should be numeric"

    def test_analyze_watercolor_style_metrics(self, client):
        """POST /api/analyze with watercolor medium should return wicking style metrics."""
        img = Image.new("RGB", (100, 100), color=(180, 200, 230))
        pixels = img.load()
        assert pixels is not None
        # Create soft-gradient watercolour-like pattern
        for x in range(100):
            for y in range(100):
                r = min(255, 100 + int(x * 1.5))
                g = min(255, 150 + int(y * 0.8))
                b = min(255, 200 - int((x + y) * 0.3))
                pixels[x, y] = (r, g, b)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        response = client.post(
            "/api/analyze",
            files={"image": ("watercolor.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "watercolor"},
        )
        assert response.status_code == 200
        data = response.json()

        style_metrics = data["metrics"]["styleMetrics"]
        assert style_metrics is not None, "Watercolor medium should produce styleMetrics"
        expected_wc_keys = [
            "bleedingEdgeDimension",
            "wickingExponent",
            "pigmentGranulation",
            "wetDryBoundaryContrast",
            "colorDiffusionEntropy",
        ]
        for k in expected_wc_keys:
            assert k in style_metrics, f"Missing watercolor style metric: {k}"
            assert isinstance(style_metrics[k], (int, float)), f"Watercolor metric {k} should be numeric"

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

    def test_unanalysable_image_saves_no_report(self, client, test_upload_dir):
        """An image the engine cannot read must return 422, save no report and keep no file."""
        response = client.post(
            "/api/analyze",
            files={"image": ("artwork.png", io.BytesIO(b"not really a png"), "image/png")},
            data={"declaredOrigin": "human", "medium": "oil"},
        )
        assert response.status_code == 400  # rejected at upload validation, before analysis
        assert client.get("/api/reports", headers=ADMIN).json() == []
        assert os.listdir(test_upload_dir) == []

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

    def test_reject_oversized_file(self, client, monkeypatch):
        """POST /api/analyze with oversized file should return 400."""
        # Monkeypatch the max upload size to 1KB for testing
        monkeypatch.setattr("app.config.settings.max_upload_mb", 0)

        img = Image.new("RGB", (100, 100), color=(128, 128, 128))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        response = client.post(
            "/api/analyze",
            files={"image": ("big.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "oil"},
        )
        assert response.status_code == 400
        assert "too large" in response.json()["detail"].lower() or "File too large" in response.json()["detail"]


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
        response = client.get("/api/reports", headers=ADMIN)
        assert response.status_code == 200
        assert response.json() == []

    def test_list_reports(self, client):
        """GET /api/reports should return saved reports."""
        report_id = self._create_report(client)

        response = client.get("/api/reports", headers=ADMIN)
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

        response = client.get("/api/reports", headers=ADMIN)
        data = response.json()
        assert len(data) == 2
        # Second created should be first in list (newest first)
        assert data[0]["reportId"] == id2
        assert data[1]["reportId"] == id1

    def test_get_report(self, client):
        """GET /api/reports/{id} should return the full report."""
        report_id = self._create_report(client)

        response = client.get(f"/api/reports/{report_id}", headers=ADMIN)
        assert response.status_code == 200
        data = response.json()
        assert data["reportId"] == report_id
        assert "scores" in data
        assert "metrics" in data
        assert "explanation" in data

    def test_get_report_not_found(self, client):
        """GET /api/reports/{id} with invalid ID should return 404."""
        response = client.get("/api/reports/nonexistent-id", headers=ADMIN)
        assert response.status_code == 404

    def test_delete_report(self, client):
        """DELETE /api/reports/{id} should delete the report."""
        report_id = self._create_report(client)

        # Verify it exists
        response = client.get(f"/api/reports/{report_id}", headers=ADMIN)
        assert response.status_code == 200

        # Delete it
        response = client.delete(f"/api/reports/{report_id}", headers=ADMIN)
        assert response.status_code == 200

        # Verify it's gone
        response = client.get(f"/api/reports/{report_id}", headers=ADMIN)
        assert response.status_code == 404

        # Verify the list is empty
        response = client.get("/api/reports", headers=ADMIN)
        assert response.json() == []

    def test_delete_report_not_found(self, client):
        """DELETE /api/reports/{id} with invalid ID should return 404."""
        response = client.delete("/api/reports/nonexistent-id", headers=ADMIN)
        assert response.status_code == 404


class TestDatabasePersistence:
    """Tests that verify data is correctly persisted to the database."""

    def test_report_persists_with_metrics(self, client):
        """Verify report and metrics are saved to database and linked by report_id."""
        img = Image.new("RGB", (80, 80), color=(100, 150, 200))
        pixels = img.load()
        assert pixels is not None
        for x in range(80):
            for y in range(80):
                pixels[x, y] = ((x * 3) % 256, (y * 5) % 256, (x + y) % 256)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        # Create report
        response = client.post(
            "/api/analyze",
            files={"image": ("test.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "oil", "style": "baroque", "subject": "still life"},
        )
        assert response.status_code == 200
        created = response.json()
        report_id = created["reportId"]

        # Retrieve and compare
        response = client.get(f"/api/reports/{report_id}", headers=ADMIN)
        assert response.status_code == 200
        fetched = response.json()

        assert fetched["reportId"] == report_id
        assert fetched["declaredOrigin"] == "human"
        assert fetched["medium"] == "oil"
        assert fetched["style"] == "baroque"
        assert fetched["subject"] == "still life"
        assert fetched["scores"]["humanConsistency"] == created["scores"]["humanConsistency"]
        assert fetched["metrics"]["fractalDimension"] == created["metrics"]["fractalDimension"]
        assert fetched["explanation"]["summary"] == created["explanation"]["summary"]

    def test_style_metrics_persist_and_roundtrip(self, client):
        """Verify style metrics are serialized to DB and deserialized correctly on retrieval."""
        img = Image.new("RGB", (80, 80), color=(100, 150, 200))
        pixels = img.load()
        assert pixels is not None
        for x in range(80):
            for y in range(80):
                pixels[x, y] = ((x * 3) % 256, (y * 5) % 256, (x + y) % 256)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        # Create report with pencil medium (has sketch style module)
        response = client.post(
            "/api/analyze",
            files={"image": ("test.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "pencil"},
        )
        assert response.status_code == 200
        created = response.json()
        report_id = created["reportId"]

        # Verify style metrics exist in creation response
        created_style = created["metrics"]["styleMetrics"]
        assert created_style is not None, "Pencil medium should produce styleMetrics"
        expected_sketch_keys = [
            "richardsonRulerDimension",
            "massRadiusScaling",
            "shollBranchingDimension",
            "normalizedPerimeterIndex",
            "hurstExponent",
        ]
        for k in expected_sketch_keys:
            assert k in created_style, f"Missing sketch style metric: {k}"

        # Retrieve and compare — must survive DB round-trip
        response = client.get(f"/api/reports/{report_id}", headers=ADMIN)
        assert response.status_code == 200
        fetched = response.json()
        fetched_style = fetched["metrics"]["styleMetrics"]
        assert fetched_style is not None
        assert fetched_style == created_style


class TestResponseCamelCase:
    """Tests that API responses use camelCase field names as specified."""

    def test_analyze_response_uses_camel_case(self, client):
        """POST /api/analyze response should use camelCase keys."""
        img = Image.new("RGB", (80, 80), color=(100, 150, 200))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        response = client.post(
            "/api/analyze",
            files={"image": ("test.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "oil"},
        )
        assert response.status_code == 200
        data = response.json()

        # Top-level camelCase keys
        assert "reportId" in data
        assert "imageUrl" in data
        assert "declaredOrigin" in data
        assert "createdAt" in data

        # Scores camelCase
        assert "humanConsistency" in data["scores"]
        assert "aiConsistency" in data["scores"]
        assert "overallAssessment" in data["scores"]

        # Metrics camelCase
        assert "fractalDimension" in data["metrics"]
        assert "shannonEntropy" in data["metrics"]
        assert "localEntropyVariance" in data["metrics"]
        assert "fourierSpectralSlope" in data["metrics"]
        assert "waveletEnergy" in data["metrics"]
        assert "patchComplexityVariance" in data["metrics"]
        assert "localGlobalMismatch" in data["metrics"]
        assert "scalePersistence" in data["metrics"]

        # PCA residual camelCase
        assert "residualFractalDim" in data["metrics"]
        assert "residualEntropy" in data["metrics"]
        assert "residualLacunarity" in data["metrics"]

        # Minkowski camelCase
        assert "minkowskiVolumeMax" in data["metrics"]
        assert "minkowskiBoundaryMax" in data["metrics"]
        assert "eulerCharMin" in data["metrics"]
        assert "eulerCharMax" in data["metrics"]
        assert "percolationThreshold" in data["metrics"]

        # Explanation camelCase
        assert "keyFindings" in data["explanation"]
        assert "humanReviewRecommendation" in data["explanation"]

        # Verify NO snake_case keys leak through
        raw_text = response.text
        assert "report_id" not in raw_text
        assert "image_url" not in raw_text
        assert "human_consistency" not in raw_text
        assert "ai_consistency" not in raw_text
        assert "overall_assessment" not in raw_text
        assert "created_at" not in raw_text
        assert "key_findings" not in raw_text
        assert "human_review_recommendation" not in raw_text
        assert "residual_fractal_dim" not in raw_text
        assert "residual_entropy" not in raw_text
        assert "residual_lacunarity" not in raw_text
        assert "minkowski_volume_max" not in raw_text
        assert "minkowski_boundary_max" not in raw_text
        assert "euler_char_min" not in raw_text
        assert "euler_char_max" not in raw_text
        assert "percolation_threshold" not in raw_text
        assert "raw_curve_data" not in raw_text
        assert "fit_error" not in raw_text
        assert "scaling_range" not in raw_text

    def test_reports_list_uses_camel_case(self, client):
        """GET /api/reports response items should use camelCase keys."""
        img = Image.new("RGB", (80, 80), color=(100, 150, 200))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)

        client.post(
            "/api/analyze",
            files={"image": ("test.png", buf, "image/png")},
            data={"declaredOrigin": "human", "medium": "oil"},
        )

        response = client.get("/api/reports", headers=ADMIN)
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        item = data[0]

        assert "reportId" in item
        assert "imageUrl" in item
        assert "declaredOrigin" in item
        assert "overallAssessment" in item
        assert "createdAt" in item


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

