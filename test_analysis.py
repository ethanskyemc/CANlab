# CANlab 0.6.0 | Regression tests for projects, signed discovery and GNSS
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import cantools
from analysis_tools import read_track, speed_matches, add_signal, candidate_fields
from capture import columns, compare
from projects import Projects

class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.lab=SimpleNamespace(stream=None,busy=False,root=self.root,logs=lambda:[])
        self.p=Projects(self.root,self.lab,Mock())

    def test_track(self):
        track=self.root/'drive.csv'
        track.write_text('timestamp,lat,lon,speed_kmh\n'+''.join(f'{i},34,-118,{i*2}\n' for i in range(30)))
        log=self.root/'drive.log'
        log.write_text(''.join(f'({i+2}) A 200#{i:02x}\n' for i in range(30)))
        points,_=read_track(track)
        self.assertIn('A:200   B0    +100.0%',speed_matches(log,points,2)[0])
        with self.assertRaises(ValueError):
            speed_matches(log,points,300)

    def test_gpx(self):
        path=self.root/'test.gpx'
        path.write_text('<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'+''.join(
            f'<trkpt lat="34.000{i}" lon="-118"><time>2026-01-01T00:00:0{i}Z</time></trkpt>' for i in range(3))+'</trkseg></trk></gpx>')
        pts,km=read_track(path)
        self.assertAlmostEqual(km,.02224,places=4)
        self.assertAlmostEqual(pts[-1][3],40,places=1)

    def test_signed(self):
        cols=dict(columns([bytes.fromhex('ffff'),bytes.fromhex('0001')]))
        self.assertEqual(cols['B0 signedBE16'],[-1,1])
        self.assertEqual(candidate_fields('A:123   B3.0   +98%')['length'],1)

    def test_dbc(self):
        d=candidate_fields('B:00000123   B1 signedBE16   +90%')
        d.update(name='Sample',scale='0.5',offset='1',dlc='8',unit='km/h')
        out=add_signal('',d)
        msg=cantools.database.load_string(out,'dbc').messages[0]
        self.assertTrue(msg.is_extended_frame)
        self.assertEqual(msg.decode(bytes.fromhex('00fffe0000000000'))['Sample'],0)
        with self.assertRaises(Exception):
            add_signal(out,dict(d,name='Overlap'))
        self.p.save_db(out)
        self.p.save_db(out.replace('Sample','Edited'))
        self.assertEqual(len(list((self.root/'revisions').glob('*'))),1)
        (self.root/'active.dbc').write_text('external')
        with self.assertRaises(ValueError):
            self.p.save_db(out)

    def test_project(self):
        self.p.activate('Silverado')
        self.assertEqual(self.lab.root,self.root/'Projects'/'Silverado')
        with self.assertRaises(ValueError):
            self.p.activate('../other')
        self.lab.stream=True
        with self.assertRaises(ValueError):
            self.p.activate('Default')

    def test_last(self):
        import json
        paths=[]
        for i in range(4):
            path=self.root/f'{i}.jsonl'
            path.write_text('\n'.join(json.dumps(dict(kind='snapshot',t=t,fields={'Fuel %':{'value':v}})) for t,v in [(0,0),(100,i)]))
            path.with_suffix('.log').write_text(''.join(f'({t}) A 201#{i:02x}\n' for t in range(90)))
            paths.append(path)
        self.assertFalse(compare(paths,'Fuel %','',''))
        self.assertTrue(compare(paths,'Fuel %','','','Last'))
