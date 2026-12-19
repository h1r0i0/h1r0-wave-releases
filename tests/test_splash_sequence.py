"""Deterministic splash sequence tests. No actual window or media playback."""
from pathlib import Path
from queue import Queue
from threading import Event
from unittest import TestCase
from unittest.mock import Mock, patch

from miniplayer.ui import h1r0_splash as splash


class SplashSequenceTests(TestCase):
    def setUp(self):
        w = self.w = Mock()
        w._failed, w._stop = Event(), Event()
        w._finished = False
        w._started_at = w._pending = None
        w._opened_at = 0.
        w._frames = Queue()
        w.finish = splash.H1R0SplashScreen.finish.__get__(w)

    def advance(self, t):
        with patch.object(splash, 'perf_counter', return_value=t):
            splash.H1R0SplashScreen._advance(self.w)

    def test_decode_all_original_frames(self):
        w = self.w
        w._branding = Path(__file__).resolve().parents[1] / 'assets' / 'branding'
        indices = []

        def consume(frame, timeout):
            number, image = frame
            indices.append(number)
            self.assertTrue(image.hasAlphaChannel())
            self.assertEqual((image.width(), image.height()), (885, 255))

        # Inspect each image immediately instead of retaining ~195 MB of RGBA.
        w._frames.put = consume
        splash.H1R0SplashScreen._decode(w, w._frames)
        self.assertFalse(w._failed.is_set())
        self.assertEqual(indices, list(range(216)))

    def test_delayed_tick_skips_old_frames_and_preserves_next(self):
        w = self.w
        for i in range(216):
            w._frames.put((i, i))
        with patch.object(splash, 'QTimer') as timer:
            self.advance(0.)
            self.advance(.501)
            self.assertEqual(w._image, 30)
            self.assertEqual(w._pending, (31, 31))
            self.advance(.502)
            self.assertEqual(w._image, 30)
            self.advance(3.59)
            self.assertEqual(w._image, 215)
            timer.singleShot.assert_called_once()
        self.advance(3.601)
        w.finish()
        self.check_finished()

    def test_empty_queue_has_bounded_wait(self):
        self.advance(4.99)
        self.w.show.assert_not_called()
        self.w.finished.emit.assert_not_called()
        self.advance(5.)
        self.check_finished()

    def test_failed_decode_exits_without_waiting(self):
        self.w._failed.set()
        self.advance(.01)
        self.check_finished()

    def check_finished(self):
        self.w._timer.stop.assert_called_once()
        self.assertTrue(self.w._stop.is_set())
        self.assertIsNone(self.w._frames)
        self.w.finished.emit.assert_called_once()
        self.w.deleteLater.assert_called_once()
