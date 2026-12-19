import unittest
from miniplayer.ui import layouts


class ShapedControlsTests(unittest.TestCase):
    def test_controls_fit_intermediate_width(self):
        for shape in ('square', 'vertical'):
            for i in range(35, 101):
                width = layouts.card_rect(shape, i/100)[2]
                layout = layouts.control_layout(shape, width)
                with self.subTest(shape=shape, percent=i):
                    self.assertLessEqual(layout['progress'][1] + 6, width)
                    self.assertLessEqual(layout['volume'][1] + 40, width)
                    xs = list(layout['buttons'].values())
                    self.assertGreaterEqual(min(xs), 22)
                    self.assertLessEqual(max(xs) + 22, width)
                    self.assertGreaterEqual(min(xs[1]-xs[0], xs[2]-xs[1]), 40)
                    if i == 100:
                        self.assertEqual(layout, layouts.get_layout(shape))

    def test_vertical_bars_clear_volume_when_visible(self):
        for i in range(65, 101):
            bars = layouts.equalizer_rects('vertical', i/100, 0, True, levels=[1])
            self.assertGreater(min(y for x, y, w, h in bars), 283 + 13)
            self.assertLessEqual(max(y+h for x, y, w, h in bars), 380+10*i/100)

    def test_square_volume_fade_and_spectrum_bounds(self):
        for i in range(101):
            t = i / 100
            bars = layouts.equalizer_rects('square', t, 0, True, levels=[1])
            self.assertLessEqual(max(y+h for x, y, w, h in bars), 126+174*t)
            if layouts.volume_reveal('square', t) > 0:
                self.assertGreater(min(y for x, y, w, h in bars), 224)
