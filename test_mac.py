# CANlab 0.5.1 | Verify listen-only operation and extended frame mapping
import unittest,threading,sys
from types import SimpleNamespace
from unittest.mock import MagicMock,patch
from mac_adapter import receive

class MacTest(unittest.TestCase):
    def test_receive(self):
        driver=MagicMock()
        stop=threading.Event()
        output=[]
        msg=SimpleNamespace(is_error_frame=False,is_extended_id=True,arbitration_id=291,
                            data=b'\x01\xa2',is_remote_frame=False)
        driver.return_value.__enter__.return_value.recv.return_value=msg
        with patch.dict(sys.modules,kvaser_mac=SimpleNamespace(KvaserMacBus=driver)):
            receive(('Kvaser Mac','0','500000'),stop,
                    lambda *args:(output.append(args),stop.set()),lambda:None)
        driver.assert_called_once_with(channel=0,bitrate=500000,listen_only=True)
        self.assertEqual(output,[('00000123',msg.data,'#01A2')])
        driver.return_value.__exit__.assert_called_once()
