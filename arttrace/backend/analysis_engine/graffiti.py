"""
ArtTrace Module D — Graffiti, Aerosol, and Spray-Paint Art.

Computes 5 metrics focused on turbulent fluid dispersion and aerosol
atomization:

1. Perimeter-Area Fractal Dimension (D_PA)
2. Ensemble Correlation Dimension (D_e)
3. DLA Growth Exponent (α = D_f / 2)
4. Small-Angle Scattering (SAS) Exponent (τ)
5. Kullback-Leibler Divergence (spatial heterogeneity)
"""

from __future__ import annotations

import logging

import numpy as np
from scipy import ndimage, stats

from analysis_engine.style_base import log_log_regression, register_module, safe_metric

logger = logging.getLogger(__name__)

# Try importing skimage for labelling
try:
    from skimage.measure import label, regionprops

    _HAS_SKIMAGE_MEASURE = True
except ImportError:
    _HAS_SKIMAGE_MEASURE = False
    logger.info("skimage.measure not available; graffiti metrics will use fallbacks.")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _label_regions(binary: np.ndarray, min_area: int = 5) -> list:
    """Label connected components and return their regionprops.

    Falls back to scipy.ndimage.label if skimage is unavailable.
    """
    if _HAS_SKIMAGE_MEASURE:
        labeled = label(binary > 0.5)
        regions = regionprops(labeled)
        return [r for r in regions if r.area >= min_area]
    else:
        labeled, num = ndimage.label(binary > 0.5)
        regions = []
        for i in range(1, num + 1):
            mask = labeled == i
            area = int(mask.sum())
            if area < min_area:
                continue
            # Approximate perimeter as edge pixel count
            eroded = ndimage.binary_erosion(mask)
            perimeter = int((mask & ~eroded).sum())
            coords = np.argwhere(mask)
            centroid = coords.mean(axis=0)
            # Mimic regionprops interface with a simple namespace
            r = type("Region", (), {
                "area": area,
                "perimeter": max(perimeter, 1),
                "centroid": tuple(centroid),
            })()
            regions.append(r)
        return regions


# ---------------------------------------------------------------------------
# Public metric functions
# ---------------------------------------------------------------------------


@safe_metric
def compute_perimeter_area_dimension(gray: np.ndarray) -> float:
    """Compute the individual Perimeter-Area fractal dimension D_PA.

    log P = (D_PA / 2) × log A + constant

    Measured across all connected components (paint blobs / droplets).
    D_PA = 2 × slope of log(P) vs log(A).  For a smooth circle D_PA = 1;
    rougher boundaries yield higher values.
    """
    from analysis_engine.metrics import _get_binary_map

    binary = _get_binary_map(gray)
    regions = _label_regions(binary)

    if len(regions) < 5:
        return 1.0

    areas = np.array([r.area for r in regions], dtype=np.float64)
    perimeters = np.array([r.perimeter for r in regions], dtype=np.float64)

    # Filter invalid
    valid = (areas > 1) & (perimeters > 0)
    if valid.sum() < 5:
        return 1.0

    log_a = np.log(areas[valid])
    log_p = np.log(perimeters[valid])

    slope, _, _, _, _ = stats.linregress(log_a, log_p)
    d_pa = 2.0 * slope

    return max(1.0, min(2.5, d_pa))


@safe_metric
def compute_correlation_dimension(gray: np.ndarray) -> float:
    """Compute the ensemble correlation dimension D_e.

    $$C(r) = \frac{2}{N(N-1)} \sum_{i<j} \Theta(r - |x_i - x_j|) \propto r^{D_e}$$

    Uses centroids of connected components as the point set.
    D_e characterises the spatial clustering of splatter droplets.
    """
    from analysis_engine.metrics import _get_binary_map

    binary = _get_binary_map(gray)
    regions = _label_regions(binary)

    if len(regions) < 10:
        return 0.0

    # Extract centroids
    centroids = np.array([r.centroid for r in regions], dtype=np.float64)
    n = len(centroids)

    # Compute pairwise distances (vectorised upper triangle)
    # Use broadcasting for efficiency
    diffs = centroids[:, np.newaxis, :] - centroids[np.newaxis, :, :]
    dists = np.sqrt(np.sum(diffs ** 2, axis=2))

    # Extract upper triangle (i < j)
    triu_idx = np.triu_indices(n, k=1)
    pair_dists = dists[triu_idx]

    if len(pair_dists) == 0:
        return 0.0

    # C(r) at multiple radii
    max_r = pair_dists.max()
    if max_r < 1:
        return 0.0

    radii = np.logspace(np.log10(max(1.0, pair_dists.min())), np.log10(max_r), num=20)
    n_pairs = len(pair_dists)
    c_r = np.array([np.sum(pair_dists <= r) / n_pairs for r in radii], dtype=np.float64)

    # Filter valid
    valid = c_r > 0
    if valid.sum() < 3:
        return 0.0

    slope, _ = log_log_regression(radii[valid], c_r[valid])
    return max(0.0, min(3.0, slope))


@safe_metric
def compute_dla_growth_exponent(gray: np.ndarray) -> float:
    """Compute the DLA (Diffusion-Limited Aggregation) growth exponent.

    $$N(t) \propto t^\alpha \quad \text{where} \quad \alpha = \frac{D_f}{2}$$

    We estimate D_f via the mass-radius relationship of the largest
    connected component (the main spray aggregate), then derive α.
    """
    from analysis_engine.metrics import _get_binary_map

    binary = _get_binary_map(gray)
    regions = _label_regions(binary, min_area=20)

    if not regions:
        return 0.0

    # Use the largest region
    largest = max(regions, key=lambda r: r.area)
    cy, cx = largest.centroid

    # Get pixels of this component
    # Re-extract the largest component's mask
    h, w = binary.shape
    yy, xx = np.ogrid[:h, :w]
    dist_from_centroid = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)

    max_r = min(h, w) / 3.0
    if max_r < 5:
        return 0.0

    # Mass-radius scaling for this component
    radii = np.logspace(np.log10(2), np.log10(max_r), num=15)
    masses = np.array(
        [np.sum(binary * (dist_from_centroid <= r)) for r in radii],
        dtype=np.float64,
    )

    valid = masses > 0
    if valid.sum() < 3:
        return 0.0

    slope, _ = log_log_regression(radii[valid], masses[valid])
    d_f = max(0.0, min(3.0, slope))

    # α = D_f / 2
    return d_f / 2.0


@safe_metric
def compute_sas_exponent(gray: np.ndarray) -> float:
    """Compute the Small-Angle Scattering (SAS) exponent τ.

    $$I(q) \propto q^{-\tau}$$

    where I(q) is the radially-averaged power spectrum intensity at spatial
    frequency q.  The exponent distinguishes mass fractals (τ = D_f) from
    surface fractals (τ = 6 − D_s).
    """
    h, w = gray.shape
    fft = np.fft.fft2(gray)
    fft_shift = np.fft.fftshift(fft)
    power = np.abs(fft_shift) ** 2

    cy, cx = h // 2, w // 2
    y_coords, x_coords = np.ogrid[:h, :w]
    r = np.sqrt((x_coords - cx) ** 2 + (y_coords - cy) ** 2).astype(int)
    max_r = min(cx, cy)

    # Radial average
    radial_profile = np.zeros(max_r, dtype=np.float64)
    for i in range(1, max_r):
        mask = r == i
        if mask.any():
            radial_profile[i] = power[mask].mean()

    # Fit in the "small angle" regime (low-to-mid frequencies)
    freqs = np.arange(1, max_r)
    profile = radial_profile[1:max_r]
    valid = profile > 0

    if valid.sum() < 5:
        return 0.0

    log_q = np.log10(freqs[valid].astype(np.float64))
    log_i = np.log10(profile[valid])

    slope, _, _, _, _ = stats.linregress(log_q, log_i)
    # τ = −slope (since I ∝ q^{-τ})
    tau = -slope

    return max(0.0, min(6.0, tau))


@safe_metric
def compute_kl_divergence(gray: np.ndarray, rgb: np.ndarray) -> float:
    """Compute decoupled Kullback-Leibler divergence for spatial heterogeneity.

    D_KL(P ‖ Q) = Σ P(i) log₂(P(i) / Q(i))

    Splits the image into quadrants, computes intensity histograms for
    each pair, and returns the mean KL divergence across all pairs.
    Higher values indicate more spatially heterogeneous paint distribution.
    """
    h, w = gray.shape
    # Split into 4 quadrants
    mid_y, mid_x = h // 2, w // 2
    quadrants = [
        gray[:mid_y, :mid_x],
        gray[:mid_y, mid_x:],
        gray[mid_y:, :mid_x],
        gray[mid_y:, mid_x:],
    ]

    # Compute normalised histograms
    hists = []
    for q in quadrants:
        counts, _ = np.histogram(q.ravel(), bins=64, range=(0.0, 1.0))
        # Add small epsilon to avoid log(0)
        probs = (counts + 1e-10) / (counts.sum() + 1e-10 * len(counts))
        hists.append(probs)

    # Compute KL divergence for all pairs
    kl_values: list[float] = []
    for i in range(len(hists)):
        for j in range(i + 1, len(hists)):
            p = hists[i]
            q = hists[j]
            kl = float(np.sum(p * np.log2(p / q)))
            if np.isfinite(kl):
                kl_values.append(abs(kl))

    if not kl_values:
        return 0.0
    return float(np.mean(kl_values))


# ---------------------------------------------------------------------------
# Module entry point
# ---------------------------------------------------------------------------


def compute_style_metrics(gray: np.ndarray, rgb: np.ndarray) -> dict[str, float]:
    """Compute all 5 graffiti/aerosol style metrics.

    Args:
        gray: 2D float64 array in [0, 1], shape (512, 512).
        rgb:  3D float64 array in [0, 1], shape (512, 512, 3).

    Returns:
        Dictionary of metric name → value.
    """
    return {
        "perimeterAreaDimension": compute_perimeter_area_dimension(gray),
        "correlationDimension": compute_correlation_dimension(gray),
        "dlaGrowthExponent": compute_dla_growth_exponent(gray),
        "sasExponent": compute_sas_exponent(gray),
        "klDivergence": compute_kl_divergence(gray, rgb),
    }


# Register for graffiti medium
register_module(["graffiti"], compute_style_metrics)
