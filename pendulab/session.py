"""Game/run logic with no pygame dependency (so it is easy to test headless)."""
from __future__ import annotations

import math

import numpy as np

from .controllers import Controller
from .io import InputState
from .symbolic import System


class Session:
    """One balancing run: modes, failure detection, timing, ranking eligibility."""

    def __init__(self, system: System, controller: Controller | None = None,
                 rng: np.random.Generator | None = None, perturb: float = 0.06) -> None:
        self.system, self.controller = system, controller
        self.rng = rng or np.random.default_rng()
        self.perturb = perturb
        meta = system.meta
        self.pos, self.angle = meta.get("pos"), meta.get("angle")
        self.track_half = meta.get("track_half")
        self.fail_angle = meta.get("fail_angle")
        self.force_input = meta.get("force_input", system.input_names[0] if system.input_names else None)
        self.force_range = meta.get("force_range", (2.0, 20.0))
        self.mode = "manual"
        self.reset()

    # ------------------------------------------------------------------ state
    def reset(self) -> None:
        init = {}
        if self.angle:
            init[self.angle] = float(self.rng.uniform(-self.perturb, self.perturb))
        self.system.reset(init)
        self.elapsed = 0.0
        self.failed = False
        self.fail_reason = ""
        self.manual_only = self.mode == "manual"
        self.last_force = 0.0

    def set_mode(self, mode: str) -> None:
        if mode == "auto" and self.controller is None:
            return
        self.mode = mode
        if mode == "auto":
            self.manual_only = False  # a run that used the computer is never ranked

    def toggle_mode(self) -> None:
        self.set_mode("auto" if self.mode == "manual" else "manual")

    @property
    def ranked(self) -> bool:
        """True if this finished run may go on the leaderboard."""
        return self.failed and self.manual_only and self.elapsed >= 1.0

    # ----------------------------------------------------------------- update
    def force_from_input(self, inp: InputState) -> float:
        lo, hi = self.force_range
        return inp.axis * (lo + inp.knob * (hi - lo))

    def update(self, dt: float, inp: InputState) -> None:
        if self.failed or self.force_input is None:
            return
        if self.mode == "auto" and self.controller is not None:
            u = self.controller(self.system.state)[self.force_input]
        else:
            u = self.force_from_input(inp)
        self.last_force = u
        self.system.step(dt, {self.force_input: u})
        self.elapsed += dt
        self._check_failure()

    def _check_failure(self) -> None:
        st = self.system.state_dict()
        if self.angle and self.fail_angle is not None and abs(st[self.angle]) > self.fail_angle:
            self.failed, self.fail_reason = True, "fell over"
        elif self.pos and self.track_half is not None and abs(st[self.pos]) >= self.track_half:
            self.failed, self.fail_reason = True, "hit the end of the track"
