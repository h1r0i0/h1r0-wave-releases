"""Exercise Player methods without starting devices, hotkeys or media services."""
import unittest
from unittest.mock import Mock, patch

import main  # Preserve the app's audio-before-Qt initialization order.
from miniplayer.ui import window
from miniplayer.ui.window import Player, FRAME_MS, anim


class WindowMotionTests(unittest.TestCase):
    def setUp(self):
        self.w = w = Mock()
        w.cfg = {}
        w.visible_card_rect = (0., 0., 380., 354.)
        w.isMinimized.return_value = False
        w.hidden_by_user = w.closing = w.shutdown_started = False
        w.motion = anim.InteractionMotion()
        w.motion.trigger('play', (10, 20))
        w.motion.step(.02, 'play', 'player', 'smooth')
        w.buttons = [{'h': .9, 'pop': .8}]
        w.sl_tmp = {'scale': 130}
        w.sl_drag = 'scale'
        w.seeking = w.dragging = w.vol_drag = True
        w.hover = 'play'
        w.timer.interval.return_value = 250
        for method in ('toggle_visible', '_set_timer_interval', '_cancel_interaction',
                       '_resume_window'):
            if hasattr(Player, method):
                setattr(w, method, getattr(Player, method).__get__(w))

    def test_hide_mid_drag_then_restore(self):
        w = self.w
        w.toggle_visible()
        self.assertTrue(w.hidden_by_user)
        self.assertFalse(w.dragging or w.seeking or w.vol_drag or w.sl_drag)
        self.assertEqual(w.sl_tmp, {})
        self.assertIsNone(w.hover)
        self.assertEqual(w.motion.pulse('play'), 0)
        self.assertEqual(w.motion.level('play'), 0)
        w.toggle_visible()
        self.assertFalse(w.hidden_by_user)
        w.timer.setInterval.assert_called_with(FRAME_MS)
        w.show.assert_called_once()

    def test_settings_from_tray_resumes_frame_clock(self):
        w = self.w
        w.hidden_by_user = True
        Player.open_settings(w)
        w.timer.setInterval.assert_called_with(FRAME_MS)
        self.assertTrue(w.settings_open)
        self.assertFalse(w.history_open or w.hidden_by_user)

    def test_minimized_toggle_restores_in_one_action(self):
        w = self.w
        w.isMinimized.return_value = True
        w.toggle_visible()
        w.showNormal.assert_called_once()
        w.hide.assert_not_called()

    def test_hide_cannot_suspend_close_fade(self):
        self.w.closing = True
        self.w.toggle_visible()
        self.w.hide.assert_not_called()

    def test_cover_arriving_after_empty_obs_update(self):
        w = self.w
        w.cfg = {'obs_enabled': True, 'obs_cover': True}
        w._obs_last = 0
        w.cover_ver = 1
        w.cur_img = None
        w._obs_cover_key = None
        with patch.object(window, 'overlay_payload', return_value={}):
            Player.publish_obs(w, 1.)
            self.assertEqual(w.obs.publish.call_args.args[1], b'')
            image = window.QImage(2, 2, window.QImage.Format.Format_RGB32)
            image.fill(0)
            with patch.object(window, 'make_tile'), patch.object(window, 'dominant', return_value=(0, 0)):
                Player._apply_cover(w, image, 1.1)
            Player.publish_obs(w, 2.)
            self.assertTrue(w.obs.publish.call_args.args[1].startswith(b"\x89PNG\r\n\x1a\n"))
            Player.publish_obs(w, 3.)
            self.assertIsNone(w.obs.publish.call_args.args[1])

    def test_outgoing_history_cannot_activate_settings(self):
        w = self.w
        w.e = w.ctl = 1.
        w.es = .95
        w.settings_open = w.history_open = False
        w._panel_height = window.HISTORY_H
        self.assertIsNone(Player.hit(w, 100, 95))
        w.panel.hit.assert_not_called()
        w.settings_open = True
        Player.hit(w, 100, 95)
        w.panel.hit.assert_called_once()

    def test_exiting_history_keeps_its_own_content(self):
        w = self.w
        w.settings_open = w.history_open = False
        w.es = .9
        w._panel_height = window.HISTORY_H
        self.assertTrue(Player.showing_history.fget(w))
        w.es = 0.
        self.assertFalse(Player.showing_history.fget(w))
        w.es = .9
        w.settings_open = True
        self.assertFalse(Player.showing_history.fget(w))
