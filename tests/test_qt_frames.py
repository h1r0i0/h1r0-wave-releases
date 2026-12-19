"""Raster smoke with synthetic metadata, no Player or system services."""
import importlib.util
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from miniplayer.config import BTN_X, BTN_Y, DEFAULTS
from miniplayer.ui.anim import InteractionMotion
from miniplayer.ui.layouts import card_rect, get_layout


@unittest.skipIf(sys.platform != "win32" and importlib.util.find_spec("PySide6") is None,
                 "Qt raster smoke requires PySide6 (mandatory on Windows)")
class QtFrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(["wave-test", "-platform", "offscreen"])

    def render(self, shape, theme, expansion, motion):
        from PySide6.QtGui import QImage, QPainter
        from miniplayer.ui.customization import PatternLayer
        from miniplayer.ui.fonts import Fonts
        from miniplayer.ui.render import Renderer
        from miniplayer.ui.theme import Theme

        cfg = dict(DEFAULTS, shape=shape, theme=theme, button_effect="press")
        motion.configure(cfg)
        rect = card_rect(shape, expansion)
        card = SimpleNamespace(
            cfg=cfg, fonts=Fonts(), theme=Theme(cfg), visible_card_rect=rect,
            sc=1, h=rect[3], e=expansion, es=0, ctl=1, ca=0, pk=0,
            settings_open=False, history_open=False, showing_history=False, click_hint_visible=False,
            bg_image=None, pattern_layer=PatternLayer(), cv_to=None, cv_k=1,
            txt={key: dict(show=value, t=1) for key, value in
                 (("artist", "Artist"), ("title", "Тест"))},
            gear_h=0, close_h=0, history_h=0, prog_h=0, vol_h=0,
            frac=.25, vol=.5, vol_ok=True, muted=False, volume_scope="",
            buttons=[dict(name=k, cx=x, h=0, big=k == "play") for k, x in BTN_X.items()],
            motion=motion, spectrum=SimpleNamespace(levels=[.25] * 18),
            panel=SimpleNamespace(draw=lambda painter, opacity: None),
        )
        image = QImage(round(rect[2]), round(rect[3]), QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        try:
            with patch("miniplayer.ui.render.state", dict(sources=[], duration=120, playing=False)):
                Renderer(card).paint(painter)
        finally:
            painter.end()
        return image

    def test_expansion_frames(self):
        for shape in ("horizontal", "square", "vertical"):
            for stage in (0, .25, .5, .75, 1):
                with self.subTest(shape=shape, stage=stage):
                    frames = [self.render(shape, theme, stage, InteractionMotion())
                              for theme in ("dark", "light")]
                    for image in frames:
                        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
                        self.assertEqual(image.pixelColor(image.width() // 2,
                                                          image.height() // 2).alpha(), 255)
                    self.assertNotEqual(frames[0], frames[1])

    def test_play_pulse_changes_button_and_returns_to_idle(self):
        for shape in ("horizontal", "square", "vertical"):
            layout = get_layout(shape)
            x = layout.get("buttons", BTN_X)["play"]
            y = layout.get("buttons_y", BTN_Y)
            for theme in ("dark", "light"):
                with self.subTest(shape=shape, theme=theme):
                    motion = InteractionMotion()
                    idle = self.render(shape, theme, 1, motion)
                    motion.trigger("play")
                    pressed = self.render(shape, theme, 1, motion)
                    bounds = (x - 23, y - 23, 46, 46)
                    self.assertNotEqual(idle.copy(*bounds), pressed.copy(*bounds))
                    motion.step(.4, None, None, "smooth")
                    self.assertEqual(idle, self.render(shape, theme, 1, motion))
