"""Reference system: inverted pendulum (point mass, massless rod) on a cart.

Generalized coordinates: cart position ``x`` and pendulum angle ``th`` measured
from *upright* (th = 0 is the unstable equilibrium).  Input ``F`` is the force on
the cart.
"""
from __future__ import annotations

import math

import sympy as sp

from ..symbolic import Component, Namespace, System
from .components import ACCENT, HALF, STEEL, WARM, Spring, Track
from .registry import register_system

PIVOT_Y = 0.2  # pivot height above the ground (drawing only)

PRESETS = {
    "easy":   {"M": 2.0, "m": 0.10, "l": 1.00, "b": 0.5, "c": 0.01},
    "normal": {"M": 1.0, "m": 0.20, "l": 0.60, "b": 0.3, "c": 0.005},
    "hard":   {"M": 0.8, "m": 0.30, "l": 0.35, "b": 0.2, "c": 0.002},
}


class Cart(Component):
    """Cart of mass ``M`` with viscous friction ``b``; driven by force input ``F``."""

    PARAMS = {"M": 1.0, "b": 0.3}
    INPUTS = ("F",)

    def __init__(self, coord: str = "x", **kw: float) -> None:
        super().__init__(**kw)
        self.coord = coord

    def kinetic(self, ns: Namespace):
        return HALF * ns.p["M"] * ns.qd[self.coord] ** 2

    def dissipation(self, ns: Namespace):
        return HALF * ns.p["b"] * ns.qd[self.coord] ** 2

    def forces(self, ns: Namespace):
        return {self.coord: ns.u["F"]}

    def draw(self, surface, view, state, params):
        x = state[self.coord]
        w = 0.36 + 0.04 * params["M"]
        view.rect(surface, ACCENT, (x, 0.12), w, 0.16, radius=4)
        for dx in (-w * 0.3, w * 0.3):
            view.circle(surface, (40, 44, 56), (x + dx, 0.03), 0.03)


class PointPendulum(Component):
    """Point mass ``m`` on a massless rod of length ``l``; pivot damping ``c``."""

    PARAMS = {"m": 0.2, "l": 0.6, "g": 9.81, "c": 0.005}

    def __init__(self, cart_coord: str = "x", angle_coord: str = "th", **kw: float) -> None:
        super().__init__(**kw)
        self.xc, self.tc = cart_coord, angle_coord

    def kinetic(self, ns: Namespace):
        # velocity of the bob from d/dt of its position, via the chain rule
        m, l = ns.p["m"], ns.p["l"]
        th, thd, xd = ns.q[self.tc], ns.qd[self.tc], ns.qd[self.xc]
        vx = xd + l * sp.cos(th) * thd
        vy = -l * sp.sin(th) * thd
        return HALF * m * (vx ** 2 + vy ** 2)

    def potential(self, ns: Namespace):
        return ns.p["m"] * ns.p["g"] * ns.p["l"] * sp.cos(ns.q[self.tc])

    def dissipation(self, ns: Namespace):
        return HALF * ns.p["c"] * ns.qd[self.tc] ** 2

    def draw(self, surface, view, state, params):
        x, th, l = state[self.xc], state[self.tc], params["l"]
        pivot = (x, PIVOT_Y)
        bob = (x + l * math.sin(th), PIVOT_Y + l * math.cos(th))
        view.line(surface, STEEL, pivot, bob, 4)
        view.circle(surface, WARM, bob, 0.03 + 0.05 * math.sqrt(params["m"]))
        view.circle(surface, (230, 230, 240), pivot, 0.025)


@register_system("cart_pendulum")
def cart_pendulum(**param_overrides: float) -> System:
    """Cart + inverted pendulum with the game metadata the UI/controllers use."""
    system = System(
        "cart_pendulum", ["x", "th"],
        [Track(2.5), Cart(), PointPendulum()],
        angular=["th"],
        meta={
            "game": True, "pos": "x", "angle": "th", "force_input": "F",
            "track_half": 2.5, "fail_angle": math.pi / 4, "force_range": (3.0, 25.0),
            "presets": PRESETS, "default_preset": "normal",
            "sliders": [("m", "pendulum mass (kg)", 0.05, 1.0),
                        ("l", "pendulum length (m)", 0.2, 1.2),
                        ("c", "pivot damping", 0.0, 0.05),
                        ("M", "cart mass (kg)", 0.5, 5.0)],
        },
    )
    for k, v in PRESETS["normal"].items():
        system.set_param(k, v)
    for k, v in param_overrides.items():
        system.set_param(k, v)
    return system


@register_system("cart_pendulum_spring")
def cart_pendulum_spring(k: float = 8.0) -> System:
    """Same system, plus a spring tethering the cart to the left wall.

    Adding a physical element is one line: ``add_component(Spring(...))``.
    """
    system = cart_pendulum()
    system.name = "cart_pendulum_spring"
    system.add_component(Spring("x", k=k, rest=0.0, anchor=-2.5, y=0.12, half_width=0.2))
    system.meta["sliders"] = system.meta["sliders"] + [("k", "wall spring k (N/m)", 0.0, 40.0)]
    return system
