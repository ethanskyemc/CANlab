# CANlab 0.6.1 | Desktop editor round-trip and byte order tests
import unittest
from dbc_window import bits,load,properties,Signal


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
