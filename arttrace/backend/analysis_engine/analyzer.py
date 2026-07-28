"""
ArtTrace artwork analyzer.

Main entry point for image analysis. Preprocesses an image, computes structural
complexity metrics, applies a placeholder heuristic scoring model, and generates
a cautious natural-language explanation.

IMPORTANT — SCORING DISCLAIMER:
The scoring model used here is a PLACEHOLDER HEURISTIC. It is NOT scientifically
validated and should NOT be treated as ground truth. It is designed to produce
reasonable-looking outputs for development and demonstration purposes.
It MUST be replaced by a trained, validated classification model before any
real-world deployment.
"""

import logging

import numpy as np
from PIL import Image

from analysis_engine.metrics import compute_all_metrics
from analysis_engine.style_base import MEDIUM_TO_MODULE
from analysis_engine.pca_preprocessing import compute_residual_metrics
from analysis_engine.minkowski import compute_minkowski_functionals

# Import style modules to trigger their register_module() calls
import analysis_engine.oil_paintings  # noqa: F401  (registers oil, acrylic)
import analysis_engine.poured_drip    # noqa: F401  (registers mixed_media)
import analysis_engine.sketches       # noqa: F401  (registers pencil, ink)
import analysis_engine.graffiti       # noqa: F401  (registers graffiti)
import analysis_engine.printmaking    # noqa: F401  (registers printmaking)
import analysis_engine.watercolors    # noqa: F401  (registers watercolor)

logger = logging.getLogger(__name__)

# Target size for analysis (width, height)
ANALYSIS_SIZE = (512, 512)

# Enforce image size limit globally to prevent decompression bombs.
# 89478485 pixels is approx 89 megapixels.
Image.MAX_IMAGE_PIXELS = 89478485


# ---------------------------------------------------------------------------
# Image preprocessing
# ---------------------------------------------------------------------------


def _preprocess_image(image_path: str) -> tuple[np.ndarray, np.ndarray]:
    """
    Load and preprocess an image for analysis.

    Steps:
    1. Open image safely via Pillow.
    2. Handle alpha channels by compositing onto white background.
    3. Convert to RGB.
    4. Resize to 512x512 with high-quality resampling.
    5. Build RGB float64 array in [0, 1].
    6. Convert to grayscale (luminance).
    7. Normalize intensity to [0.0, 1.0] float64.

    Args:
        image_path: Path to the image file on disk.

    Returns:
        Tuple of (gray, rgb):
            gray — 2D numpy array of float64 values in [0, 1], shape (512, 512).
            rgb  — 3D numpy array of float64 values in [0, 1], shape (512, 512, 3).

    Raises:
        ValueError: If the image cannot be loaded or processed.
    """
    try:
        img = Image.open(image_path)
        img.load()  # Force full load to catch truncated images
    except Image.DecompressionBombError as e:
        raise ValueError(f"Image exceeds maximum allowed size: {e}") from e
    except Exception as e:
        raise ValueError(f"Failed to load image: {e}") from e

    # Handle alpha channel: composite onto white background
    if img.mode == "RGBA":
        background = Image.new("RGBA", img.size, (255, 255, 255, 255))
        background.paste(img, mask=img.split()[3])  # Use alpha as mask
        img = background.convert("RGB")
    elif img.mode == "LA" or img.mode == "PA":
        img = img.convert("RGBA")
        background = Image.new("RGBA", img.size, (255, 255, 255, 255))
        background.paste(img, mask=img.split()[3])
        img = background.convert("RGB")
    elif img.mode != "RGB":
        img = img.convert("RGB")

    # Resize to analysis size
    img = img.resize(ANALYSIS_SIZE, Image.Resampling.LANCZOS)

    # RGB float64 array in [0, 1]
    rgb_array = np.array(img, dtype=np.float64) / 255.0

    # Convert to grayscale (luminance)
    img_gray = img.convert("L")

    # Convert to numpy float64 normalized to [0, 1]
    gray_array = np.array(img_gray, dtype=np.float64) / 255.0

    return gray_array, rgb_array


# ---------------------------------------------------------------------------
# Statistical scoring model — Min-Max normalisation + two-sample t-test
# ---------------------------------------------------------------------------

# Population-derived bounds for Min-Max normalisation.
# Each entry: (min_observed, max_observed)
# ============================================================================
# PLACEHOLDER STATISTICS — derived from published literature ranges.
# TODO(ML_TEAM): Replace with empirically measured values from a curated
# dataset of known human and AI artworks once available.
# ============================================================================
_METRIC_BOUNDS: dict[str, tuple[float, float]] = {
    "fractalDimension":       (1.0,  2.0),
    "shannonEntropy":         (0.0,  8.0),
    "lacunarity":             (1.0,  5.0),
    "edgeDensity":            (0.01, 0.35),
    "localEntropyVariance":   (0.0,  3.0),
    "fourierSpectralSlope":   (-5.0, 0.0),
    "waveletEnergy":          (0.0,  1.0),
    "patchComplexityVariance": (0.0, 0.3),
    "localGlobalMismatch":    (0.0,  0.5),
    "scalePersistence":       (0.0,  1.0),
    "structuralStability":    (0.0,  0.5),
}

# Baseline population statistics for the two-sample t-test.
# Each entry: (mean, std_dev) for the *normalised* metric value.
# "human" and "ai" represent the reference populations.
# ============================================================================
# PLACEHOLDER STATISTICS — hand-estimated from literature.
# TODO(ML_TEAM): Replace with empirically measured distribution parameters.
# ============================================================================
_HUMAN_POPULATION: dict[str, tuple[float, float]] = {
    "fractalDimension":       (0.55, 0.15),   # centred around FD ≈ 1.55
    "shannonEntropy":         (0.75, 0.10),    # ~6.0 bits
    "lacunarity":             (0.35, 0.12),    # moderate gappiness
    "edgeDensity":            (0.35, 0.15),    # ~0.12 raw
    "localEntropyVariance":   (0.40, 0.15),    # uneven complexity
    "fourierSpectralSlope":   (0.60, 0.12),    # slope ≈ -2.0
    "waveletEnergy":          (0.55, 0.15),    # moderate detail energy
    "patchComplexityVariance": (0.45, 0.15),   # uneven patches
    "localGlobalMismatch":    (0.25, 0.10),    # low mismatch
    "scalePersistence":       (0.70, 0.12),    # structure persists
    "structuralStability":    (0.20, 0.10),    # low entropy std
}

_AI_POPULATION: dict[str, tuple[float, float]] = {
    "fractalDimension":       (0.30, 0.18),    # extremes (low or high)
    "shannonEntropy":         (0.50, 0.15),    # ~4.0 bits
    "lacunarity":             (0.20, 0.10),    # more uniform
    "edgeDensity":            (0.50, 0.18),    # can be higher
    "localEntropyVariance":   (0.15, 0.10),    # uniform complexity
    "fourierSpectralSlope":   (0.35, 0.15),    # deviates from -2.0
    "waveletEnergy":          (0.35, 0.15),    # less texture
    "patchComplexityVariance": (0.20, 0.12),   # uniform patches
    "localGlobalMismatch":    (0.50, 0.15),    # higher mismatch
    "scalePersistence":       (0.40, 0.15),    # structure fades
    "structuralStability":    (0.50, 0.15),    # higher entropy std
}

# Weights for the composite score S = Σ wᵢ Mᵢ_norm
_METRIC_WEIGHTS: dict[str, float] = {
    "fractalDimension":       0.13,
    "shannonEntropy":         0.09,
    "lacunarity":             0.07,
    "edgeDensity":            0.07,
    "localEntropyVariance":   0.10,
    "fourierSpectralSlope":   0.10,
    "waveletEnergy":          0.09,
    "patchComplexityVariance": 0.09,
    "localGlobalMismatch":    0.07,
    "scalePersistence":       0.09,
    "structuralStability":    0.10,
}


def _min_max_normalize(value: float, vmin: float, vmax: float) -> float:
    """Apply Min-Max normalisation: X_norm = (X - X_min) / (X_max - X_min).

    Clamps the result to [0, 1].
    """
    if vmax <= vmin:
        return 0.0
    return max(0.0, min(1.0, (value - vmin) / (vmax - vmin)))


def _two_sample_t(
    sample_value: float,
    pop_mean: float,
    pop_std: float,
    n: int = 30,
) -> float:
    """Compute a two-sample t-statistic comparing a single observation to a population.

    Uses the formula  t = (x̄₁ − x̄₂) / (sₚ √(2/n))  where sₚ is the
    pooled standard deviation.  For a single observation vs. a population
    estimate we treat the observation as a degenerate sample (std≈0) so:

        sₚ = pop_std   (conservative estimate)
        t  = (sample_value − pop_mean) / (pop_std × √(2/n))

    Returns the raw t-value (positive = sample > population mean).
    """
    if pop_std <= 0:
        return 0.0
    denominator = pop_std * np.sqrt(2.0 / n)
    if denominator == 0:
        return 0.0
    return float((sample_value - pop_mean) / denominator)


def _compute_scores(metrics: dict[str, float], medium: str, declared_origin: str) -> dict:
    """
    Compute provenance scores from structural metrics using Min-Max
    normalisation and a two-sample t-test composite model.

    ============================================================================
    STATISTICAL SCORING MODEL
    ============================================================================
    This replaces the earlier hand-tuned heuristic with two principled steps:

    1. **Min-Max Normalisation**  — each raw metric is scaled to [0, 1]
       using population-derived bounds:  X_norm = (X − X_min) / (X_max − X_min).

    2. **Two-Sample T-Test**  — for each normalised metric, a t-statistic
       is computed against both the "human" and "AI" reference populations.
       The composite human score is a weighted sum of signed t-values
       (positive t toward human, negative toward AI).

    The population parameters are currently **placeholder estimates** derived
    from published literature.  They MUST be replaced with empirically
    measured values before production use.
    ============================================================================
    """

    # --- Step 1: Min-Max normalise every metric ---------------------------------
    normalised: dict[str, float] = {}
    for name, bounds in _METRIC_BOUNDS.items():
        raw = metrics.get(name, 0.0)
        normalised[name] = _min_max_normalize(raw, bounds[0], bounds[1])

    # --- Step 2: Two-sample t-test per metric -----------------------------------
    t_human_scores: list[float] = []
    t_ai_scores: list[float] = []
    weight_list: list[float] = []

    for name in _METRIC_BOUNDS:
        norm_val = normalised[name]
        h_mean, h_std = _HUMAN_POPULATION[name]
        a_mean, a_std = _AI_POPULATION[name]
        w = _METRIC_WEIGHTS.get(name, 0.0)

        # t-statistic: how far is the normalised value from each population?
        t_vs_human = _two_sample_t(norm_val, h_mean, h_std)
        t_vs_ai = _two_sample_t(norm_val, a_mean, a_std)

        # A positive t_vs_human means the sample is *above* the human mean;
        # we want closeness, so use negative absolute distance.
        # Score = how much closer to human than to AI.
        human_distance = abs(t_vs_human)
        ai_distance = abs(t_vs_ai)

        # If closer to human (smaller |t|), this contributes positively
        metric_human_signal = ai_distance / (human_distance + ai_distance + 1e-9)

        t_human_scores.append(metric_human_signal)
        t_ai_scores.append(1.0 - metric_human_signal)
        weight_list.append(w)

    # --- Step 3: Weighted composite score  S = Σ wᵢ Mᵢ -------------------------
    total_weight = sum(weight_list)
    if total_weight == 0:
        total_weight = 1.0

    human_raw = sum(s * w for s, w in zip(t_human_scores, weight_list)) / total_weight

    # Scale to 0-100
    human_consistency = round(human_raw * 100, 1)
    ai_consistency = round((1.0 - human_raw) * 100, 1)

    # Uncertainty: higher when scores are close to 50/50
    uncertainty = round((1.0 - abs(human_raw - 0.5) * 2) * 100, 1)

    # Confidence: inverse of uncertainty, boosted by signal agreement
    signal_spread = float(np.std(t_human_scores))
    confidence_raw = (1.0 - uncertainty / 100.0) * 0.7 + min(signal_spread / 0.3, 1.0) * 0.3
    confidence = round(max(10.0, min(90.0, confidence_raw * 100)), 1)

    # Overall assessment
    if human_consistency >= 60 and confidence >= 30:
        overall = "structurally_consistent_with_human"
    elif ai_consistency >= 60 and confidence >= 30:
        overall = "structurally_consistent_with_ai"
    else:
        overall = "mixed_or_uncertain"

    return {
        "humanConsistency": human_consistency,
        "aiConsistency": ai_consistency,
        "uncertainty": uncertainty,
        "confidence": confidence,
        "overallAssessment": overall,
    }


# ---------------------------------------------------------------------------
# Explanation generator
# ---------------------------------------------------------------------------


def _generate_explanation(
    metrics: dict[str, float],
    scores: dict,
    medium: str,
    declared_origin: str,
    style: str | None,
    subject: str | None,
) -> dict:
    """
    Generate a cautious, hedged natural-language explanation of the analysis.

    Uses careful language that avoids definitive claims. The explanation is
    informational and recommends human review.
    """
    assessment = scores["overallAssessment"]
    confidence = scores["confidence"]
    scores["humanConsistency"]
    scores["aiConsistency"]

    # --- Summary ---
    if assessment == "structurally_consistent_with_human":
        summary = (
            f"The structural analysis of this {medium.replace('_', ' ')} artwork suggests "
            f"patterns that are more consistent with human-created art. "
            f"The confidence in this assessment is {confidence:.0f}%. "
            f"This analysis is based on structural metrics only and should not be "
            f"interpreted as definitive proof of origin."
        )
    elif assessment == "structurally_consistent_with_ai":
        summary = (
            f"The structural analysis of this {medium.replace('_', ' ')} artwork suggests "
            f"patterns that are more consistent with AI-generated imagery. "
            f"The confidence in this assessment is {confidence:.0f}%. "
            f"This analysis is based on structural metrics only and should not be "
            f"interpreted as definitive proof of origin."
        )
    else:
        summary = (
            f"The structural analysis of this {medium.replace('_', ' ')} artwork shows "
            f"mixed signals that do not clearly align with either human-created or "
            f"AI-generated patterns. The confidence is limited at {confidence:.0f}%. "
            f"Human review is strongly recommended."
        )

    # --- Key findings ---
    findings = []

    fd = metrics.get("fractalDimension", 0)
    if fd > 1.4:
        findings.append(
            f"The fractal dimension ({fd:.2f}) suggests multi-scale structural "
            f"complexity that is commonly observed in human-created artwork."
        )
    elif fd < 1.2:
        findings.append(
            f"The fractal dimension ({fd:.2f}) is relatively low, which may indicate "
            f"smoother, less self-similar structure sometimes seen in generated images."
        )

    entropy = metrics.get("shannonEntropy", 0)
    if entropy > 6.5:
        findings.append(
            f"High Shannon entropy ({entropy:.2f}) indicates rich intensity variation "
            f"across the image."
        )
    elif entropy < 4.0:
        findings.append(
            f"Low Shannon entropy ({entropy:.2f}) suggests limited tonal range, "
            f"which could indicate simplified rendering."
        )

    lev = metrics.get("localEntropyVariance", 0)
    if lev > 0.8:
        findings.append(
            f"High local entropy variance ({lev:.3f}) suggests uneven complexity "
            f"distribution, which is more typical of human artistic choices."
        )
    elif lev < 0.1:
        findings.append(
            f"Low local entropy variance ({lev:.3f}) indicates uniform complexity "
            f"distribution across the image, sometimes observed in AI outputs."
        )

    sp = metrics.get("scalePersistence", 0)
    if sp > 0.7:
        findings.append(
            f"High scale persistence ({sp:.2f}) indicates structural features that "
            f"persist across multiple resolution levels."
        )

    fss = metrics.get("fourierSpectralSlope", 0)
    if -2.5 < fss < -1.5:
        findings.append(
            f"The spectral slope ({fss:.2f}) falls within the range typical of "
            f"natural scenes and human-created imagery."
        )

    ss = metrics.get("structuralStability", 0)
    if ss < 0.05:
        findings.append(
            f"Low structural stability variance ({ss:.4f}) indicates the image's "
            f"information content is robust to noise perturbation, a hallmark of "
            f"genuine photographic or hand-crafted structure."
        )
    elif ss > 0.15:
        findings.append(
            f"High structural stability variance ({ss:.4f}) suggests the image's "
            f"detail may be superficial and sensitive to noise perturbation, which "
            f"is sometimes observed in AI-generated outputs."
        )

    if not findings:
        findings.append(
            "The image metrics fall within typical ranges and do not show strong "
            "distinguishing characteristics in either direction."
        )

    # --- Limitations ---
    limitations = [
        "This analysis uses structural image metrics only and cannot detect "
        "semantic or contextual indicators of origin.",
        "The scoring model uses placeholder population statistics for Min-Max "
        "normalisation and t-test comparisons. These MUST be replaced with "
        "empirically measured values before production use.",
        "Artistic techniques, post-processing, compression artifacts, and image "
        "editing can significantly affect metric values.",
        "This system cannot distinguish between AI-assisted and fully AI-generated "
        "artwork with high confidence.",
        "Results should not be used as sole evidence in any legal, academic, or "
        "professional decision-making context.",
    ]

    # --- Human review recommendation ---
    if confidence < 40:
        recommendation = (
            "The confidence level is low. Human expert review is strongly "
            "recommended before drawing any conclusions about this artwork's origin."
        )
    elif assessment == "mixed_or_uncertain":
        recommendation = (
            "The analysis shows mixed signals. An expert review by someone familiar "
            "with the claimed medium and style would help clarify the assessment."
        )
    else:
        recommendation = (
            "While the analysis suggests a direction, human review is always "
            "recommended to consider context, provenance documentation, and artistic "
            "intent that structural analysis alone cannot capture."
        )

    return {
        "summary": summary,
        "keyFindings": findings,
        "limitations": limitations,
        "humanReviewRecommendation": recommendation,
    }


# ---------------------------------------------------------------------------
# Mock / fallback result
# ---------------------------------------------------------------------------


def _mock_analysis_result() -> dict:
    """
    Return a clearly-marked mock analysis result for use when the real
    analysis engine fails.

    This is NOT random — it returns fixed middle-ground values that clearly
    indicate the result is a fallback.
    """
    return {
        "metrics": {
            "fractalDimension": 0.0,
            "shannonEntropy": 0.0,
            "lacunarity": 0.0,
            "edgeDensity": 0.0,
            "localEntropyVariance": 0.0,
            "fourierSpectralSlope": 0.0,
            "waveletEnergy": 0.0,
            "patchComplexityVariance": 0.0,
            "localGlobalMismatch": 0.0,
            "scalePersistence": 0.0,
            "structuralStability": 0.0,
        },
        "scores": {
            "humanConsistency": 50.0,
            "aiConsistency": 50.0,
            "uncertainty": 100.0,
            "confidence": 10.0,
            "overallAssessment": "mixed_or_uncertain",
        },
        "explanation": {
            "summary": (
                "[FALLBACK] The analysis engine encountered an error processing this "
                "image. The results shown are placeholder values and do not reflect "
                "any actual analysis. Please retry or contact support."
            ),
            "keyFindings": [
                "Analysis could not be completed due to a processing error.",
                "All metric values are set to zero as placeholders.",
            ],
            "limitations": [
                "This is a fallback result and does not represent a real analysis.",
                "The image may be corrupted, in an unsupported format, or too small.",
            ],
            "humanReviewRecommendation": (
                "This result is a fallback due to an analysis error. Please try "
                "re-uploading the image or contact support for assistance."
            ),
        },
        "styleMetrics": None,
        "rawCurveData": None,
        "fitError": None,
        "scalingRange": None,
    }


# ---------------------------------------------------------------------------
# Main public API
# ---------------------------------------------------------------------------


def analyze_artwork(
    image_path: str,
    medium: str,
    declared_origin: str,
    style: str | None = None,
    subject: str | None = None,
) -> dict:
    """
    Analyze an artwork image and return a complete analysis report.

    This is the main entry point for the analysis engine. It:
    1. Preprocesses the image (load, alpha handling, resize, normalize).
    2. Computes 10 structural complexity metrics.
    3. Applies a placeholder heuristic scoring model.
    4. Generates a cautious natural-language explanation.

    If any step fails, returns a clearly-marked mock/fallback result.

    Args:
        image_path: Path to the uploaded image file.
        medium: Declared artistic medium (e.g., "oil", "digital_art").
        declared_origin: Declared origin (e.g., "human", "ai_generated").
        style: Optional style description.
        subject: Optional subject description.

    Returns:
        Dictionary with keys "metrics", "scores", and "explanation".
    """
    try:
        # Step 1: Preprocess
        gray, rgb = _preprocess_image(image_path)
        logger.info(
            "Preprocessed image: gray=%s, rgb=%s, range=[%.3f, %.3f]",
            gray.shape, rgb.shape, gray.min(), gray.max(),
        )

        # Step 2: Compute foundational metrics
        metrics = compute_all_metrics(gray)
        logger.info("Computed metrics: %s", {k: round(v, 4) for k, v in metrics.items()})

        # Step 2.5: PCA residual metrics (subtle AI artifact detection)
        try:
            residual_metrics = compute_residual_metrics(gray)
            metrics.update(residual_metrics)
            logger.info("Computed PCA residual metrics: %s", {
                k: round(v, 4) for k, v in residual_metrics.items()
            })
        except Exception as e:
            logger.warning("PCA residual metrics failed: %s", e)

        # Step 2.75: Minkowski functionals (phase-percolation analysis)
        raw_curve_data: dict | None = None
        try:
            mink_result = compute_minkowski_functionals(gray)
            # Extract scalar metrics into foundational metrics
            for key in ["minkowskiVolumeMax", "minkowskiBoundaryMax",
                        "eulerCharMin", "eulerCharMax", "percolationThreshold"]:
                metrics[key] = mink_result.get(key, 0.0)
            # Store curve data for rawCurveData
            curves = mink_result.get("curves", {})
            if curves:
                raw_curve_data = {"minkowski": curves}
            logger.info("Computed Minkowski functionals: volume_max=%.4f, euler_range=[%.4f, %.4f], percolation=%.4f",
                mink_result.get("minkowskiVolumeMax", 0.0),
                mink_result.get("eulerCharMin", 0.0),
                mink_result.get("eulerCharMax", 0.0),
                mink_result.get("percolationThreshold", 0.5),
            )
        except Exception as e:
            logger.warning("Minkowski functional computation failed: %s", e)

        # Step 3: Compute style-specific metrics (if module registered for this medium)
        style_metrics: dict[str, float] | None = None
        style_func = MEDIUM_TO_MODULE.get(medium)
        if style_func is not None:
            style_metrics = style_func(gray, rgb)
            logger.info("Computed style metrics for medium '%s': %s", medium, {
                k: round(v, 4) for k, v in style_metrics.items()
            })
        else:
            logger.info("No style module registered for medium '%s'; skipping.", medium)

        # Step 4: Score
        scores = _compute_scores(metrics, medium, declared_origin)
        logger.info("Computed scores: %s", scores)

        # Step 5: Explain
        explanation = _generate_explanation(
            metrics, scores, medium, declared_origin, style, subject
        )

        return {
            "metrics": metrics,
            "scores": scores,
            "explanation": explanation,
            "styleMetrics": style_metrics,
            "rawCurveData": raw_curve_data,
            "fitError": None,  # Populated by individual modules when applicable
            "scalingRange": None,  # Populated by individual modules when applicable
        }

    except Exception as e:
        logger.warning("Analysis engine failed for '%s': %s — falling back to mock result", image_path, e, exc_info=True)
        return _mock_analysis_result()
