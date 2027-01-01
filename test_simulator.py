import socket
import time
import unittest

import cantools

from engine import Engine
from links import slcan
from simulator import DBC


class SimulatorTests(unittest.TestCase):
    def test_connected_transmitter(self):
        engine = Engine()
        server = socket.socket()
        self.addCleanup(server.close)
        server.bind(('127.0.0.1', 0))
        server.listen()
        server.settimeout(3)
        engine.configure([('WiCAN Pro', '127.0.0.1', str(server.getsockname()[1]))])
        peer, _ = server.accept()
        self.addCleanup(peer.close)
        self.addCleanup(engine.close)
        peer.settimeout(5)
        self.assertEqual(peer.recv(2), b'O\r')
        values = [2, 3, 50, 0, 0, 0, 0, 0, 0, 0, 0, 0, 75, 2400, 60]
        db = cantools.database.load_file(DBC)
        deadline = time.monotonic() + 2
        while not engine.sim.info()['endpoints'] and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertFalse(engine.sim.info()['active'])
        self.assertEqual(engine.total, 0)
        bench = engine.sim.dashboard
        schema = bench('simulation/schema', {})
        self.assertEqual(len(schema['modules']), 10)
        self.assertGreater(len(schema['fields']), 100)
        bench('config', {'endpoint': 'A', 'channels': [
            {'enabled': True, 'bitrate': 500000}, {'enabled': False, 'bitrate': 125000}]})
        bench('state', {'rpm': 2400, 'ignition': 2, 'driver_door': True})
        self.assertEqual(bench('update', {})['state']['rpm'], 2400)
        bench('simulation', {'module': 'ABS', 'enabled': False})
        bench('diagnostics', {'action': 'add', 'ecu': 'ECM', 'code': 'P0300', 'flags': 1})
        self.assertEqual(bench('diagnostics', {})['ecus'][0]['dtcs'][0]['code'], 'P0300')
        with self.assertRaises(ValueError):
            bench('can.start', {})
        peer.sendall(b't7E0802010C0000000000\r')
        time.sleep(.05)
        self.assertEqual(engine.sim.count, 0)
        bench('can.start', {'confirmed': True})
        peer.sendall(b't7E0802010C0000000000\r')
        buffer = b''
        frames = []
        reply = None
        while len(frames) < 2 or reply is None:
            buffer += peer.recv(4096)
            while b'\r' in buffer:
                line, buffer = buffer.split(b'\r', 1)
                key, data, _ = slcan(line.decode())
                if key == '100':
                    frames.append(data)
                if key == '7E8':
                    reply = data
                else:
                    self.assertLess(int(key, 16), 0x200)
                self.assertNotEqual(key, '110')
        self.assertEqual(reply[:5], bytes.fromhex('04 41 0C 25 80'))
        self.assertTrue(bench('diagnostics/log', {}))
        engine.sim.stop()
        self.assertEqual(db.decode_message(256, frames[0])['rpm'], 2400)
        self.assertEqual(frames[0][7], (1 + sum(frames[0][:7])) % 256)
        self.assertEqual(frames[1][6], 1)
        count = engine.total
        time.sleep(.04)
        self.assertEqual(engine.total, count)
        engine.sim.start('A', 2, False, values)
        deadline = time.monotonic() + 2
        while 'A:18FF42F0' not in engine.latest and time.monotonic() < deadline:
            time.sleep(.01)
        engine.sim.stop()
        self.assertIn('A:200', engine.latest)
        self.assertIn('A:18FF42F0', engine.latest)
        self.assertEqual(engine.sim.info()['count'], engine.total - count)


if __name__ == '__main__':
    unittest.main()
