"""pygame front-end: menu, play, auto mode, sliders, leaderboard."""
from __future__ import annotations

import numpy as np
import pygame

from ..controllers import Controller
from ..io import InputDevice, KeyboardInput
from ..leaderboard import Leaderboard
from ..session import Session
from ..symbolic import System
from .view import View
from .widgets import Slider

BG, PANEL, TEXT, DIM = (18, 20, 28), (26, 29, 40), (230, 234, 245), (140, 148, 170)
GOOD, BAD, WARN = (110, 220, 150), (255, 110, 110), (255, 200, 90)
SCENE_W = 700


class App:
    """Runs one :class:`System`.  Systems with ``meta['game']`` get the full
    menu + leaderboard experience; others open straight into a sandbox viewer."""

    def __init__(self, system: System, controller: Controller | None = None,
                 input_device: InputDevice | None = None, leaderboard: Leaderboard | None = None,
                 *, frame_dt: float | None = None, fps: int = 60, physics_dt: float = 1 / 250,
                 window: tuple[int, int] = (1000, 620), seed: int | None = None,
                 start_auto: bool = False) -> None:
        pygame.init()
        pygame.display.set_caption("pendulab")
        self.screen = pygame.display.set_mode(window)
        self.clock = pygame.time.Clock()
        self.font, self.mid, self.big = (pygame.font.Font(None, s) for s in (22, 34, 76))
        self.system, self.fps, self.physics_dt, self.frame_dt = system, fps, physics_dt, frame_dt
        self.input = input_device or KeyboardInput()
        self.board = leaderboard
        self.game = bool(system.meta.get("game"))
        self.session = Session(system, controller, rng=np.random.default_rng(seed))
        self.view = View((SCENE_W // 2, int(window[1] * 0.72)), 118)
        self.sliders = [Slider(pygame.Rect(720, 372 + 50 * i, 250, 8), n, lab, lo, hi)
                        for i, (n, lab, lo, hi) in enumerate(system.meta.get("sliders", []))]
        self.preset = "custom"
        self.running = True
        self.state = "menu" if self.game else "play"
        self.name = ""
        self.last_rank: int | None = None
        self.inp = self.input.poll(0.0)
        if self.game:
            self.apply_preset(system.meta.get("default_preset", "normal"))
        if start_auto:
            self.session.set_mode("auto")
            self.session.reset()

    # ----------------------------------------------------------------- logic
    def apply_preset(self, name: str) -> None:
        for k, v in self.system.meta["presets"][name].items():
            self.system.set_param(k, v)
        self.preset = name
        self.session.reset()
        self.state = "menu" if self.state == "menu" else "play"

    def start_run(self) -> None:
        self.session.reset()
        self.state = "play"

    def finish_run(self) -> None:
        s = self.session
        if self.game and self.board and s.ranked and self.board.qualifies(s.elapsed, self.preset):
            self.name, self.state = "", "name_entry"
        else:
            self.state = "gameover"

    def handle_event(self, ev: pygame.event.Event) -> None:
        if ev.type == pygame.QUIT:
            self.running = False
            return
        if self.state != "name_entry":
            for sl in self.sliders:
                val = sl.handle(ev)
                if val is not None:
                    self.system.set_param(sl.name, val)  # live change; controller retunes itself
                    if self.game and self.preset != "custom":
                        self.preset = "custom"
        if ev.type != pygame.KEYDOWN:
            return
        key = ev.key
        if self.state == "name_entry":
            if key == pygame.K_RETURN and self.name:
                self.last_rank = self.board.add(self.name, self.session.elapsed, self.preset,
                                                dict(self.system.params))
                self.state = "gameover"
            elif key == pygame.K_ESCAPE:
                self.state = "gameover"
            elif key == pygame.K_BACKSPACE:
                self.name = self.name[:-1]
            elif len(self.name) < 3 and ev.unicode.isalnum():
                self.name += ev.unicode.upper()
            return
        if key == pygame.K_ESCAPE:
            if self.state == "menu" or not self.game:
                self.running = False
            else:
                self.state = "menu"
        elif key == pygame.K_SPACE:
            if self.state in ("menu", "gameover"):
                self.start_run()
            elif self.state == "paused":
                self.state = "play"
        elif key == pygame.K_p and self.state in ("play", "paused"):
            self.state = "paused" if self.state == "play" else "play"
        elif key == pygame.K_r:
            self.start_run()
        elif key == pygame.K_m:
            self.session.toggle_mode()
            if self.state in ("menu", "gameover"):
                self.session.reset()  # pick the mode before starting a run
        elif key == pygame.K_c:
            self.input.recalibrate()
        elif self.game and key in (pygame.K_1, pygame.K_2, pygame.K_3):
            names = list(self.system.meta["presets"])
            self.apply_preset(names[key - pygame.K_1])

    # ------------------------------------------------------------------ loop
    def run(self, max_frames: int | None = None) -> None:
        frames, acc = 0, 0.0
        while self.running and (max_frames is None or frames < max_frames):
            for ev in pygame.event.get():
                self.handle_event(ev)
            dt = self.frame_dt or min(self.clock.tick(self.fps) / 1000.0, 0.1)
            acc += dt
            if self.state == "play":
                while acc >= self.physics_dt:
                    self.inp = self.input.poll(self.physics_dt)
                    self.session.update(self.physics_dt, self.inp)
                    acc -= self.physics_dt
                    if self.session.failed:
                        self.finish_run()
                        break
            else:
                self.inp = self.input.poll(dt)
                acc = 0.0
            self.draw()
            pygame.display.flip()
            frames += 1
        self.input.close()
        pygame.quit()

    # ---------------------------------------------------------------- drawing
    def text(self, s, pos, color=TEXT, font=None, center=False):
        img = (font or self.font).render(s, True, color)
        rect = img.get_rect(center=pos) if center else img.get_rect(topleft=pos)
        self.screen.blit(img, rect)

    def draw(self) -> None:
        scr, s = self.screen, self.session
        scr.fill(BG)
        self.system.draw(scr, self.view)
        self.draw_hud()
        self.draw_panel()
        if self.state == "menu":
            self.draw_menu()
        elif self.state == "paused":
            self.overlay(["PAUSED", "SPACE or P to resume"])
        elif self.state == "gameover":
            lines = [f"Pendulum {s.fail_reason}" if self.game else "Stopped", f"{s.elapsed:.2f} s"]
            if self.last_rank:
                lines.append(f"Rank #{self.last_rank} on the {self.preset} board!")
            elif s.failed and not s.manual_only:
                lines.append("Auto mode was used: not ranked")
            lines.append("SPACE retry   ESC menu")
            self.overlay(lines)
        elif self.state == "name_entry":
            self.overlay([f"New high score!  {s.elapsed:.2f} s", "Enter initials:",
                          (self.name + "_" * (3 - len(self.name))), "ENTER to save   ESC to skip"])

    def draw_hud(self) -> None:
        s = self.session
        st = self.system.state_dict()
        self.text(f"{s.elapsed:5.2f} s", (SCENE_W // 2, 50), TEXT, self.big, center=True)
        mode_col = GOOD if s.mode == "auto" else WARN
        self.text(f"mode: {s.mode.upper()}", (20, 16), mode_col, self.mid)
        if s.mode == "manual" and not s.manual_only:
            self.text("run not ranked (auto used)", (20, 48), BAD)
        parts = [f"{k} = {v:+.2f}" for k, v in st.items() if not k.endswith("_dot")]
        if s.angle:
            parts = [f"x = {st[s.pos]:+.2f} m", f"angle = {np.degrees(st[s.angle]):+.1f} deg"]
        self.text("   ".join(parts) + f"   force = {s.last_force:+.1f} N", (20, 585), DIM)

    def draw_panel(self) -> None:
        pygame.draw.rect(self.screen, PANEL, pygame.Rect(SCENE_W, 0, 300, 620))
        self.text(self.system.name.replace("_", " "), (720, 18), TEXT, self.mid)
        if self.game:
            self.text(f"preset: {self.preset}  (keys 1/2/3)", (720, 52), DIM)
        src_ok = self.inp.connected
        self.text(f"input: {self.inp.source}", (720, 90), GOOD if src_ok else WARN)
        self.text("sensitivity", (720, 130), DIM)
        bar = pygame.Rect(720, 154, 250, 12)
        pygame.draw.rect(self.screen, (60, 66, 84), bar, border_radius=4)
        pygame.draw.rect(self.screen, WARN, (bar.x, bar.y, int(bar.w * self.inp.knob), bar.h), border_radius=4)
        self.text("stick", (720, 184), DIM)
        mid = pygame.Rect(720, 208, 250, 12)
        pygame.draw.rect(self.screen, (60, 66, 84), mid, border_radius=4)
        pygame.draw.circle(self.screen, TEXT, (int(mid.centerx + self.inp.axis * mid.w / 2), mid.centery), 8)
        hint = ["A/D or arrows: move cart", "W/S or up/down: sensitivity",
                "P pause   R restart   M mode", "C recalibrate stick   ESC menu"]
        for i, h in enumerate(hint):
            self.text(h, (720, 250 + 20 * i), DIM)
        for sl in self.sliders:
            sl.draw(self.screen, self.font, self.system.params[sl.name])

    def overlay(self, lines: list[str]) -> None:
        veil = pygame.Surface((SCENE_W, 620), pygame.SRCALPHA)
        veil.fill((10, 12, 18, 200))
        self.screen.blit(veil, (0, 0))
        for i, line in enumerate(lines):
            self.text(line, (SCENE_W // 2, 200 + 52 * i), TEXT if i else WARN,
                      self.mid if i != 1 else self.big, center=True)

    def draw_menu(self) -> None:
        veil = pygame.Surface((SCENE_W, 620), pygame.SRCALPHA)
        veil.fill((10, 12, 18, 215))
        self.screen.blit(veil, (0, 0))
        c = SCENE_W // 2
        self.text("PENDULAB", (c, 60), TEXT, self.big, center=True)
        self.text(f"Leaderboard - {self.preset}", (c, 120), WARN, self.mid, center=True)
        rows = self.board.top(self.preset) if self.board else []
        for i in range(10):
            if i < len(rows):
                r = rows[i]
                label = f"{i + 1:>2}.  {r['name']:<3}   {r['time']:6.2f} s"
                col = TEXT
            else:
                label, col = f"{i + 1:>2}.  ---", DIM
            self.text(label, (c, 165 + 28 * i), col, center=True)
        self.text("SPACE start   1/2/3 preset   M auto demo   ESC quit", (c, 500), GOOD, center=True)
        self.text("Keep the pendulum upright as long as you can!", (c, 530), DIM, center=True)
