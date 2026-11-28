"""Controller interface: swap controllers without touching the game loop."""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from ..symbolic import System


class Controller(ABC):
    """Maps the system state to input values (``{input_name: value}``).

    Controllers re-tune themselves automatically: ``__call__`` compares the
    system's ``param_version`` with the one it last tuned for.
    """

    def __init__(self, system: System) -> None:
        self.system = system
        self._tuned_for = -1

    def __call__(self, state: np.ndarray) -> dict[str, float]:
        if self._tuned_for != self.system.param_version:
            self.retune()
            self._tuned_for = self.system.param_version
        return self.compute(state)

    @abstractmethod
    def retune(self) -> None:
        """Recompute gains from the system's current parameters."""

    @abstractmethod
    def compute(self, state: np.ndarray) -> dict[str, float]:
        """Return input values for ``state``."""
