"""World-unit drawing helpers (metres, y up) on top of pygame."""
from __future__ import annotations

import math

import pygame


class View:
    def __init__(self, origin_px: tuple[int, int], scale: float) -> None:
        self.ox, self.oy, self.scale = origin_px[0], origin_px[1], scale

    def to_px(self, x: float, y: float) -> tuple[int, int]:
        return int(self.ox + x * self.scale), int(self.oy - y * self.scale)

    def line(self, surf, color, a, b, width: int = 2) -> None:
        pygame.draw.line(surf, color, self.to_px(*a), self.to_px(*b), width)

    def circle(self, surf, color, center, radius: float, width: int = 0) -> None:
        pygame.draw.circle(surf, color, self.to_px(*center), max(1, int(radius * self.scale)), width)

    def rect(self, surf, color, center, w: float, h: float, width: int = 0, radius: int = 3) -> None:
        cx, cy = self.to_px(*center)
        r = pygame.Rect(0, 0, max(1, int(w * self.scale)), max(1, int(h * self.scale)))
        r.center = (cx, cy)
        pygame.draw.rect(surf, color, r, width, border_radius=radius)

    def spring(self, surf, color, a, b, coils: int = 8, amp: float = 0.05, width: int = 2) -> None:
        """Zig-zag spring from ``a`` to ``b`` (world coords)."""
        (ax, ay), (bx, by) = a, b
        length = math.hypot(bx - ax, by - ay)
        if length < 1e-6:
            return
        ux, uy, nx, ny = (bx - ax) / length, (by - ay) / length, -(by - ay) / length, (bx - ax) / length
        lead = min(0.1, length / 4)
        pts = [a, (ax + ux * lead, ay + uy * lead)]
        n = coils * 2
        for i in range(1, n):
            t = lead + (length - 2 * lead) * i / n
            s = amp if i % 2 else -amp
            pts.append((ax + ux * t + nx * s, ay + uy * t + ny * s))
        pts += [(bx - ux * lead, by - uy * lead), b]
        pygame.draw.lines(surf, color, False, [self.to_px(*p) for p in pts], width)
