"""
ArtTrace Module A — Oil Paintings, Impasto, and Painterly Media.

Computes 5 metrics focused on 3D surface complexity, physical turbulence,
and asymmetric multifractal scaling:

1. WTMM Hölder Exponent
2. Wavelet Leader Singularity Spectrum Width (Δα)
3. Log-Cumulant c₁ (smoothness)
4. Log-Cumulant c₂ (heterogeneity)
5. Fractal Turbulence Index (FTI)
"""

from __future__ import annotations

import logging

import numpy as np
from scipy import stats

from analysis_engine.style_base import register_module, safe_metric

logger = logging.getLogger(__name__)

# Try importing PyWavelets
pywt = None
try:
    import pywt

    _HAS_PYWT = True
except ImportError:
    _HAS_PYWT = False
    logger.info("PyWavelets not available; oil painting metrics will use fallbacks.")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _wavelet_leaders_1d(signal: np.ndarray, wavelet: str = "db3", max_level: int = 6) -> dict:
    """Compute wavelet leaders and structure function scaling exponents.

    Returns a dict with:
        leaders: list of arrays (per level)
        zeta_q:  scaling exponent ζ(q) for q in [-3, 3]
        delta_alpha: singularity spectrum width Δα
        c1, c2: first two log-cumulants
    """
    if not _HAS_PYWT:
        return {"leaders": [], "zeta_q": np.zeros(13), "delta_alpha": 0.0, "c1": 0.0, "c2": 0.0}

    assert pywt is not None
    n = len(signal)
    level = min(max_level, pywt.dwt_max_level(n, wavelet))
    if level < 2:
        return {"leaders": [], "zeta_q": np.zeros(13), "delta_alpha": 0.0, "c1": 0.0, "c2": 0.0}

    # Decompose
    coeffs = pywt.wavedec(signal, wavelet, level=level)

    # Compute wavelet leaders: L(j,k) = sup of |d(λ')| over 3λ_{j,k}
    leaders_by_level: list[np.ndarray] = []
    for j in range(1, len(coeffs)):
        d = np.abs(coeffs[j])
        if len(d) < 3:
            leaders_by_level.append(d.copy())
            continue
        # Supremum over 3-neighbourhood
        leaders = np.empty(len(d), dtype=np.float64)
        leaders[0] = max(d[0], d[1])
        leaders[-1] = max(d[-2], d[-1])
        for k in range(1, len(d) - 1):
            leaders[k] = max(d[k - 1], d[k], d[k + 1])
        leaders_by_level.append(leaders)

    # Structure function S(j, q) = mean(L^q) for q in [-3, 3]
    q_values = np.linspace(-3.0, 3.0, 13)
    scales = []
    structure = []

    for j, L in enumerate(leaders_by_level):
        L_pos = L[L > 0]
        if len(L_pos) < 2:
            continue
        scales.append(2 ** (j + 1))
        row = []
        for q in q_values:
            row.append(np.mean(L_pos ** q))
        structure.append(row)

    if len(structure) < 2:
        return {"leaders": leaders_by_level, "zeta_q": np.zeros(13),
                "delta_alpha": 0.0, "c1": 0.0, "c2": 0.0}

    scales_arr = np.array(scales, dtype=np.float64)
    structure_arr = np.array(structure, dtype=np.float64)

    # ζ(q) = slope of log2(S(j,q)) vs j
    log_scales = np.log2(scales_arr)
    zeta_q = np.zeros(len(q_values))
    for qi in range(len(q_values)):
        col = structure_arr[:, qi]
        valid = col > 0
        if valid.sum() >= 2:
            slope, _, _, _, _ = stats.linregress(log_scales[valid], np.log2(col[valid]))
            zeta_q[qi] = float(slope)

    # τ(q) = ζ(q) - 1  (for normalisation convention)
    tau_q = zeta_q - 1.0

    # Legendre transform → singularity spectrum
    # α(q) = dτ/dq, f(α) = qα - τ
    dq = q_values[1] - q_values[0]
    alpha_q = np.gradient(tau_q, dq)
    f_alpha = q_values * alpha_q - tau_q

    # Spectrum width
    delta_alpha = float(np.max(alpha_q) - np.min(alpha_q)) if len(alpha_q) > 0 else 0.0

    # Log-cumulant expansion: ζ(q) ≈ c₁q + (c₂/2)q² + ...
    # Fit polynomial of degree 3 to ζ(q)
    try:
        poly_coeffs = np.polyfit(q_values, zeta_q, 3)
        # poly_coeffs = [a3, a2, a1, a0] for a3*q³ + a2*q² + a1*q + a0
        # ζ(q) = c1*q + (c2/2)*q² + (c3/6)*q³
        # So: c1 = a1, c2 = 2*a2, c3 = 6*a3
        c1 = float(poly_coeffs[2])  # coefficient of q
        c2 = float(2.0 * poly_coeffs[1])  # coefficient of q²
    except (np.linalg.LinAlgError, ValueError):
        c1, c2 = 0.0, 0.0

    return {
        "leaders": leaders_by_level,
        "zeta_q": zeta_q,
        "delta_alpha": delta_alpha,
        "c1": c1,
        "c2": c2,
    }


# ---------------------------------------------------------------------------
# Public metric functions
# ---------------------------------------------------------------------------


@safe_metric
def compute_wtmm_holder_exponent(gray: np.ndarray) -> float:
    """Estimate the dominant Hölder exponent via CWT modulus maxima.

    The Hölder exponent α characterises local regularity.
    $$|W(a, b)| \propto a^{\alpha(b) + 1/2}$$  — we extract α from the median ridge slope.

    For efficiency, we operate on 8 randomly-sampled rows of the image.
    """
    if not _HAS_PYWT:
        return 0.0
    assert pywt is not None

    h, w = gray.shape
    rng = np.random.default_rng(42)
    row_indices = rng.choice(h, size=min(8, h), replace=False)

    holder_estimates: list[float] = []
    scales = np.arange(1, 17)

    for ri in row_indices:
        signal = gray[ri, :]
        if signal.std() < 1e-10:
            continue

        # CWT with Ricker (Mexican hat) wavelet
        cwt_matrix = np.zeros((len(scales), len(signal)), dtype=np.float64)
        wavelet_obj = pywt.ContinuousWavelet("mexh")
        int_psi, x_grid = pywt.integrate_wavelet(wavelet_obj, precision=8)
        step = x_grid[1] - x_grid[0]
        for si, s in enumerate(scales):
            j = np.arange(s * (x_grid[-1] - x_grid[0]) + 1) / (s * step)
            j = j.astype(int)
            j = j[j < len(int_psi)]
            if len(j) < 2:
                continue
            int_psi_scale = int_psi[j]
            conv = np.convolve(signal, int_psi_scale[::-1], mode="same")
            cwt_matrix[si, :] = conv

        # Find modulus maxima ridges
        modulus = np.abs(cwt_matrix)
        # Take the maximum modulus across positions for each scale
        max_mod = np.max(modulus, axis=1)
        max_mod = max_mod[max_mod > 0]

        if len(max_mod) >= 3:
            valid_scales = scales[:len(max_mod)]
            log_a = np.log(valid_scales.astype(np.float64))
            log_w = np.log(max_mod)
            slope, _, _, _, _ = stats.linregress(log_a, log_w)
            # |W(a,b)| ∝ a^(α + 1/2), so α = slope - 0.5
            alpha = slope - 0.5
            holder_estimates.append(alpha)

    if not holder_estimates:
        return 0.0
    return float(np.median(holder_estimates))


@safe_metric
def compute_wavelet_leader_spectrum_width(gray: np.ndarray) -> float:
    """Compute the multifractal singularity spectrum width Δα.

    $$\Delta\alpha = \alpha_{max} - \alpha_{min}$$ from the Legendre transform of ζ(q).
    Wider spectra indicate richer multifractal structure — typical of
    physical paint application.
    """
    # Average over 8 row profiles for stability
    h = gray.shape[0]
    rng = np.random.default_rng(42)
    row_indices = rng.choice(h, size=min(8, h), replace=False)

    widths: list[float] = []
    for ri in row_indices:
        result = _wavelet_leaders_1d(gray[ri, :])
        if result["delta_alpha"] > 0:
            widths.append(result["delta_alpha"])

    if not widths:
        return 0.0
    return float(np.mean(widths))


@safe_metric
def compute_log_cumulant_c1(gray: np.ndarray) -> float:
    """Compute the first log-cumulant c₁ (smoothness) from ζ(q).

    c₁ is the linear coefficient in the polynomial expansion
    $$\zeta(q) \approx c_1 q + \frac{c_2}{2}q^2 + \dots$$
    """
    h = gray.shape[0]
    rng = np.random.default_rng(42)
    row_indices = rng.choice(h, size=min(8, h), replace=False)

    c1_values: list[float] = []
    for ri in row_indices:
        result = _wavelet_leaders_1d(gray[ri, :])
        if abs(result["c1"]) > 1e-12:
            c1_values.append(result["c1"])

    if not c1_values:
        return 0.0
    return float(np.mean(c1_values))


@safe_metric
def compute_log_cumulant_c2(gray: np.ndarray) -> float:
    """Compute the second log-cumulant c₂ (heterogeneity/intermittency).

    c₂ < 0 indicates multifractal behaviour (typical of turbulent paint).
    c₂ ≈ 0 indicates monofractal (typical of uniform digital rendering).
    """
    h = gray.shape[0]
    rng = np.random.default_rng(42)
    row_indices = rng.choice(h, size=min(8, h), replace=False)

    c2_values: list[float] = []
    for ri in row_indices:
        result = _wavelet_leaders_1d(gray[ri, :])
        if abs(result["c2"]) > 1e-12:
            c2_values.append(result["c2"])

    if not c2_values:
        return 0.0
    return float(np.mean(c2_values))


@safe_metric
def compute_fractal_turbulence_index(gray: np.ndarray) -> float:
    """Compute the Fractal Turbulence Index (FTI).

    $$FTI = \Delta\alpha \times (1 - H(2))$$

    where Δα is the singularity spectrum width and H(2) is the Hurst
    exponent estimated from the structure function at q=2.
    Higher FTI indicates more turbulent, physically complex surface.
    """
    h = gray.shape[0]
    rng = np.random.default_rng(42)
    row_indices = rng.choice(h, size=min(8, h), replace=False)

    fti_values: list[float] = []
    for ri in row_indices:
        result = _wavelet_leaders_1d(gray[ri, :])
        delta_alpha = result["delta_alpha"]
        zeta_q = result["zeta_q"]
        # q=2 is at index 10 in linspace(-3, 3, 13)
        # Index for q=2: (2 - (-3)) / (6/12) = 5 / 0.5 = 10
        h2 = zeta_q[10] / 2.0 if len(zeta_q) > 10 else 0.0  # H(2) = ζ(2)/2
        fti = delta_alpha * (1.0 - h2)
        if np.isfinite(fti):
            fti_values.append(fti)

    if not fti_values:
        return 0.0
    return float(np.mean(fti_values))


# ---------------------------------------------------------------------------
# Angular 2D-MFDFA: Anisotropic Asymmetry Ratio
# ---------------------------------------------------------------------------


@safe_metric
def compute_anisotropic_asymmetry_ratio(gray: np.ndarray) -> float:
    """Compute the Anisotropic Asymmetry Ratio (AAR) via directional 2D-MFDFA.

    For each angle θ ∈ [0°, 180°) in 15° steps:
    1. Rotate the luminance map by θ.
    2. Extract row profiles and compute wavelet-leader Δα(θ).
    3. $$AAR = \frac{\max_\theta \Delta\alpha(\theta)}{\min_\theta \Delta\alpha(\theta)}$$

    AAR significantly > 1.0 indicates anisotropic brushwork — a hallmark
    of physical human painting.  AAR ≈ 1.0 indicates isotropic (uniform)
    structure, more typical of algorithmic generation.
    """
    from scipy.ndimage import rotate as ndimage_rotate

    angles = np.arange(0, 180, 15)  # 12 angles
    delta_alphas: list[float] = []

    rng = np.random.default_rng(42)

    for theta in angles:
        # Rotate the image
        if theta == 0:
            rotated = gray
        else:
            rotated = ndimage_rotate(gray, theta, reshape=False, order=1, mode="reflect")

        h = rotated.shape[0]
        # Sample 6 row profiles
        row_indices = rng.choice(h, size=min(6, h), replace=False)

        widths: list[float] = []
        for ri in row_indices:
            result = _wavelet_leaders_1d(rotated[ri, :])
            if result["delta_alpha"] > 0:
                widths.append(result["delta_alpha"])

        if widths:
            delta_alphas.append(float(np.mean(widths)))
        else:
            delta_alphas.append(0.0)

    # Filter out zeros
    nonzero = [da for da in delta_alphas if da > 1e-12]
    if len(nonzero) < 2:
        return 1.0

    aar = max(nonzero) / min(nonzero)
    return float(aar)


# ---------------------------------------------------------------------------
# Module entry point
# ---------------------------------------------------------------------------


def compute_style_metrics(gray: np.ndarray, rgb: np.ndarray) -> dict[str, float]:
    """Compute all 6 oil-painting style metrics.

    Args:
        gray: 2D float64 array in [0, 1], shape (512, 512).
        rgb:  3D float64 array in [0, 1], shape (512, 512, 3).

    Returns:
        Dictionary of metric name → value.
    """
    return {
        "wtmmHolderExponent": compute_wtmm_holder_exponent(gray),
        "waveletLeaderSpectrumWidth": compute_wavelet_leader_spectrum_width(gray),
        "logCumulantC1": compute_log_cumulant_c1(gray),
        "logCumulantC2": compute_log_cumulant_c2(gray),
        "fractalTurbulenceIndex": compute_fractal_turbulence_index(gray),
        "anisotropicAsymmetryRatio": compute_anisotropic_asymmetry_ratio(gray),
    }


# Register for oil and acrylic media (watercolor now has its own module)
register_module(["oil", "acrylic"], compute_style_metrics)
