# Keyboard fallback so everything works without hardware.
from __future__ import annotations

from .base import InputDevice, InputState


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


class MockInput(InputDevice): # Only for testing, not actually used in gameplay
    """Scriptable device for tests and demos: ``axis_fn(t)`` is evaluated on poll."""

    def __init__(self, axis_fn=lambda t: 0.0, knob: float = 0.5) -> None:
        self.axis_fn, self.knob, self.t = axis_fn, knob, 0.0

    def poll(self, dt: float) -> InputState:
        self.t += dt
        return InputState(float(self.axis_fn(self.t)), self.knob, "mock", True)
