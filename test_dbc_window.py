# CANlab 0.6.5 | DBC editing, byte order and editor page controller tests
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from dbc_window import Editor,bits,load,properties,Signal
from projects import Projects


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.message={'Name':'Status','ID':'0x310','DLC':'8','Cycle time (ms)':'50',
                      'Type':'CAN Standard','Transmitters':'Engine','Comment':'Test'}
        self.signal={'Name':'Mode','Start bit':'7','Length (bit)':'16','Byte order':'Motorola',
                     'Value type':'Unsigned','Factor':'1','Offset':'0','Minimum':'0','Maximum':'65535',
                     'Unit':'','Receivers':'Dash','Value descriptions':'0 = Off\n1 = On','Comment':''}
        self.text=properties(load(''),'message',-1,-1,self.message)

    def test_bits(self):
        self.assertEqual(list(bits(Signal('S',7,10,byte_order='big_endian'))),[7,6,5,4,3,2,1,0,15,14])
        self.assertEqual(list(bits(Signal('S',5,5))),[5,6,7,8,9])

    def test_edit_and_rename(self):
        text=properties(load(self.text),'signal',0,-1,self.signal)
        text=properties(load(text),'signal',0,0,dict(self.signal,Name='State'))
        db=load(properties(load(text),'node',-1,1,{'Name':'Display','Comment':'test'}))
        msg=db.messages[0]
        self.assertEqual(msg.cycle_time,50)
        self.assertEqual(str(msg.decode(bytes.fromhex('0001000000000000'))['State']),'On')
        self.assertEqual(msg.signals[0].receivers,['Display'])

    def test_overlaps(self):
        text=properties(load(self.text),'signal',0,-1,self.signal)
        with self.assertRaisesRegex(Exception,'overlap'):
            properties(load(text),'signal',0,-1,dict(self.signal,Name='Conflict'))
        with self.assertRaises(ValueError):
            properties(load(text),'message',-1,-1,self.message)

    def test_extended_id(self):
        db=load(properties(load(self.text),'message',-1,-1,dict(self.message,Name='Ext',Type='CAN Extended')))
        self.assertEqual([m.is_extended_frame for m in db.messages],[False,True])

    def test_page_controller(self):
        with tempfile.TemporaryDirectory() as folder:
            lab=SimpleNamespace(root=Path(folder),stream=None,busy=False,fields={},output=[])
            projects=Projects(Path(folder),lab,SimpleNamespace(reload=lambda:None))
            editor=projects.editor=Editor(projects)
            def run(action,data=None):
                result=editor.execute(action,json.dumps(data))
                self.assertNotIn('error',result,result)
                return result
            run('open')
            run('commit',dict(kind='message',mi=-1,si=-1,values=self.message))
            run('commit',dict(kind='signal',mi=0,si=-1,values=self.signal))
            view=run('view',dict(kind='messages',mi=-1,si=-1,hex=True))
            self.assertTrue(view['dirty'])
            self.assertEqual(view['table']['rows'][0]['cells'][:2],['Status','0x310'])
            shown=run('form',dict(kind='message',mi=0,si=-1))
            self.assertEqual(len(shown['layout']),64)
            self.assertEqual([s['name'] for s in shown['signals']],['Mode'])
            self.assertIn('error',projects.execute('switch','"Other"'))
            run('save')
            self.assertFalse(editor.dirty)
            self.assertIn('Status',(Path(folder)/'active.dbc').read_text())
            run('remove',dict(kind='signal',mi=0,si=0))
            run('history',False)
            self.assertEqual(len(editor.db.messages[0].signals),1)
            run('history',True)
            run('discard')
            self.assertEqual(len(editor.db.messages[0].signals),1)
            self.assertEqual(run('candidate','310   B1    +90.0%    +0 ms    n=40')['mi'],0)
