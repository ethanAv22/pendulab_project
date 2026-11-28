"""Arduino joystick + knob over a serial port.

Protocol (one line, ASCII, 115200 baud, ~200 Hz)::

    J,<joystick 0-1023>,<knob 0-1023>\\n

Features: port auto-detection, reconnect after unplugging, joystick centre
calibration + dead zone, and a fail-safe (axis 0 if data goes stale).
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable

from .base import InputDevice, InputState

KNOWN_VIDS = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}  # Arduino, CH340, FTDI, CP210x


def parse_line(line: bytes | str) -> tuple[int, int] | None:
    """Parse ``J,<joy>,<knob>``; return ``None`` for any malformed line."""
    if isinstance(line, bytes):
        line = line.decode("ascii", errors="ignore")
    parts = line.strip().split(",")
    if len(parts) != 3 or parts[0] != "J":
        return None
    try:
        joy, knob = int(parts[1]), int(parts[2])
    except ValueError:
        return None
    if not (0 <= joy <= 1023 and 0 <= knob <= 1023):
        return None
    return joy, knob


@dataclass
class Calibration:
    center: float = 512.0
    span: float = 512.0
    deadzone: float = 0.08
    invert: bool = False

    def normalize(self, raw: float) -> float:
        a = max(-1.0, min(1.0, (raw - self.center) / self.span))
        if abs(a) < self.deadzone:
            return 0.0
        a = (abs(a) - self.deadzone) / (1.0 - self.deadzone) * (1 if a > 0 else -1)
        return -a if self.invert else a


def find_arduino_port() -> str | None:
    """Best-effort guess of the Arduino's serial port."""
    from serial.tools import list_ports
    ports = list(list_ports.comports())
    for p in ports:
        text = f"{p.description} {p.manufacturer}".lower()
        if p.vid in KNOWN_VIDS or "arduino" in text or "usb serial" in text:
            return p.device
    return None


class ArduinoInput(InputDevice):
    def __init__(self, port: str | None = None, baud: int = 115200,
                 calibration: Calibration | None = None, stale_after: float = 0.5,
                 serial_factory: Callable[..., object] | None = None, retry_s: float = 1.0) -> None:
        self.port, self.baud, self.stale_after, self.retry_s = port, baud, stale_after, retry_s
        self.cal = calibration or Calibration()
        self._factory = serial_factory
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._joy, self._knob, self._last_rx = 512, 512, 0.0
        self._calib_samples: list[int] = []
        self._calibrating = 0
        self.connected = False
        self.recalibrate()  # assume the stick is centred at start-up
        self._thread = threading.Thread(target=self._run, name="arduino-reader", daemon=True)
        self._thread.start()

    # ----------------------------------------------------------------- public
    def recalibrate(self) -> None:
        """Average the next 30 samples as the stick centre (keep it released!)."""
        with self._lock:
            self._calib_samples = []
            self._calibrating = 30

    def poll(self, dt: float) -> InputState:
        with self._lock:
            live = self.connected and (time.monotonic() - self._last_rx) < self.stale_after
            axis = self.cal.normalize(self._joy) if live else 0.0
            return InputState(axis, self._knob / 1023.0, "arduino", live)

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=1.0)

    # ---------------------------------------------------------------- reader
    def _open(self):
        port = self.port or find_arduino_port()
        if port is None:
            return None
        if self._factory is not None:
            return self._factory(port, self.baud, timeout=0.05)
        import serial
        return serial.Serial(port, self.baud, timeout=0.05)

    def _run(self) -> None:
        ser = None
        while not self._stop.is_set():
            if ser is None:
                try:
                    ser = self._open()
                except Exception:  # port busy / permission / unplugged
                    ser = None
                if ser is None:
                    with self._lock:
                        self.connected = False
                    self._stop.wait(self.retry_s)
                    continue
            try:
                line = ser.readline()
            except Exception:  # serial.SerialException, OSError: device vanished
                try:
                    ser.close()
                except Exception:
                    pass
                ser = None
                with self._lock:
                    self.connected = False
                continue
            parsed = parse_line(line) if line else None
            if parsed is None:
                continue
            joy, knob = parsed
            with self._lock:
                self.connected = True
                self._joy, self._knob, self._last_rx = joy, knob, time.monotonic()
                if self._calibrating > 0:
                    self._calib_samples.append(joy)
                    self._calibrating -= 1
                    if self._calibrating == 0:
                        self.cal.center = sum(self._calib_samples) / len(self._calib_samples)
        if ser is not None:
            try:
                ser.close()
            except Exception:
                pass


class FallbackInput(InputDevice):
    """Use ``primary`` while it is connected, otherwise ``fallback`` (keyboard)."""

    def __init__(self, primary: InputDevice, fallback: InputDevice) -> None:
        self.primary, self.fallback = primary, fallback

    def poll(self, dt: float) -> InputState:
        st = self.primary.poll(dt)
        if st.connected:
            return st
        fb = self.fallback.poll(dt)
        fb.source = "keyboard (Arduino not connected)"
        return fb

    def recalibrate(self) -> None:
        self.primary.recalibrate()

    def close(self) -> None:
        self.primary.close()
        self.fallback.close()
