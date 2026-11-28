"""Example of porting to a very different system: a driven spring-mass-damper."""
from __future__ import annotations

from ..symbolic import System
from .components import Damper, Mass1D, Spring, Track
from .registry import register_system


@register_system("spring_mass")
def spring_mass(m: float = 1.0, k: float = 30.0, c: float = 0.4) -> System:
    system = System(
        "spring_mass", ["x"],
        [Track(2.5), Spring("x", k=k, anchor=-2.0), Damper("x", c=c), Mass1D("x", m=m)],
        meta={"force_input": "F", "force_range": (2.0, 20.0),
              "sliders": [("m", "mass (kg)", 0.2, 5.0), ("k", "spring k (N/m)", 1.0, 100.0),
                          ("c", "damping", 0.0, 5.0)]},
    )
    system.reset({"x": 1.0})
    return system
