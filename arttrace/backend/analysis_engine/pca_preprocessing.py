"""
ArtTrace PCA residual preprocessing.

Extracts low-correlation PCA residual signals from grayscale images to
detect high-frequency physical anomalies (dry friction, paper grain, canvas
noise, digital anti-aliasing) that are invisible in the full-spectrum image.

The residual image is then analyzed with foundational complexity metrics
to reveal subtle AI artifacts hidden beneath dominant visual content.
"""

from __future__ import annotations

import logging

import numpy as np

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# PCA residual extraction
# ---------------------------------------------------------------------------


def extract_pca_residual(
    gray: np.ndarray,
    patch_size: int = 16,
    n_components_keep: int = 3,
) -> np.ndarray:
    """Extract the PCA residual (low-eigenvalue components) from a grayscale image.

    Process:
    1. Segment the image into overlapping patches of size ``patch_size × patch_size``.
    2. Stack patches into a 2D matrix and center (subtract mean).
    3. Compute PCA via SVD.
    4. Reconstruct using *only* the ``n_components_keep`` smallest-eigenvalue
       principal components (the residual noise / physical micro-texture).
    5. Reassemble the residual patches back into a full image.

    Args:
        gray: 2D float64 array in [0, 1], shape (H, W).
        patch_size: Side length of each square patch (default 16).
        n_components_keep: Number of lowest-variance components to retain
                           in the residual reconstruction (default 3).

    Returns:
        2D float64 array of the same shape as ``gray``, containing the
        PCA residual image normalised to [0, 1].
    """
    h, w = gray.shape
    step = patch_size // 2  # 50% overlap
    if step < 1:
        step = 1

    # Collect patches
    patches: list[np.ndarray] = []
    positions: list[tuple[int, int]] = []

    for y in range(0, h - patch_size + 1, step):
        for x in range(0, w - patch_size + 1, step):
            patch = gray[y : y + patch_size, x : x + patch_size]
            patches.append(patch.ravel())
            positions.append((y, x))

    if len(patches) < n_components_keep + 1:
        # Not enough patches — return zeros (no residual signal)
        return np.zeros_like(gray)

    # Build patch matrix: (n_patches, patch_size²)
    patch_matrix = np.array(patches, dtype=np.float64)
    patch_mean = patch_matrix.mean(axis=0)
    centered = patch_matrix - patch_mean

    # SVD — full_matrices=False for efficiency
    try:
        U, S, Vt = np.linalg.svd(centered, full_matrices=False)
    except np.linalg.LinAlgError:
        logger.warning("SVD failed in PCA residual extraction; returning zeros.")
        return np.zeros_like(gray)

    # Keep only the n_components_keep SMALLEST eigenvalue components
    # (these are the last columns of Vt / last singular values)
    n_total = min(len(S), Vt.shape[0])
    if n_components_keep >= n_total:
        n_components_keep = max(1, n_total - 1)

    # Zero out the top (dominant) components, keep only the tail
    S_residual = np.zeros_like(S)
    S_residual[-n_components_keep:] = S[-n_components_keep:]

    # Reconstruct residual patches
    residual_centered = U @ np.diag(S_residual) @ Vt
    residual_patches = residual_centered  # don't add mean back — we want the residual

    # Reassemble into image with averaging in overlap regions
    residual_image = np.zeros_like(gray)
    weight_map = np.zeros_like(gray)

    for idx, (y, x) in enumerate(positions):
        patch_2d = residual_patches[idx].reshape(patch_size, patch_size)
        residual_image[y : y + patch_size, x : x + patch_size] += patch_2d
        weight_map[y : y + patch_size, x : x + patch_size] += 1.0

    # Average overlapping regions
    mask = weight_map > 0
    residual_image[mask] /= weight_map[mask]

    # Normalise to [0, 1]
    r_min = residual_image.min()
    r_max = residual_image.max()
    if r_max - r_min > 1e-12:
        residual_image = (residual_image - r_min) / (r_max - r_min)
    else:
        residual_image = np.zeros_like(gray)

    return residual_image


# ---------------------------------------------------------------------------
# Residual-based complexity metrics
# ---------------------------------------------------------------------------


def compute_residual_metrics(gray: np.ndarray) -> dict[str, float]:
    """Compute foundational complexity metrics on the PCA residual image.

    Runs fractal dimension, Shannon entropy, and lacunarity on the
    extracted residual signal to detect subtle AI artifacts.

    Args:
        gray: 2D float64 array in [0, 1], shape (H, W).

    Returns:
        Dictionary with keys:
            - ``residualFractalDim``
            - ``residualEntropy``
            - ``residualLacunarity``
    """
    try:
        from analysis_engine.metrics import (
            compute_fractal_dimension,
            compute_lacunarity,
            compute_shannon_entropy,
        )

        residual = extract_pca_residual(gray)

        fd = compute_fractal_dimension(residual)
        ent = compute_shannon_entropy(residual)
        lac = compute_lacunarity(residual)

        return {
            "residualFractalDim": float(fd) if np.isfinite(fd) else 0.0,
            "residualEntropy": float(ent) if np.isfinite(ent) else 0.0,
            "residualLacunarity": float(lac) if np.isfinite(lac) else 0.0,
        }
    except Exception as e:
        logger.warning("PCA residual metric computation failed: %s", e)
        return {
            "residualFractalDim": 0.0,
            "residualEntropy": 0.0,
            "residualLacunarity": 0.0,
        }
