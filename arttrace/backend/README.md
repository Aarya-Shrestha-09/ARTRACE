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
- **Interactive OpenAPI Docs:** `http://localhost:8000/docs`

### File Storage & Database
- **Uploads:** Saved in `backend/uploads/` and served statically at `/static/uploads/{filename}`.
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
  "imageUrl": "http://localhost:8000/static/uploads/7a5b32f22b.jpg",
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
