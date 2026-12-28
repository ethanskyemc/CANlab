# CANlab 0.5.3 | Cluster mapping and simulated USB integration
import unittest, threading, time
from unittest.mock import patch
from cluster import Cluster
from engine import Engine
import tempfile
from pathlib import Path

class TestCluster(unittest.TestCase):
    def test_channel(self):
        c=Cluster('test','B',threading.Event(),threading.Event())
        c.observe('A','140',bytes.fromhex('00000C'))
        c.observe('B','0C9',bytes.fromhex('001F400000000000'))
        c.observe('B','3E9',bytes.fromhex('1900000000000000'))
        c.observe('B','1F5',bytes.fromhex('3000000000000000'))
        self.assertEqual(c.packet(),b'D 2000 100 3 0\n')
        c.observe('B','140',bytes.fromhex('000004'))
        self.assertEqual(c.packet(),b'D 2000 100 3 1\n')

    def test_device(self):
        with tempfile.TemporaryDirectory() as tmp,patch('cluster.serial.Serial') as port:
            log=Path(tmp)/'test.log'
            log.write_text('(0) A 0C9#001F400000000000\n(0.2) A 140#000000\n')
            serial=port.return_value.__enter__.return_value
            serial.readline.side_effect=lambda:b'CAYENNE-TWAI/1\n' if serial.write.call_count==1 else b'OK\n'
            bus=Engine()
            bus.configure([('Replay',str(log),'1')],('usb','A'))
            bus.workers[0].join(3)
            self.assertEqual(bus.states['A'],'Finished')
            serial.write.assert_any_call(b'D 2000 0 0 0\n')
            serial.write.assert_called_with(b'STOP\n')
            bus.close()

    def test_init_failure_is_reported(self):
        with patch('cluster.serial.Serial') as port:
            link=port.return_value.__enter__.return_value
            link.readline.return_value=b'ERR TWAI init ESP_ERR_INVALID_ARG\r\n'
            device=Cluster('usb','A',threading.Event(),threading.Event())
            with self.assertRaisesRegex(OSError,'ERR TWAI init ESP_ERR_INVALID_ARG'):
                device.play(lambda:self.fail('unexpected playback'))
            link.write.assert_called_once_with(b'CANLAB?\n')

    def test_silent_port(self):
        with patch('cluster.serial.Serial') as port:
            link=port.return_value.__enter__.return_value
            link.readline.return_value=b''
            device=Cluster('usb','A',threading.Event(),threading.Event())
            with self.assertRaisesRegex(OSError,'No USB reply'):
                device.play(lambda:self.fail('unexpected playback'))
