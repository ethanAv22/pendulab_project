"""Reusable building blocks.  Each one is a small ``Component`` subclass."""
from __future__ import annotations

import math

import sympy as sp

from ..symbolic import Component, Namespace

HALF = sp.Rational(1, 2)
STEEL = (150, 160, 175)
ACCENT = (90, 170, 255)
WARM = (255, 150, 80)
GREY = (70, 76, 92)


class Track(Component):
    """Ground + end stops (drawing only; the *game* decides what hitting an end means)."""

    def __init__(self, half_length: float = 2.5) -> None:
        super().__init__()
        self.half_length = half_length

    def draw(self, surface, view, state, params):
        h = self.half_length
        view.line(surface, GREY, (-h - 0.3, 0.0), (h + 0.3, 0.0), 3)
        for sgn in (-1, 1):
            view.rect(surface, WARM, (sgn * (h + 0.06), 0.17), 0.08, 0.34)


class Mass1D(Component):
    """A block of mass ``m`` sliding along coordinate ``coord`` (optionally driven)."""

    PARAMS = {"m": 1.0}

    def __init__(self, coord: str = "x", driven: str | None = "F", **kw: float) -> None:
        super().__init__(**kw)
        self.coord = coord
        self.driven = driven

    @property
    def inputs(self):
        return (self.driven,) if self.driven else ()

    def kinetic(self, ns: Namespace):
        return HALF * ns.p["m"] * ns.qd[self.coord] ** 2

    def forces(self, ns: Namespace):
        return {self.coord: ns.u[self.driven]} if self.driven else {}

    def draw(self, surface, view, state, params):
        x = state[self.coord]
        w = 0.25 + 0.1 * math.sqrt(params["m"])
        view.rect(surface, ACCENT, (x, 0.15), w, 0.3)


class Spring(Component):
    """Linear spring from ground to ``coord``: V = k/2 (q - q_eq)^2.

    Several springs can coexist by giving each a distinct ``tag`` (params ``k<tag>``).
    """

    def __init__(self, coord: str = "x", k: float = 20.0, rest: float = 0.0, tag: str = "",
                 anchor: float = -2.0, y: float = 0.15, half_width: float = 0.2) -> None:
        super().__init__()
        self.coord, self.tag, self.anchor, self.y, self.half_width = coord, tag, anchor, y, half_width
        self.kname, self.rname = f"k{tag}", f"{coord}_eq{tag}"
        self.params = {self.kname: float(k), self.rname: float(rest)}

    def potential(self, ns: Namespace):
        return HALF * ns.p[self.kname] * (ns.q[self.coord] - ns.p[self.rname]) ** 2

    def draw(self, surface, view, state, params):
        x = state[self.coord] - self.half_width
        view.rect(surface, GREY, (self.anchor - 0.03, self.y), 0.06, 0.4)
        view.spring(surface, STEEL, (self.anchor, self.y), (x, self.y), coils=10, amp=0.06)


class Damper(Component):
    """Viscous damper on ``coord``: R = c/2 qd^2."""

    def __init__(self, coord: str = "x", c: float = 0.5, tag: str = "") -> None:
        super().__init__()
        self.coord, self.cname = coord, f"c{tag}"
        self.params = {self.cname: float(c)}

    def dissipation(self, ns: Namespace):
        return HALF * ns.p[self.cname] * ns.qd[self.coord] ** 2
