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



class KeyboardInput(InputDevice):
    """Left/Right (or A/D) = cart direction.  Up/Down (or W/S) = sensitivity."""

    def __init__(self, knob: float = 0.5, knob_rate: float = 0.6) -> None:
        self.knob, self.knob_rate = knob, knob_rate

    def poll(self, dt: float) -> InputState:
        import pygame
        k = pygame.key.get_pressed()
        axis = (k[pygame.K_RIGHT] or k[pygame.K_d]) - (k[pygame.K_LEFT] or k[pygame.K_a])
        knob_dir = (k[pygame.K_UP] or k[pygame.K_w]) - (k[pygame.K_DOWN] or k[pygame.K_s])
        self.knob = min(1.0, max(0.0, self.knob + knob_dir * self.knob_rate * dt))
        return InputState(float(axis), self.knob, "keyboard", True)


class MockInput(InputDevice):
    """Scriptable device for tests and demos: ``axis_fn(t)`` is evaluated on poll."""

    def __init__(self, axis_fn=lambda t: 0.0, knob: float = 0.5) -> None:
        self.axis_fn, self.knob, self.t = axis_fn, knob, 0.0

    def poll(self, dt: float) -> InputState:
        self.t += dt
        return InputState(float(self.axis_fn(self.t)), self.knob, "mock", True)


class CombinedInput(InputDevice):
    """Combine keyboard and Arduino axes; either source can contribute at once.

    Axes are added and clamped to [-1, 1]. The Arduino knob controls sensitivity
    while connected; otherwise the keyboard sensitivity setting is used.
    """

    def __init__(self, arduino: InputDevice, keyboard: InputDevice) -> None:
        self.arduino, self.keyboard = arduino, keyboard

    def poll(self, dt: float) -> InputState:
        hw = self.arduino.poll(dt)
        keys = self.keyboard.poll(dt)
        axis = max(-1.0, min(1.0, hw.axis + keys.axis))
        if hw.connected:
            knob = hw.knob
            source = "Arduino + keyboard"
        else:
            knob = keys.knob
            source = "keyboard (Arduino disconnected)"
        return InputState(axis, knob, source, hw.connected)

    def recalibrate(self) -> None:
        self.arduino.recalibrate()

    def close(self) -> None:
        self.arduino.close()
        self.keyboard.close()
