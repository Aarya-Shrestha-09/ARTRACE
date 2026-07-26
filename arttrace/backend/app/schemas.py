"""
ArtTrace Pydantic schemas for API request/response validation.

All response models use camelCase field aliases to match the specified API contract.
"""

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

# ---------------------------------------------------------------------------
# Auth schemas
# ---------------------------------------------------------------------------

class UserCreate(BaseModel):
    """Schema for registering a new user."""

    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)
    email: EmailStr
    phone: str | None = None

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """Ensure password has at least one number and one letter."""
        if not re.search(r"[A-Za-z]", v) or not re.search(r"[0-9]", v):
            raise ValueError("Password must contain at least one letter and one number")
        return v


class UserResponse(BaseModel):
    """Schema for returning user data (with decrypted PII)."""

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    id: str
    username: str
    email: str
    phone: str | None = None
    created_at: str = Field(..., alias="createdAt")


class Token(BaseModel):
    """Schema for returning JWT access token."""

    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Schema for data stored within the JWT token."""

    username: str | None = None


# ---------------------------------------------------------------------------
# Enums for validated input fields
# ---------------------------------------------------------------------------


class DeclaredOrigin(StrEnum):
    """Allowed values for the declared origin of an artwork."""

    HUMAN = "human"
    AI_GENERATED = "ai_generated"
    AI_ASSISTED = "ai_assisted"
    UNKNOWN = "unknown"


class Medium(StrEnum):
    """Allowed values for the artwork medium."""

    OIL = "oil"
    ACRYLIC = "acrylic"
    WATERCOLOR = "watercolor"
    PENCIL = "pencil"
    INK = "ink"
    DIGITAL_ART = "digital_art"
    GRAFFITI = "graffiti"
    PRINTMAKING = "printmaking"
    MIXED_MEDIA = "mixed_media"
    UNKNOWN = "unknown"


class OverallAssessment(StrEnum):
    """Possible overall assessment outcomes."""

    HUMAN = "structurally_consistent_with_human"
    AI = "structurally_consistent_with_ai"
    MIXED = "mixed_or_uncertain"


# ---------------------------------------------------------------------------
# Response sub-schemas
# ---------------------------------------------------------------------------


class ScoresSchema(BaseModel):
    """Scoring breakdown for a provenance report."""

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    human_consistency: float = Field(..., alias="humanConsistency")
    ai_consistency: float = Field(..., alias="aiConsistency")
    uncertainty: float = Field(..., alias="uncertainty")
    confidence: float = Field(..., alias="confidence")
    overall_assessment: str = Field(..., alias="overallAssessment")


class MetricsSchema(BaseModel):
    """Raw image-analysis metrics."""

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    fractal_dimension: float = Field(..., alias="fractalDimension")
    shannon_entropy: float = Field(..., alias="shannonEntropy")
    lacunarity: float = Field(..., alias="lacunarity")
    edge_density: float = Field(..., alias="edgeDensity")
    local_entropy_variance: float = Field(..., alias="localEntropyVariance")
    fourier_spectral_slope: float = Field(..., alias="fourierSpectralSlope")
    wavelet_energy: float = Field(..., alias="waveletEnergy")
    patch_complexity_variance: float = Field(..., alias="patchComplexityVariance")
    local_global_mismatch: float = Field(..., alias="localGlobalMismatch")
    scale_persistence: float = Field(..., alias="scalePersistence")
    structural_stability: float = Field(..., alias="structuralStability")
    residual_fractal_dim: float = Field(0.0, alias="residualFractalDim")
    residual_entropy: float = Field(0.0, alias="residualEntropy")
    residual_lacunarity: float = Field(0.0, alias="residualLacunarity")
    minkowski_volume_max: float = Field(0.0, alias="minkowskiVolumeMax")
    minkowski_boundary_max: float = Field(0.0, alias="minkowskiBoundaryMax")
    euler_char_min: float = Field(0.0, alias="eulerCharMin")
    euler_char_max: float = Field(0.0, alias="eulerCharMax")
    percolation_threshold: float = Field(0.5, alias="percolationThreshold")
    style_metrics: dict[str, float] | None = Field(None, alias="styleMetrics")
    raw_curve_data: dict | None = Field(None, alias="rawCurveData")
    fit_error: float | None = Field(None, alias="fitError")
    scaling_range: list[float] | None = Field(None, alias="scalingRange")


class ExplanationSchema(BaseModel):
    """Human-readable explanation of the analysis."""

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    summary: str
    key_findings: list[str] = Field(..., alias="keyFindings")
    limitations: list[str] = Field(..., alias="limitations")
    human_review_recommendation: str = Field(..., alias="humanReviewRecommendation")


# ---------------------------------------------------------------------------
# Full report response
# ---------------------------------------------------------------------------


class ReportResponse(BaseModel):
    """Complete provenance report returned by the API."""

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    report_id: str = Field(..., alias="reportId")
    image_url: str = Field(..., alias="imageUrl")
    declared_origin: str = Field(..., alias="declaredOrigin")
    medium: str
    style: str | None = None
    subject: str | None = None
    scores: ScoresSchema
    metrics: MetricsSchema
    explanation: ExplanationSchema
    created_at: str = Field(..., alias="createdAt")


# ---------------------------------------------------------------------------
# Dashboard list item
# ---------------------------------------------------------------------------


class ReportListItem(BaseModel):
    """Summary item for the reports dashboard list."""

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    report_id: str = Field(..., alias="reportId")
    image_url: str = Field(..., alias="imageUrl")
    medium: str
    declared_origin: str = Field(..., alias="declaredOrigin")
    overall_assessment: str = Field(..., alias="overallAssessment")
    confidence: float
    created_at: str = Field(..., alias="createdAt")
