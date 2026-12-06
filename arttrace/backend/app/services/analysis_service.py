"""
ArtTrace analysis service.

Business logic bridge between API routes and the analysis engine.
Handles running the analyzer and creating ORM objects. Engine failures raise
AnalysisError and nothing is saved.
"""

import json
import logging
from datetime import UTC, datetime

from PIL import Image
from sqlalchemy.orm import Session

from analysis_engine.analyzer import analyze_artwork
from app.models import Metric, Report
from app.utils.converters import image_url_for

logger = logging.getLogger(__name__)


def run_analysis_and_save(
    db: Session,
    image_path: str,
    declared_origin: str,
    medium: str,
    style: str | None = None,
    subject: str | None = None,
    owner_token_hash: str | None = None,
    user_id: str | None = None,
    image: Image.Image | None = None,
) -> Report:
    """
    Run the analysis engine on an uploaded image and persist results to the database.

    Args:
        db: SQLAlchemy session.
        image_path: Absolute path to the saved image file.
        image: The decoded upload, if already in memory (saves reading it back).
        user_id: Set to save the piece straight into that account's vault.
        declared_origin: User-declared origin of the artwork.
        medium: User-declared artistic medium.
        style: Optional style description.
        subject: Optional subject description.

    Returns:
        The created Report ORM instance with its associated Metric.
    """
    # Run the analysis engine
    result = analyze_artwork(
        image_path=image if image is not None else image_path,
        medium=medium,
        declared_origin=declared_origin,
        style=style,
        subject=subject,
    )

    scores = result["scores"]
    metrics_data = result["metrics"]
    explanation = result["explanation"]
    style_metrics = result.get("styleMetrics")

    # Create the report
    report = Report(
        image_path=image_path,
        image_url="",  # set below once the id exists
        declared_origin=declared_origin,
        medium=medium,
        style=style,
        subject=subject,
        human_consistency=scores["humanConsistency"],
        ai_consistency=scores["aiConsistency"],
        uncertainty=scores["uncertainty"],
        confidence=scores["confidence"],
        overall_assessment=scores["overallAssessment"],
        summary=explanation["summary"],
        key_findings=json.dumps(explanation["keyFindings"]),
        limitations=json.dumps(explanation["limitations"]),
        human_review_recommendation=explanation["humanReviewRecommendation"],
        score_breakdown=json.dumps(result["breakdown"]),
        created_at=datetime.now(UTC),
        owner_token_hash=owner_token_hash,
        user_id=user_id,
    )

    db.add(report)
    db.flush()  # Generate ID
    report.image_url = image_url_for(report)

    # Create the metrics record
    metric = Metric(
        report_id=report.id,
        fractal_dimension=metrics_data["fractalDimension"],
        shannon_entropy=metrics_data["shannonEntropy"],
        lacunarity=metrics_data["lacunarity"],
        edge_density=metrics_data["edgeDensity"],
        local_entropy_variance=metrics_data["localEntropyVariance"],
        fourier_spectral_slope=metrics_data["fourierSpectralSlope"],
        wavelet_energy=metrics_data["waveletEnergy"],
        patch_complexity_variance=metrics_data["patchComplexityVariance"],
        local_global_mismatch=metrics_data["localGlobalMismatch"],
        scale_persistence=metrics_data["scalePersistence"],
        structural_stability=metrics_data["structuralStability"],
        residual_fractal_dim=metrics_data.get("residualFractalDim", 0.0),
        residual_entropy=metrics_data.get("residualEntropy", 0.0),
        residual_lacunarity=metrics_data.get("residualLacunarity", 0.0),
        minkowski_volume_max=metrics_data.get("minkowskiVolumeMax", 0.0),
        minkowski_boundary_max=metrics_data.get("minkowskiBoundaryMax", 0.0),
        euler_char_min=metrics_data.get("eulerCharMin", 0.0),
        euler_char_max=metrics_data.get("eulerCharMax", 0.0),
        percolation_threshold=metrics_data.get("percolationThreshold", 0.5),
        style_metrics_json=json.dumps(style_metrics) if style_metrics else None,
        raw_curve_data=json.dumps(result.get("rawCurveData")) if result.get("rawCurveData") else None,
        fit_error=result.get("fitError"),
        scaling_range=json.dumps(result.get("scalingRange")) if result.get("scalingRange") else None,
    )

    db.add(metric)
    db.commit()
    db.refresh(report)

    logger.info("Saved report %s with assessment: %s", report.id, report.overall_assessment)
    return report
