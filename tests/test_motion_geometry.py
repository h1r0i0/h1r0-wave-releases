"""Logical card geometry only. No Qt or display timing assumptions."""
from itertools import product
import unittest

from miniplayer.config import HISTORY_H, SETTINGS_H, W
from miniplayer.ui.placement import nearest_corner, place_card


# Reference bounds in logical pixels, independent of the interpolation code.
BOUNDS = {
    'horizontal': ((380, 92), (380, 237)),
    'square': ((126, 126), (300, 300)),
    'vertical': ((92, 380), (230, 390)),
}
SCREEN = (-1920, -150, 1920, 1080)


class MotionGeometryTests(unittest.TestCase):
    def test_reversals_and_panel_transitions_keep_the_same_corner(self):
        # One full traversal, 20 mid-transition reversals, then return to rest.
        progress = [0, .25, .5, .75, 1] + [.25, .75] * 10 + [.5, .25, 0]
        for shape, corner, percent in product(BOUNDS, product((0, 1), repeat=2),
                                              range(25, 151, 5)):
            scale = percent / 100
            collapsed, expanded = BOUNDS[shape]
            edge = tuple(SCREEN[i] + corner[i] * SCREEN[i+2] for i in range(2))
            origin = tuple(edge[i] - corner[i] * round(collapsed[i] * scale)
                           for i in range(2))
            for panel in (None, HISTORY_H, SETTINGS_H):
                with self.subTest(shape=shape, corner=corner, scale=scale, panel=panel):
                    start = expanded if panel else collapsed
                    end = (W, panel) if panel else expanded
                    rest = origin
                    for t in progress:
                        rest, rect = place_card(shape, rest, scale, SCREEN,
                                                1 if panel else t, t if panel else 0,
                                                panel, corner)
                        expected = tuple(round((a + (b - a) * t) * scale)
                                         for a, b in zip(start, end))
                        self.assertEqual(rest, origin)
                        self.assertEqual(rect[2:], expected)
                        for i in range(2):
                            self.assertEqual(rect[i] + corner[i] * rect[i+2], edge[i])

    def test_recover_after_monitor_is_removed(self):
        for shape, percent in product(BOUNDS, range(25, 151, 5)):
            with self.subTest(shape=shape, scale=percent):
                rest = (-1900, -150)
                for t in (0, .25, .5, 1, .5, 0):
                    rest, rect = place_card(shape, rest, percent / 100,
                                            (0, 0, 1280, 720), t, 1, SETTINGS_H)
                    self.assertEqual(rest, (0, 0))
                    for i, limit in enumerate((1280, 720)):
                        self.assertGreaterEqual(rect[i], 0)
                        self.assertLessEqual(rect[i] + rect[i+2], limit)

    def test_drag_dead_band_keeps_previous_direction_per_axis(self):
        for corner in product((0, 1), repeat=2):
            for dx, dy in product((-24, -23, 0, 23, 24), repeat=2):
                pos = (-1010 + dx, 340 + dy)
                expected = tuple(corner[i] if abs(d) < 24 else int(d > 0)
                                 for i, d in enumerate((dx, dy)))
                self.assertEqual(nearest_corner(pos, (100, 100), SCREEN, corner), expected)
