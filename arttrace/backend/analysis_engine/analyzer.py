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

logger = logging.getLogger(__name__)

# Target size for analysis (width, height)
ANALYSIS_SIZE = (512, 512)


# ---------------------------------------------------------------------------
# Image preprocessing
# ---------------------------------------------------------------------------


def _preprocess_image(image_path: str) -> np.ndarray:
    """
    Load and preprocess an image for analysis.

    Steps:
    1. Open image safely via Pillow.
    2. Handle alpha channels by compositing onto white background.
    3. Convert to RGB.
    4. Resize to 512x512 with high-quality resampling.
    5. Convert to grayscale (luminance).
    6. Normalize intensity to [0.0, 1.0] float64.

    Args:
        image_path: Path to the image file on disk.

    Returns:
        2D numpy array of float64 values in [0, 1], shape (512, 512).

    Raises:
        ValueError: If the image cannot be loaded or processed.
    """
    try:
        img = Image.open(image_path)
        img.load()  # Force full load to catch truncated images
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

    # Convert to grayscale (luminance)
    img_gray = img.convert("L")

    # Convert to numpy float64 normalized to [0, 1]
    gray_array = np.array(img_gray, dtype=np.float64) / 255.0

    return gray_array


# ---------------------------------------------------------------------------
# Placeholder heuristic scoring model
# ---------------------------------------------------------------------------


def _compute_scores(metrics: dict[str, float], medium: str, declared_origin: str) -> dict:
    """
    Compute provenance scores from structural metrics.

    ============================================================================
    PLACEHOLDER HEURISTIC — NOT SCIENTIFICALLY VALIDATED
    ============================================================================
    This function uses hand-tuned thresholds and weights to map image metrics
    to human/AI consistency scores. It is a transparent placeholder designed
    to produce plausible outputs for development.

    TODO(ML_TEAM): Replace with a trained, validated classification model (e.g., a
    logistic regression, random forest, or neural network trained on a curated
    dataset of known human and AI artworks with ground-truth labels).
    ============================================================================

    Heuristic rationale (approximate, not validated):
    - Higher fractal dimension → more consistent with human art
    - Higher entropy → complex, but could be either
    - Higher lacunarity → more heterogeneous, slightly more human-consistent
    - Higher edge density variance (patch complexity variance) → more human
    - Steeper spectral slope (closer to -2) → more natural/human
    - Higher wavelet energy → more detail, slightly more human
    - Higher local-global mismatch → potentially more AI (uniform local patterns)
    - Higher scale persistence → more robust structure, more human-consistent
    """

    # Extract individual metrics
    fd = metrics.get("fractalDimension", 1.5)
    entropy = metrics.get("shannonEntropy", 5.0)
    lac = metrics.get("lacunarity", 1.5)
    ed = metrics.get("edgeDensity", 0.1)
    lev = metrics.get("localEntropyVariance", 0.5)
    fss = metrics.get("fourierSpectralSlope", -2.0)
    we = metrics.get("waveletEnergy", 0.5)
    pcv = metrics.get("patchComplexityVariance", 0.1)
    lgm = metrics.get("localGlobalMismatch", 0.1)
    sp = metrics.get("scalePersistence", 0.5)

    # --- Compute individual signal scores (0-1 range, higher = more human-like) ---

    # Fractal dimension: human art tends toward 1.3-1.8; AI tends to extremes
    fd_signal = 1.0 - abs(fd - 1.55) / 0.55  # Peak at 1.55

    # Shannon entropy: moderate entropy is common; very low or very high is unusual
    ent_signal = 1.0 - abs(entropy - 6.0) / 4.0  # Peak around 6.0

    # Lacunarity: higher = more heterogeneous = slightly more human
    lac_signal = min(lac / 3.0, 1.0)

    # Edge density: moderate range typical of detailed art
    ed_signal = 1.0 - abs(ed - 0.12) / 0.15

    # Local entropy variance: higher = uneven complexity = more human
    lev_signal = min(lev / 2.0, 1.0)

    # Spectral slope: natural images ~-2.0; AI may deviate
    fss_signal = 1.0 - abs(fss - (-2.0)) / 2.0

    # Wavelet energy: higher detail energy = more textured
    we_signal = min(we / 0.8, 1.0)

    # Patch complexity variance: higher = more uneven = more human
    pcv_signal = min(pcv / 0.15, 1.0)

    # Local-global mismatch: lower = more coherent = more human
    lgm_signal = 1.0 - min(lgm / 0.5, 1.0)

    # Scale persistence: higher = structure survives blur = more human
    sp_signal = max(sp, 0.0)

    # Clamp all signals to [0, 1]
    signals = [
        fd_signal,
        ent_signal,
        lac_signal,
        ed_signal,
        lev_signal,
        fss_signal,
        we_signal,
        pcv_signal,
        lgm_signal,
        sp_signal,
    ]
    signals = [max(0.0, min(1.0, s)) for s in signals]

    # Weighted average for human consistency
    weights = [0.15, 0.10, 0.08, 0.08, 0.12, 0.12, 0.10, 0.10, 0.08, 0.07]
    human_raw = sum(s * w for s, w in zip(signals, weights, strict=False)) / sum(weights)

    # Scale to 0-100
    human_consistency = round(human_raw * 100, 1)
    ai_consistency = round((1.0 - human_raw) * 100, 1)

    # Uncertainty: higher when scores are close to 50/50
    uncertainty = round((1.0 - abs(human_raw - 0.5) * 2) * 100, 1)

    # Confidence: inverse of uncertainty, also penalized if metrics are at extremes
    signal_spread = float(np.std(signals))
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

    if not findings:
        findings.append(
            "The image metrics fall within typical ranges and do not show strong "
            "distinguishing characteristics in either direction."
        )

    # --- Limitations ---
    limitations = [
        "This analysis uses structural image metrics only and cannot detect "
        "semantic or contextual indicators of origin.",
        "The scoring model is a placeholder heuristic and has not been validated "
        "against a ground-truth dataset. Results should be treated as preliminary.",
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
        gray = _preprocess_image(image_path)
        logger.info(
            "Preprocessed image: shape=%s, range=[%.3f, %.3f]", gray.shape, gray.min(), gray.max()
        )

        # Step 2: Compute metrics
        metrics = compute_all_metrics(gray)
        logger.info("Computed metrics: %s", {k: round(v, 4) for k, v in metrics.items()})

        # Step 3: Score
        scores = _compute_scores(metrics, medium, declared_origin)
        logger.info("Computed scores: %s", scores)

        # Step 4: Explain
        explanation = _generate_explanation(
            metrics, scores, medium, declared_origin, style, subject
        )

        return {
            "metrics": metrics,
            "scores": scores,
            "explanation": explanation,
        }

    except Exception as e:
        logger.error("Analysis engine failed for '%s': %s", image_path, e, exc_info=True)
        return _mock_analysis_result()
