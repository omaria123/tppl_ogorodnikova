import math
import os
import select
import time
from abc import ABC, abstractmethod

from .errors import DeviceError

try:
    import termios
    import tty
except ImportError:  
    termios = None
    tty = None

PROTOCOL_LED_COUNT = 8


class LedState:
    def __init__(self):
        self.is_on = False
        self.color = "#000000"
        self.brightness = 100

    def effective_hex(self) -> str:
        if not self.is_on:
            return "000000"
        r = int(self.color[1:3], 16)
        g = int(self.color[3:5], 16)
        b = int(self.color[5:7], 16)
        r_eff = math.ceil(r * self.brightness / 100)
        g_eff = math.ceil(g * self.brightness / 100)
        b_eff = math.ceil(b * self.brightness / 100)
        return f"{r_eff:02X}{g_eff:02X}{b_eff:02X}"


class ExecutionBackend(ABC):
    @abstractmethod
    def on_init(self, leds: list) -> None:
        pass  

    @abstractmethod
    def on_state_change(self, leds: list, changed_indices: list) -> None:
        pass  

    @abstractmethod
    def on_wait(self, duration_ms: int) -> None:
        pass 

    @abstractmethod
    def finish(self) -> None:
        pass


class SimulationBackend(ExecutionBackend):
    def __init__(self):
        self.time_ms = 0
        self.trace = []

    def _record(self, index: int, led: LedState):
        status = "on" if led.is_on else "off"
        self.trace.append(
            f"{self.time_ms}ms: LED {index} {status}, color {led.color}, brightness {led.brightness}%"
        )

    def on_init(self, leds: list) -> None:
        for idx, led in enumerate(leds):
            self._record(idx, led)

    def on_state_change(self, leds: list, changed_indices: list) -> None:
        for idx in changed_indices:
            self._record(idx, leds[idx])

    def on_wait(self, duration_ms: int) -> None:
        self.time_ms += duration_ms

    def finish(self) -> None:
        pass

    def format_output(self) -> str:
        return "\n".join(self.trace)
        #lines = list(self.trace)
        #lines.append(f"Время завершения программы {self.time_ms} ms.")
        #return "\n".join(lines)


class DeviceTransport(ABC):
    @abstractmethod
    def connect(self) -> None:
        pass  

    @abstractmethod
    def send_frame(self, frame: str) -> str:
        pass 

    @abstractmethod
    def close(self) -> None:
        pass  


class PosixSerialTransport(DeviceTransport):

    def __init__(self, port: str, timeout: float = 2.5):
        self.port = port
        self.timeout = timeout
        self.fd = None

    def _readline(self) -> str:
        buf = bytearray()
        deadline = time.monotonic() + self.timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            ready, _, _ = select.select([self.fd], [], [], remaining)
            if not ready:
                break
            chunk = os.read(self.fd, 1)
            if not chunk:
                break
            if chunk == b"\n":
                break
            if chunk != b"\r":
                buf.extend(chunk)
        return buf.decode("utf-8", errors="ignore").strip()

    def connect(self) -> None:
        try:
            self.fd = os.open(self.port, os.O_RDWR | os.O_NOCTTY)
            if tty is not None:
                try:
                    tty.setraw(self.fd)
                    attrs = termios.tcgetattr(self.fd)
                    attrs[4] = termios.B115200
                    attrs[5] = termios.B115200
                    termios.tcsetattr(self.fd, termios.TCSANOW, attrs)
                except termios.error:
                    pass
        except OSError as e:
            raise DeviceError(f"Couldn't open {self.port}: {e}")

        time.sleep(0.2)
        self._readline() 

    def send_frame(self, frame: str) -> str:
        try:
            os.write(self.fd, (frame + "\n").encode("utf-8"))
        except OSError as e:
            raise DeviceError(f"Write error on {self.port}: {e}")
        return self._readline()

    def close(self) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


class DeviceBackend(ExecutionBackend):
    def __init__(self, transport: DeviceTransport, sleep_fn=time.sleep, verbose: bool = False):
        self.transport = transport
        self.sleep_fn = sleep_fn
        self.verbose = verbose
        self.frames_sent = []
        self.responses = []

    @staticmethod
    def build_frame(leds: list) -> str:
        if len(leds) > PROTOCOL_LED_COUNT:
            raise DeviceError(
                f"Device protocol supports at most {PROTOCOL_LED_COUNT} LEDs, got {len(leds)}"
            )
        parts = ["F"]
        for i in range(PROTOCOL_LED_COUNT):
            if i < len(leds):
                parts.append(leds[i].effective_hex())
            else:
                parts.append("000000")
        return "".join(parts)

    def _dispatch(self, leds: list):
        frame = self.build_frame(leds)
        self.frames_sent.append(frame)
        
        resp = self.transport.send_frame(frame)
        self.responses.append(resp)
        if self.verbose:
            print(f"Send: {frame} -> {resp}")
        if resp != "OK":
            raise DeviceError(f"Device responded with '{resp}' for frame '{frame}'")

    def on_init(self, leds: list) -> None:
        self.transport.connect()
        self._dispatch(leds)

    def on_state_change(self, leds: list, changed_indices: list) -> None:
        self._dispatch(leds)

    def on_wait(self, duration_ms: int) -> None:
        if duration_ms > 0:
            self.sleep_fn(duration_ms / 1000.0)

    def finish(self) -> None:
        self.transport.close()