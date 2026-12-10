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

_NEUTRAL_BAND = 0.05  # a metric within 0.05 of an even split counts as leaning neither way

# Shown on every verdict until a measured accuracy exists.
EXPERIMENTAL_PREFIX = "[EXPERIMENTAL, NOT VALIDATED] "


# ---------------------------------------------------------------------------
# Image preprocessing
# ---------------------------------------------------------------------------


def normalize_image_mode(img: Image.Image) -> Image.Image:
    """Return the image in L, LA, RGB or RGBA without losing its tonal range.

    Pillow's own convert() clips 16-bit and 32-bit grayscale (modes I;16, I, F) at
    255, so a 16-bit scan turns almost entirely white. Scale those to 8 bits instead.
    """
    if img.mode in ("L", "LA", "RGB", "RGBA"):
        return img
    if img.mode.startswith("I") or img.mode == "F":
        arr = np.asarray(img, dtype=np.float64)
        finite = arr[np.isfinite(arr)]
        lo = 0.0
        if img.mode == "F":
            hi = 1.0 if finite.size and 0.0 <= finite.min() and finite.max() <= 1.0 else None
        else:
            hi = 65535.0 if finite.size and 0.0 <= finite.min() and finite.max() <= 65535 else None
        if hi is None:  # unknown range: stretch what is there
            lo = float(finite.min()) if finite.size else 0.0
            hi = float(finite.max()) if finite.size else 1.0
        scaled = (np.nan_to_num(arr, nan=lo) - lo) / max(hi - lo, 1e-12) * 255.0
        return Image.fromarray(np.clip(np.rint(scaled), 0, 255).astype(np.uint8), mode="L")
    has_alpha = "A" in img.getbands() or "transparency" in img.info
    return img.convert("RGBA" if has_alpha else "RGB")


class AnalysisError(Exception):
    """Raised when the engine cannot analyse an image. Never turned into a fake report."""


class UnsuitableImageError(AnalysisError):
    """The image decoded fine but has nothing to measure (blank, pure noise, too small).

    Its message is written for the person who uploaded it and is safe to show them.
    """


# Smallest side, in pixels, that the metrics can say anything about.
MIN_IMAGE_SIDE = 64


def _preprocess_image(source: "str | Image.Image") -> tuple[np.ndarray, np.ndarray]:
    """
    Load and preprocess an image for analysis.

    Steps:
    1. Open image safely via Pillow (or take an already decoded image).
    2. Bring any mode (incl. 16-bit grayscale) to L/LA/RGB/RGBA without clipping.
    3. Handle alpha channels by compositing onto white background.
    4. Resize to 512x512 with high-quality resampling.
    5. Build RGB float64 array in [0, 1] and grayscale (luminance) in [0, 1].

    Returns:
        Tuple of (gray, rgb):
            gray — 2D numpy array of float64 values in [0, 1], shape (512, 512).
            rgb  — 3D numpy array of float64 values in [0, 1], shape (512, 512, 3).

    Raises:
        ValueError: If the image cannot be loaded or processed.
        UnsuitableImageError: If the image is too small to measure.
    """
    if isinstance(source, Image.Image):
        img = source
    else:
        try:
            img = Image.open(source)
            img.load()  # Force full load to catch truncated images
        except Exception as e:
            raise ValueError(f"Failed to load image: {e}") from e

    if min(img.size) < MIN_IMAGE_SIDE:
        raise UnsuitableImageError(
            f"The image is too small to analyse ({img.size[0]}x{img.size[1]} pixels). "
            f"Each side must be at least {MIN_IMAGE_SIDE} pixels."
        )

    img = normalize_image_mode(img)

    # Handle alpha channel: composite onto white background
    if img.mode in ("RGBA", "LA"):
        img = img.convert("RGBA")
        background = Image.new("RGBA", img.size, (255, 255, 255, 255))
        background.paste(img, mask=img.split()[3])
        img = background.convert("RGB")
    elif img.mode != "RGB":
        img = img.convert("RGB")

    # Blank/noise check before resizing: upscaling a small noise image smooths it
    # into something that no longer looks like noise.
    probe = img.convert("L")
    probe.thumbnail(ANALYSIS_SIZE, Image.Resampling.BOX)  # only ever shrinks
    _check_measurable(np.asarray(probe, dtype=np.float64) / 255.0)

    # Resize to analysis size
    img = img.resize(ANALYSIS_SIZE, Image.Resampling.LANCZOS)

    # RGB float64 array in [0, 1]
    rgb_array = np.array(img, dtype=np.float64) / 255.0

    # Grayscale (luminance), float64 in [0, 1]
    gray_array = np.array(img.convert("L"), dtype=np.float64) / 255.0

    return gray_array, rgb_array


# Below this spread of grey levels (about half of one 8-bit step) the image is effectively one flat tone.
_FLAT_STD = 0.002
# Spectral flatness (geometric / arithmetic mean of the power spectrum): about 0.56 for
# white noise, under 0.45 for anything with structure, even dithered or very grainy images.
_NOISE_FLATNESS = 0.5


def _spectral_flatness(gray: np.ndarray) -> float:
    power = np.abs(np.fft.fft2(gray - gray.mean())) ** 2
    power = power.ravel()[1:] + 1e-20  # drop the DC term
    return float(np.exp(np.mean(np.log(power))) / np.mean(power))


def _check_measurable(gray: np.ndarray) -> None:
    """Refuse images the metrics cannot honestly score: blank pages and pure random noise.

    Without this they get a confident-looking mid grade (blank page and static both
    scored about 5.2), which says nothing about who made them.
    """
    if float(gray.std()) < _FLAT_STD:
        raise UnsuitableImageError(
            "The image is blank or a single flat colour, so there is no structure to "
            "measure. No grade was given."
        )
    if _spectral_flatness(gray) > _NOISE_FLATNESS:
        raise UnsuitableImageError(
            "The image looks like random noise (no structure at any scale), "
            "which these measurements cannot grade. No grade was given."
        )


# ---------------------------------------------------------------------------
# Scoring model — Min-Max normalisation + distance to reference profiles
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

# Reference profiles for the standardized distance.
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


def _standardized_distance(sample_value: float, pop_mean: float, pop_std: float) -> float:
    """Signed distance of one value from a reference mean, in reference standard deviations.

    This is a z-score against hand-set placeholder references, not a hypothesis
    test: one image is not a sample, so no p-value or significance is implied.
    """
    if pop_std <= 0:
        return 0.0
    return float((sample_value - pop_mean) / pop_std)


def _metric_human_signal(name: str, norm_val: float) -> float:
    """How much closer one normalised metric is to the human profile than the AI one.

    0 = sits on the AI reference, 1 = sits on the human reference, 0.5 = equally close.
    Distances are in each reference's standard deviations.
    """
    h_mean, h_std = _HUMAN_POPULATION[name]
    a_mean, a_std = _AI_POPULATION[name]
    human_distance = abs(_standardized_distance(norm_val, h_mean, h_std))
    ai_distance = abs(_standardized_distance(norm_val, a_mean, a_std))
    return ai_distance / (human_distance + ai_distance + 1e-9)


def _metric_agreement(signals: list[float], weights: list[float], overall: float) -> float:
    """Weighted share of metrics leaning the same way as the overall score (0-1).

    A metric within the neutral band of 0.5 leans neither way and does not agree.
    """
    direction = np.sign(overall - 0.5)
    total = sum(weights) or 1.0
    if direction == 0:
        return 0.0
    agree = sum(
        w for s, w in zip(signals, weights)
        if abs(s - 0.5) >= _NEUTRAL_BAND and np.sign(s - 0.5) == direction
    )
    return float(agree / total)


def _compute_scores(metrics: dict[str, float], medium: str, declared_origin: str) -> dict:
    """
    Compute provenance scores from structural metrics using Min-Max
    normalisation and a distance-to-reference-profile composite.

    EXPERIMENTAL: no accuracy has been measured. "confidence" is a signal
    strength score (distance from 50/50 plus metric agreement, clamped to
    10-90), NOT a calibrated probability of being correct.

    ============================================================================
    STATISTICAL SCORING MODEL
    ============================================================================
    This replaces the earlier hand-tuned heuristic with two principled steps:

    1. **Min-Max Normalisation**  — each raw metric is scaled to [0, 1]
       using population-derived bounds:  X_norm = (X − X_min) / (X_max − X_min).

    2. **Standardized distance**  — for each normalised metric, a z-score
       distance to the "human" and "AI" reference profiles. Each metric votes
       by how much closer it is to the human profile; votes are weighted.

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

    # --- Step 2: Standardized distance per metric -----------------------------------
    t_human_scores: list[float] = [_metric_human_signal(name, normalised[name]) for name in _METRIC_BOUNDS]
    weight_list: list[float] = [_METRIC_WEIGHTS.get(name, 0.0) for name in _METRIC_BOUNDS]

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

    # Signal strength: 70% distance from 50/50, 30% agreement (the weighted share of
    # metrics that lean the same way as the overall score). It used to use the spread
    # of the signals, which rose when the metrics disagreed: backwards.
    agreement = _metric_agreement(t_human_scores, weight_list, human_raw)
    confidence_raw = (1.0 - uncertainty / 100.0) * 0.7 + agreement * 0.3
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
            f"The signal strength score is {confidence:.0f} out of 100 (not a probability). "
            f"This analysis is based on structural metrics only and should not be "
            f"interpreted as definitive proof of origin."
        )
    elif assessment == "structurally_consistent_with_ai":
        summary = (
            f"The structural analysis of this {medium.replace('_', ' ')} artwork suggests "
            f"patterns that are more consistent with AI-generated imagery. "
            f"The signal strength score is {confidence:.0f} out of 100 (not a probability). "
            f"This analysis is based on structural metrics only and should not be "
            f"interpreted as definitive proof of origin."
        )
    else:
        summary = (
            f"The structural analysis of this {medium.replace('_', ' ')} artwork shows "
            f"mixed signals that do not clearly align with either human-created or "
            f"AI-generated patterns. The signal strength score is low ({confidence:.0f} out of 100). "
            f"Human review is strongly recommended."
        )

    summary = EXPERIMENTAL_PREFIX + summary

    # --- Key findings ---
    findings = []

    fd = metrics.get("fractalDimension", 0)
    if fd > 1.4:
        findings.append(
            f"The fractal dimension ({fd:.2f}) suggests multi-scale structural "
            f"complexity. The placeholder references put this nearer the human-made profile."
        )
    elif fd < 1.2:
        findings.append(
            f"The fractal dimension ({fd:.2f}) is relatively low, which may indicate "
            f"smoother, less self-similar structure. Smooth hand-made work (airbrush, "
            f"soft gradients) can score this way too."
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
            f"distribution. The placeholder references treat this as leaning human-made."
        )
    elif lev < 0.1:
        findings.append(
            f"Low local entropy variance ({lev:.3f}) indicates uniform complexity "
            f"distribution across the image. The placeholder references treat this as "
            f"leaning AI, but flat or minimal hand-made work can look the same."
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
            f"natural scenes. Many AI images fall in this range too."
        )

    ss = metrics.get("structuralStability", 0)
    if ss < 0.05:
        findings.append(
            f"Low structural stability variance ({ss:.4f}) indicates the image's "
            f"information content barely changes when slight noise is added."
        )
    elif ss > 0.15:
        findings.append(
            f"High structural stability variance ({ss:.4f}) suggests the image's "
            f"information content shifts noticeably when slight noise is added."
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
        "EXPERIMENTAL: the scoring model uses hand-set placeholder reference "
        "values and its accuracy has not been measured. Do not rely on the "
        "verdict, and do not use it to accuse anyone of using AI.",
        "The signal strength score is not a probability that the verdict is correct.",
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
            "The signal strength is low. Human expert review is strongly "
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
# Score breakdown and 1.0-10.0 grade
# ---------------------------------------------------------------------------

# Plain-language name and description of each scored metric.
_METRIC_INFO: dict[str, tuple[str, str]] = {
    "fractalDimension": (
        "Fractal dimension",
        "How much edge detail keeps repeating as you zoom in and out.",
    ),
    "shannonEntropy": (
        "Tonal variety",
        "How many different brightness levels the image uses, and how evenly.",
    ),
    "lacunarity": (
        "Lacunarity (gappiness)",
        "How clumped or gappy the light and dark areas are.",
    ),
    "edgeDensity": (
        "Edge density",
        "What share of the image is made of edges and outlines.",
    ),
    "localEntropyVariance": (
        "Detail variation between regions",
        "How much the amount of detail changes from one part of the image to another.",
    ),
    "fourierSpectralSlope": (
        "Frequency balance",
        "How quickly fine detail fades compared with large shapes. Natural scenes sit near -2.",
    ),
    "waveletEnergy": (
        "Fine texture energy",
        "How much of the image's energy is in fine texture rather than smooth areas.",
    ),
    "patchComplexityVariance": (
        "Patch complexity variation",
        "How different small squares of the image are from each other in complexity.",
    ),
    "localGlobalMismatch": (
        "Local versus whole-image mismatch",
        "How much small regions differ in complexity from the image as a whole.",
    ),
    "scalePersistence": (
        "Structure across blur levels",
        "How well the edges survive when the image is progressively blurred.",
    ),
    "structuralStability": (
        "Noise sensitivity",
        "How much the image's information content wobbles when tiny noise is added.",
    ),
}

# Grade bands, keyed on human consistency so they line up with the verdict
# thresholds (60% human or 60% AI). (min human consistency, id, label, meaning)
GRADE_BANDS: list[tuple[float, str, str, str]] = [
    (80.0, "strongly_human_like", "Strongly human-like",
     "Almost every measurement fits the human reference better than the AI one."),
    (60.0, "leans_human_like", "Leans human-like",
     "More measurements fit the human reference, but several point the other way."),
    (40.0 + 1e-9, "inconclusive", "Inconclusive",
     "The measurements are split. The image does not clearly fit either reference."),
    (20.0 + 1e-9, "leans_ai_like", "Leans AI-like",
     "More measurements fit the AI reference, but several point the other way."),
    (0.0, "strongly_ai_like", "Strongly AI-like",
     "Almost every measurement fits the AI reference better than the human one."),
]

GRADE_SCALE_TEXT = (
    "1.0 to 10.0. 10.0 means the image's structure fits the human-made reference on "
    "every measurement, 1.0 means it fits the AI-generated reference on every "
    "measurement, and 5.5 is an even split. It is a rescaling of human consistency "
    "(grade = 1 + 9 x human consistency / 100), not a quality rating and not a "
    "probability. EXPERIMENTAL: the references are hand-set placeholders and the "
    "grade's accuracy has not been measured."
)



def grade_from_human_consistency(human_consistency: float) -> float:
    """Map human consistency (0-100) to the 1.0-10.0 grade."""
    return round(1.0 + 9.0 * human_consistency / 100.0, 1)


def grade_band(human_consistency: float) -> tuple[str, str, str]:
    """Return (id, label, meaning) of the grade band for a human consistency."""
    for threshold, band_id, label, meaning in GRADE_BANDS:
        if human_consistency >= threshold:
            return band_id, label, meaning
    return GRADE_BANDS[-1][1:]


def _fmt(v: float) -> str:
    """Plain decimal for readers: no scientific notation, no trailing zeros."""
    text = f"{v:.3f}" if abs(v) < 10 else f"{v:.1f}"
    text = text.rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _build_breakdown(metrics: dict[str, float], scores: dict) -> dict:
    """Explain the grade: each metric's contribution, direction and reason in plain words.

    Contributions are exact: 5.5 + sum(gradeImpact) equals the unrounded grade.
    """
    total_weight = sum(_METRIC_WEIGHTS.values()) or 1.0
    items = []
    for name, (vmin, vmax) in _METRIC_BOUNDS.items():
        raw = float(metrics.get(name, 0.0))
        norm = _min_max_normalize(raw, vmin, vmax)
        signal = _metric_human_signal(name, norm)
        weight = _METRIC_WEIGHTS.get(name, 0.0) / total_weight
        impact = 9.0 * weight * (signal - 0.5)
        human_ref = vmin + _HUMAN_POPULATION[name][0] * (vmax - vmin)
        ai_ref = vmin + _AI_POPULATION[name][0] * (vmax - vmin)
        label, what = _METRIC_INFO[name]

        if signal >= 0.5 + _NEUTRAL_BAND:
            leans = "human"
            reason = (f"This image's value ({_fmt(raw)}) fits the typical human-made value "
                      f"({_fmt(human_ref)}) better than the typical AI value ({_fmt(ai_ref)}), "
                      f"so it raised the grade by {impact:.2f}.")
        elif signal <= 0.5 - _NEUTRAL_BAND:
            leans = "ai"
            reason = (f"This image's value ({_fmt(raw)}) fits the typical AI value "
                      f"({_fmt(ai_ref)}) better than the typical human-made value "
                      f"({_fmt(human_ref)}), so it lowered the grade by {abs(impact):.2f}.")
        else:
            leans = "neither"
            reason = (f"This image's value ({_fmt(raw)}) sits about as close to the human-made "
                      f"value ({_fmt(human_ref)}) as to the AI value ({_fmt(ai_ref)}), "
                      f"so it barely moved the grade ({impact:+.2f}).")
        if raw < vmin or raw > vmax:
            reason += (f" The value is outside the expected range ({_fmt(vmin)} to "
                       f"{_fmt(vmax)}), so it was treated as the nearest end of that range.")

        items.append({
            "key": name,
            "label": label,
            "whatItMeasures": what,
            "value": round(raw, 4),
            "humanReference": round(human_ref, 4),
            "aiReference": round(ai_ref, 4),
            "weightPercent": round(weight * 100, 1),
            "humanSignal": round(signal * 100, 1),
            "leansToward": leans,
            "gradeImpact": round(impact, 3),
            "reason": reason,
        })
    items.sort(key=lambda i: abs(i["gradeImpact"]), reverse=True)

    hc = scores["humanConsistency"]
    ai = scores["aiConsistency"]
    conf = scores["confidence"]
    grade = grade_from_human_consistency(hc)
    band_id, band_label, band_meaning = grade_band(hc)

    n_human = sum(i["leansToward"] == "human" for i in items)
    n_ai = sum(i["leansToward"] == "ai" for i in items)
    n_neither = len(items) - n_human - n_ai
    up = [i["label"].lower() for i in items if i["gradeImpact"] > 0][:2]
    down = [i["label"].lower() for i in items if i["gradeImpact"] < 0][:2]

    summary = (f"Grade {grade:.1f} out of 10 ({band_label}). {band_meaning} "
               f"{n_human} of {len(items)} measurements leaned human-made, {n_ai} leaned AI"
               + (f" and {n_neither} leaned neither way. " if n_neither else ". "))
    if up:
        summary += f"The biggest pushes toward human-made came from {' and '.join(up)}. "
    if down:
        summary += f"The biggest pushes toward AI came from {' and '.join(down)}. "
    summary += ("The reference values are hand-set placeholders, not measured from real "
                "artwork, so treat this grade as an experiment, not evidence.")

    assessment = scores["overallAssessment"]
    if assessment == "structurally_consistent_with_human":
        verdict = (f"The verdict is 'consistent with human-made' because human consistency "
                   f"({hc:.1f}%) is at least 60% and signal strength ({conf:.0f}) is at least 30.")
    elif assessment == "structurally_consistent_with_ai":
        verdict = (f"The verdict is 'consistent with AI' because AI consistency ({ai:.1f}%) "
                   f"is at least 60% and signal strength ({conf:.0f}) is at least 30.")
    elif max(hc, ai) >= 60:
        side = "human-made" if hc >= 60 else "AI"
        verdict = (f"The grade leans {side}, but signal strength ({conf:.0f}) is under 30, "
                   f"so the verdict stays 'mixed or uncertain'.")
    else:
        verdict = (f"The verdict is 'mixed or uncertain' because neither human consistency "
                   f"({hc:.1f}%) nor AI consistency ({ai:.1f}%) reached 60%.")

    signal_text = (
        f"Signal strength is {conf:.0f} out of 100 (clamped to 10-90). 70% of it comes from "
        f"how far the score is from an even 50/50 split, and 30% from how many of the "
        f"{len(items)} measurements (by weight) lean the same way as the overall score. "
        f"It is not a probability that "
        f"the verdict is right: no accuracy has been measured."
    )

    return {
        "grade": grade,
        "gradeBand": band_id,
        "gradeLabel": band_label,
        "gradeMeaning": band_meaning,
        "gradeScale": GRADE_SCALE_TEXT,
        "experimental": True,
        "summary": summary,
        "verdictReasoning": verdict,
        "signalStrengthReasoning": signal_text,
        "metrics": items,
        "notScored": (
            "PCA residual, Minkowski and medium-specific style measurements are shown in "
            "the report for reference but do not affect the grade or the verdict."
        ),
    }


# ---------------------------------------------------------------------------
# Main public API
# ---------------------------------------------------------------------------


def analyze_artwork(
    image_path: "str | Image.Image",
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

    If any step fails, raises AnalysisError (no placeholder result is produced).

    Args:
        image_path: Path to the uploaded image file, or an already decoded image.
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
            "breakdown": _build_breakdown(metrics, scores),
        }

    except AnalysisError:
        raise
    except Exception as e:
        logger.warning("Analysis engine failed: %s", e, exc_info=True)
        raise AnalysisError(str(e)) from e
