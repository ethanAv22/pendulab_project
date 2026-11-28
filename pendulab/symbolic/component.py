"""The Component interface: one physical element of a system.

A component contributes *symbolic* pieces of the physics (energies, dissipation,
generalized forces) plus drawing code.  The :class:`~pendulab.symbolic.System`
sums these pieces, builds the Lagrangian, and derives the equations of motion.

To add a new element (a spring, a damper, a rotor...) subclass ``Component``,
override only the hooks you need, and hand it to a ``System``.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

import sympy as sp


@dataclass(frozen=True)
class Namespace:
    """Symbols available to components, looked up by name.

    ``q``/``qd`` are generalized coordinates and velocities, ``p`` the physical
    parameters (live-tunable at run time) and ``u`` the external inputs.
    """

    q: Mapping[str, sp.Symbol]
    qd: Mapping[str, sp.Symbol]
    p: Mapping[str, sp.Symbol]
    u: Mapping[str, sp.Symbol]


class Component:
    """Base class.  Override any of the hooks below; all default to "nothing"."""

    #: parameter name -> default value.  Parameters with the same name in several
    #: components are shared (their defaults must agree).
    PARAMS: dict[str, float] = {}
    #: names of external inputs (generalized forces you can drive at run time)
    INPUTS: tuple[str, ...] = ()

    def __init__(self, **overrides: float) -> None:
        self.params: dict[str, float] = dict(self.PARAMS)
        for key, value in overrides.items():
            if key not in self.params:
                raise KeyError(f"{type(self).__name__} has no parameter {key!r}")
            self.params[key] = float(value)

    @property
    def inputs(self) -> tuple[str, ...]:
        return self.INPUTS

    # ---- symbolic hooks -------------------------------------------------
    def kinetic(self, ns: Namespace) -> Any:
        """Kinetic energy T as a sympy expression."""
        return sp.Integer(0)

    def potential(self, ns: Namespace) -> Any:
        """Potential energy V as a sympy expression."""
        return sp.Integer(0)

    def dissipation(self, ns: Namespace) -> Any:
        """Rayleigh dissipation function R (generalized force is -dR/dqd)."""
        return sp.Integer(0)

    def forces(self, ns: Namespace) -> dict[str, Any]:
        """Extra generalized forces, ``{coordinate_name: expression}``."""
        return {}

    # ---- drawing hook ---------------------------------------------------
    def draw(self, surface: Any, view: Any, state: Mapping[str, float],
             params: Mapping[str, float]) -> None:
        """Draw this element.  ``view`` offers pygame-free world-unit helpers
        (``view.line/circle/rect/spring``) so components never import pygame."""
