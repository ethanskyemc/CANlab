import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import reverse
from engine import Engine
from toolkit import Toolkit


def drive(presses=(2.0, 5.0, 8.0, 11.0)):
    """A synthetic bus: counter, two sensor bytes, CRC, and a switch that follows the presses."""
    rows = []
    for i in range(700):
        t = i * .02
        body = [i % 16, (i * 7) % 251, (i * 13 + i // 9) % 256, 0, 0, 0, 0]
        body.append(reverse.crc8(bytes(body), 0x1D) ^ 0x5A)
        rows.append((1000 + t, 'A:123', bytes(body)))
        pressed = any(p + .1 <= t < p + .6 for p in presses)
        rows.append((1000 + t + .001, 'A:321', bytes([0, 4 if pressed else 0, 0x11, 0])))
    return rows


class ReverseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def write(self, name, rows, events=()):
        (self.folder / (name + '.log')).write_text(''.join(
            f'({t:.6f}) {k[0]} {k[2:]}#{d.hex()}\n' for t, k, d in rows))
        (self.folder / (name + '.jsonl')).write_text(''.join(json.dumps(e) + '\n' for e in events))
        return reverse.load(self.folder / (name + '.log'))

    def test_bit_numbering(self):
        data = bytes([0x12, 0x34])
        self.assertEqual(reverse.value(data, 0, 16, False), 0x3412)
        self.assertEqual(reverse.value(data, 7, 16, True), 0x1234)
        self.assertEqual(reverse.value(bytes([0xF0]), 4, 4, False, True), -1)
        self.assertIsNone(reverse.value(data, 16, 8, False))

    def test_identify(self):
        found = reverse.identify([self.write('one', drive()), self.write('two', drive())])
        kinds = {(r['ident'], r['kind'], r['field']) for r in found}
        self.assertIn(('A:123', 'Counter', 'B0.0–B0.3'), kinds)
        self.assertIn(('A:123', 'Checksum', 'B7'), kinds)
        check = next(r for r in found if r['kind'] == 'Checksum')
        self.assertTrue(check['detail'].startswith('CRC8 J1850'))
        self.assertEqual(check['score'], 100)
        self.assertTrue(any(r['ident'] == 'A:321' and r['kind'] == 'Constant' for r in found))

    def test_discover_prefers_fields_that_only_sometimes_move(self):
        found = reverse.discover([self.write('idle', drive(())), self.write('pressed', drive())])
        self.assertEqual((found[0]['ident'], found[0]['start'], found[0]['length']), ('A:321', 10, 1))
        self.assertIn('1 of 2 logs', found[0]['detail'])

    def test_events(self):
        marks = [dict(t=1000 + p, kind='input', value=1) for p in (2, 5, 8, 11)]
        releases = [dict(t=1000 + p + .5, kind='input', value=0) for p in (2, 5, 8, 11)]
        recording = self.write('coach', drive(), sorted(marks + releases, key=lambda e: e['t']))
        times = reverse.event_times(self.folder / 'coach.log')
        self.assertEqual(times, [1002, 1005, 1008, 1011])
        best = reverse.correlate(recording, times, .5)[0]
        self.assertEqual((best['ident'], best['start']), ('A:321', 10))
        self.assertGreaterEqual(best['score'], 70)
        # A counter bit changes after every event, but also all the rest of the time.
        self.assertFalse([r for r in reverse.correlate(recording, times, .5) if r['ident'] == 'A:123'])
        with self.assertRaises(ValueError):
            reverse.correlate(recording, [])

    def test_series_keeps_short_pulses(self):
        recording = self.write('coach', drive((5.0,)))
        out = reverse.series(recording, [dict(ident='A:321', start=10, length=1, big=False)], 20)
        self.assertEqual((out['series'][0]['low'], out['series'][0]['high']), (0, 1))

    def test_compare_ignores_busy_bits(self):
        bus = Engine()
        for i in range(30):
            bus.add('A:100', bytes([i, 0, 0]), '')
        toolkit = Toolkit(SimpleNamespace(root=self.folder), bus)
        toolkit.snapshot('before')
        bus.add('A:100', bytes([31, 0x20, 0]), '')
        bus.add('A:100', bytes([32, 0x20, 1]), '')
        bus.add('A:100', bytes([33, 0x20, 0]), '')
        rows = toolkit.snapshot('after')['rows']
        self.assertEqual([(r['field'], r['kind']) for r in rows], [('B1.5', 'Changed'), ('B2.0', 'Pulsed')])
        bus.reset()
        bus.add('A:100', b'\x00', '')
        self.assertIn('error', toolkit.snapshot('after'))

    def test_signal_status(self):
        toolkit = Toolkit(SimpleNamespace(root=self.folder), Engine())
        item = dict(ident='A:321', start=10, length=1, big=False)
        self.assertEqual(toolkit.track(json.dumps(item)), '')
        self.assertEqual(toolkit.track(json.dumps(dict(item, status='Confirmed', name='Wiper'))), '')
        self.assertEqual([(s['name'], s['status']) for s in toolkit.tracked()], [('Wiper', 'Confirmed')])
        self.assertTrue(toolkit.track(json.dumps(dict(item, status='Maybe'))))
        toolkit.track(json.dumps(dict(item, status='')))
        self.assertEqual(toolkit.tracked(), [])


if __name__ == '__main__':
    unittest.main()
