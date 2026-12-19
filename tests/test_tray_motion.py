"""Exercise the tray controller with simulated Qt calls, without opening a window."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

from miniplayer.ui import anim


class TrayMotionTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / 'miniplayer/ui/tray_popup.py'
        spec = importlib.util.spec_from_file_location('miniplayer.ui.tray_popup', path)
        tray = self.tray = importlib.util.module_from_spec(spec)
        mocks = {name: MagicMock() for name in (
            'PySide6.QtCore', 'PySide6.QtGui', 'PySide6.QtWidgets',
            'miniplayer.ui.cover', 'miniplayer.ui.render', 'miniplayer.ui.theme',
            'miniplayer.core.media', 'miniplayer.log')}
        mocks['PySide6.QtWidgets'].QWidget = object
        with patch.dict(sys.modules, mocks):
            spec.loader.exec_module(tray)
        tray.state = {'playing': False}
        tray.time = MagicMock()
        tray.time.perf_counter.return_value = 0.
        self.enterContext(patch.object(anim, '_dt', .016))
        bounds = tray.QGuiApplication.screenAt.return_value.availableGeometry.return_value
        bounds.left.return_value = bounds.top.return_value = 0
        bounds.right.return_value = bounds.bottom.return_value = 1000
        self.pos = MagicMock()
        self.pos.x.return_value = self.pos.y.return_value = 500
        p = self.popup = MagicMock()
        p.win.sc = 1
        p.width.return_value, p.height.return_value = tray.PW, tray.PH
        p.pop = dict.fromkeys(tray.NAMES, 0.)
        tray.TrayPopup.show_at(p, self.pos)

    def test_reopen_clears_interaction_and_cover(self):
        p = self.popup
        p.hover = 'play'
        p.hv['play'] = p.pop['play'] = 1.
        p.tile = p._img = object()
        self.tray.TrayPopup.close_popup(p)
        p.win.cur_img = None
        self.tray.TrayPopup.show_at(p, self.pos)
        self.assertIsNone(p.hover)
        self.assertFalse(any(p.hv.values()))
        self.assertFalse(any(p.pop.values()))
        self.assertIsNone(p.tile)

    def test_entrance_finishes_once_and_outside_click_still_closes(self):
        p = self.popup
        p._mouse_down.return_value = False
        p.geometry.return_value.contains.return_value = False
        for t in (.09, .21, .3, .4):
            self.tray.time.perf_counter.return_value = t
            self.tray.TrayPopup._tick(p)
        self.tray.log_exc.assert_not_called()
        self.assertEqual(p.update.call_count, 4)
        self.assertEqual(p.move.call_count, 3)
        self.assertEqual(p.setWindowOpacity.call_count, 3)
        p.setWindowOpacity.assert_called_with(1.)
        p.close_popup.assert_not_called()
        p._mouse_down.return_value = True
        self.tray.time.perf_counter.return_value = .5
        self.tray.TrayPopup._tick(p)
        p.close_popup.assert_called_once()
