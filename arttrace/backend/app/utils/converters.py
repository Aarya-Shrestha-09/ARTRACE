"""
ArtTrace response converters.

Shared helpers for converting ORM models to Pydantic response schemas.
Eliminates duplication between analysis and reports routes.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from analysis_engine.analyzer import grade_from_human_consistency
from app.models import Report
from app.schemas import (
    ExplanationSchema,
    MetricsSchema,
    ReportListItem,
    ReportResponse,
    ScoresSchema,
)


def _iso_utc(dt: datetime | None) -> str:
    """ISO time with its UTC offset. SQLite hands times back without a zone, and a
    browser reads a zone-less time as local time, shifting every date by hours."""
    if dt is None:
        return ""
    return (dt if dt.tzinfo else dt.replace(tzinfo=UTC)).isoformat()


def image_url_for(report: Report) -> str:
    """Where the report's owner fetches its image. Never a public link.

    Relative on purpose: an absolute URL built from the request's Host header could be
    poisoned by whoever sent the request. Older reports stored a public
    /static/uploads link; this replaces it on the way out.
    """
    if report.user_id is not None:
        return f"/api/vault/{report.id}/image"
    return f"/api/reports/{report.id}/image"


def report_to_response(report: Report) -> ReportResponse:
    """Convert an ORM Report (with loaded metrics) to a ReportResponse schema."""
    metrics_obj = report.metrics
    return ReportResponse(
        reportId=report.id,
        imageUrl=image_url_for(report),
        declaredOrigin=report.declared_origin,
        medium=report.medium,
        style=report.style,
        subject=report.subject,
        scores=ScoresSchema(
            humanConsistency=report.human_consistency,
            aiConsistency=report.ai_consistency,
            uncertainty=report.uncertainty,
            confidence=report.confidence,
            overallAssessment=report.overall_assessment,
            grade=grade_from_human_consistency(report.human_consistency),
        ),
        metrics=MetricsSchema(
            fractalDimension=metrics_obj.fractal_dimension if metrics_obj else 0.0,
            shannonEntropy=metrics_obj.shannon_entropy if metrics_obj else 0.0,
            lacunarity=metrics_obj.lacunarity if metrics_obj else 0.0,
            edgeDensity=metrics_obj.edge_density if metrics_obj else 0.0,
            localEntropyVariance=metrics_obj.local_entropy_variance if metrics_obj else 0.0,
            fourierSpectralSlope=metrics_obj.fourier_spectral_slope if metrics_obj else 0.0,
            waveletEnergy=metrics_obj.wavelet_energy if metrics_obj else 0.0,
            patchComplexityVariance=(metrics_obj.patch_complexity_variance if metrics_obj else 0.0),
            localGlobalMismatch=metrics_obj.local_global_mismatch if metrics_obj else 0.0,
            scalePersistence=metrics_obj.scale_persistence if metrics_obj else 0.0,
            structuralStability=metrics_obj.structural_stability if metrics_obj else 0.0,
            residualFractalDim=metrics_obj.residual_fractal_dim if metrics_obj else 0.0,
            residualEntropy=metrics_obj.residual_entropy if metrics_obj else 0.0,
            residualLacunarity=metrics_obj.residual_lacunarity if metrics_obj else 0.0,
            minkowskiVolumeMax=metrics_obj.minkowski_volume_max if metrics_obj else 0.0,
            minkowskiBoundaryMax=metrics_obj.minkowski_boundary_max if metrics_obj else 0.0,
            eulerCharMin=metrics_obj.euler_char_min if metrics_obj else 0.0,
            eulerCharMax=metrics_obj.euler_char_max if metrics_obj else 0.0,
            percolationThreshold=metrics_obj.percolation_threshold if metrics_obj else 0.5,
            styleMetrics=json.loads(metrics_obj.style_metrics_json) if metrics_obj and metrics_obj.style_metrics_json else None,
            rawCurveData=json.loads(metrics_obj.raw_curve_data) if metrics_obj and metrics_obj.raw_curve_data else None,
            fitError=metrics_obj.fit_error if metrics_obj else None,
            scalingRange=json.loads(metrics_obj.scaling_range) if metrics_obj and metrics_obj.scaling_range else None,
        ),
        explanation=ExplanationSchema(
            summary=report.summary,
            keyFindings=json.loads(report.key_findings) if report.key_findings else [],
            limitations=json.loads(report.limitations) if report.limitations else [],
            humanReviewRecommendation=report.human_review_recommendation,
        ),
        breakdown=json.loads(report.score_breakdown) if report.score_breakdown else None,
        createdAt=_iso_utc(report.created_at),
    )


def report_to_list_item(report: Report) -> ReportListItem:
    """Convert an ORM Report to a dashboard list item."""
    return ReportListItem(
        reportId=report.id,
        imageUrl=image_url_for(report),
        medium=report.medium,
        declaredOrigin=report.declared_origin,
        overallAssessment=report.overall_assessment,
        confidence=report.confidence,
        grade=grade_from_human_consistency(report.human_consistency),
        createdAt=_iso_utc(report.created_at),
    )
