# pendulab

A symbolic physics sandbox. The first system is a **cart with an inverted pendulum**:
sympy derives the equations of motion, compiles them to fast numpy code, and pygame
lets you balance the pendulum with an Arduino joystick, or let an LQR controller do it.

```
pip install -e .            # sympy, numpy, scipy, pygame, pyserial
python -m pendulab          # Arduino auto-detected, keyboard fallback otherwise
python -m pendulab --keyboard --start-auto     # no hardware, computer balances
python -m pendulab --system spring_mass        # a completely different system
python -m pendulab --list-systems
pytest                      # headless tests (no display or hardware needed)
```

## Playing

| Key | Action |
|---|---|
| Space | start / retry / resume |
| A, D or arrows | push the cart (keyboard fallback) |
| W, S or up/down | sensitivity (keyboard fallback) |
| M | toggle manual / computer (LQR) mode (using it makes the run **unranked**) |
| 1 / 2 / 3 | easy / normal / hard preset |
| P, R, C, Esc | pause, restart, re-centre joystick, menu/quit |

Sliders on the right change pendulum mass, length, pivot damping and cart mass **live**
(no re-derivation; the LQR gains retune automatically). Touching a slider switches to the
"custom" board. Runs fail when the pendulum passes 45 degrees or the cart hits a track end.
Leaderboards are kept per preset in `~/.pendulab/leaderboard.json` (override with
`--leaderboard PATH` or `PENDULAB_LEADERBOARD`), top 10 each, and each score stores the
full parameter set. Qualifying manual runs prompt for 3-character initials.

## Arduino

Flash `arduino/joystick_pendulum/joystick_pendulum.ino`.

* Joystick **VRx -> A0**, **+5V -> 5V**, **GND -> GND** (only the X axis is used).
* Sensitivity potentiometer: **wiper -> A1**, outer legs to **5V** and **GND**.

Serial protocol (115200 baud, ~200 Hz, ASCII): `J,<joystick 0-1023>,<knob 0-1023>\n`.
The Python side auto-detects the port (`--port` overrides), reconnects after a
disconnect, centres the stick from the first 30 samples (keep it released at start, or
press **C**), applies a dead zone (`--deadzone`, default 0.08), flips with
`--invert-joy`, and outputs zero force if data goes stale for 0.5 s. The knob maps
linearly to a force range (meta `force_range`, default 3 to 25 N for full deflection).

## How it works

```
pendulab/
  symbolic/     System, Component, RK4.  Euler-Lagrange -> accelerations -> lambdify(cse=True)
  systems/      components.py (Mass1D, Spring, Damper, Track), cart_pendulum.py, spring_mass.py, registry
  controllers/  Controller interface; LQRController (scipy Riccati); CascadePDController
  io/           InputDevice; ArduinoInput, KeyboardInput, MockInput, FallbackInput
  leaderboard/  JSON store
  session.py    run logic (modes, failure, ranking), pygame-free
  ui/           pygame app, sliders, world-unit View
```

Speed: expressions are compiled once (`System.compile()`, sympy `lambdify` with common
sub-expression elimination). Parameters are ordinary arguments of the compiled function,
so changing a slider only edits an array; only `add_component` triggers a rebuild.
Physics runs at a fixed 250 Hz (RK4, sub-stepped to <= 2 ms) independent of the frame rate.

## Adding a new system (e.g. a spring)

A component contributes symbolic energies/forces plus drawing code; the `System` builds
the Lagrangian from the sum, so there is no hand-derivation.

```python
from pendulab import System, register_system
from pendulab.systems import Mass1D, Spring, Damper, Track

@register_system("my_oscillator")
def make():
    return System("my_oscillator", ["x"],
                  [Track(), Spring("x", k=30, anchor=-2), Damper("x", c=0.4), Mass1D("x", m=1)],
                  meta={"sliders": [("m", "mass", 0.2, 5), ("k", "spring k", 1, 100)]})
```

Run it with `python -m pendulab --system my_oscillator` (import your module first, or
put it in `pendulab/systems/` and add it to `systems/__init__.py`).

To write your own element, subclass `Component`: set `PARAMS` (live-tunable) and `INPUTS`,
and override any of `kinetic`, `potential`, `dissipation` (Rayleigh function), `forces`,
`draw`. Drawing uses `view.line/circle/rect/spring` in metres, so no pygame import is needed.
`Spring("x", tag="2")` lets several springs coexist. Adding one to the cart-pendulum is one
line, shown by the registered `cart_pendulum_spring` system.

Rigid-body, multi-link or rotational systems work the same way: add coordinates, write
T and V, and the equations, linearization and LQR design follow automatically.

## Notes / limits

* The pendulum is a point mass on a massless rod; swap `PointPendulum` for a rod with
  inertia by writing a different component.
* "Swing-limited" LQR means position/velocity weights in `Q` plus force saturation; it keeps
  the cart near the track centre for small disturbances, not guaranteed for large ones.
* Not yet included: swing-up control, pygame sliders for the force range, per-system menus.
