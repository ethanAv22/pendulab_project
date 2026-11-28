"""Fixed-step integrators (kept dependency-free for speed and determinism)."""
from __future__ import annotations

from typing import Callable

import numpy as np

Deriv = Callable[[np.ndarray], np.ndarray]


def rk4(f: Deriv, s: np.ndarray, h: float) -> np.ndarray:
    """One classical Runge-Kutta 4 step of ds/dt = f(s) with step ``h``."""
    k1 = f(s)
    k2 = f(s + 0.5 * h * k1)
    k3 = f(s + 0.5 * h * k2)
    k4 = f(s + h * k3)
    return s + (h / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
