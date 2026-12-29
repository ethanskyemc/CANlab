# CANlab 0.5.0 | Offline discovery and recording regression tests
from capture import *
import tempfile, unittest, sys, types
from pathlib import Path
from engine import Engine

class TestCapture(unittest.TestCase):
    def test_sequence(self):
        steps=sequence(PRESETS['Signature'],2,3,5)
        self.assertEqual(sum(s[0]=='PRESS' for s in steps),12)
        self.assertEqual(sum(s[0]=='HOLD' for s in steps),2)
        self.assertEqual(steps[0],steps[-1])
        for pattern in PRESETS.values():
            if pattern:
                sequence(pattern,1,1,1)
        with self.assertRaises(ValueError):
            sequence('oops',1,1,1)

    def test_sections(self):
        grouped=[name for _,names in SECTIONS for name in names]
        self.assertEqual(sorted(grouped),sorted(FIELDS))

    def test_analysis(self):
        with tempfile.TemporaryDirectory() as folder:
            paths=[]
            for j in range(4):
                p=Path(folder)/f'{j}.jsonl'
                paths.append(p)
                entries=[dict(kind='snapshot',t=0,fields={'Fuel %':dict(value=10*j)}),
                         dict(kind='begin',run='x',t=0)]
                with p.with_suffix('.log').open('w') as f:
                    for i in range(200):
                        state=int(20<=i<40 or 71<=i<110)
                        if i in (20,40,71,110):
                            entries.append(dict(t=i/20,kind='input',run='x',value=state))
                        f.write(f'({i/20}) can0 123##0{state*8:02X}{j:02X}\n')
                    f.write('(10) can0 333#R8\n')
                entries.append(dict(kind='end',run='x',t=10))
                p.write_text(''.join(json.dumps(e)+'\n' for e in entries))
            self.assertTrue(any('B0.3' in h and '+100.0%' in h for h in discover(p,'x','input')))
            self.assertTrue(any('B1 ' in h for h in compare(paths,'Fuel %','','')))
            self.assertFalse(compare(paths,'Fuel %','other',''))

    def test_record(self):
        try:
            import PyQt6.QtCore
        except ImportError:
            sys.modules['PyQt6.QtCore']=types.SimpleNamespace(QObject=object,pyqtSlot=lambda *a,**kw:lambda f:f)
        from lab import Lab
        with tempfile.TemporaryDirectory() as folder:
            b=Engine()
            b.name='Demo'
            lab=Lab(Path(folder),b,None)
            lab.snapshot('{"Vehicle":{"value":"Truck","source":"Manual"}}')
            self.assertTrue(lab.record().endswith('.log'))
            lab.begin('test','Manual','',1,1,1)
            lab.mark('input','{"value":1}')
            b.add('123',b'\x08','#08')
            lab.mark('input','{"value":0}')
            lab.snapshot('{}')
            lab.record()
            self.assertEqual(len(lab.logs()),1)
            report=lab.review(lab.logs()[0])
            self.assertEqual(len(report['runs']),1)
            self.assertEqual([row['kind'] for row in report['events']],['Details','Experiment','Input','Input','Details','Ended'])
            self.assertEqual(lab.preview('1 H',1,1,1)['count'],len(sequence('1 H',1,1,1)))
            self.assertIn('error',lab.preview('oops',1,1,1))
            self.assertEqual([e['kind'] for e in events(lab.paths()[0])],['snapshot','begin','input','input','snapshot','end'])
            self.assertEqual(next(frames(lab.paths()[0]))[2],b'\x08')

if __name__=='__main__':
    unittest.main()
