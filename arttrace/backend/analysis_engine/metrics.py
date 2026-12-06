"""
ArtTrace image-analysis metrics.

Each function accepts a preprocessed image (numpy array) and returns a single
numeric metric value. All functions are designed to fail gracefully, returning
0.0 with a logged warning on error.

These metrics measure structural complexity properties of 2D artwork images.
They are used as inputs to the scoring model (currently a placeholder heuristic).
"""

import logging

import numpy as np
from scipy import ndimage, stats

logger = logging.getLogger(__name__)

# Try importing optional dependencies
cv2 = None
try:
    import cv2

    _HAS_CV2 = True
except ImportError:
    _HAS_CV2 = False
    logger.info("OpenCV not available; using fallback edge detection.")

pywt = None
try:
    import pywt

    _HAS_PYWT = True
except ImportError:
    _HAS_PYWT = False
    logger.info("PyWavelets not available; using gradient energy fallback.")

local_binary_pattern = None
threshold_otsu = None
threshold_local = None
try:
    from skimage.filters import threshold_local, threshold_otsu

    _HAS_SKIMAGE = True
except ImportError:
    _HAS_SKIMAGE = False
    logger.info("scikit-image not available; using basic thresholding fallback.")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


class MetricError(ValueError):
    """A scored metric could not be computed. Raised instead of scoring a made-up 0.0."""


def _safe_metric(func):
    """Decorator that turns a failed or non-finite metric into a MetricError.

    It used to return 0.0, and that 0.0 was then scored as if it had been measured,
    silently pushing the grade one way.
    """

    def wrapper(*args, **kwargs):
        try:
            result = func(*args, **kwargs)
        except Exception as e:
            raise MetricError(f"Metric '{func.__name__}' failed: {e}") from e
        if result is None or not np.isfinite(result):
            raise MetricError(f"Metric '{func.__name__}' gave a non-finite value: {result!r}")
        return float(result)

    wrapper.__name__ = func.__name__
    wrapper.__doc__ = func.__doc__
    return wrapper


def _get_edge_map(gray: np.ndarray) -> np.ndarray:
    """
    Compute binary edge map from a grayscale image.

    Uses Canny (OpenCV) if available, otherwise falls back to Sobel magnitude
    thresholded at the mean + 1 std.
    """
    if _HAS_CV2:
        assert cv2 is not None
        # Scale to uint8 for Canny
        img_uint8 = (np.clip(gray, 0, 1) * 255).astype(np.uint8)
        edges = cv2.Canny(img_uint8, 50, 150)
        return (edges > 0).astype(np.float64)
    else:
        # Sobel fallback
        sx = ndimage.sobel(gray, axis=0)  # type: ignore
        sy = ndimage.sobel(gray, axis=1)  # type: ignore
        mag = np.hypot(sx, sy)
        threshold = mag.mean() + mag.std()
        return (mag > threshold).astype(np.float64)


def _get_binary_map(gray: np.ndarray) -> np.ndarray:
    """
    Compute a binary thresholded image using dual-thresholding.

    Combines Otsu's method (macro structures) with Gaussian adaptive
    thresholding via ``threshold_local`` (micro textures). A pixel is
    foreground if it exceeds *either* threshold (logical OR), capturing
    both large-scale forms and fine-grained detail.

    Falls back to simple mean threshold if scikit-image is unavailable.
    """
    if _HAS_SKIMAGE:
        assert threshold_otsu is not None
        assert threshold_local is not None
        try:
            otsu_thresh = threshold_otsu(gray)
        except ValueError:
            otsu_thresh = 0.5

        # Adaptive local threshold for micro-textures
        # block_size must be odd; 51 covers ~10% of a 512-wide image
        block_size = 51
        if min(gray.shape) < block_size:
            block_size = max(3, min(gray.shape) // 2 * 2 + 1)  # ensure odd
        local_thresh = threshold_local(gray, block_size=block_size, method="gaussian")

        # Combine: pixel is foreground if it passes either threshold
        global_mask = gray > otsu_thresh
        local_mask = gray > local_thresh
        return (global_mask | local_mask).astype(np.float64)
    else:
        thresh = gray.mean()
        return (gray > thresh).astype(np.float64)


def _split_patches(img: np.ndarray, patch_size: int = 64) -> list[np.ndarray]:
    """Split an image into non-overlapping square patches."""
    h, w = img.shape[:2]
    patches = []
    for y in range(0, h - patch_size + 1, patch_size):
        for x in range(0, w - patch_size + 1, patch_size):
            patches.append(img[y : y + patch_size, x : x + patch_size])
    return patches


def _histogram_entropy(patch: np.ndarray, bins: int = 256) -> float:
    """Compute Shannon entropy H = -Σ pᵢ log₂(pᵢ) from an intensity histogram.

    Uses raw frequency counts divided by total count to form the discrete
    probability distribution, avoiding the heavier ``density=True`` PDF
    normalization.
    """
    counts, _ = np.histogram(patch.ravel(), bins=bins, range=(0.0, 1.0))
    counts = counts[counts > 0]
    if len(counts) == 0:
        return 0.0
    probs = counts / counts.sum()
    return float(-np.sum(probs * np.log2(probs)))


# ---------------------------------------------------------------------------
# Public metric functions
# ---------------------------------------------------------------------------


@_safe_metric
def compute_fractal_dimension(gray: np.ndarray) -> float:
    """
    Estimate the fractal dimension using box-counting on the edge map.

    Uses an **integral image (summed area table)** for O(1) box-sum queries,
    replacing the previous O(N × size²) nested-loop approach.

    The fractal dimension measures self-similarity across scales. Human art
    often exhibits fractal-like structure (e.g., Jackson Pollock ~1.7).

    Algorithm:
        1. Build integral image I via cumulative sums.
        2. For each box size s, compute all box sums in one vectorized step:
           S = I[y2,x2] - I[y1,x2] - I[y2,x1] + I[y1,x1]
        3. Count boxes where S > 0.
        4. Linear regression on log(1/s) vs log(count) gives the fractal dim.
    """
    edge_map = _get_edge_map(gray)
    if edge_map.sum() == 0:
        return 1.0  # Flat image

    h, w = edge_map.shape
    min_dim = min(h, w)

    # Build integral image with zero-padded top row and left column
    integral = np.zeros((h + 1, w + 1), dtype=np.float64)
    integral[1:, 1:] = np.cumsum(np.cumsum(edge_map, axis=0), axis=1)

    # Generate box sizes as powers of 2 from 2 to min_dim/2
    sizes = []
    s = 2
    while s <= min_dim // 2:
        sizes.append(s)
        s *= 2

    if len(sizes) < 2:
        return 1.0

    counts = []
    for size in sizes:
        # Vectorized box-sum via integral image
        # Grid of top-left corners for non-overlapping boxes
        y_starts = np.arange(0, h - size + 1, size)
        x_starts = np.arange(0, w - size + 1, size)
        y1, x1 = np.meshgrid(y_starts, x_starts, indexing="ij")
        y2 = y1 + size
        x2 = x1 + size

        # O(1) box sum: I[y2,x2] - I[y1,x2] - I[y2,x1] + I[y1,x1]
        box_sums = (
            integral[y2, x2]
            - integral[y1, x2]
            - integral[y2, x1]
            + integral[y1, x1]
        )
        count = int(np.count_nonzero(box_sums))
        counts.append(max(count, 1))

    # Linear regression on log-log plot: log(count) vs log(1/size)
    log_sizes = np.log(1.0 / np.array(sizes, dtype=np.float64))
    log_counts = np.log(np.array(counts, dtype=np.float64))

    slope, _, _r_value, _, _ = stats.linregress(log_sizes, log_counts)

    # Fractal dimension is the slope; clamp to reasonable range [1.0, 2.0]
    return max(1.0, min(2.0, float(slope)))  # type: ignore


@_safe_metric
def compute_shannon_entropy(gray: np.ndarray) -> float:
    """
    Compute Shannon entropy from the grayscale intensity histogram.

    Higher entropy indicates more complex/varied intensity distributions.
    Maximum for 256-bin histogram is 8.0 bits.
    """
    return _histogram_entropy(gray, bins=256)


@_safe_metric
def compute_lacunarity(gray: np.ndarray) -> float:
    """
    Compute lacunarity using a gliding-box method on a binary image.

    Uses an **integral image** for exact box-mass computation, avoiding the
    edge-padding artifacts of ``uniform_filter(mode='constant')``.

    Lacunarity at scale r is computed from the first and second moments of
    the box-mass distribution S over all valid (fully interior) windows:

        Λ(r) = ⟨S²⟩ / ⟨S⟩²

    where ⟨S⟩ = mean(S) and ⟨S²⟩ = mean(S²).  This is algebraically
    equivalent to Var(S)/⟨S⟩² + 1 but expressed in the canonical form from
    the research poster.

    Returns the mean Λ across all scales.
    """
    binary = _get_binary_map(gray)
    h, w = binary.shape

    # Build integral image with zero-padded top row and left column
    integral = np.zeros((h + 1, w + 1), dtype=np.float64)
    integral[1:, 1:] = np.cumsum(np.cumsum(binary, axis=0), axis=1)

    box_sizes = [4, 8, 16, 32, 64]
    lacunarity_values = []

    for r in box_sizes:
        if r >= min(h, w):
            continue

        # Vectorized gliding-box mass via integral image
        # All valid top-left corners so the box is fully interior
        y_starts = np.arange(0, h - r + 1)
        x_starts = np.arange(0, w - r + 1)
        y1, x1 = np.meshgrid(y_starts, x_starts, indexing="ij")
        y2 = y1 + r
        x2 = x1 + r

        # O(1) box sum per position
        box_mass = (
            integral[y2, x2]
            - integral[y1, x2]
            - integral[y2, x1]
            + integral[y1, x1]
        )

        mean_s = box_mass.mean()
        if mean_s > 0:
            mean_s2 = (box_mass ** 2).mean()
            lac = mean_s2 / (mean_s ** 2)
            lacunarity_values.append(lac)

    if not lacunarity_values:
        return 1.0

    # Return mean lacunarity across scales
    return float(np.mean(lacunarity_values))


@_safe_metric
def compute_edge_density(gray: np.ndarray) -> float:
    """
    Compute edge density as the fraction of edge pixels in the image.

    Edge density = (number of edge pixels) / (total pixels).
    Typical range: 0.01 to 0.30.
    """
    edge_map = _get_edge_map(gray)
    total_pixels = edge_map.size
    edge_pixels = edge_map.sum()
    return float(edge_pixels / total_pixels) if total_pixels > 0 else 0.0


@_safe_metric
def compute_local_entropy_variance(gray: np.ndarray, patch_size: int = 64) -> float:
    """
    Compute variance of Shannon entropy across image patches.

    High variance suggests uneven complexity distribution (common in human art).
    Low variance suggests uniform complexity (more common in AI-generated images).
    """
    patches = _split_patches(gray, patch_size)
    if len(patches) < 2:
        return 0.0

    entropies = [_histogram_entropy(p) for p in patches]
    return float(np.var(entropies))


@_safe_metric
def compute_fourier_spectral_slope(gray: np.ndarray) -> float:
    """
    Estimate the slope of the radially-averaged power spectrum in log-log space.

    Natural images and human art tend to exhibit 1/f^β power spectra.
    The spectral slope β is typically between -1.5 and -3.0 for natural scenes.
    AI-generated images may deviate from this.
    """
    h, w = gray.shape
    # Compute 2D FFT and power spectrum
    fft = np.fft.fft2(gray)
    fft_shift = np.fft.fftshift(fft)
    power = np.abs(fft_shift) ** 2

    # Radial averaging
    cy, cx = h // 2, w // 2
    y_coords, x_coords = np.ogrid[:h, :w]
    r = np.sqrt((x_coords - cx) ** 2 + (y_coords - cy) ** 2).astype(int)
    max_r = min(cx, cy)

    radial_profile = np.zeros(max_r)
    for i in range(1, max_r):
        mask = r == i
        if mask.any():
            radial_profile[i] = power[mask].mean()

    # Fit line to log-log plot (skip DC component and very high frequencies)
    valid = radial_profile[1:max_r] > 0
    freqs = np.arange(1, max_r)
    if valid.sum() < 3:
        # Not the "natural" -2.0 default: that would score a flat image as human-like
        raise ValueError("power spectrum is empty; the image has no structure")

    log_freq = np.log10(freqs[valid])
    log_power = np.log10(radial_profile[1:max_r][valid])

    slope, _, _, _, _ = stats.linregress(log_freq, log_power)
    return max(-5.0, min(0.0, float(slope)))  # type: ignore


@_safe_metric
def compute_wavelet_energy(gray: np.ndarray) -> float:
    """
    Compute wavelet decomposition energy using PyWavelets.

    Measures the total energy in detail coefficients, which captures texture
    complexity at multiple scales. Falls back to gradient energy if PyWavelets
    is not installed.
    """
    if _HAS_PYWT:
        assert pywt is not None
        # 2-level wavelet decomposition using Haar wavelet
        coeffs = pywt.wavedec2(gray, "haar", level=3)
        detail_energy = 0.0
        total_energy = 0.0

        for i, c in enumerate(coeffs):
            if i == 0:
                # Approximation coefficients
                total_energy += np.sum(c**2)
            else:
                # Detail coefficients (tuple of cH, cV, cD)
                for detail in c:
                    e = np.sum(detail**2)
                    detail_energy += e
                    total_energy += e

        if total_energy == 0:
            return 0.0
        # Return fraction of energy in detail coefficients
        return float(detail_energy / total_energy)
    else:
        # Fallback: gradient-based detail energy
        gx = ndimage.sobel(gray, axis=1)
        gy = ndimage.sobel(gray, axis=0)
        gradient_energy = np.mean(gx**2 + gy**2)
        total_energy = np.mean(gray**2) + gradient_energy
        if total_energy == 0:
            return 0.0
        return float(gradient_energy / total_energy)


@_safe_metric
def compute_patch_complexity_variance(gray: np.ndarray, patch_size: int = 64) -> float:
    """
    Compute variance of per-patch complexity scores.

    Complexity per patch = normalized(entropy) + normalized(edge_density).
    High variance indicates uneven detail distribution across the image.
    """
    patches = _split_patches(gray, patch_size)
    if len(patches) < 2:
        return 0.0

    complexities = []
    for patch in patches:
        ent = _histogram_entropy(patch)
        edge_map = _get_edge_map(patch)
        ed = edge_map.sum() / edge_map.size if edge_map.size > 0 else 0.0
        # Combine entropy (max ~8) and edge density (max ~0.3) into a single score
        complexity = (ent / 8.0) * 0.7 + (ed / 0.3) * 0.3
        complexities.append(complexity)

    return float(np.var(complexities))


@_safe_metric
def compute_local_global_mismatch(gray: np.ndarray, patch_size: int = 64) -> float:
    """
    Compute mismatch between whole-image complexity and mean patch complexity.

    A large mismatch can indicate that local detail patterns differ significantly
    from the overall image structure, which may be a signal of AI generation
    or heavy post-processing.
    """
    # Global complexity
    global_entropy = _histogram_entropy(gray)
    global_edge_map = _get_edge_map(gray)
    global_ed = global_edge_map.sum() / global_edge_map.size if global_edge_map.size > 0 else 0.0
    global_complexity = (global_entropy / 8.0) * 0.7 + (global_ed / 0.3) * 0.3

    # Mean patch complexity
    patches = _split_patches(gray, patch_size)
    if len(patches) == 0:
        return 0.0

    patch_complexities = []
    for patch in patches:
        ent = _histogram_entropy(patch)
        edge_map = _get_edge_map(patch)
        ed = edge_map.sum() / edge_map.size if edge_map.size > 0 else 0.0
        patch_complexities.append((ent / 8.0) * 0.7 + (ed / 0.3) * 0.3)

    mean_patch = float(np.mean(patch_complexities))

    # Mismatch as absolute difference
    return abs(global_complexity - mean_patch)


@_safe_metric
def compute_scale_persistence(gray: np.ndarray) -> float:
    """
    Measure how much edge structure persists across multiple blur scales.

    Computes edge maps at several Gaussian blur levels and measures the
    correlation between consecutive scales. High persistence (high correlation)
    suggests robust structural features; low persistence may indicate
    superficial detail typical of some AI generators.
    """
    sigmas = [0.5, 1.0, 2.0, 4.0, 8.0]
    edge_maps = []

    for sigma in sigmas:
        blurred = ndimage.gaussian_filter(gray, sigma=sigma)
        edge_map = _get_edge_map(blurred)
        edge_maps.append(edge_map.ravel())

    if len(edge_maps) < 2:
        return 0.0

    # Compute correlation between consecutive scale edge maps
    correlations = []
    for i in range(len(edge_maps) - 1):
        a, b = edge_maps[i], edge_maps[i + 1]
        if a.std() == 0 or b.std() == 0:
            correlations.append(0.0)
        else:
            corr = np.corrcoef(a, b)[0, 1]
            correlations.append(float(corr) if np.isfinite(corr) else 0.0)

    # Scale persistence = mean correlation across scales
    return float(np.mean(correlations))


@_safe_metric
def compute_structural_stability(gray: np.ndarray, n_perturbations: int = 30) -> float:
    """
    Measure structural stability under stochastic noise injection.

    Adds Gaussian noise to the image ``n_perturbations`` times, computes
    Shannon entropy of each perturbed version, and returns the standard
    deviation of those entropies.  Lower values indicate that the image's
    information content is robust to small perturbations — a hallmark of
    genuine photographic or hand-crafted structure.  Higher values suggest
    the detail is superficial and collapses under noise.

    The noise is generated with a fixed seed (42) for reproducibility.

    Args:
        gray: 2D numpy array, float64, values in [0, 1].
        n_perturbations: Number of noise injection rounds (default 30).

    Returns:
        Standard deviation of Shannon entropies across perturbations.
    """
    rng = np.random.default_rng(42)
    entropies = np.empty(n_perturbations, dtype=np.float64)

    for i in range(n_perturbations):
        # Noise scaled to [0, 1] range (5.0/255.0 ≈ 0.0196)
        noise = rng.normal(0, 5.0 / 255.0, size=gray.shape)
        perturbed = np.clip(gray + noise, 0.0, 1.0)
        entropies[i] = _histogram_entropy(perturbed)

    return float(np.std(entropies))


# ---------------------------------------------------------------------------
# Convenience: compute all metrics at once
# ---------------------------------------------------------------------------


def compute_all_metrics(gray: np.ndarray) -> dict[str, float]:
    """
    Compute all 11 image-analysis metrics on a preprocessed grayscale image.

    Args:
        gray: 2D numpy array, float64, values in [0, 1], typically 512x512.

    Returns:
        Dictionary mapping metric names to their computed values.
    """
    return {
        "fractalDimension": compute_fractal_dimension(gray),
        "shannonEntropy": compute_shannon_entropy(gray),
        "lacunarity": compute_lacunarity(gray),
        "edgeDensity": compute_edge_density(gray),
        "localEntropyVariance": compute_local_entropy_variance(gray),
        "fourierSpectralSlope": compute_fourier_spectral_slope(gray),
        "waveletEnergy": compute_wavelet_energy(gray),
        "patchComplexityVariance": compute_patch_complexity_variance(gray),
        "localGlobalMismatch": compute_local_global_mismatch(gray),
        "scalePersistence": compute_scale_persistence(gray),
        "structuralStability": compute_structural_stability(gray),
    }
