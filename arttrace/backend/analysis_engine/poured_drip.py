"""
ArtTrace Module B — Poured, Drip, and Fluid-Dynamic Abstract Art.

Computes 5 metrics focused on fluid mechanics, gravity-driven instability,
and spatial heterogeneity (e.g., Pollock drip paintings):

1. Bi-Fractal Scale Break Threshold: $L_T$
2. Fine-to-Coarse Scaling Deviation Variance: $s_d$
3. Color-Space Box-Counting Fractal Dimension: $D_{color}$ (derived from $N(\epsilon) \propto \epsilon^{-D}$)
4. Multi-Scale Compositional Score (CS)
5. Gliding-Box Lacunarity: Calculates structural gap distributions using color-weighted variants.
   the colour-weighted variant)
"""

from __future__ import annotations

import logging

import numpy as np
from scipy import stats

from analysis_engine.style_base import (
    build_integral_image,
    log_log_regression,
    register_module,
    safe_metric,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _box_counting_curve(binary: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Compute (sizes, counts) for box-counting on a binary image.

    Uses an integral image for O(1) box-sum queries.  Returns arrays of
    box sizes and the corresponding number of non-empty boxes.
    """
    h, w = binary.shape
    min_dim = min(h, w)

    integral = build_integral_image(binary)

    sizes_list: list[int] = []
    counts_list: list[int] = []

    s = 2
    while s <= min_dim // 2:
        y_starts = np.arange(0, h - s + 1, s)
        x_starts = np.arange(0, w - s + 1, s)
        y1, x1 = np.meshgrid(y_starts, x_starts, indexing="ij")
        y2 = y1 + s
        x2 = x1 + s

        box_sums = (
            integral[y2, x2]
            - integral[y1, x2]
            - integral[y2, x1]
            + integral[y1, x1]
        )
        count = int(np.count_nonzero(box_sums))
        if count > 0:
            sizes_list.append(s)
            counts_list.append(count)
        s *= 2

    return np.array(sizes_list, dtype=np.float64), np.array(counts_list, dtype=np.float64)


# ---------------------------------------------------------------------------
# Public metric functions
# ---------------------------------------------------------------------------


@safe_metric
def compute_bi_fractal_scale_break(gray: np.ndarray) -> float:
    """Detect the bi-fractal scale-break threshold $L_T$.

    Poured art exhibits two distinct fractal regimes: fine-scale dripping
    (D_D) and coarse-scale artist motion (D_A).  We fit a piecewise linear
    model to the log-log box-counting curve and find the break point that
    minimises the total residual.

    Returns $L_T$ (the scale at which the break occurs), normalised by image
    size.  Returns 0.0 if no clear break is found.
    """
    from analysis_engine.metrics import _get_binary_map

    binary = _get_binary_map(gray)
    sizes, counts = _box_counting_curve(binary)

    if len(sizes) < 4:
        return 0.0

    log_s = np.log(1.0 / sizes)
    log_n = np.log(counts.astype(np.float64).clip(min=1))

    # Try every interior point as a break candidate
    best_break = 0
    best_residual = np.inf

    for bp in range(2, len(log_s) - 1):
        # Fit two lines
        s1, _, r1, _, _ = stats.linregress(log_s[:bp], log_n[:bp])
        s2, _, r2, _, _ = stats.linregress(log_s[bp:], log_n[bp:])

        # Total residual
        pred1 = s1 * log_s[:bp] + (log_n[0] - s1 * log_s[0])
        pred2 = s2 * log_s[bp:] + (log_n[bp] - s2 * log_s[bp])
        res = np.sum((log_n[:bp] - pred1) ** 2) + np.sum((log_n[bp:] - pred2) ** 2)

        if res < best_residual:
            best_residual = res
            best_break = bp

    if best_break == 0:
        return 0.0

    # Return normalised break scale
    min_dim = min(gray.shape)
    return float(sizes[best_break] / min_dim)


@safe_metric
def compute_scaling_deviation_variance(gray: np.ndarray) -> float:
    """Compute fine-to-coarse scaling deviation variance $s_d$.

    $$s_d = \sqrt{\frac{1}{M} \sum \text{deviation}_i^2}$$ where deviations are residuals
    from the ideal linear log-log box-counting fit.

    Higher $s_d$ indicates structured, physically-motivated deviations from
    pure mathematical fractals — characteristic of real poured art.
    """
    from analysis_engine.metrics import _get_binary_map

    binary = _get_binary_map(gray)
    sizes, counts = _box_counting_curve(binary)

    if len(sizes) < 3:
        return 0.0

    log_s = np.log(1.0 / sizes)
    log_n = np.log(counts.astype(np.float64).clip(min=1))

    # Fit ideal linear model
    slope, intercept, _, _, _ = stats.linregress(log_s, log_n)
    predicted = slope * log_s + intercept
    deviations = log_n - predicted

    # $s_d$ = RMS deviation
    return float(np.sqrt(np.mean(deviations ** 2)))


@safe_metric
def compute_color_space_fractal_dim(gray: np.ndarray, rgb: np.ndarray) -> float:
    """Compute Color-Space Box-Counting Fractal Dimension $D_{color}$.

    Derived from $$N(\epsilon) \propto \epsilon^{-D_{color}}$$

    Operates on the unique colours present in the image, treated as
    points in the [0,1]³ colour cube.  Uses box-counting in 3D.
    """
    # Quantise to reduce memory: map each channel to [0, 63]
    rgb_q = (rgb * 63).astype(np.uint8)
    h, w, _ = rgb_q.shape
    # Flatten to set of unique 3D points
    flat = rgb_q.reshape(-1, 3)
    unique_colors = np.unique(flat, axis=0).astype(np.float64) / 63.0

    if len(unique_colors) < 10:
        return 0.0

    # 3D box-counting
    sizes_list: list[int] = []
    counts_list: list[int] = []

    for n_bins in [4, 8, 16, 32, 64]:
        # Bin each dimension
        bins = np.floor(unique_colors * n_bins).astype(int)
        bins = np.clip(bins, 0, n_bins - 1)
        # Count unique occupied bins
        occupied = set(map(tuple, bins))
        sizes_list.append(n_bins)
        counts_list.append(len(occupied))

    sizes_arr = np.array(sizes_list, dtype=np.float64)
    counts_arr = np.array(counts_list, dtype=np.float64)

    slope, _ = log_log_regression(sizes_arr, counts_arr)
    return abs(slope)  # D_color is positive


@safe_metric
def compute_multi_scale_compositional_score(gray: np.ndarray) -> float:
    """Compute the multi-scale compositional score.

    CS = (C × (1 − σ_stability)) / Λ(L)

    Where C is the fractal complexity (Shannon entropy normalised),
    σ_stability is the structural stability, and Λ is the lacunarity.

    Integrates information from foundational metrics already computed.
    We re-compute a lightweight version here for self-containment.
    """
    from analysis_engine.metrics import (
        _histogram_entropy,
        compute_lacunarity,
        compute_structural_stability,
    )

    # C = normalised Shannon entropy (max 8 bits)
    c = _histogram_entropy(gray) / 8.0

    # σ_stability
    sigma = compute_structural_stability(gray)

    # Λ = lacunarity
    lac = compute_lacunarity(gray)
    if lac <= 0:
        lac = 1.0

    cs = (c * (1.0 - sigma)) / lac
    return float(cs)


@safe_metric
def compute_color_weighted_lacunarity(gray: np.ndarray, rgb: np.ndarray) -> float:
    """Compute lacunarity weighted by colour channel variance.

    For poured art, each colour layer (drip colour) has its own spatial
    distribution.  We compute lacunarity per channel and return the
    variance across channels — higher = more heterogeneous layering.
    """
    from analysis_engine.metrics import compute_lacunarity

    channel_lacs: list[float] = []
    for c in range(3):
        lac = compute_lacunarity(rgb[:, :, c])
        channel_lacs.append(lac)

    if len(channel_lacs) < 2:
        return 0.0
    return float(np.var(channel_lacs))


# ---------------------------------------------------------------------------
# Module entry point
# ---------------------------------------------------------------------------


def compute_style_metrics(gray: np.ndarray, rgb: np.ndarray) -> dict[str, float]:
    """Compute all 5 poured/drip art style metrics.

    Args:
        gray: 2D float64 array in [0, 1], shape (512, 512).
        rgb:  3D float64 array in [0, 1], shape (512, 512, 3).

    Returns:
        Dictionary of metric name → value.
    """
    return {
        "biFractalScaleBreak": compute_bi_fractal_scale_break(gray),
        "scalingDeviationVariance": compute_scaling_deviation_variance(gray),
        "colorSpaceFractalDim": compute_color_space_fractal_dim(gray, rgb),
        "multiScaleCompositionalScore": compute_multi_scale_compositional_score(gray),
        "colorWeightedLacunarity": compute_color_weighted_lacunarity(gray, rgb),
    }


# Register for mixed_media medium
register_module(["mixed_media"], compute_style_metrics)
