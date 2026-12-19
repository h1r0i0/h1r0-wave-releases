"""Главное окно: события мыши, логика сворачивания/разворачивания и цикл анимации."""
import ctypes
import os
import time
import secrets
from ctypes import wintypes

from PySide6.QtCore import QEvent, QByteArray, QBuffer, QIODevice, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication, QImage, QPainter, QRegion
from PySide6.QtWidgets import QApplication, QWidget

from ..config import (APP_NAME, APP_VERSION, BTN_R, BTN_X, BTN_Y, C, DEFAULTS, DEVICE_ROWS, ROW_STEP, FRAME_MS, H_WIN, HISTORY_H,
                      IDLE_MS, PROG_Y, PX0, PX1, SETTINGS_H, TOGGLES, TX0, TX1, VOL_Y, VX0, VX1, W)
from ..core import audio, media
from ..core.lifecycle import exit_guard
from ..core.state import pst, state
from ..log import log_exc, log_slow
from ..settings import add_history, load_history, load_settings, save_settings, set_autostart
from ..utils import clamp, ellipsize, hash_hue
from . import anim
from .cover import make_tile, ImageLoader
from .customization import PatternLayer
from .sounds import InterfaceSounds
from .device_panel import DevicePanel
from .fonts import Fonts
from .history_panel import HistoryPanel
from .hotkey import GlobalHotkey
from .shortcuts import ShortcutManager
from ..core.obs_overlay import OverlayServer, overlay_payload
from ..core.spectrum import SpectrumService
from .layouts import card_rect, control_layout, get_layout, volume_reveal
from .placement import nearest_corner, place_card
from .render import Renderer
from .settings_panel import SettingsPanel
from .theme import Theme, dominant
from .tray import Tray


class Player(QWidget):
    def __init__(self):
        super().__init__()
        self.cfg = load_settings()
        self.hotkey = GlobalHotkey(self.toggle_click_through)
        self.hotkey.register()
        if self.cfg.get('click_through') and not self.hotkey.available:
            self.cfg['click_through'] = False
            save_settings(self.cfg)
        self.click_hint_visible = False
        self.sc = clamp(self.cfg["scale"] / 100.0, 0.7, 1.5)

        self.setWindowFlags(self._flags())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)
        self.setWindowTitle(f'{APP_NAME} {APP_VERSION}')
        self._fit_scale_to_monitor()
        self.visible_card_rect = card_rect(self.cfg.get("shape", "horizontal"), 0.0)
        self.collapsed_pos = QPoint(0, 0)
        self.resize(round(self.visible_card_rect[2] * self.sc),
                    round(self.visible_card_rect[3] * self.sc))
        self._restore_position()
        self.setWindowOpacity(0.0)

        self.fonts = Fonts()
        self.theme = Theme(self.cfg)
        self.render = Renderer(self)
        self.panel = SettingsPanel(self)
        self.history_panel = HistoryPanel(self)
        bg_path = str(self.cfg.get("background_image") or "")
        self.images = ImageLoader()
        self.pattern_layer=PatternLayer()
        self.pattern_revision=0
        self.sounds=InterfaceSounds(self)
        self.sounds.configure()
        if self.cfg.get("pattern_file"):self.images.request("pattern",0,self.cfg["pattern_file"])
        self.bg_image = None
        self._background_revision = 0
        if bg_path:self.images.request('background',0,bg_path)

        now = time.perf_counter()
        self.txt = {n: {"show": "", "t0": now, "t": 1.0} for n in ("artist", "title")}
        self.h = float(self.visible_card_rect[3])
        self.e = self.ev = 0.0          # разворот: кнопки, прогресс, громкость
        self.es = self.esv = 0.0        # панель настроек
        self.ctl = self.ca = 0.0        # прозрачность элементов управления / нижней полосы источников
        self.want = False
        self.hidden_by_user = False     # окно скрыто через трей
        self.leave_t = now if self.cfg.get("always_expanded", False) else -100.0
        self.settings_open = False
        self.device_settings_open = False
        self.device_settings_t = self.device_settings_v = 0.0
        self.history_open = False
        self.history_scroll = 0
        self.history_selection = None
        self.history_key = None
        self.history_revision = 0
        self.history_status_revision = 0
        self.drag_button = None
        self.last = now
        self.alpha, self.alpha_set = 0.0, -1.0
        self.closing = False
        self.shutdown_started = False
        self.dirty = True
        self.key = None
        self.hover = None
        self.motion = anim.InteractionMotion()
        self.muted = False
        self.volume_scope = ''
        self.card_hovered = False
        self.drag_last_global = None
        self.dragging = False
        self.sl_drag = None
        self.sl_tmp = {}
        self.frac = self.seek_frac = self.prog_h = 0.0
        self.seeking = False
        self.vol = self.vol_target = 0.5
        self.vol_h = 0.0
        self.vol_drag = self.vol_ok = False
        self.close_h = self.gear_h = self.history_h = 0.0
        self.tg = {k: 1.0 if self.cfg[k] else 0.0 for k in TOGGLES}
        self.pk, self.was_playing = 0.0, None
        self.cover_ver = -1
        self.cur_img = None
        self.cv_from = self.cv_to = None
        self.cv_t0, self.cv_k = now, 1.0
        self.audio = audio.Service()
        self._audio_revision = 0
        self.a_ref = self.a_get = 0.0
        self.chip_rects = []
        self.buttons = [{"name": n, "cx": BTN_X[n], "h": 0.0, "pop": 0.0,
                         "big": n == "play", "hr": BTN_R[n]} for n in ("prev", "play", "next")]

        self.tray = Tray(self) if Tray.available() else None
        self.device_panel = DevicePanel(self)
        self.spectrum = SpectrumService()
        self._spectrum_revision = 0
        self.shortcuts = ShortcutManager(self, {
            'click': self.toggle_click_through, 'play': lambda: media.send('play'),
            'prev': lambda: media.send('prev'), 'next': lambda: media.send('next'),
            'visible': self.toggle_visible, 'audio': self.toggle_audio_panel})
        self.obs = OverlayServer()
        self._obs_last = 0.
        self._obs_cover_key = None
        self.apply_extensions()

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self._on_timer)
        self.timer.start(FRAME_MS)

    # ====================== окно и настройки ======================
    def _flags(self):
        f = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus
        if self.cfg["topmost"]:
            f |= Qt.WindowType.WindowStaysOnTopHint
        if self.cfg.get('click_through'):
            f |= Qt.WindowType.WindowTransparentForInput
        return f

    def toggle_click_through(self):
        if self.shutdown_started:
            return
        self.cfg['click_through'] = not self.cfg.get('click_through', False)
        self.change('click_through')

    def toggle_audio_panel(self):
        self.open_settings()
        self.panel.section='audio_devices'
        self.panel.audio.kind=None
        self.panel.scroll_offset=0
        self.panel.scroll(10000)
        self.panel.audio.refresh(True)

    def apply_extensions(self):
        if self.cfg.get('obs_enabled'):
            if not self.cfg.get('obs_token'):
                self.cfg['obs_token'] = secrets.token_hex(16)
                save_settings(self.cfg)
            if not self.obs.start(self.cfg['obs_token']):
                self.cfg['obs_enabled'] = False
                save_settings(self.cfg)
        else:
            self.obs.pause()
            self._obs_cover_key = None
        self._obs_last = 0

    def publish_obs(self, now):
        if not self.cfg.get('obs_enabled') or self.obs.server is None or now - self._obs_last < 1.0:
            return
        self._obs_last = now
        cover = None
        key = (self.cover_ver, bool(self.cfg.get('obs_cover')))
        if key != self._obs_cover_key:
            self._obs_cover_key = key
            cover = b''
            if self.cfg.get('obs_cover') and self.cur_img is not None and not self.cur_img.isNull():
                image = self.cur_img.scaled(160,160,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
                data = QByteArray()
                buffer = QBuffer(data)
                buffer.open(QIODevice.OpenModeFlag.WriteOnly)
                image.save(buffer,'PNG')
                buffer.close()
                cover = bytes(data)
        self.obs.publish(overlay_payload(state,self.cfg),cover)

    def apply_click_through(self):
        if self.cfg.get('click_through') and not self.hotkey.available:
            self.cfg['click_through'] = False
            self.setToolTip('Горячие клавиши заняты. Клик сквозь виджет недоступен.')
        else:
            self.setToolTip('')
        self._cancel_interaction()
        if self.cfg.get('click_through'):
            self.settings_open = self.history_open = False
            self.leave_t = -100.0
        self.apply_topmost()
        self.device_panel.sync()

    def _restore_position(self):
        self._form_anchor = None
        x, y = self.cfg["x"], self.cfg["y"]
        screen = self._selected_screen()
        if screen:
            g = screen.availableGeometry()
            if x is not None and y is not None:
                self.collapsed_pos = QPoint(int(x), int(y))
            else:
                self.collapsed_pos = QPoint(g.left() + 60, g.top() + 60)
        else:
            self.collapsed_pos = QPoint(60, 60)
        saved = self.cfg.get('position_anchor')
        if (isinstance(saved, (list, tuple)) and len(saved) == 4
                and all(isinstance(v, int) and abs(v) < 1_000_000 for v in saved[:2])
                and all(v in (0, 1) for v in saved[2:])):
            self._form_anchor = tuple(saved)
            self._apply_form_anchor()
        self._clamp_to_monitor()

    def _remember_form_anchor(self):
        if getattr(self, '_form_anchor', None) is None:
            shape, _, scale = self._placement_key
            layout = get_layout(shape)
            corner = self._corner_anchor
            self._form_anchor = (self.collapsed_pos.x() + corner[0]*round(layout['collapsed_width']*scale),
                                 self.collapsed_pos.y() + corner[1]*round(layout['collapsed_height']*scale),
                                 *corner)

    def _apply_form_anchor(self):
        x, y, ax, ay = self._form_anchor
        layout = get_layout(self.cfg.get('shape'))
        self.collapsed_pos = QPoint(x-ax*round(layout['collapsed_width']*self.sc),
                                    y-ay*round(layout['collapsed_height']*self.sc))
        self._corner_anchor = (ax, ay)

    def _store_position(self):
        self.cfg['x'], self.cfg['y'] = self.collapsed_pos.toTuple()
        self.cfg['position_anchor'] = list(self._form_anchor) if self._form_anchor else None

    def _selected_screen(self):
        screens = QGuiApplication.screens()
        if not screens:
            return None
        try:
            index = int(self.cfg.get("monitor", 0))
        except (TypeError, ValueError):
            index = 0
        return screens[max(0, min(len(screens) - 1, index))]

    def _fit_scale_to_monitor(self):
        requested = clamp(float(self.cfg.get("scale", 100)) / 100.0, 0.1, 1.5)
        screen = self._selected_screen()
        if screen is None:
            self.sc = requested
            return
        g = screen.availableGeometry()
        self.sc = max(0.1, min(requested, g.width() / W, g.height() / H_WIN))

    def _clamp_to_monitor(self):
        screen = self._selected_screen()
        if screen is None:
            return
        g = screen.availableGeometry()
        shape = self.cfg.get("shape", "horizontal")
        layout = get_layout(shape)
        screen_rect = (g.x(), g.y(), g.width(), g.height())
        rest_size = (round(layout['collapsed_width'] * self.sc),
                     round(layout['collapsed_height'] * self.sc))
        key = (shape, screen_rect, self.sc)
        previous = getattr(self, '_corner_anchor', None) if getattr(self, '_placement_key', None) == key else None
        fixed = getattr(self, '_form_anchor', None)
        self._corner_anchor = tuple(fixed[2:]) if fixed and not getattr(self, 'dragging', False) else nearest_corner(
            (self.collapsed_pos.x(), self.collapsed_pos.y()), rest_size, screen_rect, previous)
        self._placement_key = key
        # Keep the outgoing panel's height until it has finished closing.
        if getattr(self, 'history_open', False):
            self._panel_height = HISTORY_H
        elif getattr(self, 'settings_open', False):
            self._panel_height = SETTINGS_H
        panel_height = getattr(self, '_panel_height', SETTINGS_H)
        e, es = getattr(self, 'e', 0.0), getattr(self, 'es', 0.0)
        rect = card_rect(shape, e, es, panel_height)
        if (getattr(self, 'dragging', False) and previous is not None
                and previous != self._corner_anchor and e > 0.0):
            # Crossing the screen center changes the collapse corner, but the
            # card under the mouse must not jump to the other side of its anchor.
            _, old_geometry = place_card(shape, (self.collapsed_pos.x(), self.collapsed_pos.y()),
                                         self.sc, screen_rect, e, es, panel_height, previous)
            self.collapsed_pos = QPoint(*(old_geometry[i] + self._corner_anchor[i]
                                          * (old_geometry[i + 2] - rest_size[i]) for i in (0, 1)))
        rest, geometry = place_card(shape, (self.collapsed_pos.x(), self.collapsed_pos.y()),
                                    self.sc, screen_rect, e, es, panel_height, self._corner_anchor)
        self.collapsed_pos = QPoint(*rest)
        self.h = rect[3]
        self._apply_visible_geometry(rect, QRect(*geometry))

    def _apply_visible_geometry(self, rect, geometry):
        """Make the native window match the visible card and place it on screen."""
        self.visible_card_rect = rect
        # One native operation avoids an intermediate frame resized at the old position.
        if self.geometry() != geometry:
            self.setGeometry(geometry)

    def apply_topmost(self):
        pos = self.pos()
        self.setWindowFlags(self._flags())       # Qt пересоздаёт окно и скрывает его
        self.move(pos)
        self._clamp_to_monitor()
        self.apply_taskbar()                     # стиль для панели задач задаём до показа
        if not self.hidden_by_user:
            self.show()
        self.setWindowOpacity(max(0.0, self.alpha_set))

    def apply_taskbar(self, refresh=False):
        """Показывает/прячет кнопку на панели задач (окно при этом не берёт фокус).

        Используем только Qt-овские hide/show: «сырые» вызовы ShowWindow ломали состояние окна.
        """
        try:
            user32 = ctypes.windll.user32
            user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
            user32.GetWindowLongW.restype = ctypes.c_long
            user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
            hwnd = int(self.winId())
            gwl_exstyle, app_window, tool_window = -20, 0x00040000, 0x00000080
            ex = user32.GetWindowLongW(hwnd, gwl_exstyle)
            if self.cfg["taskbar"]:
                new = (ex | app_window) & ~tool_window
            else:
                new = (ex & ~app_window) | tool_window
            if new != ex:
                user32.SetWindowLongW(hwnd, gwl_exstyle, new)
                refresh = True
            if refresh and self.isVisible():     # перерегистрируем окно, чтобы панель задач заметила
                self.hide()
                self.show()
        except Exception:
            log_exc("taskbar")

    def _cancel_interaction(self):
        # Mouse release can be lost when the native window disappears.
        self.hover = None
        self.click_hint_visible = False
        self.dragging = self.seeking = self.vol_drag = False
        self.sl_drag = self.drag_button = self.drag_last_global = None
        self.sl_tmp.clear()
        self.card_hovered = False
        self.motion = anim.InteractionMotion()
        self.motion.configure(self.cfg)
        for button in self.buttons:
            button['h'] = button['pop'] = 0.
        self.unsetCursor()

    def _resume_window(self):
        self.last = time.perf_counter()
        self.dirty = True
        self._set_timer_interval(FRAME_MS)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, 'timer'):
            if self.isMinimized():
                self._cancel_interaction()
                self.device_panel.sync()
            elif not self.hidden_by_user and not self.shutdown_started:
                self._resume_window()

    def toggle_visible(self):
        if self.closing or self.shutdown_started:
            return
        if self.hidden_by_user or self.isMinimized():
            self.hidden_by_user = False
            if self.isMinimized():
                self.showNormal()
            else:
                self.show()
            self._resume_window()
        else:
            self._cancel_interaction()
            self.hidden_by_user = True
            self.hide()
        self.device_panel.sync()

    def open_settings(self):
        """Из трея: показать окно и открыть настройки (держим развёрнутым ~5 секунд)."""
        if self.cfg.get('click_through'):
            self.cfg['click_through'] = False
            self.change('click_through')
        if self.hidden_by_user or self.isMinimized():
            self.toggle_visible()
        self.settings_open = True
        self.history_open = False
        self.leave_t = time.perf_counter() + 5.0
        self.dirty = True

    def shutdown(self):
        if self.shutdown_started:
            return
        self.shutdown_started = True
        exit_guard.arm()
        self.timer.stop()
        self.hotkey.close()
        self.shortcuts.close()
        self.obs.stop()
        self.spectrum.stop()
        self.audio.close()
        self.images.close()
        self.sounds.close()
        self.panel.audio.close()
        self.device_panel.shutdown()
        if self.tray:
            self.tray.hide()
        media.stop()
        QApplication.quit()

    def closeEvent(self, ev):
        self.shutdown()
        ev.accept()

    def apply_scale(self):
        self._remember_form_anchor()
        self._fit_scale_to_monitor()
        self._apply_form_anchor()
        self._clamp_to_monitor()
        self._store_position()
        if self.cur_img is not None:                        # обложку перерисовываем под новый масштаб
            self.cv_to = self.cv_from = make_tile(self.cur_img, C, 12, self._tile_k())
            self.cv_k = 1.0

    def change(self, key):
        """Вызывается после изменения настройки: сохраняет и применяет её."""
        if key == 'click_through':
            self.apply_click_through()
        if key == 'shape':
            self._remember_form_anchor()
            self._apply_form_anchor()
            self._clamp_to_monitor()
            self._store_position()
        if key in ("theme", "dynamic", "accent"):
            self.theme.refresh()
        elif key == "topmost":
            self.apply_topmost()
        elif key == "taskbar":
            self.apply_taskbar(refresh=True)
        elif key == "autostart":
            set_autostart(self.cfg["autostart"])
        elif key == "scale":
            self.apply_scale()
        elif key == "background_image":
            path = str(self.cfg.get("background_image") or "")
            self._background_revision += 1
            self.bg_image = None
            if path:self.images.request('background',self._background_revision,path)
        if key.startswith('obs_'):
            self.apply_extensions()
        if key in ("ui_sound","sound_volume"):self.sounds.configure()
        if key == "pattern_file":
            self.pattern_revision+=1;self.pattern_layer.set_image(None)
            if self.cfg.get(key):self.images.request("pattern",self.pattern_revision,self.cfg[key])
        save_settings(self.cfg)
        self.dirty = True

    @staticmethod
    def screen_names():
        return [screen.name() for screen in QGuiApplication.screens()]

    def next_monitor(self):
        screens = QGuiApplication.screens()
        if len(screens) < 2:
            return
        self.cfg["monitor"] = (int(self.cfg.get("monitor", 0)) + 1) % len(screens)
        self._form_anchor = None
        self.cfg['position_anchor'] = None
        self.cfg["x"] = self.cfg["y"] = None
        self.apply_scale()
        g = screens[self.cfg["monitor"]].availableGeometry()
        self.collapsed_pos = QPoint(g.left() + 60, g.top() + 60)
        self._form_anchor = None
        self._clamp_to_monitor()
        self.cfg["x"], self.cfg["y"] = self.collapsed_pos.x(), self.collapsed_pos.y()
        self.change("monitor")

    def reset_cfg(self):
        for k, v in DEFAULTS.items():
            if k not in ("x", "y"):
                self.cfg[k] = v
        self.theme.refresh()
        self.apply_topmost()
        set_autostart(False)
        self.apply_scale()
        self.panel.section = None
        self.panel.scroll_offset = 0
        self.panel.status = ''
        self.panel.audio.kind=None
        for action in tuple(self.shortcuts.bindings):
            if action != 'click':
                self.shortcuts.bind(action,'')
        self.shortcuts.bind('click','Ctrl+Shift+F10')
        self.cfg['shortcuts'] = dict(self.shortcuts.bindings)
        self.apply_extensions()
        save_settings(self.cfg)
        self.dirty = True

    # ====================== трек и обложка ======================
    def _tile_k(self):
        return self.devicePixelRatioF() * self.sc

    def _set_text(self, name, text):
        font = self.fonts.artist if name == "artist" else self.fonts.title
        t = self.txt[name]
        t["show"] = ellipsize(text, self.fonts.fm(font), TX1 - TX0)
        t["t0"] = time.perf_counter()
        t["t"] = 0.0

    def _load_cover(self, data, now):
        if data:
            self.images.request('cover',self.cover_ver,data)
        self._apply_cover(None,now)

    def _apply_cover(self, img, now):
        tile = None
        if img is not None:
            try:
                if img.isNull():
                    img = None
                else:
                    tile = make_tile(img, C, 12, self._tile_k())
                    self.theme.set_hs(*dominant(img))
            except Exception:
                tile = img = None
        if tile is None:                                    # без обложки цвет берём из названия
            self.theme.set_hs(hash_hue(self.key or ("", "")), 0.65)
        self._obs_cover_key = None  # Decoding can finish after the first blank publication.
        self.cur_img = img
        self.cv_from = self.cv_to
        self.cv_to = tile
        self.cv_t0 = now
        self.cv_k = 0.0

    # ====================== мышь ======================
    @property
    def showing_history(self):
        # _clamp_to_monitor retains the outgoing panel until its fade is over.
        return self.history_open or (
            not self.settings_open and self.es > .35
            and getattr(self, '_panel_height', None) == HISTORY_H)

    def hit(self, x, y):
        if self.e < 0.85 or self.ctl < 0.5:
            return None
        shape = self.cfg.get("shape", "horizontal")
        layout = control_layout(shape, self.visible_card_rect[2])
        panel_mode = self.settings_open or self.history_open or self.es > 0.02
        rect = card_rect(shape, self.e, self.es,
                         HISTORY_H if self.history_open else SETTINGS_H)
        width = W if panel_mode else rect[2]
        x_offset = 0.0 if panel_mode else rect[0]
        right = x_offset + width
        if (x - (right - 20)) ** 2 + (y - 20) ** 2 <= 121:
            return "close"
        if (x - (right - 48)) ** 2 + (y - 20) ** 2 <= 121:
            return "gear"
        if (x - (right - 77)) ** 2 + (y - 20) ** 2 <= 100:
            return "history_toggle"
        if self.history_open and self.es > 0.85:
            return self.history_panel.hit(x, y)
        if self.settings_open and self.es > 0.85:
            return self.panel.hit(x, y)
        if self.es > 0.05:
            return None
        shaped_controls = shape != "horizontal" and not panel_mode
        speaker_y=layout['volume'][2] if shaped_controls else VOL_Y
        volume_active = not shaped_controls or volume_reveal(shape, self.e) >= .5
        if volume_active and abs(x-(x_offset+24))<=13 and abs(y-speaker_y)<=12:
            return 'mute'
        if shaped_controls:
            by = layout["buttons_y"]
            for b in self.buttons:
                cx = x_offset + layout["buttons"][b["name"]]
                if (x - cx) ** 2 + (y - by) ** 2 <= b["hr"] ** 2:
                    return b["name"]
            x0, x1, py = layout["progress"]
            if abs(y - py) <= 9 and x_offset + x0 - 6 <= x <= x_offset + x1 + 6:
                return "prog"
            x0, x1, vy = layout["volume"]
            if volume_active and abs(y - vy) <= 9 and x_offset + x0 - 6 <= x <= x_offset + x1 + 6:
                return "vol"
        else:
            for b in self.buttons:
                if (x - b["cx"]) ** 2 + (y - BTN_Y) ** 2 <= b["hr"] ** 2:
                    return b["name"]
            if abs(y - PROG_Y) <= 9 and PX0 - 6 <= x <= PX1 + 6:
                return "prog"
            if abs(y - VOL_Y) <= 9 and VX0 - 6 <= x <= VX1 + 6:
                return "vol"
        if len(state["sources"]) >= 2 and self.ca > 0.5:
            for rect, _t, i in self.chip_rects:
                if rect.contains(x, y):
                    return f"chip{i}"
        return None

    @staticmethod
    def _frac(x, x0, x1):
        return clamp((x - x0) / (x1 - x0), 0.0, 1.0)

    def _inside_card(self, x, y):
        left, top, width, height = self.visible_card_rect
        return left <= x <= left + width and top <= y <= top + height

    def _progress_bounds(self):
        shape = self.cfg.get("shape", "horizontal")
        if shape != "horizontal" and not (self.settings_open or self.history_open or self.es > 0.02):
            layout = control_layout(shape, self.visible_card_rect[2])
            offset = self.visible_card_rect[0]
            return offset + layout["progress"][0], offset + layout["progress"][1]
        return PX0, PX1

    def _volume_bounds(self):
        shape = self.cfg.get("shape", "horizontal")
        if shape != "horizontal" and not (self.settings_open or self.history_open or self.es > 0.02):
            layout = control_layout(shape, self.visible_card_rect[2])
            offset = self.visible_card_rect[0]
            return offset + layout["volume"][0], offset + layout["volume"][1]
        return VX0, VX1

    def _logical_position(self, point):
        """Map widget-local mouse coordinates into the shared card coordinate space."""
        return (point.x() / self.sc + self.visible_card_rect[0],
                point.y() / self.sc + self.visible_card_rect[1])

    def mousePressEvent(self, ev):
        if self.cfg.get('click_through'):
            return
        if ev.button() == Qt.MouseButton.RightButton:
            x, y = self._logical_position(ev.position())
            if not self._inside_card(x, y):
                return
            self.dragging = True
            self._form_anchor = None
            self.cfg['position_anchor'] = None
            self.drag_button = Qt.MouseButton.RightButton
            self.drag_last_global = ev.globalPosition().toPoint()
            self.dirty = True
            ev.accept()
            return
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        x, y = self._logical_position(ev.position())
        h = self.hit(x, y)
        self.motion.configure(self.cfg)
        self.motion.trigger(h,(x,y))
        if h and not h.startswith("sl:") and h!="s:sound_preview":self.sounds.play()
        self.dirty = True
        if h == "close":
            self.closing = True
        elif h == "gear":
            self.history_open = False
            self.settings_open = not self.settings_open
        elif h == "history_toggle":
            self.settings_open = False
            self.history_open = not self.history_open
            if self.history_open:
                self.history_scroll = 0
        elif h and h.startswith("history:"):
            index = int(h.split(":", 1)[1])
            rows = load_history()
            if 0 <= index < len(rows):
                row = rows[index]
                self.history_selection = row.get("event_id") or (
                    row.get("title"), row.get("artist"), row.get("app_id"))
                source_id = str(row.get("app_id") or "")
                if source_id:
                    state["pref"] = state["sel"] = state["app"] = source_id
                    from ..core.media import navigate_history
                    self.history_revision += 1
                    state["history_navigation"] = {
                        "revision": self.history_revision, "status": "searching",
                        "title": row.get("title", ""), "artist": row.get("artist", ""),
                    }
                    navigate_history(source_id, row.get("title", ""), row.get("artist", ""),
                                     row, self.history_revision)
                else:
                    self.history_revision += 1
                    state["history_navigation"] = {
                        "revision": self.history_revision, "status": "source_missing",
                        "title": row.get("title", ""), "artist": row.get("artist", ""),
                    }
            self.dirty = True
        elif h in BTN_X:
            for b in self.buttons:
                if b["name"] == h:
                    b["pop"] = -1.0
            if h == "play":
                state["playing"] = not state["playing"]     # мгновенный отклик, потом сверимся с Windows
            media.send(h)
        elif h == 'mute':
            if not self.audio.has_session():self.audio.refresh()
            muted=self.audio.toggle_mute()
            if muted is not None:self.muted=muted
        elif h == "prog":
            self.seeking = True
            x0, x1 = self._progress_bounds()
            self.seek_frac = self._frac(x, x0, x1)
        elif h == "vol":
            if not self.audio.has_session():
                self.audio.refresh()
            g = self.audio.get_volume()
            self.vol_ok = g is not None
            if self.vol_ok:
                self.vol_drag = True
                x0, x1 = self._volume_bounds()
                self.vol_target = self._frac(x, x0, x1)
                self.audio.set_volume(self.vol_target)
        elif h and h.startswith("chip"):
            idx = int(h[4:])
            srcs = state["sources"]
            if idx < len(srcs):
                sid = srcs[idx]["id"]
                state["pref"] = state["sel"] = state["app"] = sid
                media.wake()
        elif h and (h.startswith("s:") or h.startswith("sl:") or h.startswith('device:') or h.startswith('audio:')):
            self.panel.press(h, x)
        else:
            ev.accept()

    def mouseMoveEvent(self, ev):
        x, y = self._logical_position(ev.position())
        if self.sl_drag:
            self.panel.drag(x)
        elif self.seeking:
            x0, x1 = self._progress_bounds()
            self.seek_frac = self._frac(x, x0, x1)
        elif self.vol_drag:
            x0, x1 = self._volume_bounds()
            self.vol_target = self._frac(x, x0, x1)
            self.audio.set_volume(self.vol_target)
        elif self.dragging and self.drag_last_global is not None and ev.buttons() & self.drag_button:
            global_pos = ev.globalPosition().toPoint()
            delta = global_pos - self.drag_last_global
            self.drag_last_global = global_pos
            self.collapsed_pos += delta
            self._clamp_to_monitor()
        else:
            h = self.hit(x, y)
            if h == self.hover:
                return
            self.hover = h
            tip=(('Включить звук' if self.muted else 'Выключить звук')+' · '+self.audio.volume_notice()).strip(' ·') if h=='mute' else self.audio.volume_notice() if h=='vol' else ''
            if self.toolTip()!=tip:self.setToolTip(tip)
            self.setCursor(Qt.CursorShape.PointingHandCursor if h else Qt.CursorShape.ArrowCursor)
        self.dirty = True

    def mouseReleaseEvent(self, ev):
        if self.seeking:
            self.seeking = False
            if state["duration"] > 0:
                target = self.seek_frac * state["duration"]
                now = time.perf_counter()
                # пока Windows не применила перемотку, держим позицию у себя
                state["position"], state["stamp"] = target, now
                state["hold"] = now + 2.5
                pst["pos"], pst["t"] = target, now
                media.send("seek", target)
        if self.sl_drag:
            name = self.sl_drag
            self.sl_drag = None
            self.cfg[name] = self.sl_tmp.pop(name, self.cfg[name])
            self.change(name)
        if self.dragging:
            self._clamp_to_monitor()
            self._remember_form_anchor()
            self._store_position()
            save_settings(self.cfg)
        self.vol_drag = False
        self.dragging = False
        self.drag_button = None
        self.drag_last_global = None
        self.dirty = True

    def wheelEvent(self, ev):
        if self.settings_open:
            self.panel.scroll(-ev.angleDelta().y()/120*ROW_STEP*3)
            ev.accept()
            return
        if self.history_open:
            from .history_panel import VISIBLE_ROWS
            maximum = max(0, len(load_history()) - VISIBLE_ROWS)
            step = -1 if ev.angleDelta().y() > 0 else 1
            self.history_scroll = max(0, min(maximum, self.history_scroll + step))
            self.dirty = True
            ev.accept()
            return
        super().wheelEvent(ev)

    def leaveEvent(self, ev):
        self.hover = None
        self.card_hovered = False
        self.dirty = True

    # ====================== отрисовка ======================
    def paintEvent(self, _ev):
        started = time.perf_counter()
        p = QPainter(self)
        try:
            self.render.paint(p)
        except Exception:
            log_exc("paint")
        finally:
            p.end()
            log_slow('UI paint', time.perf_counter() - started)

    # ====================== цикл анимации ======================
    def _on_timer(self):
        started = time.perf_counter()
        try:
            self._tick()
            self._tick_failures = 0
        except Exception:
            log_exc("tick")
            self._tick_failures = min(5, getattr(self, '_tick_failures', 0)+1)
            self._set_timer_interval(min(1000, 50 * 2**self._tick_failures))
        finally:
            log_slow('UI tick', time.perf_counter()-started)

    def _set_timer_interval(self, milliseconds):
        # Qt restarts a running timer even when setInterval receives the same value.
        if self.timer.interval() != milliseconds:
            self.timer.setInterval(milliseconds)

    def _sync_track(self, now):
        """Подхватывает новый трек, обложку и цвета. Работает и при скрытом окне (нужно для трея)."""
        dirty = False
        tkey = (state["artist"], state["title"])
        history_key = (state["app"], state["artist"], state["title"])
        if tkey != self.key:
            first = self.key is None
            self.key = tkey
            self._set_text("artist", tkey[0])
            self._set_text("title", tkey[1])
            if self.tray:
                self.tray.set_tooltip(*tkey)
            if not first:
                self.frac = 0.0
            if state["cover"] is None:
                self.theme.set_hs(hash_hue(tkey), 0.65)
            dirty = True

        if (history_key != self.history_key and history_key[0] and history_key[2]
                and history_key[2] != "Нет активного плеера"):
            self.history_key = history_key
            add_history(history_key[1], history_key[2], history_key[0])
            if self.history_open:
                dirty = True

        if state["cover_ver"] != self.cover_ver:
            self.cover_ver = state["cover_ver"]
            self._load_cover(state["cover"], now)
            dirty = True
        for kind, (revision, image) in self.images.take().items():
            if kind=='cover' and revision==self.cover_ver:
                self._apply_cover(image,now);dirty=True
            elif kind=='pattern' and revision==self.pattern_revision:
                self.pattern_layer.set_image(image);dirty=True
                if image is None:self.panel.status='Не удалось прочитать рисунок: формат или размер'
            elif kind=='background' and revision==self._background_revision:
                self.bg_image=image;dirty=True
        if self.cv_k < 1:
            self.cv_k = min(1.0, (now - self.cv_t0) / 0.65)
            if self.cv_k >= 1.0:
                self.cv_from = self.cv_to
            dirty = True

        for t in self.txt.values():
            if t["t"] < 1.0:
                t["t"] = min(1.0, (now - t["t0"]) / 0.6)
                dirty = True
        return dirty

    def _tick(self):
        background = self.hidden_by_user or (self.isMinimized() and not self.closing)
        live_spectrum=bool(self.cfg.get('equalizer_real',True) and self.cfg.get('equalizer',True)
                           and self.isVisible() and not background and not self.closing
                           and not self.settings_open and not self.history_open and self.es<.02
                           and QApplication.instance().platformName()=='windows')
        self.spectrum.set_enabled(live_spectrum)
        self.publish_obs(time.perf_counter())
        if not background and self.settings_open and self.panel.section=='audio_devices' and self.es>.98:
            self.panel.audio.refresh()
        if background:
            state['fast'] = False
            self.device_panel.sync()
            now = time.perf_counter()            # но трек, обложка и цвета должны обновляться (для трея)
            anim.set_dt(clamp(now - self.last, 0.001, 0.05),self.cfg.get('animation_profile'))
            self.last = now
            self._sync_track(now)
            moved = self.theme.step()
            pop = self.tray.popup if self.tray else None
            busy = moved or (pop is not None and pop.isVisible())
            self._set_timer_interval(33 if busy else 250)
            return
        now = time.perf_counter()
        dt = max(0.001, min(0.25, now - self.last))
        self.last = now
        anim.set_dt(dt,self.cfg.get('animation_profile'))
        dirty, self.dirty = self.dirty, False
        view=('settings',self.panel.section,self.panel.audio.kind) if self.settings_open else ('history',) if self.history_open else ('player',self.cfg.get('shape'))
        self.motion.configure(self.cfg)
        section_moving=self.panel.step(dt) if self.settings_open else False
        interaction_moving=self.motion.step(dt,self.hover,view,self.cfg.get('animation_profile','smooth'))
        before_motion = self._motion_signature()
        before_progress = (round(self.frac, 4), int(self.frac * state['duration']))
        cfg, sc, th = self.cfg, self.sc, self.theme
        media_visual = (state['app'], state['sel'], state['duration'], tuple(
            (s['id'], s['label'], s['playing']) for s in state['sources']))
        if media_visual != getattr(self, '_last_media_visual', None):
            self._last_media_visual = media_visual
            dirty = True

        # --- наведение: развернуть / свернуть ---
        pos = QCursor.pos()
        g = self.geometry().topLeft()
        lx = (pos.x() - g.x()) / sc + self.visible_card_rect[0]
        ly = (pos.y() - g.y()) / sc + self.visible_card_rect[1]
        over = self._inside_card(lx, ly)
        hint = bool(cfg.get('click_through') and over)
        if hint != self.click_hint_visible:
            self.click_hint_visible = hint
            dirty = True
        if cfg.get('click_through'):
            over = False
        self.card_hovered = over
        force = (self.seeking or self.vol_drag or self.dragging or self.sl_drag is not None
                 or (self.device_panel.isVisible() and self.device_panel.underMouse())
                 or QApplication.activeModalWidget() is not None)
        if cfg.get('click_through'):
            force = False
        if over or force:
            self.leave_t = now
        want = (not self.closing if cfg.get("always_expanded", False)
                else (now - self.leave_t) < cfg["delay"] and not self.closing)
        if want != self.want:
            self.want = want
            state["fast"] = want                 # развёрнуто: опрашиваем Windows чаще
            if want:
                media.wake()
            # A 50/250 ms idle tick must not become the first giant animation step.
            anim.set_dt(min(dt, FRAME_MS/1000), self.cfg.get('animation_profile'))
        state['fast'] = want

        # элементы управления быстро гаснут перед сворачиванием и мягко появляются при разворачивании
        self.ctl = anim.lerp_to(self.ctl, 1.0 if want else 0.0, 14.0)
        if self.ctl < 0.004 and not want:
            self.ctl = 0.0
        elif self.ctl > 0.996 and want:
            self.ctl = 1.0
        if not want and self.ctl < 0.03:
            self.settings_open = False
            self.history_open = False

        # Geometry and content fade together, without a stop before shrinking.
        te = 1.0 if want else 0.0
        self.e, self.ev = anim.spring(self.e, self.ev, te, 13.0)
        e = self.e
        self.es, self.esv = anim.spring(self.es, self.esv,
                                       1.0 if (self.settings_open or self.history_open) else 0.0, 13.0)
        self.device_settings_t, self.device_settings_v = anim.spring(
            self.device_settings_t, self.device_settings_v, 1.0 if self.device_settings_open else 0.0, 13.0)

        bar = 1.0 if len(state["sources"]) >= 2 else 0.0       # нижняя полоса с источниками
        self.ca = anim.lerp_to(self.ca, bar, 10)
        if abs(self.ca - bar) < 0.003:
            self.ca = bar
        self._clamp_to_monitor()

        dirty = self._sync_track(now) or dirty
        nav = state.get("history_navigation", {})
        nav_revision = (nav.get('revision', 0), nav.get('status'))
        if nav_revision != self.history_status_revision:
            self.history_status_revision = nav_revision
            if nav.get('uri') and nav.get('event_id'):
                from ..settings import remember_history_uri
                remember_history_uri(nav['event_id'], nav['uri'])
            dirty = True

        moved = th.step()

        # --- прогресс (считаем всегда, рисуется только в развёрнутом виде) ---
        dur = state["duration"]
        if self.seeking:
            self.frac = anim.lerp_to(self.frac, self.seek_frac, 45)
        elif e > 0.0:
            est = state["position"] + ((now - state["stamp"]) if state["playing"] else 0)
            target = clamp(est / dur, 0.0, 1.0) if dur > 0 else 0.0
            if abs(target - self.frac) > 0.15:
                self.frac = target
            else:
                self.frac = anim.lerp_to(self.frac, target, 14)
        self.prog_h = anim.lerp_to(self.prog_h, 1.0 if (self.hover == "prog" or self.seeking) else 0.0, 14)

        # --- громкость выбранного приложения (COM-вызовы только пока окно видно) ---
        if self.audio.revision != self._audio_revision:
            self._audio_revision = self.audio.revision
            self.a_get = 0.
        visible = e > 0.01 and self.es < 0.02
        animating = 0.0 < e < 1.0 or 0.0 < self.es < 1.0
        if visible and not animating and (state["app"] != self.audio.current_app() or (
                now - self.a_ref > 2.0 or (not self.audio.has_session() and now - self.a_ref > 1.5))):
            self.audio.refresh()
            self.a_ref = now
        if visible and not animating and now - self.a_get > 0.3 and not self.vol_drag:
            self.a_get = now
            gv = self.audio.get_volume()
            muted=bool(self.audio.get_mute())
            notice=self.audio.volume_notice()
            if (muted,notice)!=(self.muted,self.volume_scope):dirty=True
            self.muted=bool(muted);self.volume_scope=notice
            self.vol_ok = gv is not None
            if gv is not None:
                self.vol_target = gv
        self.vol = anim.lerp_to(self.vol, self.vol_target, 22)
        self.vol_h = anim.lerp_to(self.vol_h, 1.0 if (self.hover == "vol" or self.vol_drag) else 0.0, 14)
        self.close_h = anim.lerp_to(self.close_h, 1.0 if self.hover == "close" else 0.0, 14)
        self.gear_h = anim.lerp_to(self.gear_h, 1.0 if self.hover == "gear" else 0.0, 14)
        self.history_h = anim.lerp_to(self.history_h, 1.0 if self.hover == "history_toggle" or self.history_open else 0.0, 14)
        tg_moving = False
        for k in TOGGLES:
            goal = 1.0 if cfg[k] else 0.0
            self.tg[k] = anim.lerp_to(self.tg[k], goal, 16)
            tg_moving = tg_moving or abs(self.tg[k] - goal) > 0.01

        # --- кнопки ---
        self.pk = anim.lerp_to(self.pk, 1.0 if state["playing"] else 0.0, 16)
        for b in self.buttons:
            b["h"] = self.motion.level(b["name"])
            b["pop"] = anim.decay(b["pop"], 11)
            if b["big"] and self.was_playing is not state["playing"]:
                if self.was_playing is not None:
                    b["pop"] = 1.0
                self.was_playing = state["playing"]

        # --- прозрачность окна ---
        a_c, a_e = cfg["alpha_c"] / 100.0, cfg["alpha_e"] / 100.0
        target_a = 0.0 if self.closing else a_c + (a_e - a_c) * e
        self.alpha = anim.lerp_to(self.alpha, target_a, 9)
        a = clamp(self.alpha, 0.0, 1.0)
        alpha_moving = abs(a - target_a) > 0.003
        if abs(a - self.alpha_set) > 0.003:
            self.alpha_set = a
            self.setWindowOpacity(a)
        if self.closing and self.alpha < 0.03:
            self.shutdown()
            return
        self.device_panel.sync()

        # --- перерисовываем только если что-то реально меняется ---
        spectrum_changed=self._spectrum_revision!=self.spectrum.revision
        self._spectrum_revision=self.spectrum.revision
        equalizer_moving = (cfg.get("equalizer", True) and
                            (spectrum_changed if cfg.get('equalizer_real',True) else state["playing"]) and self.es < .02
                            and not self.settings_open and not self.history_open)
        motion = before_motion != self._motion_signature()
        progress = visible and before_progress != (round(self.frac, 4), int(self.frac * dur))
        geometry_moving = self.e != te or self.es != float(self.settings_open or self.history_open)
        active = section_moving or dirty or moved or alpha_moving or tg_moving or motion or interaction_moving or geometry_moving
        if active:
            self.update()
        elif equalizer_moving or progress:
            self.update(self._live_region(equalizer_moving, progress))
        # Smooth transitions keep 60 Hz. Steady visualisation needs only 30 Hz;
        # static/paused cards do not repaint. Hover remains responsive at 50 ms.
        self._set_timer_interval(FRAME_MS if active or self.device_panel.animating else 33 if equalizer_moving or progress else IDLE_MS)

    def _motion_signature(self):
        values = (self.e, self.es, self.device_settings_t, self.ctl, self.ca, self.prog_h,
                  self.vol, self.vol_h, self.close_h, self.gear_h, self.history_h, self.pk)
        return tuple(round(v, 3) for v in values) + tuple(
            round(b[k], 3) for b in self.buttons for k in ('h', 'pop'))

    def _live_region(self, equalizer, progress):
        """Invalidate only animated pixels after the card has settled."""
        shape = self.cfg.get('shape', 'horizontal')
        regions = {
            'horizontal': ((282, 47, 89, 39), (30, 208, 320, 29)),
            'square': ((5, 83, 116, 39), (12, 222, 276, 48)),
            'vertical': ((4, 139, 84, 227), (9, 303, 212, 83)),
        }
        region = QRegion()
        def add(rect):
            x, y, width, height = rect
            return QRegion(QRect(int(x*self.sc), int(y*self.sc),
                                 int(width*self.sc)+2, int(height*self.sc)+2))
        if equalizer:
            region |= add(regions.get(shape, regions['horizontal'])[int(self.e >= .5)])
        if progress:
            if shape == 'horizontal':
                region |= add((48, 75, 284, 34))
            else:
                layout = get_layout(shape)
                x0, x1, y = layout['progress']
                region |= add((x0-7, layout['time_y']-10, x1-x0+14, y-layout['time_y']+20))
        return region
