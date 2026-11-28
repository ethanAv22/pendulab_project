"""LQR balancing controller designed from the symbolic linearization."""
from __future__ import annotations

import numpy as np
from scipy.linalg import solve_continuous_are

from ..symbolic import System
from .base import Controller


class LQRController(Controller):
    """u = -K (s - s_ref), K from the continuous algebraic Riccati equation.

    The "swing limit" on the cart comes from (a) the position/velocity weights in
    ``Q``, which pull the cart back toward the reference, and (b) saturating the
    force at ``u_max``.  Gains are recomputed whenever a parameter changes.
    """

    def __init__(self, system: System, input_name: str = "F", q_diag=(2.0, 80.0, 1.0, 8.0),
                 r: float = 0.05, u_max: float = 40.0, reference: dict[str, float] | None = None) -> None:
        super().__init__(system)
        self.input_name = input_name
        self.Q = np.diag(q_diag)
        self.R = np.array([[r]])
        self.u_max = u_max
        self.ref = np.zeros(2 * system.n)
        for name, val in (reference or {}).items():
            self.ref[system.coords.index(name)] = val
        self.K = np.zeros((1, 2 * system.n))
        self._wrap = [system.coords.index(c) for c in system.angular]

    def retune(self) -> None:
        A, B = self.system.linearize()
        b = B[:, [self.system.input_names.index(self.input_name)]]
        P = solve_continuous_are(A, b, self.Q, self.R)
        self.K = np.linalg.solve(self.R, b.T @ P)

    def compute(self, state: np.ndarray) -> dict[str, float]:
        err = state - self.ref
        for i in self._wrap:
            err[i] = (err[i] + np.pi) % (2 * np.pi) - np.pi
        u = float(-(self.K @ err)[0])
        return {self.input_name: float(np.clip(u, -self.u_max, self.u_max))}
