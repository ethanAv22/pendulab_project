# pendulab

A symbolic physics sandbox. The first system is a **cart with an inverted pendulum**: sympy derives the equations of motion, compiles them to fast numpy code, and pygame lets you balance the pendulum with an Arduino joystick, or let an LQR controller do it for you.

Because the physics is derived symbolically from energies, the same engine can be pointed at very different systems (springs, masses, pendulums) without rewriting any equations.

The slides for the project are attached below: [View Presentation](https://docs.google.com/presentation/d/1cqzfazv7K41uP5sFOqaynFVQvSz3od4X_3kLa20L7bI/edit?usp=sharing)


## Install

Requires Python 3.10 or newer.

```
pip install -e .
```

This installs the dependencies: sympy, numpy, scipy, pygame, pyserial. To install them by hand instead:

```
pip install sympy numpy scipy pygame pyserial
```

If pygame fails to build on a very new Python version, install the drop-in replacement instead: `pip install pygame-ce`. The code still uses `import pygame` and needs no changes.

## Run

```
python -m pendulab                        # Arduino auto-detected, keyboard works too
python -m pendulab --keyboard             # ignore the Arduino, use the keyboard only
python -m pendulab --start-auto           # start with the computer balancing
python -m pendulab --system spring_mass   # a completely different system
python -m pendulab --list-systems
```

All options:

| Option | Meaning |
|---|---|
| `--system NAME` | Which registered system to run (default `cart_pendulum`) |
| `--list-systems` | Print the available systems and exit |
| `--start-auto` | Start in computer-balanced mode |
| `--keyboard` | Ignore the Arduino and use the keyboard |
| `--port PORT` | Serial port, for example `COM3` (default: auto-detect) |
| `--baud N` | Serial baud rate (default 115200) |
| `--invert-joy` | Flip the joystick direction |
| `--deadzone X` | Joystick dead zone from 0 to 1 (default 0.08) |
| `--leaderboard PATH` | Leaderboard file (default `~/.pendulab/leaderboard.json`) |

### Running from an IDE such as Spyder

Don't run files inside the `pendulab` folder directly, because the package uses relative imports. Instead, run a file named `run_pendulab.py` 
```
Within this run file, it includes the different configurations of the simulation. Uncomment out the configuration you pick.

If the pygame window freezes or won't reopen on a second run, restart the kernel by closing and reopening Spyder, or run the file in an external system terminal.

## Playing

The pendulum starts with a small random tilt and falls if you do nothing. Keep it upright as long as you can.

| Key | Action |
|---|---|
| Space | Start, retry, or resume |
| A / D or left / right arrows | Push the cart (keyboard fallback) |
| W / S or up / down arrows | Sensitivity (keyboard fallback) |
| M | Toggle manual / computer (LQR) mode |
| P | Pause |
| R | Restart the run |
| C | Re-center the joystick |
| Esc | Back to the menu, then quit |

**Force.** The joystick axis (from -1 to +1) sets direction and amount. The sensitivity knob sets how strong a full push is: force = axis x (3 N + knob x 22 N), so the knob ranges from 3 N to 25 N at full deflection. The joystick gives smooth control. The keyboard is all or nothing, so balancing with it is harder.

**Sliders** on the right panel change the pendulum mass, pendulum length, pivot damping, and cart mass live. The LQR gains retune automatically.

**A run ends** when the pendulum passes 45 degrees from upright or the cart reaches the end of the 2.5 m half-length track.

**Leaderboard.** There is one top-10 board, saved in `~/.pendulab/leaderboard.json` (or the path in the `PENDULAB_LEADERBOARD` environment variable, or `--leaderboard`). A run is ranked only if all of these are true:

- it lasted at least 1 second,
- you never used computer mode during the run, and
- all parameters are still at their starting values (the side panel shows "default settings: runs ranked" or "custom settings: runs not ranked").

Moving a slider makes runs unranked until you restart the app. A qualifying run prompts for three-character initials, and each score is saved with the parameters it used.

## Arduino

Flash `arduino/joystick_pendulum/joystick_pendulum.ino` to the board.

Wiring:

- Joystick **VRx** to **A0**, joystick **+5V** to **5V**, joystick **GND** to **GND**. Only the X axis is used.
- Sensitivity potentiometer: **wiper** to **A1**, outer legs to **5V** and **GND**.

Serial protocol (115200 baud, about 200 lines per second, plain text):

```
J,<joystick 0-1023>,<knob 0-1023>
```

The Python side:

- finds the port automatically (use `--port` to override) and reconnects if the cable is unplugged,
- measures the stick center from the first 30 readings after start-up, so keep the stick released while the app starts (press **C** to redo it at any time),
- applies a dead zone around the center,
- outputs zero force if no valid data arrives for 0.5 seconds (fail-safe), and
- falls back to the keyboard whenever the Arduino isn't connected. The side panel shows which input is active.

Close the Arduino IDE's Serial Monitor first, because it holds the port open and blocks the connection.

## How it works

Every physical element (cart, pendulum, spring, damper) is a small `Component` that supplies symbolic energies, forces, and drawing code. The `System` adds them up into a Lagrangian L = T - V and applies the Euler-Lagrange equations:

```
d/dt (dL/dq') - dL/dq = Q - dR/dq'
```

where Q are external forces and R is the Rayleigh dissipation function (viscous friction). It solves for the accelerations in the form M(q) q'' = rhs. For the cart and pendulum this reproduces the textbook equations, which the tests check:

```
(M + m) x'' + m l cos(th) th'' - m l sin(th) th'^2 + b x' = F
m l^2 th'' + m l cos(th) x'' - m g l sin(th) + c th' = 0
```

(th is measured from upright, so th = 0 is the unstable balance point.)

**Speed.** The symbolic expressions are compiled once with `sympy.lambdify(cse=True)`, which turns them into straight-line numpy code with repeated sub-expressions computed once. Parameters are ordinary arguments of the compiled function, so moving a slider only edits an array. Nothing is re-derived or recompiled. Only adding a component to a system triggers a rebuild.

**Time stepping.** Physics runs at a fixed 250 Hz using RK4, sub-stepped to at most 2 ms, independent of the screen's frame rate. Inputs are held constant within each step.

**Linearization.** The engine also computes the linear model s' = A s + B u around the upright equilibrium, directly from the symbolic equations.

**Computer mode.** An LQR controller takes that linear model and solves the Riccati equation (`scipy.linalg.solve_continuous_are`) for a feedback gain K, then applies u = -K (s - s_ref), saturated at 40 N. Gains are recomputed automatically whenever a parameter changes. Weights on cart position and velocity keep the cart near the center, and the force limit keeps it realistic.

## Project layout

```
pendulab/
  __init__.py, __main__.py   public API and command-line entry point
  session.py                 run rules: modes, failure, ranking (no pygame)
  symbolic/
    component.py             Component base class and Namespace
    system.py                derivation, linearization, compilation, stepping
    integrators.py           RK4
  systems/
    components.py            Track, Mass1D, Spring, Damper
    cart_pendulum.py         Cart, PointPendulum, the cart_pendulum systems
    spring_mass.py           an unrelated example system
    registry.py              @register_system and make_system
  controllers/
    base.py                  Controller interface (auto-retuning)
    lqr.py                   LQR balancing controller
  io/
    base.py                  InputDevice and InputState
    keyboard.py              KeyboardInput, and MockInput for tests
    arduino.py               serial reader, calibration, fallback
  leaderboard/store.py       JSON leaderboard
  ui/
    app.py                   pygame application
    view.py, widgets.py      drawing helpers and the slider
arduino/joystick_pendulum/   the Arduino sketch
tests/                       pytest suite
```

## Built-in systems

| Name | Description |
|---|---|
| `cart_pendulum` | The main game: cart with an inverted pendulum |
| `cart_pendulum_spring` | The same system with a spring tethering the cart to the left wall |
| `spring_mass` | A spring, damper, and mass, shown in a plain viewer (no game) |

## Adding a new system

A component contributes energies and forces, and the `System` builds the equations from the sum, so there is no hand derivation. Create a file such as `pendulab/systems/my_oscillator.py`:

```python
from pendulab import System, register_system
from pendulab.systems import Damper, Mass1D, Spring, Track


@register_system("my_oscillator")
def make():
    return System(
        "my_oscillator", ["x"],
        [Track(),
         Spring((-2.0, 0.15), ("x", 0.15), k=30, length=2.0),
         Damper("x", c=0.4),
         Mass1D("x", m=1.0)],
        meta={"sliders": [("m", "mass (kg)", 0.2, 5.0), ("k", "spring k (N/m)", 1.0, 100.0)]},
    )
```

Then add the file to the import line in `pendulab/systems/__init__.py` (the decorator only runs when the file is imported):

```python
from . import cart_pendulum, spring_mass, my_oscillator  # noqa: F401
```

Run it with `python -m pendulab --system my_oscillator`.

Checklist for a new system:

1. Choose the coordinates (the fewest numbers that describe the configuration).
2. List the components, reusing `Mass1D`, `Spring`, `Damper`, and `Track` where possible. Parameters with the same name in different components are shared, so avoid accidental clashes.
3. Wrap it in a function and register it.
4. Check it: turn friction off and confirm that energy stays constant, or compare against a case with a known answer.

The `meta` dictionary is optional and only affects the display and rules: `sliders` is a list of `(parameter, label, min, max)`, `force_input` and `force_range` set which input the joystick drives and how strong it is, and `game`, `pos`, `angle`, `track_half`, and `fail_angle` turn on the menu, leaderboard, and failure rules (those are written for the cart and pendulum).

### Springs

A spring connects two points in the x-y plane. Each end is a pair (x, y) where each entry is either a number (a fixed position in meters) or the name of a coordinate (that end follows it):

```python
Spring((-2.5, 0.12), ("x", 0.12), k=8.0, length=2.5)   # wall to a sliding cart
Spring((0.0, 3.0), ("x", "y"), k=50.0, length=1.0)     # hangs from a point, moves in x and y
```

The spring's natural length is the parameter `L0` (the `length` argument), and its stiffness is `k`. Give each spring a different `tag` if a system has several, which names the parameters `k<tag>` and `L0<tag>`.

An end that isn't itself a coordinate, such as the pendulum bob, takes a function of the system's symbols. `bob_point()` in `cart_pendulum.py` is an example:

```python
Spring((-2.0, 1.0), bob_point(), k=6.0, length=2.0, tag="b")
```

Two things to watch with springs: the two ends must never coincide (zero length has no direction), and square roots make `sp.simplify` very slow, so set `system.simplify = False` before the first use. It only affects how tidy the printed equations are, not the simulation.

### Writing your own component

Subclass `Component` and override any of these hooks: `kinetic`, `potential`, `dissipation` (the Rayleigh function), `forces`, and `draw`. Set `PARAMS` for live-tunable parameters (name and default) and `INPUTS` for external force inputs. Drawing uses `view.line`, `view.circle`, `view.rect`, and `view.spring` in meters, so components never import pygame.

## Tests

```
python -m pytest
```

This takes about 30 seconds (sympy re-derives the physics several times) and needs no display or Arduino. Using `python -m pytest` instead of plain `pytest` makes sure the project folder is on the import path. The tests check that:

- the derived equations match the textbook equations,
- energy is conserved when friction is off,
- the linearization matches numerical derivatives,
- LQR stabilizes the pendulum for several pendulum lengths,
- parameter changes don't trigger a recompile,
- springs match exact solutions (horizontal and vertical),
- serial parsing, calibration, fail-safe, and fallback behave correctly,
- the leaderboard ranks, saves, and survives a corrupt file, and
- the whole pygame app runs headless.

## Notes and limits

- The pendulum is a point mass on a massless rod. A rod with its own inertia would need a new component that writes its own kinetic and potential energy.
- LQR works near the upright position only. It cannot swing the pendulum up from hanging down, so swing-up control is not included.
- The joystick feel and the force range (3 N to 25 N, set by `force_range` in `cart_pendulum.py`) were chosen without testing on real hardware, so tune them to taste.
- The LQR weights (`q_diag` and `r` in `controllers/lqr.py`) set how aggressive computer mode is: larger values in `q_diag` regulate that state more strictly, and a larger `r` gives gentler pushes.
