import math

import numpy as np
import pytest

from pendulab import make_system
from pendulab.controllers import CascadePDController, LQRController
from pendulab.symbolic import System
from pendulab.systems import Damper, Mass1D, Spring, available_systems, register_system


@pytest.fixture(scope="module")
def cp():
    return make_system("cart_pendulum")


def test_equations_match_textbook(cp):
    """Residuals of the hand-derived cart-pendulum equations must vanish."""
    p = cp.params
    M, m, l, g, b, c = (p[k] for k in ("M", "m", "l", "g", "b", "c"))
    rng = np.random.default_rng(1)
    for _ in range(20):
        s = rng.uniform(-1, 1, 4)
        F = rng.uniform(-5, 5)
        x, th, xd, thd = s
        xdd, thdd = cp.deriv(s, [F])[2:]
        r1 = (M + m) * xdd + m * l * thdd * math.cos(th) - m * l * thd**2 * math.sin(th) + b * xd - F
        r2 = m * l**2 * thdd + m * l * xdd * math.cos(th) - m * g * l * math.sin(th) + c * thd
        assert abs(r1) < 1e-9 and abs(r2) < 1e-9


def test_energy_conserved_without_friction():
    s = make_system("cart_pendulum", b=0.0, c=0.0)
    s.max_step = 1e-3
    s.reset({"th": 0.4, "x_dot": 0.3, "th_dot": -0.5})
    e0 = s.energy()
    for _ in range(5000):  # 5 s
        s.step(1e-3)
    assert abs(s.energy() - e0) < 1e-6


def test_linearization_matches_numeric_jacobian(cp):
    A, B = cp.linearize()
    s0, u0, eps = np.zeros(4), np.zeros(1), 1e-6
    An = np.column_stack([(cp.deriv(s0 + eps * e, u0) - cp.deriv(s0 - eps * e, u0)) / (2 * eps)
                          for e in np.eye(4)])
    Bn = ((cp.deriv(s0, u0 + eps) - cp.deriv(s0, u0 - eps)) / (2 * eps)).reshape(4, 1)
    assert np.allclose(A, An, atol=1e-5) and np.allclose(B, Bn, atol=1e-5)


@pytest.mark.parametrize("Ctl", [LQRController, CascadePDController])
@pytest.mark.parametrize("preset", ["easy", "normal", "hard"])
def test_controllers_stabilize(Ctl, preset):
    s = make_system("cart_pendulum")
    for k, v in s.meta["presets"][preset].items():
        s.set_param(k, v)
    ctl = Ctl(s)
    s.reset({"th": 0.1})
    for _ in range(2500):  # 10 s
        s.step(0.004, ctl(s.state))
    assert np.abs(s.state).max() < 5e-3


def test_unstable_without_control(cp):
    cp.reset({"th": 0.05})
    for _ in range(1000):
        cp.step(0.004, {"F": 0.0})
    assert abs(cp.state[1]) > 0.5


def test_lqr_retunes_when_parameters_change():
    s = make_system("cart_pendulum")
    ctl = LQRController(s)
    ctl(s.state)
    k_before = ctl.K.copy()
    version = s.param_version
    s.set_param("l", 1.1)
    assert s.param_version == version + 1
    ctl(s.state)
    assert not np.allclose(k_before, ctl.K)


def test_param_change_does_not_recompile(cp):
    cp.compile()
    f = cp._f
    cp.set_param("m", 0.33)
    cp.step(0.004)
    assert cp._f is f


def test_registry_and_spring_mass_analytic():
    assert {"cart_pendulum", "spring_mass", "cart_pendulum_spring"} <= set(available_systems())
    sm = make_system("spring_mass", m=2.0, k=50.0, c=0.0)
    sm.reset({"x": 1.0})
    w = math.sqrt(50.0 / 2.0)
    for _ in range(500):  # 1 s
        sm.step(0.002, {"F": 0.0})
    assert sm.state[0] == pytest.approx(math.cos(w * sm.time), abs=1e-6)


def test_add_component_extends_system():
    s = make_system("cart_pendulum_spring")
    assert "k" in s.params
    A, _ = s.linearize()
    assert A[2, 0] == pytest.approx(-s.params["k"] / (s.params["M"] ), rel=0.2)  # spring restoring force on x


def test_custom_system_in_a_few_lines():
    @register_system("test_two_springs")
    def two():
        return System("two", ["x"], [Mass1D("x", driven=None, m=1.0), Spring("x", k=4.0, tag="1"),
                                     Spring("x", k=5.0, tag="2"), Damper("x", c=0.0)])
    s = make_system("test_two_springs")
    s.reset({"x": 0.1})
    assert s.deriv(s.state, [])[1] == pytest.approx(-9.0 * 0.1)
