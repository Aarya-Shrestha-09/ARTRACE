"""
ArtTrace response converters.

Shared helpers for converting ORM models to Pydantic response schemas.
Eliminates duplication between analysis and reports routes.
"""

from __future__ import annotations

import json

from app.models import Report
from app.schemas import (
    ExplanationSchema,
    MetricsSchema,
    ReportListItem,
    ReportResponse,
    ScoresSchema,
)


def report_to_response(report: Report) -> ReportResponse:
    """Convert an ORM Report (with loaded metrics) to a ReportResponse schema."""
    metrics_obj = report.metrics
    return ReportResponse(
        reportId=report.id,
        imageUrl=report.image_url,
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
        ),
        explanation=ExplanationSchema(
            summary=report.summary,
            keyFindings=json.loads(report.key_findings) if report.key_findings else [],
            limitations=json.loads(report.limitations) if report.limitations else [],
            humanReviewRecommendation=report.human_review_recommendation,
        ),
        createdAt=report.created_at.isoformat() if report.created_at else "",
    )


def report_to_list_item(report: Report) -> ReportListItem:
    """Convert an ORM Report to a dashboard list item."""
    return ReportListItem(
        reportId=report.id,
        imageUrl=report.image_url,
        medium=report.medium,
        declaredOrigin=report.declared_origin,
        overallAssessment=report.overall_assessment,
        confidence=report.confidence,
        createdAt=report.created_at.isoformat() if report.created_at else "",
    )
