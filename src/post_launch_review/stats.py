"""Small, dependency-free statistics: means, deviations, Welch interval, Cohen's d, OLS slope."""

from __future__ import annotations

import math
from collections.abc import Sequence


def mean(xs: Sequence[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def sd(xs: Sequence[float]) -> float | None:
    """Sample standard deviation (n - 1)."""
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def welch_ci(a: Sequence[float], b: Sequence[float], z: float = 1.96
             ) -> tuple[float, float] | None:
    """95% interval for mean(b) - mean(a), Welch standard error, normal approximation."""
    sa, sb = sd(a), sd(b)
    if sa is None or sb is None:
        return None
    se = math.sqrt(sa * sa / len(a) + sb * sb / len(b))
    d = sum(b) / len(b) - sum(a) / len(a)
    return d - z * se, d + z * se


def cohens_d(a: Sequence[float], b: Sequence[float]) -> float | None:
    """Standardised difference (mean(b) - mean(a)) / pooled sd. None if undefined."""
    sa, sb = sd(a), sd(b)
    if sa is None or sb is None:
        return None
    pooled = math.sqrt(((len(a) - 1) * sa * sa + (len(b) - 1) * sb * sb) / (len(a) + len(b) - 2))
    if pooled == 0:
        return None
    return (sum(b) / len(b) - sum(a) / len(a)) / pooled


def slope(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    """Ordinary least squares slope of ys on xs."""
    if len(xs) < 3:
        return None
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx


def effect_label(d: float | None) -> str:
    """Cohen's conventional words for |d|."""
    if d is None:
        return "n/a"
    a = abs(d)
    if a < 0.2:
        return "negligible"
    if a < 0.5:
        return "small"
    if a < 0.8:
        return "medium"
    return "large"
