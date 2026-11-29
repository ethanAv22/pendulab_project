# Reusable building blocks.  Each one is a small Component subclass
from __future__ import annotations

import math

import sympy as sp

from ..symbolic import Component, Namespace

# For convenience
HALF = sp.Rational(1, 2)

# Pygame drawing colors
STEEL = (150, 160, 175)
ACCENT = (90, 170, 255)
WARM = (255, 150, 80)
GREY = (70, 76, 92)


class Track(Component):
    # Ground. Visual only as states determine "game" end

    def __init__(self, half_length: float = 2.5) -> None:
        super().__init__()
        self.half_length = half_length

    def draw(self, surface, view, state, params):
        h = self.half_length
        view.line(surface, GREY, (-h - 0.3, 0.0), (h + 0.3, 0.0), 3)
        for sgn in (-1, 1):
            view.rect(surface, WARM, (sgn * (h + 0.06), 0.17), 0.08, 0.34)


class Mass1D(Component):
    # Block of mass "m" sliding along coordinate "coord" with driven optional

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
    #Linear spring between two points in the x-y plane

    """Each end 'a' / 'b' is a pair (x, y) where each entry is either a number
    (fixed, in meters) or the name of a coordinate:
    (-2.5, 0.12) is a fixed point, ("x", 0.12) slides along x at height 0.12,
    ("x", "y") moves freely in the plane.
    Give each spring a distinct tag so several can coexist.
    The two ends must never coincide (zero length has no defined direction)."""


    def __init__(self, a, b, k: float = 20.0, length: float = 1.0, tag: str = "") -> None:
        super().__init__()
        self.a, self.b = self._as_point(a), self._as_point(b)
        self.kname, self.lname = f"k{tag}", f"L0{tag}"
        self.params = {self.kname: float(k), self.lname: float(length)}

    @staticmethod
    def _as_point(point):
        if callable(point):
            return point
        def axis(v, ns):
            return ns.q[v] if isinstance(v, str) else sp.sympify(v)
        return lambda ns: (axis(point[0], ns), axis(point[1], ns))

    def potential(self, ns: Namespace):
        (x1, y1), (x2, y2) = self.a(ns), self.b(ns)
        stretched = sp.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
        return HALF * ns.p[self.kname] * (stretched - ns.p[self.lname]) ** 2

    @staticmethod
    def _locate(point, state, params):
        """Numeric (x, y) of an attachment point, for drawing."""
        names = [k for k in state if not k.endswith("_dot")]
        ns = Namespace(q={k: sp.Symbol(k, real=True) for k in names}, qd={},
                       p={k: sp.Symbol(k, real=True) for k in params}, u={})
        values = {sp.Symbol(k, real=True): v for k, v in {**state, **params}.items()}
        return tuple(float(sp.sympify(e).subs(values)) for e in point(ns))

    def draw(self, surface, view, state, params):
        p1 = self._locate(self.a, state, params)
        p2 = self._locate(self.b, state, params)
        view.spring(surface, STEEL, p1, p2, coils=10, amp=0.06)
        for pt in (p1, p2):
            view.circle(surface, GREY, pt, 0.025)


class Damper(Component):
    # Rayleigh dissipation

    def __init__(self, coord: str = "x", c: float = 0.5, tag: str = "") -> None:
        super().__init__()
        self.coord, self.cname = coord, f"c{tag}"
        self.params = {self.cname: float(c)}

    def dissipation(self, ns: Namespace):
        return HALF * ns.p[self.cname] * ns.qd[self.coord] ** 2
