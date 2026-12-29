# CANlab 0.6.2 | Decoder, profile persistence and recording privacy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lab import Lab
from vin import lookup

SAMPLE = '1HGCM82633A004352'


class VehicleTests(unittest.TestCase):
    @patch('urllib.request.urlopen')
    def test_local(self, request):
        for invalid in (SAMPLE[:-1], 'I'+SAMPLE[1:], SAMPLE+'1'):
            with self.assertRaises(ValueError):
                lookup(invalid, True)
        result = lookup(SAMPLE.lower(), False)
        self.assertEqual(result['specs'], {'make':'Honda', 'year':'2003'})
        request.assert_not_called()

    @patch('urllib.request.urlopen')
    def test_network(self, request):
        request.return_value.__enter__.return_value.read.return_value = json.dumps({
            'Results':[{'Make':'HONDA','Model':'Accord','ErrorCode':'1','ErrorText':'Check digit'}]
        }).encode()
        result = lookup(SAMPLE, True)
        self.assertIn('Check digit', result['status'])
        self.assertEqual(result['specs']['model'], 'Accord')
        request.side_effect = TimeoutError()
        self.assertIn('Offline estimate', lookup(SAMPLE, True)['status'])

    def test_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = Lab(Path(directory), None, None)
            attrs = {'Vehicle':{'value':'Coupe'}, 'VIN':dict(lookup(SAMPLE, False), value=SAMPLE)}
            payload = json.dumps(attrs)
            self.assertEqual(lab.profile(payload), 'Profile saved')
            lab = Lab(Path(directory), None, None)
            self.assertEqual(lab.profiles['Coupe'], attrs)
            lab.snapshot(payload)
            self.assertEqual(lab.fields, {'Vehicle':attrs['Vehicle']})
            self.assertNotEqual(lab.profile(payload.replace(SAMPLE, 'A'*17)), 'Profile saved')
