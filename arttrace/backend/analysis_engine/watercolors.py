"""
ArtTrace Module F — Watercolors and Calligraphy.

Computes 5 metrics focused on capillary wicking, pigment diffusion, and
wet-media edge behavior governed by the Lucas-Washburn equation:

    $$t = \frac{4\mu x^2}{d \sigma \cos\theta}$$

On fractal paper matrices, the bleeding edge x scales nonclassically over time t:

    $$x \propto t^m \quad \text{where} \quad m = \frac{1}{2d_\tau}$$

*(with typical wicking exponent $m \approx 0.35\text{--}0.50$)*

Metrics:
1. Bleeding Edge Fractal Dimension D  (Richardson's Ruler on colour boundaries)
2. Wicking Exponent m  (capillary spread profile scaling)
3. Pigment Granulation  (micro-texture from physical pigment settling)
4. Wet-Dry Boundary Contrast  (sharpness difference between wet-on-wet vs wet-on-dry)
5. Color Diffusion Entropy  (Shannon entropy of colour gradients at boundaries)

Attribution Logic:
    Edge dimension 1.35 ≤ D ≤ 1.45 → Physical wicking (Human)
    D → 1.0 or digital anti-aliasing → AI
"""

from __future__ import annotations

import logging

import numpy as np
from scipy import ndimage, stats

from analysis_engine.style_base import register_module, safe_metric

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _extract_bleeding_edges(gray: np.ndarray) -> np.ndarray:
    """Segment bleeding edges of wet-on-wet areas.

    Bleeding edges are characterised by gradual intensity gradients
    (as opposed to sharp edges). We detect regions where the gradient
    magnitude is moderate — not sharp, not flat.

    Returns a binary edge mask highlighting bleeding boundaries.
    """
    # Compute gradient magnitude
    grad_y = ndimage.sobel(gray, axis=0)
    grad_x = ndimage.sobel(gray, axis=1)
    grad_mag = np.hypot(grad_x, grad_y)

    if grad_mag.max() < 1e-10:
        return np.zeros_like(gray, dtype=bool)

    # Normalise gradient magnitude
    grad_norm = grad_mag / grad_mag.max()

    # Bleeding edges: moderate gradients (not sharp, not flat)
    # Typically in the range [0.05, 0.40] of normalised gradient
    bleeding = (grad_norm > 0.05) & (grad_norm < 0.40)

    # Clean up with morphological operations
    struct = np.ones((3, 3))
    bleeding = ndimage.binary_closing(bleeding, structure=struct, iterations=1)
    bleeding = ndimage.binary_opening(bleeding, structure=struct, iterations=1)

    return bleeding


def _contour_length_at_step(contour: np.ndarray, step: int) -> float:
    """Measure contour length using ruler of given step size."""
    if len(contour) < step + 1:
        return 0.0
    subsampled = contour[::step]
    if len(subsampled) < 2:
        return 0.0
    diffs = np.diff(subsampled, axis=0)
    return float(np.sum(np.sqrt(np.sum(diffs ** 2, axis=1))))


# ---------------------------------------------------------------------------
# Public metric functions
# ---------------------------------------------------------------------------


@safe_metric
def compute_bleeding_edge_dimension(gray: np.ndarray) -> float:
    """Compute the fractal dimension of bleeding edges via Richardson's Ruler.

    log L(s) = (1 − D) log(s) + b

    Physical wicking on paper: D ∈ [1.35, 1.45]
    Digital anti-aliased edges: D → 1.0
    """
    bleeding = _extract_bleeding_edges(gray)
    if bleeding.sum() < 20:
        return 1.0

    # Extract contour coordinates
    coords = np.argwhere(bleeding)
    if len(coords) < 30:
        return 1.0

    # Sort coordinates to form an approximate contour path
    # Use nearest-neighbour greedy ordering
    ordered = [coords[0]]
    remaining = set(range(1, len(coords)))

    # Limit to first 2000 points for performance
    max_pts = min(2000, len(coords))
    subset_indices = np.random.default_rng(42).choice(
        len(coords), size=max_pts, replace=False
    )
    subset = coords[subset_indices]

    # Simple ordering: sort by angle from centroid
    centroid = subset.mean(axis=0)
    angles = np.arctan2(subset[:, 0] - centroid[0], subset[:, 1] - centroid[1])
    order = np.argsort(angles)
    ordered_contour = subset[order]

    if len(ordered_contour) < 30:
        return 1.0

    # Richardson's ruler at multiple step sizes
    steps = [1, 2, 4, 8, 16, 32]
    valid_steps: list[float] = []
    valid_lengths: list[float] = []

    for s in steps:
        length = _contour_length_at_step(ordered_contour, s)
        if length > 0:
            valid_steps.append(float(s))
            valid_lengths.append(length)

    if len(valid_steps) < 3:
        return 1.0

    # log L(s) = (1 − D) log(s) + b → slope = 1 − D → D = 1 − slope
    log_s = np.log(np.array(valid_steps))
    log_l = np.log(np.array(valid_lengths))

    slope, _, _, _, _ = stats.linregress(log_s, log_l)
    d = 1.0 - slope

    return max(1.0, min(2.0, d))


@safe_metric
def compute_wicking_exponent(gray: np.ndarray) -> float:
    """Estimate the capillary wicking exponent m = 1/(2·d_τ).

    Measures the radial spread profile of colour boundaries from
    the centroids of coloured blobs.  Physical wicking produces
    m ≈ 0.35–0.50 (depending on paper tortuosity).

    Returns the estimated wicking exponent m.
    """
    # Find colour blobs using threshold levels
    bleeding = _extract_bleeding_edges(gray)
    if bleeding.sum() < 20:
        return 0.0

    # Use the gradient image to find spread profiles
    grad_y = ndimage.sobel(gray, axis=0)
    grad_x = ndimage.sobel(gray, axis=1)
    grad_mag = np.hypot(grad_x, grad_y)

    # Find blobs (connected regions of significant intensity)
    blob_mask = gray < 0.7  # coloured regions
    labeled, n_blobs = ndimage.label(blob_mask)

    if n_blobs < 1:
        return 0.0

    # For each blob, measure gradient magnitude vs distance from centroid
    radial_profiles: list[tuple[np.ndarray, np.ndarray]] = []

    for blob_id in range(1, min(n_blobs + 1, 6)):  # Limit to 5 blobs
        blob_coords = np.argwhere(labeled == blob_id)
        if len(blob_coords) < 20:
            continue

        cy, cx = blob_coords.mean(axis=0)
        distances = np.sqrt((blob_coords[:, 0] - cy) ** 2 + (blob_coords[:, 1] - cx) ** 2)
        max_r = distances.max()
        if max_r < 5:
            continue

        # Radial bins
        radii = np.linspace(2, max_r, num=10)
        grad_at_r = []
        valid_r = []

        for r in radii:
            ring = (np.abs(distances - r) < 2.0)
            if ring.sum() < 3:
                continue
            ring_coords = blob_coords[ring]
            grad_vals = grad_mag[ring_coords[:, 0], ring_coords[:, 1]]
            grad_at_r.append(np.mean(grad_vals))
            valid_r.append(r)

        if len(valid_r) >= 3:
            radial_profiles.append((np.array(valid_r), np.array(grad_at_r)))

    if not radial_profiles:
        return 0.0

    # Fit gradient spread: \log(\text{grad}) = -m \cdot \log(r) + C
    slopes: list[float] = []
    for r_arr, g_arr in radial_profiles:
        valid = (r_arr > 0) & (g_arr > 0)
        if valid.sum() < 3:
            continue
        log_r = np.log(r_arr[valid])
        log_g = np.log(g_arr[valid])
        slope, _, _, _, _ = stats.linregress(log_r, log_g)
        slopes.append(abs(slope))

    if not slopes:
        return 0.0

    m = float(np.mean(slopes))
    return max(0.0, min(1.0, m))


@safe_metric
def compute_pigment_granulation(gray: np.ndarray, rgb: np.ndarray) -> float:
    """Measure pigment granulation (micro-texture from physical pigment settling).

    Physical watercolour pigments settle into paper fibres creating
    micro-granular texture.  Digital rendering produces smooth gradients.

    Returns the high-frequency energy fraction (granulation index).
    """
    # Compute local variance in small windows as a granulation proxy
    h, w = gray.shape
    kernel_size = 5

    # Local mean and local variance
    local_mean = ndimage.uniform_filter(gray, size=kernel_size)
    local_sq_mean = ndimage.uniform_filter(gray ** 2, size=kernel_size)
    local_var = local_sq_mean - local_mean ** 2
    local_var = np.maximum(local_var, 0.0)

    # Focus on coloured regions (not white paper)
    paint_mask = gray < 0.85
    if paint_mask.sum() < 100:
        return 0.0

    # Granulation = mean local variance within painted regions
    granulation = float(np.mean(local_var[paint_mask]))

    # Normalise to reasonable range
    return granulation


@safe_metric
def compute_wet_dry_boundary_contrast(gray: np.ndarray) -> float:
    """Quantify the sharpness difference between wet-on-wet and wet-on-dry edges.

    Wet-on-wet edges are soft (low gradient).
    Wet-on-dry edges are sharp (high gradient).
    The ratio of these characterises physical water media.

    Returns the coefficient of variation of edge sharpness.
    """
    grad_y = ndimage.sobel(gray, axis=0)
    grad_x = ndimage.sobel(gray, axis=1)
    grad_mag = np.hypot(grad_x, grad_y)

    # Only consider edge pixels (gradient above noise floor)
    threshold = 0.02
    edge_mask = grad_mag > threshold

    if edge_mask.sum() < 50:
        return 0.0

    edge_values = grad_mag[edge_mask]

    # Coefficient of variation: high CV = mix of soft and sharp edges
    mean_val = np.mean(edge_values)
    if mean_val < 1e-12:
        return 0.0

    cv = float(np.std(edge_values) / mean_val)
    return cv


@safe_metric
def compute_color_diffusion_entropy(gray: np.ndarray, rgb: np.ndarray) -> float:
    """Compute Shannon entropy of colour gradients at boundary regions.

    Physical watercolour diffusion creates complex, high-entropy
    colour gradient distributions.  Digital gradients are smoother
    and lower-entropy.

    Returns the normalised entropy of the gradient orientation histogram.
    """
    # Compute per-channel gradients
    all_angles: list[float] = []

    for c in range(3):
        channel = rgb[:, :, c]
        grad_y = ndimage.sobel(channel, axis=0)
        grad_x = ndimage.sobel(channel, axis=1)
        mag = np.hypot(grad_x, grad_y)

        # Only significant gradients
        sig_mask = mag > 0.02
        if sig_mask.sum() < 10:
            continue

        angles = np.arctan2(grad_y[sig_mask], grad_x[sig_mask])
        all_angles.extend(angles.tolist())

    if len(all_angles) < 50:
        return 0.0

    # Histogram of gradient orientations
    hist, _ = np.histogram(all_angles, bins=36, range=(-np.pi, np.pi))
    hist = hist.astype(np.float64)

    # Normalise to probability
    total = hist.sum()
    if total < 1:
        return 0.0
    probs = hist / total

    # Shannon entropy
    probs = probs[probs > 0]
    entropy = -float(np.sum(probs * np.log2(probs)))

    # Normalise by max entropy (log2(36) ≈ 5.17)
    max_entropy = np.log2(36)
    return entropy / max_entropy if max_entropy > 0 else 0.0


# ---------------------------------------------------------------------------
# Module entry point
# ---------------------------------------------------------------------------


def compute_style_metrics(gray: np.ndarray, rgb: np.ndarray) -> dict[str, float]:
    """Compute all 5 watercolour/calligraphy style metrics.

    Args:
        gray: 2D float64 array in [0, 1], shape (512, 512).
        rgb:  3D float64 array in [0, 1], shape (512, 512, 3).

    Returns:
        Dictionary of metric name → value.
    """
    return {
        "bleedingEdgeDimension": compute_bleeding_edge_dimension(gray),
        "wickingExponent": compute_wicking_exponent(gray),
        "pigmentGranulation": compute_pigment_granulation(gray, rgb),
        "wetDryBoundaryContrast": compute_wet_dry_boundary_contrast(gray),
        "colorDiffusionEntropy": compute_color_diffusion_entropy(gray, rgb),
    }


# Register for watercolor medium (takes over from oil_paintings.py)
register_module(["watercolor"], compute_style_metrics)
