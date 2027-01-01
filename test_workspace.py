import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from can import BLFWriter, Message
from capture import frames
from dbc_window import Editor, load, properties
from engine import Engine
from preferences import Preferences
from projects import Projects
from recording_import import import_recording


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.project = self.folder / 'project'
        self.project.mkdir()

    def test_settings(self):
        prefs = Preferences(self.folder)
        self.assertFalse(prefs.setOption('demo', 'false'))
        self.assertFalse(prefs.setOption('accent', '"#29aa99"'))
        self.assertFalse(prefs.assign('Truck', 'Garage'))
        self.assertTrue(prefs.setOption('order', '[1,2]'))
        restored = Preferences(self.folder)
        self.assertFalse(restored.options['demo'])
        self.assertEqual(restored.accent.name(), '#29aa99')
        self.assertEqual(restored.options['vehicles']['Truck'], 'Garage')

    def test_snapshot(self):
        engine = Engine()
        engine.add('A:123', b'\x01\x02', '#0102')
        engine.add('B:123', b'\x01\x06', '#0106')
        frozen = engine.snapshot()
        engine.add('A:123', b'\x03\x04', '#0304')
        self.assertEqual(frozen.latest['A:123'], b'\x01\x02')
        self.assertEqual(len(frozen.hist['A:123']), 1)
        self.assertEqual(frozen.inspect('B:123', 1)['cells'][14][0], 1)
        self.assertEqual(engine.total, 3)

    def test_pair(self):
        first = self.folder / 'high.txt'
        first.write_text('(5) can0 123#0102\n(6) can0 123#0203\n')
        second = self.folder / 'single.csv'
        second.write_text('timestamp,can_id,data\n1,123,03 04\n1.5,18FF1234,FE\n')
        result = import_recording(self.project, first, second, True, .25)
        side = self.project / (result['name'] + '.jsonl')
        self.assertEqual([(t, k) for t, k, _ in frames(side)],
                         [(0, 'A:123'), (.25, 'B:123'), (.75, 'B:18FF1234'), (1, 'A:123')])
        engine = Engine()
        self.addCleanup(engine.close)
        engine.configure([('Replay', str(side.with_suffix('.log')), '4')])
        engine.workers[0].join(2)
        self.assertEqual(engine.latest['A:123'], b'\x02\x03')
        self.assertEqual(engine.latest['B:123'], b'\x03\x04')
        with self.assertRaises(ValueError):
            import_recording(self.project, first, second)
        self.assertEqual(len(list(self.project.glob('*.log'))), 1)

    def test_pair_without_overlap(self):
        first = self.folder / 'early.log'
        first.write_text('(5) can0 123#01\n(6) can0 123#02\n')
        second = self.folder / 'late.log'
        second.write_text('(900) can1 321#03\n(901) can1 321#04\n')
        with self.assertRaisesRegex(ValueError, 'do not overlap'):
            import_recording(self.project, first, second)
        self.assertFalse(list(self.project.glob('*.log')))
        self.assertEqual(import_recording(self.project, first, second, True)['name'], 'early + late')

    def test_blf_and_sidecar(self):
        path = self.folder / 'test.blf'
        with BLFWriter(path) as writer:
            writer.on_message_received(Message(timestamp=1700000000, channel=1, arbitration_id=0x123,
                                               is_extended_id=False, data=b'\x01'))
            writer.on_message_received(Message(timestamp=1700000001, channel=2, arbitration_id=0x123,
                                               is_extended_id=True, data=b'\x02'))
        import_recording(self.project, path)
        self.assertEqual([k for _, k, _ in frames(self.project/'test.jsonl')], ['A:123', 'B:00000123'])
        log = self.folder / 'drive.log'
        log.write_text('(4) A 234#00\n')
        log.with_suffix('.jsonl').write_text('{"kind":"input","t":4}\n')
        import_recording(self.project, log)
        self.assertEqual((self.project/'drive.jsonl').read_text(), log.with_suffix('.jsonl').read_text())

    def test_vehicle_channels(self):
        lab = SimpleNamespace(root=self.project, busy=False, stream=None, profiles={'Truck': {}, 'Car': {}})
        projects = Projects(self.project, lab, Mock())
        editor = projects.editor = Editor(projects)
        for vehicle, channel, name in [('Truck', 'A', 'High'), ('Truck', 'B', 'Low'), ('Car', 'A', 'Car')]:
            projects.select_vehicle(vehicle)
            editor.run('open', channel)
            editor.apply(f'BO_ 291 {name}: 8 Vector__XXX\n')
            with self.assertRaises(ValueError):
                editor.run('open', 'A' if channel == 'B' else 'B')
            editor.save()
        projects.select_vehicle('Truck')
        editor.run('open', 'A')
        self.assertEqual(editor.db.messages[0].name, 'High')
        editor.run('open', 'B')
        self.assertEqual(editor.db.messages[0].name, 'Low')
        editor.run('duplicate', dict(kind='message', mi=0))
        self.assertEqual(editor.db.messages[1].frame_id, 292)
        editor.history(False)
        self.assertEqual(len(editor.db.messages), 1)

    def test_mux(self):
        db = load('BO_ 291 Status: 8 Vector__XXX\n')
        field = {'Start bit':'0','Length (bit)':'8','Byte order':'Intel','Value type':'Unsigned',
                 'Factor':'1','Offset':'0','Minimum':'0','Maximum':'255','Unit':'',
                 'Receivers':'','Value descriptions':'','Comment':''}
        text = properties(db, 'signal', 0, -1, dict(field, Name='Page', Multiplexing='Selector'))
        for i in range(2):
            text = properties(load(text), 'signal', 0, -1, dict(field, Name='Field'+str(i),
                              Multiplexing='Page', **{'Start bit':'8', 'Mux values':str(i)}))
        self.assertEqual(load(text).messages[0].decode(bytes.fromhex('0105000000000000')),
                         {'Page':1, 'Field1':5})
