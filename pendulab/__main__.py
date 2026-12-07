from __future__ import annotations

import argparse

from . import available_systems, make_system


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="pendulab", description="Symbolic cart-pendulum physics sandbox")
    ap.add_argument("--system", default="cart_pendulum", help="registered system to run")
    ap.add_argument("--list-systems", action="store_true", help="list registered systems and exit")
    ap.add_argument("--keyboard", action="store_true", help="use keyboard instead of Arduino")
    ap.add_argument("--port", help="serial port (default: auto-detect)")
    args = ap.parse_args(argv)

    if args.list_systems:
        print("\n".join(available_systems()))
        return

    from .controllers import LQRController
    from .io import ArduinoInput, Calibration, FallbackInput, KeyboardInput
    from .leaderboard import Leaderboard
    from .ui import App

    system = make_system(args.system)
    is_game = bool(system.meta.get("game"))
    controller = LQRController(system) if is_game else None

    keyboard = KeyboardInput()
    device = (
        keyboard
        if args.keyboard
        else FallbackInput(ArduinoInput(args.port, 115200, Calibration()), keyboard)
    )
    board = Leaderboard() if is_game else None
    App(system, controller, device, board).run()


if __name__ == "__main__":
    main()