"""
ArtTrace Module E — Printmaking, Etching, and Woodcuts.

Computes 5 metrics based on the Kardar-Parisi-Zhang (KPZ) universality
class of kinetic interface roughening, which governs physical carving and
printing processes:

    $$\frac{\partial h}{\partial t} = \nu\nabla^2h + \frac{\lambda}{2}(\nabla h)^2 + \eta$$

1. KPZ Roughness Exponent α  (interface width scaling)
2. Interface Growth Exponent β  (dynamic growth scaling)
3. Line Rugosity  (contour deviation from smooth vectors)
4. Carving Asymmetry  (stroke pressure left-right imbalance)
5. Ink Absorption Variance  (physical absorption irregularity)

Attribution Logic:
    α ≈ 0.38 (2+1 KPZ class) → Human carved/printed
    α → 1.0 (deterministic vector) or → 0.0 (flat) → AI/Plotter
"""

from __future__ import annotations

import logging

import numpy as np
from scipy import ndimage, stats

from analysis_engine.style_base import register_module, safe_metric

logger = logging.getLogger(__name__)

# Try importing skimage for contour finding
try:
    from skimage.measure import find_contours

    _HAS_SKIMAGE = True
except ImportError:
    _HAS_SKIMAGE = False
    logger.info("skimage.measure not available; printmaking metrics will use fallbacks.")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _extract_ink_boundary(gray: np.ndarray, threshold: float = 0.4) -> np.ndarray:
    """Extract the boundary contour of printed ink lines.

    Thresholds the image to isolate dark ink regions, then extracts
    the boundary via morphological erosion difference.

    Returns a binary edge map.
    """
    # Ink is dark — threshold below the given level
    ink_mask = gray < threshold

    if ink_mask.sum() < 10:
        # Try adaptive: use median as threshold
        ink_mask = gray < np.median(gray)

    if ink_mask.sum() < 10:
        return np.zeros_like(gray, dtype=bool)

    # Clean up with morphological closing
    struct = np.ones((3, 3))
    ink_mask = ndimage.binary_closing(ink_mask, structure=struct, iterations=1)

    # Extract boundary
    eroded = ndimage.binary_erosion(ink_mask, structure=struct)
    boundary = ink_mask & ~eroded

    return boundary


def _interface_width_at_scale(boundary_coords: np.ndarray, window_size: int) -> float:
    """Compute the interface standard deviation (width) w(L).

    For a set of boundary points, measures the standard deviation of
    perpendicular displacements within sliding windows of length L.
    """
    n = len(boundary_coords)
    if n < window_size or window_size < 3:
        return 0.0

    widths: list[float] = []
    for start in range(0, n - window_size + 1, max(1, window_size // 2)):
        segment = boundary_coords[start : start + window_size]
        # Fit a line through the segment
        if len(segment) < 3:
            continue
        y_coords = segment[:, 0]
        x_coords = segment[:, 1]

        # Use the perpendicular distance from fitted line
        if np.std(x_coords) < 1e-10 and np.std(y_coords) < 1e-10:
            continue

        # Simple: use the deviation in the minor axis direction
        mean_y, mean_x = np.mean(y_coords), np.mean(x_coords)
        dy = y_coords - mean_y
        dx = x_coords - mean_x

        # PCA to find principal direction
        cov = np.cov(np.vstack([dx, dy]))
        if cov.shape != (2, 2):
            continue
        eigvals, eigvecs = np.linalg.eigh(cov)
        # Minor axis eigenvector
        minor_axis = eigvecs[:, 0]
        # Project onto minor axis
        projections = dx * minor_axis[0] + dy * minor_axis[1]
        w = np.std(projections)
        if np.isfinite(w) and w > 0:
            widths.append(w)

    if not widths:
        return 0.0
    return float(np.mean(widths))


# ---------------------------------------------------------------------------
# Public metric functions
# ---------------------------------------------------------------------------


@safe_metric
def compute_kpz_roughness_exponent(gray: np.ndarray) -> float:
    """Extract the KPZ roughness exponent α from ink line boundaries.

    Measures interface width w(L) over varying lateral window lengths L,
    then fits:
        log(w(L)) = α log(L) + C

    $$\alpha \approx 0.38$$ for the (2+1) KPZ universality class (typical of physical carving).
    α → 1.0 for deterministic vector plotting.
    α → 0.0 for completely flat (digital) boundaries.
    """
    boundary = _extract_ink_boundary(gray)
    if boundary.sum() < 20:
        return 0.0

    # Get boundary coordinates as ordered contour
    if _HAS_SKIMAGE:
        contours = find_contours(boundary.astype(np.float64), level=0.5)
    else:
        coords = np.argwhere(boundary)
        contours = [coords] if len(coords) > 10 else []

    if not contours:
        return 0.0

    # Use the longest contour
    longest = max(contours, key=len)
    if len(longest) < 30:
        return 0.0

    # Measure w(L) at multiple scales
    window_sizes = [8, 16, 32, 64, 128]
    valid_sizes: list[float] = []
    valid_widths: list[float] = []

    for L in window_sizes:
        if L >= len(longest):
            break
        w = _interface_width_at_scale(longest, L)
        if w > 0:
            valid_sizes.append(float(L))
            valid_widths.append(w)

    if len(valid_sizes) < 3:
        return 0.0

    # log-log regression: log(w) = α log(L) + C
    log_L = np.log(np.array(valid_sizes))
    log_w = np.log(np.array(valid_widths))

    slope, _, _, _, _ = stats.linregress(log_L, log_w)

    return max(0.0, min(2.0, slope))


@safe_metric
def compute_interface_growth_beta(gray: np.ndarray) -> float:
    """Measure the dynamic growth exponent β.

    β describes how the interface width grows with increasing evaluation
    area.  For KPZ in 2+1 dimensions, $$\beta \approx 0.24$$.

    Computed by measuring w(L) at different radii from the image centre
    and fitting the growth curve.
    """
    boundary = _extract_ink_boundary(gray)
    if boundary.sum() < 20:
        return 0.0

    h, w_img = boundary.shape
    cy, cx = h / 2.0, w_img / 2.0

    # Measure boundary density in annular rings of increasing radius
    coords = np.argwhere(boundary)
    if len(coords) < 10:
        return 0.0

    distances = np.sqrt((coords[:, 0] - cy) ** 2 + (coords[:, 1] - cx) ** 2)
    max_r = min(cy, cx) * 0.9

    radii = np.linspace(20, max_r, num=10)
    cumulative_widths: list[float] = []
    valid_radii: list[float] = []

    for r in radii:
        mask = distances <= r
        if mask.sum() < 5:
            continue
        subset = coords[mask]
        # Width = std of radial distances
        w_val = float(np.std(distances[mask]))
        if w_val > 0:
            cumulative_widths.append(w_val)
            valid_radii.append(float(r))

    if len(valid_radii) < 3:
        return 0.0

    log_r = np.log(np.array(valid_radii))
    log_w = np.log(np.array(cumulative_widths))

    slope, _, _, _, _ = stats.linregress(log_r, log_w)
    return max(0.0, min(2.0, slope))


@safe_metric
def compute_line_rugosity(gray: np.ndarray) -> float:
    """Compute line rugosity: ratio of actual contour length to bounding-box diagonal.

    Rugosity > 1.0 for rough, physically carved lines.
    Rugosity ≈ 1.0 for smooth vector-plotted lines.
    """
    boundary = _extract_ink_boundary(gray)
    if boundary.sum() < 10:
        return 1.0

    if _HAS_SKIMAGE:
        contours = find_contours(boundary.astype(np.float64), level=0.5)
    else:
        coords = np.argwhere(boundary)
        contours = [coords] if len(coords) > 10 else []

    if not contours:
        return 1.0

    longest = max(contours, key=len)
    if len(longest) < 5:
        return 1.0

    # Actual contour length
    diffs = np.diff(longest, axis=0)
    actual_length = float(np.sum(np.sqrt(np.sum(diffs ** 2, axis=1))))

    # Bounding-box diagonal
    y_range = longest[:, 0].max() - longest[:, 0].min()
    x_range = longest[:, 1].max() - longest[:, 1].min()
    diagonal = np.sqrt(y_range ** 2 + x_range ** 2)

    if diagonal < 1e-6:
        return 1.0

    return actual_length / diagonal


@safe_metric
def compute_carving_asymmetry(gray: np.ndarray) -> float:
    """Measure left-right stroke pressure asymmetry from edge gradient distributions.

    Physical carving with a hand-held tool creates asymmetric edge
    profiles (steeper on the push side, gentler on the pull side).
    Digital/plotted lines have symmetric gradients.

    Returns the asymmetry ratio (0 = perfectly symmetric, higher = more asymmetric).
    """
    # Compute horizontal gradient
    grad_x = ndimage.sobel(gray, axis=1)

    # Extract gradients at ink boundaries
    boundary = _extract_ink_boundary(gray)
    if boundary.sum() < 10:
        return 0.0

    boundary_gradients = grad_x[boundary]
    if len(boundary_gradients) < 10:
        return 0.0

    # Split into positive (left-to-right transitions) and negative
    pos = boundary_gradients[boundary_gradients > 0]
    neg = boundary_gradients[boundary_gradients < 0]

    if len(pos) < 3 or len(neg) < 3:
        return 0.0

    # Asymmetry = |mean(pos) - |mean(neg)|| / max(mean(pos), |mean(neg)|)
    mean_pos = np.mean(pos)
    mean_neg = abs(np.mean(neg))

    denom = max(mean_pos, mean_neg)
    if denom < 1e-12:
        return 0.0

    asymmetry = abs(mean_pos - mean_neg) / denom
    return float(asymmetry)


@safe_metric
def compute_ink_absorption_variance(gray: np.ndarray, rgb: np.ndarray) -> float:
    """Compute variance of intensity within ink regions.

    Physical printing shows micro-variance in ink density due to
    uneven paper absorption, fibre orientation, and pressure variation.
    Digital rendering produces perfectly uniform fills.

    Returns the coefficient of variation within ink regions.
    """
    # Define ink region (dark areas)
    ink_mask = gray < 0.4
    if ink_mask.sum() < 100:
        ink_mask = gray < np.median(gray)
    if ink_mask.sum() < 100:
        return 0.0

    # Compute per-channel variance within ink regions
    channel_cvs: list[float] = []
    for c in range(3):
        channel = rgb[:, :, c]
        ink_values = channel[ink_mask]
        mean_val = np.mean(ink_values)
        if mean_val < 1e-12:
            continue
        cv = float(np.std(ink_values) / mean_val)
        channel_cvs.append(cv)

    if not channel_cvs:
        return 0.0

    return float(np.mean(channel_cvs))


# ---------------------------------------------------------------------------
# Module entry point
# ---------------------------------------------------------------------------


def compute_style_metrics(gray: np.ndarray, rgb: np.ndarray) -> dict[str, float]:
    """Compute all 5 printmaking/etching style metrics.

    Args:
        gray: 2D float64 array in [0, 1], shape (512, 512).
        rgb:  3D float64 array in [0, 1], shape (512, 512, 3).

    Returns:
        Dictionary of metric name → value.
    """
    return {
        "kpzRoughnessExponent": compute_kpz_roughness_exponent(gray),
        "interfaceGrowthBeta": compute_interface_growth_beta(gray),
        "lineRugosity": compute_line_rugosity(gray),
        "carvingAsymmetry": compute_carving_asymmetry(gray),
        "inkAbsorptionVariance": compute_ink_absorption_variance(gray, rgb),
    }


# Register for printmaking medium
register_module(["printmaking"], compute_style_metrics)
