"""
ArtTrace SQLAlchemy ORM models.

Defines the Report and Metric tables for storing analysis results.
"""

import uuid
from datetime import UTC, datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _generate_uuid() -> str:
    """Generate a new UUID4 string for use as a primary key."""
    return str(uuid.uuid4())


class User(Base):
    """Stores user authentication and profile data."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_generate_uuid)
    username: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)

    # Encrypted PII
    encrypted_email: Mapped[str] = mapped_column(String, nullable=False)
    encrypted_phone: Mapped[str | None] = mapped_column(String, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    # Relationship to reports (one-to-many)
    reports: Mapped[list["Report"]] = relationship(
        "Report",
        back_populates="user",
    )

    def __repr__(self) -> str:
        return f"<User id={self.id!r} username={self.username!r}>"


class Report(Base):
    """Stores an art provenance analysis report."""

    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_generate_uuid)
    user_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    image_path: Mapped[str] = mapped_column(String, nullable=False)
    image_url: Mapped[str] = mapped_column(String, nullable=False)
    declared_origin: Mapped[str] = mapped_column(String, nullable=False)
    medium: Mapped[str] = mapped_column(String, nullable=False)
    style: Mapped[str | None] = mapped_column(String, nullable=True)
    subject: Mapped[str | None] = mapped_column(String, nullable=True)

    # Scores
    human_consistency: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ai_consistency: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    uncertainty: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    overall_assessment: Mapped[str] = mapped_column(String, nullable=False, default="mixed_or_uncertain")

    # Explanation
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    key_findings: Mapped[str] = mapped_column(Text, nullable=False, default="[]")  # JSON-encoded list
    limitations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")  # JSON-encoded list
    human_review_recommendation: Mapped[str] = mapped_column(Text, nullable=False, default="")

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    # Relationship to metrics (one-to-one)
    metrics: Mapped[Optional["Metric"]] = relationship(
        "Metric",
        back_populates="report",
        uselist=False,
        cascade="all, delete-orphan",
    )

    # Relationship back to user
    user: Mapped[Optional["User"]] = relationship("User", back_populates="reports")

    def __repr__(self) -> str:
        return (
            f"<Report id={self.id!r} medium={self.medium!r} assessment={self.overall_assessment!r}>"
        )


class Metric(Base):
    """Stores the raw image-analysis metrics for a report."""

    __tablename__ = "metrics"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_generate_uuid)
    report_id: Mapped[str] = mapped_column(
        String, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, unique=True
    )

    fractal_dimension: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    shannon_entropy: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    lacunarity: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    edge_density: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    local_entropy_variance: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fourier_spectral_slope: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    wavelet_energy: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    patch_complexity_variance: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    local_global_mismatch: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    scale_persistence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    structural_stability: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # PCA residual metrics (subtle AI artifact detection)
    residual_fractal_dim: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    residual_entropy: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    residual_lacunarity: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Minkowski functional scalar summaries
    minkowski_volume_max: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    minkowski_boundary_max: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    euler_char_min: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    euler_char_max: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    percolation_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)

    # Flexible JSON blob for style-specific metrics (varies per medium)
    style_metrics_json: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)

    # Diagnostic curve data: log-log curves, angular profiles, Minkowski scans
    raw_curve_data: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)

    # Goodness-of-fit (R²) for primary log-log regression
    fit_error: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)

    # Physical scale bounds [ε_min, ε_max] used during regression (JSON array)
    scaling_range: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)

    # Relationship back to report
    report: Mapped["Report"] = relationship("Report", back_populates="metrics")

    def __repr__(self) -> str:
        return f"<Metric id={self.id!r} report_id={self.report_id!r}>"
