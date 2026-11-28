import time

import numpy as np
import pytest

from pendulab import make_system
from pendulab.controllers import LQRController
from pendulab.io import ArduinoInput, Calibration, FallbackInput, InputState, MockInput, parse_line
from pendulab.leaderboard import Leaderboard
from pendulab.session import Session


def test_parse_line():
    assert parse_line(b"J,512,1023\n") == (512, 1023)
    for bad in (b"", b"J,5,6,7", b"X,1,2", b"J,a,2", b"J,2000,1", b"J,512"):
        assert parse_line(bad) is None


def test_calibration_deadzone_and_invert():
    c = Calibration(center=500, deadzone=0.1)
    assert c.normalize(500) == 0 and c.normalize(520) == 0
    assert c.normalize(1023) == pytest.approx(1.0, abs=0.01) and c.normalize(0) < -0.9
    assert Calibration(invert=True).normalize(1000) < 0


class FakeSerial:
    def __init__(self, lines):
        self.lines, self.i = lines, 0

    def readline(self):
        time.sleep(0.002)
        line = self.lines[min(self.i, len(self.lines) - 1)]
        self.i += 1
        return line

    def close(self):
        pass


def test_arduino_reader_with_fake_serial():
    # first 30 samples centre the stick at 500, then the stick is pushed right
    lines = [b"garbage\n"] + [b"J,500,256\n"] * 40 + [b"J,900,256\n"]
    dev = ArduinoInput(port="FAKE", serial_factory=lambda *a, **k: FakeSerial(lines))
    deadline = time.time() + 3
    st = dev.poll(0.01)
    while time.time() < deadline and st.axis <= 0.5:
        time.sleep(0.01)
        st = dev.poll(0.01)
    dev.close()
    assert st.connected and st.axis > 0.5 and st.knob == pytest.approx(256 / 1023)


def test_arduino_failsafe_and_fallback():
    dev = ArduinoInput(port=None, retry_s=0.05)  # nothing plugged in
    st = FallbackInput(dev, MockInput(lambda t: 1.0)).poll(0.01)
    dev.close()
    assert st.axis == 1.0 and "keyboard" in st.source


def test_leaderboard(tmp_path):
    path = tmp_path / "lb.json"
    lb = Leaderboard(path)
    for i in range(12):
        lb.add(f"p{i}", 1.0 + i, "normal", {"l": 0.6})
    top = lb.top("normal")
    assert len(top) == 10 and top[0]["time"] == 12.0 and top[-1]["time"] == 3.0
    assert not lb.qualifies(2.0, "normal") and lb.qualifies(3.5, "normal") and lb.qualifies(0.1, "hard")
    assert lb.add("abcdef", 20, "normal") == 1
    assert Leaderboard(path).top("normal")[0]["name"] == "ABC"  # persisted, trimmed to 3 chars
    assert Leaderboard(path).top("normal")[1]["params"] == {"l": 0.6}


def test_leaderboard_survives_corrupt_file(tmp_path):
    path = tmp_path / "lb.json"
    path.write_text("{not json")
    assert Leaderboard(path).top("normal") == []


def run(session, seconds, inp=InputState()):
    for _ in range(int(seconds / 0.004)):
        session.update(0.004, inp)


def test_session_manual_no_input_falls():
    s = Session(make_system("cart_pendulum"), rng=np.random.default_rng(0))
    run(s, 5)
    assert s.failed and s.ranked is (s.elapsed >= 1.0)


def test_session_auto_balances_and_is_not_ranked():
    sys_ = make_system("cart_pendulum")
    s = Session(sys_, LQRController(sys_), rng=np.random.default_rng(0))
    s.set_mode("auto")
    s.reset()
    run(s, 20)
    assert not s.failed and not s.manual_only and abs(sys_.state[1]) < 1e-2
    s.failed = True
    assert not s.ranked


def test_session_toggle_mid_run_disqualifies():
    sys_ = make_system("cart_pendulum")
    s = Session(sys_, LQRController(sys_), rng=np.random.default_rng(0))
    run(s, 0.3)
    s.toggle_mode(); run(s, 0.3); s.toggle_mode()
    assert not s.manual_only


def test_force_scales_with_knob():
    s = Session(make_system("cart_pendulum"))
    assert s.force_from_input(InputState(1.0, 0.0)) == 3.0
    assert s.force_from_input(InputState(-1.0, 1.0)) == -25.0
