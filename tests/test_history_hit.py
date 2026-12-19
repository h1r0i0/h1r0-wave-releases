import unittest
from unittest.mock import Mock, patch

from miniplayer.ui.history_panel import HistoryPanel, W


class HistoryHitTests(unittest.TestCase):
    def setUp(self):
        self.panel = HistoryPanel(Mock(history_scroll=0))
        history = patch('miniplayer.ui.history_panel.load_history', return_value=[{}] * 12)
        self.rows = history.start()
        self.addCleanup(history.stop)

    def test_footer_cannot_select_unpainted_track(self):
        for y in range(322, 340):
            self.assertIsNone(self.panel.hit(100, y))

    def test_margins_and_row_gaps_are_inactive(self):
        for x in (0, 13.99, W - 14, W):
            self.assertIsNone(self.panel.hit(x, 90))
        for i in range(6):
            for y in (113, 116.99):
                self.assertIsNone(self.panel.hit(100, y + 41 * i))
        self.rows.assert_not_called()

    def test_scrolled_buttons_and_partial_page(self):
        self.panel.win.history_scroll = 3
        for i in range(6):
            self.assertEqual(self.panel.hit(14, 76 + 41 * i), f'history:{3 + i}')
            self.assertEqual(self.panel.hit(W - 14.01, 112.99 + 41 * i), f'history:{3 + i}')
        self.rows.return_value = [{}] * 4
        self.assertIsNone(self.panel.hit(100, 117))
        self.rows.return_value = []
        self.assertIsNone(self.panel.hit(100, 76))
