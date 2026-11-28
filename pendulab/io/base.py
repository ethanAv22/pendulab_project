"""Input device interface shared by keyboard, Arduino and mock devices."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class InputState:
    axis: float = 0.0        # -1 (left) .. +1 (right)
    knob: float = 0.5        # 0 .. 1  (sensitivity)
    source: str = "none"
    connected: bool = True


class InputDevice(ABC):
    @abstractmethod
    def poll(self, dt: float) -> InputState:
        """Latest input.  ``dt`` is the time since the previous poll."""

    def recalibrate(self) -> None:
        """Re-centre the stick (no-op for devices that don't need it)."""

    def close(self) -> None:
        """Release resources."""
