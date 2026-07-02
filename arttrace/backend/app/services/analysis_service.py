"""
ArtTrace analysis service.

Business logic bridge between API routes and the analysis engine.
Handles running the analyzer, creating ORM objects, and fallback generation.
"""

import json
import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from analysis_engine.analyzer import analyze_artwork
from app.models import Metric, Report

logger = logging.getLogger(__name__)


def run_analysis_and_save(
    db: Session,
    image_path: str,
    image_url: str,
    declared_origin: str,
    medium: str,
    style: str | None = None,
    subject: str | None = None,
) -> Report:
    """
    Run the analysis engine on an uploaded image and persist results to the database.

    Args:
        db: SQLAlchemy session.
        image_path: Absolute path to the saved image file.
        image_url: Public URL where the image can be accessed.
        declared_origin: User-declared origin of the artwork.
        medium: User-declared artistic medium.
        style: Optional style description.
        subject: Optional subject description.

    Returns:
        The created Report ORM instance with its associated Metric.
    """
    # Run the analysis engine
    result = analyze_artwork(
        image_path=image_path,
        medium=medium,
        declared_origin=declared_origin,
        style=style,
        subject=subject,
    )

    scores = result["scores"]
    metrics_data = result["metrics"]
    explanation = result["explanation"]

    # Create the report
    report = Report(
        image_path=image_path,
        image_url=image_url,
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
        created_at=datetime.now(UTC),
    )

    db.add(report)
    db.flush()  # Generate ID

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
    )

    db.add(metric)
    db.commit()
    db.refresh(report)

    logger.info("Saved report %s with assessment: %s", report.id, report.overall_assessment)
    return report
