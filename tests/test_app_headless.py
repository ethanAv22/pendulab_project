import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from pendulab import make_system  # noqa: E402
from pendulab.controllers import LQRController  # noqa: E402
from pendulab.io import MockInput  # noqa: E402
from pendulab.leaderboard import Leaderboard  # noqa: E402
from pendulab.ui import App  # noqa: E402


def key(k, unicode=""):
    return pygame.event.Event(pygame.KEYDOWN, key=k, unicode=unicode)


def test_full_game_flow_without_hardware(tmp_path):
    system = make_system("cart_pendulum")
    board = Leaderboard(tmp_path / "lb.json")
    app = App(system, LQRController(system), MockInput(), board, frame_dt=1 / 60, seed=3)
    assert app.state == "menu"
    app.handle_event(key(pygame.K_SPACE))               # start; no input -> pendulum falls
    app.run(max_frames=400)                             # run() quits pygame at the end
    assert app.state == "name_entry" or app.session.failed
    assert app.session.elapsed > 0.3


def test_name_entry_saves_score(tmp_path):
    pygame.quit()
    system = make_system("cart_pendulum")
    board = Leaderboard(tmp_path / "lb.json")
    app = App(system, LQRController(system), MockInput(), board, frame_dt=1 / 60, seed=3)
    app.handle_event(key(pygame.K_SPACE))
    for _ in range(600):
        app.session.update(0.004, app.inp)
        if app.session.failed:
            break
    app.session.elapsed = 5.0                            # pretend it was a good run
    app.finish_run()
    assert app.state == "name_entry"
    for ch in "ab":
        app.handle_event(key(ord(ch), ch))
    app.handle_event(key(pygame.K_RETURN))
    assert app.state == "gameover" and board.top("normal")[0]["name"] == "AB"
    app.draw()
    pygame.quit()


def test_auto_mode_and_slider_retune(tmp_path):
    pygame.quit()
    system = make_system("cart_pendulum")
    ctl = LQRController(system)
    app = App(system, ctl, MockInput(), Leaderboard(tmp_path / "lb.json"), frame_dt=1 / 60, seed=1, start_auto=True)
    app.handle_event(key(pygame.K_SPACE))
    app.run(max_frames=300)
    assert not app.session.failed and app.session.elapsed > 4.9
    pygame.quit()


def test_sandbox_viewer_for_other_system():
    pygame.quit()
    app = App(make_system("spring_mass"), frame_dt=1 / 60)
    assert app.state == "play"
    app.run(max_frames=60)
    pygame.quit()
