# Example of porting to a driven spring-mass-damper.
from __future__ import annotations

from ..symbolic import System
from .components import Damper, Mass1D, Spring, Track
from .registry import register_system


@register_system("spring_mass")
def spring_mass(m: float = 1.0, k: float = 30.0, c: float = 0.4) -> System:
    system = System(
        "spring_mass",

        ["x"],   # one coordinate: the mass's position along the track

        [Track(2.5),
         # wall at x = -2.0 (fixed point), other end follows the mass's x coordinate
         # at the same height (0.15). length = 2.0 is the wall-to-mass distance at x = 0,
         # so the spring is relaxed when the mass sits at x = 0.
         Spring((-2.0, 0.15), ("x", 0.15), k=k, length=2.0),
         Damper("x", c=c),
         Mass1D("x", m=m)],

        meta={"force_input": "F", "force_range": (2.0, 20.0),
              "sliders": [("m", "mass (kg)", 0.2, 5.0), ("k", "spring k (N/m)", 1.0, 100.0),
                          ("c", "damping", 0.0, 5.0)]},
    )
    system.reset({"x": 1.0})   # start displaced 1 m from the relaxed position
    return system
