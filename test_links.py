# CANlab 0.5.0 | Loopback adapters, channel isolation, replay and interruption tests
import socket, tempfile, threading, time, unittest
from pathlib import Path
from engine import Engine
from links import slcan, gmlan, monitor, replay
from capture import frames

class LinkTests(unittest.TestCase):
    def test_protocol(self):
        self.assertEqual(slcan('t12320AFF1234')[1],b'\x0a\xff')
        self.assertEqual(slcan('T000001231FA')[0],'00000123')
        self.assertEqual(slcan('R001122338')[2],'#R8')
        for broken in ('tFFF0','t1111','TFFFFFFFF0','OK','t1231GG','t1239'):
            self.assertIsNone(slcan(broken))
        self.assertEqual(gmlan('10 01 00 01 12 FF')[1],b'\x12\xff')
        self.assertIsNone(gmlan('SEARCHING...'))

    def test_elm(self):
        commands=[]
        incoming=iter([b'OK\r>']*5+[b'10 01 00',b' 01 12 FF\r',b'STOPPED\r>'])
        out=[]
        with self.assertRaises(ConnectionError):
            monitor(lambda:next(incoming),commands.append,threading.Event(),lambda *args:out.append(args),True)
        self.assertEqual(commands[-2:], [b'ATMA\r',b' '])
        self.assertEqual(out[0][0],'10010001')

    def test_dual(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'pair.log'
            engine=Engine()
            sockets=[]
            try:
                for _ in range(2):
                    s=socket.socket()
                    sockets.append(s)
                    s.bind(('127.0.0.1',0))
                    s.listen()
                    s.settimeout(2)
                engine.configure([('WiCAN Pro','127.0.0.1',str(s.getsockname()[1])) for s in sockets])
                engine.file=path.open('w')
                for server,val in zip(sockets[:],(b'11',b'22')):
                    peer,_=server.accept()
                    sockets.append(peer)
                    peer.settimeout(2)
                    self.assertEqual(peer.recv(2),b'O\r')
                    peer.sendall(b't12')
                    peer.sendall(b'31'+val+b'\r')
                deadline=time.monotonic()+2
                while engine.total<2 and time.monotonic()<deadline:
                    time.sleep(.01)
                expected={'A:123':b'\x11','B:123':b'\x22'}
                self.assertEqual(engine.latest,expected)
                engine.close()
                self.assertEqual({k:v for _,k,v in frames(path)},expected)
                engine.configure([('Replay',str(path),'4')])
                engine.workers[0].join(2)
                self.assertEqual(engine.latest,expected)
            finally:
                engine.close()
                for s in sockets:
                    s.close()

    def test_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'session.log'
            p.write_text('junk\n(1) B 123#00\n(1) A 123##1AA\n')
            rows=[]
            replay(p,1,threading.Event(),threading.Event(),lambda *r:rows.append(r))
            self.assertEqual([r[0] for r in rows],['B','A'])
            self.assertEqual(rows[-1][-1],'##1AA')

if __name__=='__main__':
    unittest.main()
