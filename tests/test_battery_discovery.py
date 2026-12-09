import ctypes
from threading import Event
import unittest
from unittest.mock import patch

from miniplayer.core.battery_profiles import BatteryReading, BatteryResolver, PollSchedule
from miniplayer.core.standard_battery import battery_fields, decode_field
from miniplayer.core.windows_devices import combine_nodes
from miniplayer.core.xinput_battery import BatteryInfo, XInputBattery


class BatteryDiscoveryTests(unittest.TestCase):
    def test_windows_keeps_unclassified_device_with_a_real_reading(self):
        node = dict(uid='speaker', name='Bluetooth speaker', kind=None, transport='bluetooth',
                    connection='connected', battery=73, charging=None)
        result = combine_nodes([node])
        self.assertEqual((result[0]['kind'], result[0]['battery']), ('other', 73))
        self.assertEqual(combine_nodes([dict(node, battery=None)]), [])

    def test_standard_hid_battery_system_charge(self):
        descriptor = bytes.fromhex('05 85 09 64 15 00 25 64 75 08 95 01 85 06 B1 02')
        fields, lengths = battery_fields(descriptor)
        self.assertEqual(lengths[('feature', 6)], 2)
        self.assertEqual(decode_field(fields[0], b'\x06\x49'), 73)
        self.assertIsNone(decode_field(fields[0], b'\x06\xff'))

    def test_cooldown_does_not_replace_an_unknown_level_with_a_cached_value(self):
        class Profiles:
            def method(self, identity):
                return None

            def remember(self, identity, method):
                pass

        resolver = BatteryResolver(Profiles())
        calls = []

        def no_reading():
            calls.append(1)

        attempts = [('hid', no_reading)]
        with patch('miniplayer.core.battery_profiles.time.monotonic', return_value=10):
            self.assertEqual(resolver.resolve('device', attempts), (None, ''))
            self.assertEqual(resolver.resolve('device', attempts), (None, ''))
            self.assertEqual(len(calls), 1)
            resolver.reset_discovery()
            self.assertEqual(resolver.resolve('device', [('hid', lambda: BatteryReading(76))]),
                             (BatteryReading(76), 'hid'))

    def test_schedule_reacts_to_inventory_changes_and_avoids_repeat_polling(self):
        schedule = PollSchedule()
        self.assertTrue(schedule.due(0, 'first'))
        self.assertFalse(schedule.due(10, 'first'))
        self.assertTrue(schedule.due(20, 'replacement'))
        self.assertFalse(schedule.due(40, 'replacement'))
        self.assertTrue(schedule.due(50, 'replacement'))

    def test_xinput_returns_bands_only_for_wireless_batteries(self):
        reader = XInputBattery()

        def query(slot, device_type, buffer):
            if slot == 3:
                return 1167
            info = ctypes.cast(buffer, ctypes.POINTER(BatteryInfo)).contents
            info.type, info.level = ((2, 0), (1, 3), (3, 7))[slot]
            return 0

        reader.query = query
        self.assertEqual(list(reader.levels(Event())), [(0, 0)])
