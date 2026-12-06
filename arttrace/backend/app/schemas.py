"""
ArtTrace Pydantic schemas for API request/response validation.

All response models use camelCase field aliases to match the specified API contract.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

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
    confidence: float = Field(
        ...,
        alias="confidence",
        description="Signal strength score 10-90. Not a calibrated probability; accuracy is unmeasured.",
    )
    overall_assessment: str = Field(..., alias="overallAssessment")
    grade: float = Field(
        ...,
        description="1.0-10.0: 10 = fits the human reference on every metric, 1 = fits the AI "
        "reference, 5.5 = even split. Experimental, not validated, not a probability.",
    )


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


class MetricContributionSchema(BaseModel):
    """How one scored metric moved the grade, and why."""

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    key: str
    label: str
    what_it_measures: str = Field(..., alias="whatItMeasures")
    value: float
    human_reference: float = Field(..., alias="humanReference")
    ai_reference: float = Field(..., alias="aiReference")
    weight_percent: float = Field(..., alias="weightPercent")
    human_signal: float = Field(..., alias="humanSignal", description="0 = fits AI reference, 100 = fits human reference")
    leans_toward: str = Field(..., alias="leansToward", description="human, ai or neither")
    grade_impact: float = Field(..., alias="gradeImpact", description="Grade points added (+) or removed (-) from 5.5")
    reason: str


class ScoreBreakdownSchema(BaseModel):
    """Why the report got its grade, in plain language, with every metric's contribution."""

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    grade: float
    grade_band: str = Field(..., alias="gradeBand")
    grade_label: str = Field(..., alias="gradeLabel")
    grade_meaning: str = Field(..., alias="gradeMeaning")
    grade_scale: str = Field(..., alias="gradeScale")
    experimental: bool
    summary: str
    verdict_reasoning: str = Field(..., alias="verdictReasoning")
    signal_strength_reasoning: str = Field(..., alias="signalStrengthReasoning")
    metrics: list[MetricContributionSchema]
    not_scored: str = Field(..., alias="notScored")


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
    # Returned once, on upload. Send it as X-Owner-Token to view, delete or restore.
    owner_token: str | None = Field(None, alias="ownerToken")
    style: str | None = None
    subject: str | None = None
    scores: ScoresSchema
    metrics: MetricsSchema
    explanation: ExplanationSchema
    # None for reports saved before breakdowns existed
    breakdown: ScoreBreakdownSchema | None = None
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
    grade: float
    created_at: str = Field(..., alias="createdAt")
