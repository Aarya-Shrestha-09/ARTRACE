# ArtTrace Backend

ArtTrace is an explainable visual art provenance platform. The backend provides an API for analyzing uploaded 2D artwork images and generating structural complexity reports. These reports estimate whether the image is more structurally consistent with human-created art, AI-generated art, or an uncertain origin.

> [!IMPORTANT]
> **Placeholder Scoring Model**
> The current scoring logic is a heuristic placeholder designed for development and demonstration. It uses hand-tuned thresholds and weights on structural metrics and is **not scientifically validated**. It must be replaced by a trained classification model (e.g., Logistic Regression, Random Forest, or Neural Network) trained on a curated ground-truth dataset before real-world deployment.

## Tech Stack

- **Python 3.11+**
- **FastAPI** — API framework
- **SQLAlchemy** — ORM for SQLite database
- **Pydantic v2** — Data validation and schema generation
- **OpenCV / SciPy / scikit-image / PyWavelets** — Image analysis and metrics computation
- **Pytest** — Test suite

---

## Setup & Installation

1. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure the environment:**
   Copy the example environment file:
   ```bash
   cp .env.example .env
   ```
   *Note: Defaults are pre-configured for local development.*

---

## Running the Application

Start the FastAPI development server:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- **API Base URL:** `http://localhost:8000`
- **Interactive OpenAPI Docs:** `http://localhost:8000/docs` (set `ENABLE_DOCS=true` in `.env` first; off by default)

### File Storage & Database
- **Uploads:** Saved in `backend/uploads/` (signed-in users: `vault/`). They are never served publicly: the owner fetches them from `GET /api/reports/{id}/image` (with `X-Owner-Token`) or `GET /api/vault/{id}/image` (signed in). `imageUrl` in every report is that relative path.
- **Database:** By default, a SQLite database is created at `backend/arttrace.db`.
  - Use the **SQLite Viewer** VS Code extension to easily inspect the `reports` and `metrics` tables.

---

## Development Workflow (VS Code)

This project is optimized for VS Code with the following extensions:
- **Python / Pylance**: For strict type checking.
- **Ruff / Black**: `pyproject.toml` is included for linting and formatting.
- **REST Client**: Use the `api_tests.http` file to quickly test endpoints.
- **Todo Tree**: Search for `TODO(ML_TEAM)` to find where the machine learning integration needs to happen.

### Linting and Formatting
```bash
# Format code
black .
# Lint code
ruff check .
```

### Testing
Run the test suite using pytest:
```bash
pytest tests/ -v
```

---

## Access, Privacy and Deletes

- **Owner token:** `POST /api/analyze` returns an `ownerToken` once. Only its hash is stored. Send it as `X-Owner-Token` to view (`GET /api/reports/{id}`), delete or restore that report. Keep it on the user's device; it cannot be recovered.
- **Admin key:** listing every report (`GET /api/reports`) needs `X-Admin-Key` matching `ADMIN_API_KEY`. Leave it empty to turn listing off. Reports created before owner tokens existed can only be reached with the admin key.
- **Accounts:** `POST /api/auth/register` and `POST /api/auth/login` take `{"email", "password"}` (10 to 128 characters) and return a session `token`; send it as `Authorization: Bearer <token>`. Passwords are stored as salted scrypt hashes; sessions last `SESSION_DAYS` (default 30) and only their hash is stored. `POST /api/auth/logout` ends one. There is no password reset yet.
- **Private vault:** uploading while signed in (`Authorization: Bearer <token>` on `POST /api/analyze`) saves the piece straight to that account, with no owner token. For a piece analysed while signed out, `POST /api/vault/{id}` with both the session token and the report's `X-Owner-Token` saves the piece to that account. The image moves from `uploads/` to `VAULT_DIR` and is only served by `GET /api/vault/{id}/image` to its owner. `GET /api/vault` lists saved pieces. Once saved, the owner token stops working and the admin key cannot open or list the piece; anyone else gets the same 404 as a missing ID. Delete and restore with the session token on the `/api/reports/{id}` routes.
- **Privacy:** uploads are checked to be real JPEG, PNG, WebP or HEIC images, then re-encoded (PNG, or JPEG quality 95 for JPEG/HEIC sources), which strips EXIF/GPS, comments and other metadata.
- **Unsuitable images:** blank or single-colour images, pure random noise, and images under 64 pixels on a side get a 422 with a plain reason and no grade, instead of a meaningless mid grade. A damaged or cut-off file gets a 400.
- **Deletes are recoverable:** `DELETE` moves the report and image to the trash (`TRASH_DIR`); `POST /api/reports/{id}/restore` brings it back. Trashed reports are purged after `DELETE_RETENTION_DAYS` (default 30).
- **CORS:** `CORS_ORIGINS` defaults to local dev servers only (`http://localhost:3000,http://localhost:5173`). Set your frontend's origin in production. Credentials are never needed (sign-in uses a bearer token).
- **Abuse limits:** `RATE_LIMIT_PER_MINUTE` uploads per IP; `REGISTER_PER_MINUTE` sign-ups per IP; failed sign-ins only (`LOGIN_FAILURES_PER_EMAIL`, `LOGIN_FAILURES_PER_IP`), so successful sign-ins from a shared network are never blocked; `MAX_CONCURRENT_ANALYSES` at once, and `MAX_IMAGE_PIXELS` per image. The rate limit is in-memory per process; behind a proxy, limit there too.
- **Back up** `arttrace.db`, `uploads/`, `uploads_trash/` and `vault/` together; nothing in the app does this for you.

## Example API Request

To analyze an artwork, send a `multipart/form-data` request to `POST /api/analyze`. 

### Using `curl`
```bash
curl -X POST "http://localhost:8000/api/analyze" \
  -H "accept: application/json" \
  -H "Content-Type: multipart/form-data" \
  -F "image=@path/to/your/image.jpg" \
  -F "declaredOrigin=human" \
  -F "medium=oil"
```

### Example Response Payload
```json
{
  "reportId": "b8f04176-a4c3-4d43-987d-88f11c828231",
  "imageUrl": "/api/reports/b8f04176-a4c3-4d43-987d-88f11c828231/image",
  "declaredOrigin": "human",
  "medium": "oil",
  "style": null,
  "subject": null,
  "scores": {
    "humanConsistency": 72.5,
    "aiConsistency": 27.5,
    "uncertainty": 55.0,
    "confidence": 61.5,
    "overallAssessment": "structurally_consistent_with_human"
  },
  "metrics": {
    "fractalDimension": 1.65,
    "shannonEntropy": 6.8,
    "lacunarity": 1.2,
    "edgeDensity": 0.15,
    "localEntropyVariance": 0.45,
    "fourierSpectralSlope": -2.1,
    "waveletEnergy": 0.65,
    "patchComplexityVariance": 0.08,
    "localGlobalMismatch": 0.22,
    "scalePersistence": 0.78
  },
  "explanation": {
    "summary": "The structural analysis of this oil artwork suggests patterns that are more consistent with human-created art...",
    "keyFindings": [
      "The fractal dimension (1.65) suggests multi-scale structural complexity...",
      "High Shannon entropy (6.8) indicates rich intensity variation..."
    ],
    "limitations": [
      "This analysis uses structural image metrics only...",
      "The scoring model is a placeholder heuristic..."
    ],
    "humanReviewRecommendation": "While the analysis suggests a direction, human review is always recommended..."
  },
  "createdAt": "2026-07-01T20:30:45.123Z"
}
```

*Note: This API is designed to be consumed by a separate frontend application.*

---

## Inspecting the SQLite Database

The database file is created at `backend/arttrace.db`. You can inspect it with:

### VS Code Extension
Install the **SQLite Viewer** extension and open `arttrace.db` directly.

### Command Line
```bash
# List tables
sqlite3 arttrace.db ".tables"

# View reports
sqlite3 arttrace.db "SELECT id, medium, overall_assessment, created_at FROM reports;"

# View metrics for a report
sqlite3 arttrace.db "SELECT * FROM metrics WHERE report_id = '<REPORT_ID>';"

# Schema
sqlite3 arttrace.db ".schema reports"
sqlite3 arttrace.db ".schema metrics"
```

---

## Running Tests

The test suite uses **pytest** with an in-memory SQLite database and temporary upload directory so no state leaks between tests.

```bash
# Run all tests with verbose output
pytest tests/ -v

# Run a specific test class
pytest tests/test_api.py::TestAnalyzeEndpoint -v

# Run with short traceback
pytest tests/ -v --tb=short
```

The test suite covers:
- Health check endpoint
- Valid image upload (PNG, JPEG, WebP, RGBA)
- Full report JSON shape validation
- camelCase field name verification
- Invalid file type rejection
- Invalid MIME type rejection
- Empty file rejection
- Oversized file rejection
- Invalid enum validation (declaredOrigin, medium)
- Report listing, retrieval, and deletion
- Database persistence verification
- Reverse chronological ordering

---

## Grade and Score Breakdown

Every report has `scores.grade` (1.0 to 10.0) and a `breakdown` object that explains it.

**What the grade means.** 10.0 means the image's structure fits the human-made reference on every scored metric, 1.0 means it fits the AI-generated reference on every metric, and 5.5 is an even split. It is a straight rescaling of human consistency: `grade = 1 + 9 x humanConsistency / 100`. It is not a quality rating and not a probability.

| Grade | Band | Meaning |
|---|---|---|
| 8.2 to 10.0 | Strongly human-like | Almost every metric fits the human reference better |
| 6.4 to 8.1 | Leans human-like | More metrics fit the human reference, several point the other way |
| 4.6 to 6.4 | Inconclusive | Metrics are split; no clear fit either way |
| 2.8 to 4.6 | Leans AI-like | More metrics fit the AI reference, several point the other way |
| 1.0 to 2.8 | Strongly AI-like | Almost every metric fits the AI reference better |

Bands are set on human consistency (80 / 60 / 40 / 20 %) so they line up with the verdict thresholds; at the shared edges the grade rounds the same, so read `breakdown.gradeBand` rather than re-deriving it. A firm verdict also needs signal strength of at least 30, so a "leans" band can still come with a "mixed or uncertain" verdict; `verdictReasoning` says when that happens.

**What the breakdown contains.**

- `summary`: a plain-language paragraph: the grade, how many metrics leaned each way and which pushed hardest.
- `verdictReasoning` and `signalStrengthReasoning`: why the verdict and the signal strength came out as they did.
- `metrics`: one entry per scored metric, sorted by impact: what it measures, this image's value, the human and AI reference values, its weight, which way it leaned, `gradeImpact` (grade points added or removed from 5.5) and a one-sentence `reason`. `5.5 + sum(gradeImpact)` equals the grade before rounding.
- `notScored`: PCA residual, Minkowski and style metrics are reported but do not affect the grade.

Reports saved before this feature have `breakdown: null`; their `grade` is still computed.

## Scoring Disclaimer

> [!CAUTION]
> The scoring logic is a **placeholder heuristic** that uses hand-tuned weights on structural image metrics. It is **not scientifically validated** and must not be used as evidence in any legal, academic, or professional context. It is designed solely for development and demonstration. A trained, validated classification model should replace it before any real-world deployment.
