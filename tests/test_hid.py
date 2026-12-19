import unittest
from unittest.mock import patch

from miniplayer.core.standard_battery import StandardHidReader


class HidChargeTests(unittest.TestCase):
    @patch('miniplayer.core.standard_battery.hid.device')
    def test_relative_input_is_not_a_battery_level(self, device):
        dev = device.return_value
        # Generic Device Controls / Battery Strength, Data, Variable, Relative
        dev.get_report_descriptor.return_value = bytes.fromhex(
            '05 06 09 20 15 00 25 64 75 08 95 01 85 01 81 06')
        dev.get_input_report.return_value = [1, 5]
        reader = StandardHidReader()
        self.assertIsNone(reader.read(b'input'))
        self.assertIsNone(reader.read(b'input'))
        dev.get_input_report.assert_not_called()
        dev.close.assert_called_once()

    @patch('miniplayer.core.standard_battery.hid.device')
    def test_relative_feature_still_occupies_space_before_absolute_charge(self, device):
        dev = device.return_value
        # Battery System / RelativeStateOfCharge expressed as an absolute
        # percentage in the second byte. The first byte is a delta.
        dev.get_report_descriptor.return_value = bytes.fromhex(
            '05 85 09 64 15 00 25 64 75 08 95 01 85 06 B1 06 09 64 B1 02')
        dev.get_feature_report.return_value = [6, 5, 73]
        self.assertEqual(StandardHidReader().read(b'feature'), 73)
        dev.get_feature_report.assert_called_once_with(6, 3)
        dev.close.assert_called_once()
