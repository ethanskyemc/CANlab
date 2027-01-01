"""VehicleLab desktop session. A single connected endpoint owns each run."""
import ctypes as c
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parent
DBC = ROOT / 'vehiclelab/vehicle.dbc'
LIMITS = (3, 4, 100, 100, 720, 1, 1, 1, 1, 1, 1, 1, 255, 12000, 100)


class Frame(c.Structure):
    _fields_ = [('timestamp', c.c_uint64), ('id', c.c_uint32),
                ('channel', c.c_uint8), ('length', c.c_uint8),
                ('data', c.c_uint8 * 8), ('extended', c.c_bool),
                ('remote', c.c_bool), ('transmit', c.c_bool),
                ('fd', c.c_bool), ('brs', c.c_bool)]


def load_model():
    if getattr(sys, 'frozen', False):
        library = c.CDLL(str(ROOT / 'vehiclelab.dylib'))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'model.so'
            subprocess.run(['sh', str(ROOT / 'vehiclelab/build.sh'), str(output)],
                           check=True, capture_output=True)
            library = c.CDLL(str(output))
    pointer = c.c_void_p
    library.create_session.argtypes = [c.c_int, c.c_int]
    library.create_session.restype = pointer
    library.destroy_session.restype = None
    library.update_inputs.restype = None
    library.destroy_session.argtypes = [pointer]
    library.update_inputs.argtypes = [pointer, c.POINTER(c.c_double)]
    library.tick.argtypes = [pointer, c.c_uint64, c.POINTER(Frame), c.POINTER(c.c_double)]
    return library


def slcan_writer(write):
    def transmit(frame):
        ident = f'{frame.id:08X}' if frame.extended else f'{frame.id:03X}'
        payload = bytes(frame.data[:frame.length]).hex().upper()
        command = f'{"T" if frame.extended else "t"}{ident}{frame.length}{payload}\r'.encode()
        result = write(command)
        if result is not None and result != len(command):
            raise IOError('Incomplete SLCAN write')
    return transmit


class Simulator:
    def __init__(self, engine):
        self.engine = engine
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.writers = {}
        self.channel = ''
        self.worker = None
        self.library = None
        self.inputs = None
        self.count = 0
        self.readings = []
        self.status = 'Disarmed'
        self.network = 0

    def attach(self, channel, writer):
        with self.lock:
            self.writers[channel] = writer

    def detach(self, channel):
        with self.lock:
            self.writers.pop(channel, None)
            if self.channel == channel:
                self.cancel.set()
                self.status = 'Interface disconnected'

    def active(self, channel):
        return self.channel == channel and not self.cancel.is_set()

    def update(self, values):
        if len(values) != len(LIMITS):
            raise ValueError('Invalid control count')
        for index, (value, maximum) in enumerate(zip(values, LIMITS)):
            if not math.isfinite(value) or not (-maximum if index == 4 else 0) <= value <= maximum:
                raise ValueError('Control out of range')
        with self.lock:
            self.inputs = tuple(values)

    def start(self, channel, network, dynamic, values):
        if channel not in ('A', 'B') or network not in (1, 2):
            raise ValueError('Choose a channel and network')
        if self.worker and self.worker.is_alive():
            raise ValueError('Stop the current simulation first')
        self.update(values)
        with self.lock:
            if channel not in self.writers:
                raise ValueError('Connect a supported CAN interface first')
            kind, _, rate = self.engine.config[ord(channel) - ord('A')]
            if kind == 'Kvaser Mac' and int(rate) != (500000 if network == 1 else 125000):
                raise ValueError('Set the Kvaser bitrate to match the selected network')
            self.cancel.clear()
            self.channel = channel
            self.network = network
            self.count = 0
            self.readings = []
            self.status = 'Preparing VehicleLab'
            self.worker = threading.Thread(target=self.run, args=(network, dynamic), daemon=True)
            self.worker.start()

    def stop(self):
        self.cancel.set()
        if self.worker and self.library is not None:
            self.worker.join()
        with self.lock:
            self.channel = ''
            self.status = 'Disarmed'
            self.network = 0

    def run(self, network, dynamic):
        session = None
        try:
            if self.library is None:
                self.library = load_model()
            if self.cancel.is_set():
                return
            session = self.library.create_session(network, dynamic)
            self.status = 'Waiting for awake modules'
            frames = (Frame * 29)()
            readings = (c.c_double * 5)()
            previous = None
            origin = time.monotonic_ns()
            while not self.cancel.is_set():
                with self.lock:
                    values = self.inputs
                if values != previous:
                    self.library.update_inputs(session, (c.c_double * len(values))(*values))
                    previous = values
                now = (time.monotonic_ns() - origin) // 1000
                count = self.library.tick(session, now, frames, readings)
                self.readings = list(readings)
                if dynamic and network == 1 and values[0] < 2 and readings[0] <= 1:
                    self.status = 'Powertrain asleep'
                for index in range(count):
                    with self.lock:
                        if self.cancel.is_set():
                            return
                        writer = self.writers[self.channel]
                        if writer is None:
                            self.status = 'Switching Kvaser mode'
                            break
                        frame = frames[index]
                        writer(frame)
                        self.count += 1
                        self.status = 'Transmitting'
                        key = format(frame.id, '08X' if frame.extended else '03X')
                        data = bytes(frame.data[:frame.length])
                        self.engine.add(self.channel + ':' + key, data, '#' + data.hex().upper())
                self.cancel.wait(.001)
        except Exception as error:
            with self.lock:
                if not self.cancel.is_set():
                    self.status = str(error)
                self.cancel.set()
        finally:
            if session:
                self.library.destroy_session(session)
            with self.lock:
                self.channel = ''
                self.network = 0

    def info(self):
        with self.lock:
            endpoints = []
            for channel, cfg in zip('AB', self.engine.config):
                if channel in self.writers:
                    endpoints.append(f'{channel} · {cfg[0]} · {cfg[1]}')
            return dict(endpoints=endpoints, active=bool(self.channel), count=self.count,
                        channel=self.channel, network=self.network,
                        status=self.status, readings=self.readings)
