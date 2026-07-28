"""
ArtTrace Module C — Sketches, Drawings, and Line-Based Art.

Computes 5 metrics focused on biomechanical constraints, physical friction,
muscle tremor, and stroke overlap:

1. Richardson's Ruler Dimension (contour roughness)
2. Mass-Radius Growth Scaling Exponent D_f
3. Sholl-Type Cumulative Intersection Scaling D_branch
4. Normalised Perimeter Index (NPI)
5. Hurst Exponent via R/S Analysis (trace fractal dimension D = 2 − H)
"""

from __future__ import annotations

import logging

import numpy as np
from scipy import ndimage, stats

from analysis_engine.style_base import log_log_regression, register_module, safe_metric

logger = logging.getLogger(__name__)

# Try importing skimage for contour finding
try:
    from skimage.measure import find_contours

    _HAS_SKIMAGE_MEASURE = True
except ImportError:
    _HAS_SKIMAGE_MEASURE = False
    logger.info("skimage.measure not available; sketch metrics will use fallbacks.")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _extract_contours(gray: np.ndarray, level: float = 0.5) -> list[np.ndarray]:
    """Extract contours from a grayscale image at the given intensity level."""
    if _HAS_SKIMAGE_MEASURE:
        return find_contours(gray, level=level)
    else:
        # Basic fallback: threshold and find edges with Sobel
        binary = (gray > level).astype(np.float64)
        sx = ndimage.sobel(binary, axis=0)
        sy = ndimage.sobel(binary, axis=1)
        edges = np.hypot(sx, sy) > 0.5
        # Return edge pixel coordinates as a single "contour"
        coords = np.argwhere(edges)
        return [coords] if len(coords) > 10 else []


def _contour_length(contour: np.ndarray) -> float:
    """Compute the total Euclidean length of a contour (ordered point list)."""
    if len(contour) < 2:
        return 0.0
    diffs = np.diff(contour, axis=0)
    return float(np.sum(np.sqrt(np.sum(diffs ** 2, axis=1))))


def _contour_length_at_step(contour: np.ndarray, step: int) -> float:
    """Measure contour length using ruler of given step size.

    Subsamples the contour at every ``step`` points and sums the
    straight-line distances between successive subsampled points.
    """
    if len(contour) < step + 1:
        return 0.0
    subsampled = contour[::step]
    return _contour_length(subsampled)


# ---------------------------------------------------------------------------
# Public metric functions
# ---------------------------------------------------------------------------


@safe_metric
def compute_richardson_ruler_dimension(gray: np.ndarray) -> float:
    """Measure contour roughness via Richardson's ruler equation.

    log L(s) = (1 − D) log(s) + b

    L(s) is the contour length measured with ruler of step s.
    The fractal dimension D is recovered from the slope:
        slope = (1 − D)  →  D = 1 − slope

    Returns D, typically in [1.0, 2.0] for 2D contours.
    """
    contours = _extract_contours(gray)
    if not contours:
        return 1.0

    # Use the longest contour
    longest = max(contours, key=len)
    if len(longest) < 20:
        return 1.0

    # Measure at multiple ruler step sizes
    steps = [1, 2, 4, 8, 16, 32]
    lengths: list[float] = []
    valid_steps: list[float] = []

    for s in steps:
        l_s = _contour_length_at_step(longest, s)
        if l_s > 0:
            lengths.append(l_s)
            valid_steps.append(float(s))

    if len(valid_steps) < 3:
        return 1.0

    # log L(s) = (1 − D) log(s) + b  →  slope = 1 − D
    log_steps = np.log(np.array(valid_steps))
    log_lengths = np.log(np.array(lengths))

    slope, _, _, _, _ = stats.linregress(log_steps, log_lengths)
    d = 1.0 - slope

    return max(1.0, min(2.0, d))


@safe_metric
def compute_mass_radius_scaling(gray: np.ndarray) -> float:
    """Compute mass-radius growth scaling exponent D_f.

    $$M(R) = \sum \Theta(R - |r - r_c|) \propto R^{D_f}$$

    M(R) counts foreground pixels within radius R of the image centroid.
    D_f is extracted from log-log regression of R vs M(R).
    """
    from analysis_engine.metrics import _get_binary_map

    binary = _get_binary_map(gray)
    h, w = binary.shape

    # Centroid of foreground mass
    fy, fx = np.where(binary > 0.5)
    if len(fy) < 10:
        return 0.0
    cy, cx = np.mean(fy), np.mean(fx)

    # Distance of every foreground pixel from centroid
    distances = np.sqrt((fy - cy) ** 2 + (fx - cx) ** 2)
    max_r = distances.max()
    if max_r < 2:
        return 0.0

    # Compute M(R) at logarithmically spaced radii
    radii = np.logspace(np.log10(2), np.log10(max_r), num=20)
    masses = np.array([np.sum(distances <= r) for r in radii], dtype=np.float64)

    slope, _ = log_log_regression(radii, masses)
    return max(0.0, min(3.0, slope))


@safe_metric
def compute_sholl_branching_dimension(gray: np.ndarray) -> float:
    """Measure cross-hatching complexity via Sholl-type intersection scaling.

    $$N_{int}(R) \propto R^{D_{branch}}$$

    Counts the number of times edge contours intersect concentric circles
    of increasing radius R centred on the image centroid.
    """
    from analysis_engine.metrics import _get_edge_map

    edge_map = _get_edge_map(gray)
    h, w = edge_map.shape

    # Centre
    cy, cx = h / 2.0, w / 2.0
    max_r = min(cy, cx) * 0.9

    if max_r < 5:
        return 0.0

    # Radii
    radii = np.linspace(5, max_r, num=25)
    intersections = np.zeros(len(radii), dtype=np.float64)

    # Precompute distance map
    yy, xx = np.ogrid[:h, :w]
    dist_map = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)

    for i, r in enumerate(radii):
        # Annular ring of width 1 pixel at radius r
        ring = (np.abs(dist_map - r) < 1.0).astype(np.float64)
        # Count edge pixels in the ring
        intersections[i] = np.sum(edge_map * ring)

    # Filter zero intersections
    valid = intersections > 0
    if valid.sum() < 3:
        return 0.0

    slope, _ = log_log_regression(radii[valid], intersections[valid])
    return max(0.0, min(3.0, slope))


@safe_metric
def compute_normalized_perimeter_index(gray: np.ndarray) -> float:
    """Compute the Normalised Perimeter Index (NPI).

    NPI = (2 √(πA)) / P

    Where A = contour area and P = perimeter.
    NPI = 1.0 for a perfect circle; lower values indicate more jagged
    contours typical of hand-drawn strokes with muscle tremor.
    """
    contours = _extract_contours(gray)
    if not contours:
        return 1.0

    # Use the longest contour
    longest = max(contours, key=len)
    if len(longest) < 10:
        return 1.0

    # Perimeter
    perimeter = _contour_length(longest)
    if perimeter < 1e-6:
        return 1.0

    # Area via shoelace formula
    y = longest[:, 0]
    x = longest[:, 1]
    area = abs(0.5 * np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]))
    if area < 1.0:
        return 1.0

    npi = (2.0 * np.sqrt(np.pi * area)) / perimeter
    return max(0.0, min(2.0, npi))


@safe_metric
def compute_hurst_exponent(gray: np.ndarray) -> float:
    """Compute the Hurst exponent H via Rescaled Range (R/S) analysis.

    Process:
    1. Extract a 1D intensity profile (row mean).
    2. For segment sizes n, compute R(n)/S(n).
    3. Fit log(R/S) = H·log(n) + log(C).

    The trace fractal dimension is $$D = 2 - H$$.
    Returns H (typically in [0, 1]).
    """
    # Use row-mean profile as the 1D signal
    signal = np.mean(gray, axis=1)
    n_total = len(signal)
    if n_total < 16:
        return 0.5  # Default

    # R/S analysis at multiple segment sizes
    segment_sizes = []
    rs_values = []

    for n in [8, 16, 32, 64, 128, 256]:
        if n > n_total // 2:
            break

        n_segments = n_total // n
        rs_seg = []

        for seg_i in range(n_segments):
            segment = signal[seg_i * n : (seg_i + 1) * n]
            mean_seg = np.mean(segment)
            std_seg = np.std(segment)

            if std_seg < 1e-12:
                continue

            # Cumulative deviation from mean
            z = np.cumsum(segment - mean_seg)

            # Rescaled range
            r = np.max(z) - np.min(z)
            rs_seg.append(r / std_seg)

        if rs_seg:
            segment_sizes.append(n)
            rs_values.append(np.mean(rs_seg))

    if len(segment_sizes) < 3:
        return 0.5

    # Fit log(R/S) = H * log(n) + C
    log_n = np.log(np.array(segment_sizes, dtype=np.float64))
    log_rs = np.log(np.array(rs_values, dtype=np.float64))

    slope, _, _, _, _ = stats.linregress(log_n, log_rs)
    return max(0.0, min(1.0, slope))


# ---------------------------------------------------------------------------
# Module entry point
# ---------------------------------------------------------------------------


def compute_style_metrics(gray: np.ndarray, rgb: np.ndarray) -> dict[str, float]:
    """Compute all 5 sketch/line-art style metrics.

    Args:
        gray: 2D float64 array in [0, 1], shape (512, 512).
        rgb:  3D float64 array in [0, 1], shape (512, 512, 3).

    Returns:
        Dictionary of metric name → value.
    """
    return {
        "richardsonRulerDimension": compute_richardson_ruler_dimension(gray),
        "massRadiusScaling": compute_mass_radius_scaling(gray),
        "shollBranchingDimension": compute_sholl_branching_dimension(gray),
        "normalizedPerimeterIndex": compute_normalized_perimeter_index(gray),
        "hurstExponent": compute_hurst_exponent(gray),
    }


# Register for pencil and ink media
register_module(["pencil", "ink"], compute_style_metrics)
