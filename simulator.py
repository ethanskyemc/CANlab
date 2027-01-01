"""VehicleLab desktop session. A single connected endpoint owns each run."""
import ctypes as c
import json
from collections import deque
import math
from pathlib import Path
import subprocess
import sys
import tempfile
from functools import lru_cache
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


@lru_cache(maxsize=1)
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
    library.arm.argtypes = [pointer, c.c_int, c.c_uint64]
    library.arm.restype = None
    library.command.argtypes = [pointer, c.c_char_p, c.c_char_p]
    library.command.restype = c.c_char_p
    library.ingest.argtypes = [pointer, c.c_uint32, c.c_char_p, c.c_int]
    library.ingest.restype = None
    library.submitted.argtypes = [pointer, c.POINTER(Frame), c.c_bool]
    library.submitted.restype = None
    library.destroy_session.argtypes = [pointer]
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
        self.session = None
        self.origin = time.monotonic_ns()
        self.frames = (Frame * 32)()
        self.samples = (c.c_double * 5)()
        self.monitor = deque(maxlen=160)
        self.rx = [0, 0]
        self.dropped = 0
        self.rates = [500000, 125000]
        self.selected = 1
        self.endpoint = ''
        self.enabled = False
        self.connection = 0
        self.failure = ""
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
                self.failure = self.status

    def active(self, channel):
        return self.channel == channel and not self.cancel.is_set()

    def now(self):
        return (time.monotonic_ns() - self.origin) // 1000

    def prepare(self):
        if not self.session:
            self.library = load_model()
            self.session = self.library.create_session(0, True)

    def command(self, path, body):
        result = self.library.command(self.session, path.encode(), json.dumps(body).encode())
        if result is None:
            raise ValueError('Invalid setting or operation while transmitting')
        return json.loads(result)

    def update(self, values):
        if len(values) != len(LIMITS):
            raise ValueError('Invalid control count')
        for index, (value, maximum) in enumerate(zip(values, LIMITS)):
            if not math.isfinite(value) or not (-maximum if index == 4 else 0) <= value <= maximum:
                raise ValueError('Control out of range')
        fields = ('ignition', 'transmission_range', 'accelerator_pct', 'brake_pct',
                  'steering_deg', 'left_turn', 'right_turn', 'hazards', 'driver_door',
                  'light_switch', 'horn', 'parking_brake', 'speed_kmh', 'rpm', 'fuel_pct')
        with self.lock:
            self.prepare()
            manual = self.command('update', {})['simulation']['mode'] == 'manual'
            patch = dict(zip(fields, values if manual else values[:12]))
            for key in ('left_turn', 'right_turn', 'hazards', 'driver_door', 'horn', 'parking_brake'):
                patch[key] = bool(patch[key])
            patch['key_present'] = bool(values[0])
            patch['light_switch'] = 3 if values[9] else 0
            if manual:
                patch.update(gear=values[1], low_beam=bool(values[9]), parking_lights=bool(values[9]),
                             brake_lights=values[3] > 2, reverse_lights=values[1] == 1)
                for corner in ('fl', 'fr', 'rl', 'rr'):
                    patch['wheel_' + corner + '_kmh'] = values[12]
            self.command('state', patch)

    def receive(self, channel, key, data, payload):
        if not self.session or channel != self.endpoint:
            return
        with self.lock:
            if not self.session or channel != self.endpoint:
                return
            network = self.selected
            self.rx[network - 1] += 1
            identifier = int(key, 16)
            remote = payload.startswith('#R')
            flags = (2 if len(key) == 8 else 0) | (4 if remote else 0)
            self.record_frame([self.now(), network, identifier, flags,
                               int(payload[2:] or 0) if remote else len(data), data.hex().upper()])
            if (self.active(channel) and network == 1 and not flags and
                    not payload.startswith('##') and identifier in (0x7df, 0x7e0, 0x7e1)):
                self.library.ingest(self.session, identifier, data, len(data))

    def record_frame(self, row):
        if len(self.monitor) == self.monitor.maxlen:
            self.dropped += 1
        self.monitor.append(row)

    def dashboard(self, path, body):
        if path == 'can.stop':
            self.stop()
        elif path == 'can.start':
            if not self.enabled or not body.get('confirmed'):
                raise ValueError('Confirm the isolated bench and matched bitrate first')
            self.start(self.endpoint, self.selected)
        with self.lock:
            self.prepare()
            if path == 'config':
                if self.channel:
                    raise ValueError('Stop transmission before changing settings')
                channels = body['channels']
                active = [i for i, item in enumerate(channels) if item['enabled']]
                if len(channels) != 2 or len(active) > 1:
                    raise ValueError('Select one network for the connected adapter')
                rates = [item['bitrate'] for item in channels]
                if any(rate not in (33333, 50000, 83333, 100000, 125000, 250000, 500000, 1000000)
                       for rate in rates):
                    raise ValueError('Invalid bitrate')
                endpoint = body['endpoint']
                if active and endpoint not in self.writers:
                    raise ValueError('Choose a connected interface')
                self.rates = rates
                self.enabled = bool(active)
                self.endpoint = endpoint
                if active:
                    self.selected = active[0] + 1
                self.rx = [0, 0]
                self.monitor.clear()
                self.count = self.dropped = 0
                return {}
            if path in ('simulation', 'diagnostics', 'diagnostics/log', 'simulation/schema', 'state'):
                return self.command(path, body)
            if path not in ('update', 'can.start', 'can.stop'):
                raise ValueError('Unknown bench command')
            if not self.channel:
                self.library.tick(self.session, self.now(), self.frames, self.samples)
            result = self.command('update', {})
            result['type'] = 'update'
            result['frames'] = list(self.monitor)
            self.monitor.clear()
            result['can'] = dict(armed=bool(self.channel), monitor_dropped=self.dropped,
                                 channels=[dict(channel=i, bitrate=self.rates[i-1],
                                                enabled=self.enabled and self.selected == i,
                                                state='active' if self.network == i else
                                                'listen' if self.endpoint in self.writers and self.selected == i else 'off',
                                                tx=self.count if i == self.selected else 0, rx=self.rx[i-1])
                                           for i in (1, 2)])
            result['status'] = self.status
            result['failure'] = self.failure
            result['endpoints'] = self.endpoints()
            result['endpoint'] = self.endpoint
            result['connection'] = self.connection
            return result

    def endpoints(self):
        return [f'{ch} · {cfg[0]} · {cfg[1]}' for ch, cfg in zip('AB', self.engine.config)
                if ch in self.writers]

    def reset_connection(self):
        with self.lock:
            self.endpoint = ''
            self.enabled = False
            self.monitor.clear()
            self.rx = [0, 0]
            self.count = self.dropped = 0
            self.writers.clear()
            self.connection += 1

    def close(self):
        with self.lock:
            if self.session:
                self.library.destroy_session(self.session)
                self.session = None

    def start(self, channel, network, dynamic=None, values=None):
        if channel not in ('A', 'B') or network not in (1, 2):
            raise ValueError('Choose a channel and network')
        if self.worker and self.worker.is_alive():
            raise ValueError('Stop the current simulation first')
        if values is not None:
            with self.lock:
                self.prepare()
                self.command('simulation', {'mode': 'dynamic' if dynamic else 'manual'})
            self.update(values)
        with self.lock:
            if channel not in self.writers:
                raise ValueError('Connect a supported CAN interface first')
            kind, _, rate = self.engine.config[ord(channel) - ord('A')]
            if kind == 'Kvaser Mac' and int(rate) != self.rates[network-1]:
                raise ValueError('Set the Kvaser bitrate to match the selected network')
            self.endpoint = channel
            self.selected = network
            self.enabled = True
            self.cancel.clear()
            self.library.arm(self.session, network, self.now())
            self.channel = channel
            self.network = network
            self.count = 0
            self.readings = []
            self.status = 'Preparing VehicleLab'
            self.failure = ""
            self.worker = threading.Thread(target=self.run, args=(network,), daemon=True)
            self.worker.start()

    def stop(self):
        self.cancel.set()
        if self.worker:
            self.worker.join()
        with self.lock:
            self.channel = ''
            self.status = 'Disarmed'
            self.failure = ""
            self.network = 0

    def run(self, network):
        try:
            self.status = 'Waiting for awake modules'
            while not self.cancel.is_set():
                with self.lock:
                    count = self.library.tick(self.session, self.now(), self.frames, self.samples)
                    self.readings = list(self.samples)
                for index in range(count):
                    with self.lock:
                        if self.cancel.is_set():
                            return
                        writer = self.writers[self.channel]
                        if writer is None:
                            self.status = 'Switching Kvaser mode'
                            break
                        frame = self.frames[index]
                        try:
                            writer(frame)
                        except Exception:
                            self.library.submitted(self.session, c.byref(frame), False)
                            raise
                        self.library.submitted(self.session, c.byref(frame), True)
                        self.count += 1
                        self.status = 'Transmitting'
                        key = format(frame.id, '08X' if frame.extended else '03X')
                        data = bytes(frame.data[:frame.length])
                        self.record_frame([self.now(), network, frame.id, 1 | (2 if frame.extended else 0),
                                           frame.length, data.hex().upper()])
                        self.engine.add(self.channel + ':' + key, data, '#' + data.hex().upper())
                self.cancel.wait(.001)
        except Exception as error:
            with self.lock:
                if not self.cancel.is_set():
                    self.status = str(error)
                    self.failure = self.status
                self.cancel.set()
        finally:
            with self.lock:
                self.library.arm(self.session, 0, self.now())
                self.channel = ''
                self.network = 0

    def info(self):
        with self.lock:
            return dict(endpoints=self.endpoints(), active=bool(self.channel), count=self.count,
                        channel=self.channel, network=self.network,
                        status=self.status, readings=self.readings)
