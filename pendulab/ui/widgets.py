"""Tiny pygame widgets."""
from __future__ import annotations

import pygame


class Slider:
    """Horizontal slider bound to one system parameter."""

    def __init__(self, rect: pygame.Rect, name: str, label: str, lo: float, hi: float) -> None:
        self.rect, self.name, self.label, self.lo, self.hi = rect, name, label, lo, hi
        self.dragging = False

    def _value_at(self, x: int) -> float:
        t = min(1.0, max(0.0, (x - self.rect.left) / self.rect.width))
        return self.lo + t * (self.hi - self.lo)

    def handle(self, event: pygame.event.Event) -> float | None:
        """Return the new value if the event changed it."""
        hit = self.rect.inflate(0, 18)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and hit.collidepoint(event.pos):
            self.dragging = True
            return self._value_at(event.pos[0])
        if event.type == pygame.MOUSEMOTION and self.dragging:
            return self._value_at(event.pos[0])
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False
        return None

    def draw(self, surf, font, value: float) -> None:
        t = (value - self.lo) / (self.hi - self.lo) if self.hi > self.lo else 0
        t = min(1.0, max(0.0, t))
        pygame.draw.rect(surf, (60, 66, 84), self.rect, border_radius=3)
        fill = self.rect.copy()
        fill.width = int(self.rect.width * t)
        pygame.draw.rect(surf, (90, 170, 255), fill, border_radius=3)
        pygame.draw.circle(surf, (235, 240, 250), (self.rect.left + fill.width, self.rect.centery), 8)
        surf.blit(font.render(f"{self.label}: {value:.3g}", True, (200, 205, 220)),
                  (self.rect.left, self.rect.top - 20))
