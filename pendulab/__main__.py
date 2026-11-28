"""``python -m pendulab`` command line entry point."""
from __future__ import annotations

import argparse

from . import available_systems, make_system


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="pendulab", description="Symbolic cart-pendulum physics sandbox")
    ap.add_argument("--system", default="cart_pendulum", help="registered system to run")
    ap.add_argument("--list-systems", action="store_true")
    ap.add_argument("--controller", choices=["lqr", "pd"], default="lqr", help="auto-balance algorithm")
    ap.add_argument("--start-auto", action="store_true", help="start in computer-balanced mode")
    ap.add_argument("--keyboard", action="store_true", help="ignore the Arduino, use the keyboard")
    ap.add_argument("--port", help="serial port (default: auto-detect)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--invert-joy", action="store_true", help="flip joystick direction")
    ap.add_argument("--deadzone", type=float, default=0.08)
    ap.add_argument("--leaderboard", help="path to leaderboard JSON (default ~/.pendulab/leaderboard.json)")
    args = ap.parse_args(argv)

    if args.list_systems:
        print("\n".join(available_systems()))
        return

    from .controllers import CascadePDController, LQRController
    from .io import ArduinoInput, Calibration, FallbackInput, KeyboardInput
    from .leaderboard import Leaderboard
    from .ui import App

    system = make_system(args.system)
    controller = None
    if system.meta.get("game"):
        controller = (LQRController if args.controller == "lqr" else CascadePDController)(system)
    keyboard = KeyboardInput()
    device = keyboard if args.keyboard else FallbackInput(
        ArduinoInput(args.port, args.baud, Calibration(deadzone=args.deadzone, invert=args.invert_joy)),
        keyboard)
    board = Leaderboard(args.leaderboard) if system.meta.get("game") else None
    App(system, controller, device, board, start_auto=args.start_auto).run()


if __name__ == "__main__":
    main()
