"""
ArtTrace style-specific analysis — shared base utilities.

Provides the safe_metric decorator, integral image builder, log-log regression
helper, Welch's t-test, and the medium→module dispatch registry.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Callable

import numpy as np
from scipy import stats

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Safe-metric decorator (mirrors metrics.py pattern)
# ---------------------------------------------------------------------------


def safe_metric(func: Callable) -> Callable:
    """Decorator: catch exceptions in metric functions and return 0.0."""

    def wrapper(*args, **kwargs):
        try:
            result = func(*args, **kwargs)
            if result is None or not np.isfinite(result):
                return 0.0
            return float(result)
        except Exception as e:
            logger.warning("Style metric '%s' failed: %s", func.__name__, e)
            return 0.0

    wrapper.__name__ = func.__name__
    wrapper.__doc__ = func.__doc__
    return wrapper


# ---------------------------------------------------------------------------
# Shared numerical helpers
# ---------------------------------------------------------------------------


def build_integral_image(arr: np.ndarray) -> np.ndarray:
    """Build a summed-area table with a zero-padded top row and left column.

    Given an (H, W) array, returns an (H+1, W+1) integral image where
    ``I[y2, x2] - I[y1, x2] - I[y2, x1] + I[y1, x1]`` gives the sum of
    the original array over the rectangle ``[y1:y2, x1:x2]`` in O(1).
    """
    h, w = arr.shape[:2]
    integral = np.zeros((h + 1, w + 1), dtype=np.float64)
    integral[1:, 1:] = np.cumsum(np.cumsum(arr, axis=0), axis=1)
    return integral


def log_log_regression(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Perform linear regression on log₁₀(x) vs log₁₀(y).

    Returns (slope, r_squared).  Both *x* and *y* must be strictly positive.
    Returns (0.0, 0.0) if fewer than 3 valid points remain.
    """
    valid = (x > 0) & (y > 0) & np.isfinite(x) & np.isfinite(y)
    if valid.sum() < 3:
        return 0.0, 0.0
    lx = np.log10(x[valid].astype(np.float64))
    ly = np.log10(y[valid].astype(np.float64))
    slope, _intercept, r_value, _p, _se = stats.linregress(lx, ly)
    return float(slope), float(r_value ** 2)


def welch_t_test(
    sample_mean: float,
    sample_std: float,
    sample_n: int,
    pop_mean: float,
    pop_std: float,
    pop_n: int = 30,
) -> float:
    r"""Compute the Welch two-sample t-statistic.

    .. math::

        t = \frac{\bar{X}_1 - \bar{X}_2}
                 {\sqrt{\frac{s_1^2}{n_1} + \frac{s_2^2}{n_2}}}

    Returns the raw t-value.  Positive means sample_mean > pop_mean.
    """
    denom_sq = 0.0
    if sample_n > 0 and sample_std > 0:
        denom_sq += (sample_std ** 2) / sample_n
    if pop_n > 0 and pop_std > 0:
        denom_sq += (pop_std ** 2) / pop_n
    if denom_sq <= 0:
        return 0.0
    return float((sample_mean - pop_mean) / np.sqrt(denom_sq))


# ---------------------------------------------------------------------------
# Module registry — populated lazily by each style module at import time
# ---------------------------------------------------------------------------

# Mapping from medium string → callable(gray, rgb) -> dict[str, float]
MEDIUM_TO_MODULE: dict[str, Callable[[np.ndarray, np.ndarray], dict[str, float]]] = {}


def register_module(mediums: list[str], func: Callable) -> None:
    """Register *func* as the style-metrics computer for the given media."""
    for m in mediums:
        MEDIUM_TO_MODULE[m] = func
