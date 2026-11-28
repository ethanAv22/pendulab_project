"""Model-aware cascaded PD controller (an alternative to LQR)."""
from __future__ import annotations

import numpy as np

from ..symbolic import System
from .base import Controller


class CascadePDController(Controller):
    """Inner loop: PD on the pendulum angle; outer loop: PD on cart position.

    The outer loop commands a small lean angle (theta_ref = -(wx^2 x + 2 zx wx xd)/g)
    that makes the cart drift back to the centre.  Gains are scaled from the
    current parameters so the controller follows slider changes.
    """

    def __init__(self, system: System, input_name: str = "F", wn_factor: float = 2.2, zeta: float = 0.8,
                 wx_factor: float = 0.22, zx: float = 1.0, u_max: float = 40.0) -> None:
        super().__init__(system)
        self.input_name, self.zeta, self.zx, self.u_max = input_name, zeta, zx, u_max
        self.wn_factor, self.wx_factor = wn_factor, wx_factor
        self.wn = self.wx = self.kp = self.kd = 0.0
        self.g = 9.81

    def retune(self) -> None:
        p = self.system.params
        self.g = p["g"]
        w0 = (p["g"] / p["l"]) ** 0.5          # pendulum's natural rate sets both loop speeds
        self.wn, self.wx = self.wn_factor * w0, self.wx_factor * w0
        scale = (p["M"] + p["m"]) * p["l"]
        self.kp = scale * (p["g"] / p["l"] + self.wn ** 2)
        self.kd = scale * 2 * self.zeta * self.wn

    def compute(self, state: np.ndarray) -> dict[str, float]:
        x, th, xd, thd = state
        th_ref = -(self.wx ** 2 * x + 2 * self.zx * self.wx * xd) / self.g
        u = self.kp * (th - th_ref) + self.kd * thd
        return {self.input_name: float(np.clip(u, -self.u_max, self.u_max))}
