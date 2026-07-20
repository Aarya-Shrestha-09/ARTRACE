"""
ArtTrace 2D Minkowski Functionals.

Computes Minkowski Functionals (MFs) on thresholded binary image excursions
to detect unnatural phase-percolation transitions that distinguish physical
paint/ink media from algorithmically generated imagery.

The three Minkowski Functionals in 2D are:
    M₀ — Volume (relative foreground area)
    M₁ — Boundary (boundary pixel fraction)
    M₂ — Euler-Poincaré characteristic (topology: components − holes)

These are computed across a threshold sweep ρ ∈ [0.05, 0.95] and the
full curve arrays are stored for diagnostic analysis.
"""

from __future__ import annotations

import logging

import numpy as np
from scipy import ndimage

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Core Minkowski computation
# ---------------------------------------------------------------------------


def _compute_boundary_pixels(binary: np.ndarray) -> int:
    """Count boundary pixels using morphological erosion.

    A boundary pixel is a foreground pixel that has at least one
    background neighbor (4-connectivity).
    """
    if binary.sum() == 0:
        return 0
    eroded = ndimage.binary_erosion(binary, structure=np.ones((3, 3)))
    boundary = binary & ~eroded
    return int(boundary.sum())


def _compute_euler_characteristic(binary: np.ndarray) -> int:
    """Compute the Euler-Poincaré characteristic χ = C_white − C_black.

    C_white is the number of connected components of foreground pixels
    and C_black is the number of connected components of background pixels
    that are fully enclosed (holes).
    """
    # Connected components of foreground (white)
    _, c_white = ndimage.label(binary)

    # Connected components of background (black) — excluding the infinite
    # exterior component.  We flood-fill from the border to identify
    # the exterior, then count interior components.
    background = ~binary

    # Label all background components
    bg_labeled, c_bg_total = ndimage.label(background)

    # Identify border-touching labels (the exterior)
    border_labels = set()
    h, w = binary.shape
    for arr in [bg_labeled[0, :], bg_labeled[-1, :],
                bg_labeled[:, 0], bg_labeled[:, -1]]:
        border_labels.update(arr[arr > 0].tolist())

    # Holes = background components NOT touching the border
    c_black = c_bg_total - len(border_labels)
    c_black = max(0, c_black)

    return c_white - c_black


def compute_minkowski_functionals(
    gray: np.ndarray,
    n_thresholds: int = 50,
) -> dict:
    """Compute Minkowski Functionals across a threshold sweep.

    For each threshold ρ ∈ [0.05, 0.95], binarises the image and
    computes the three Minkowski Functionals:
        V(ρ) = N_white / N_total               (volume/area)
        S(ρ) = N_boundary / N_total             (boundary)
        χ(ρ) = (C_white − C_black) / N_total   (Euler characteristic)

    Args:
        gray: 2D float64 array in [0, 1], shape (H, W).
        n_thresholds: Number of threshold levels to scan.

    Returns:
        Dictionary with:
            Scalar summaries:
                - ``minkowskiVolumeMax``: max V(ρ) across thresholds
                - ``minkowskiBoundaryMax``: max S(ρ) across thresholds
                - ``eulerCharMin``: min χ(ρ) across thresholds
                - ``eulerCharMax``: max χ(ρ) across thresholds
                - ``percolationThreshold``: ρ at which χ crosses zero
                  (from positive to negative), or 0.5 if no crossing found
            Curve data (for rawCurveData storage):
                - ``curves``: dict with keys ``thresholds``, ``volume``,
                  ``boundary``, ``euler``
    """
    try:
        h, w = gray.shape
        n_total = float(h * w)
        if n_total == 0:
            return _fallback_result()

        thresholds = np.linspace(0.05, 0.95, n_thresholds)

        volumes = np.zeros(n_thresholds, dtype=np.float64)
        boundaries = np.zeros(n_thresholds, dtype=np.float64)
        eulers = np.zeros(n_thresholds, dtype=np.float64)

        for i, rho in enumerate(thresholds):
            binary = gray > rho

            # M₀: Volume
            n_white = binary.sum()
            volumes[i] = n_white / n_total

            # M₁: Boundary
            n_bound = _compute_boundary_pixels(binary)
            boundaries[i] = n_bound / n_total

            # M₂: Euler characteristic
            chi = _compute_euler_characteristic(binary)
            eulers[i] = chi / n_total

        # Scalar summaries
        volume_max = float(np.max(volumes))
        boundary_max = float(np.max(boundaries))
        euler_min = float(np.min(eulers))
        euler_max = float(np.max(eulers))

        # Percolation threshold: ρ where χ crosses zero (positive → negative)
        percolation_threshold = 0.5  # default
        for i in range(len(eulers) - 1):
            if eulers[i] > 0 and eulers[i + 1] <= 0:
                # Linear interpolation for the crossing point
                t = eulers[i] / (eulers[i] - eulers[i + 1] + 1e-12)
                percolation_threshold = float(
                    thresholds[i] + t * (thresholds[i + 1] - thresholds[i])
                )
                break

        return {
            "minkowskiVolumeMax": volume_max,
            "minkowskiBoundaryMax": boundary_max,
            "eulerCharMin": euler_min,
            "eulerCharMax": euler_max,
            "percolationThreshold": round(percolation_threshold, 4),
            "curves": {
                "thresholds": thresholds.tolist(),
                "volume": volumes.tolist(),
                "boundary": boundaries.tolist(),
                "euler": eulers.tolist(),
            },
        }

    except Exception as e:
        logger.warning("Minkowski functional computation failed: %s", e)
        return _fallback_result()


def _fallback_result() -> dict:
    """Return zeroed fallback result for Minkowski functionals."""
    return {
        "minkowskiVolumeMax": 0.0,
        "minkowskiBoundaryMax": 0.0,
        "eulerCharMin": 0.0,
        "eulerCharMax": 0.0,
        "percolationThreshold": 0.5,
        "curves": {},
    }
