"""One native, event-driven global shortcut; no keyboard hooks or polling."""
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QTimer
from PySide6.QtWidgets import QApplication


class GlobalHotkey(QAbstractNativeEventFilter):
    ID = 0x4857
    MODIFIERS = 0x0002 | 0x0004 | 0x4000  # Ctrl + Shift + no autorepeat
    CANDIDATES = (('F10', 0x79), ('F9', 0x78), ('F8', 0x77), ('F7', 0x76))

    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.available = False
        self.label = 'Недоступна'
        self.api = None
        self.installed = False

    def register(self, shortcut=None):
        if self.available:
            return True
        app = QApplication.instance()
        if app is None or app.platformName() != 'windows':
            return False
        self.api = ctypes.WinDLL('user32', use_last_error=True)
        self.api.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        self.api.RegisterHotKey.restype = wintypes.BOOL
        self.api.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        self.api.UnregisterHotKey.restype = wintypes.BOOL
        if shortcut:
            from .shortcuts import parse_shortcut
            try:
                modifiers, vk = parse_shortcut(shortcut)
            except ValueError:
                return False
            candidates = [(shortcut, vk, modifiers | 0x4000)]
        else:
            candidates = [('Ctrl+Shift+' + name, vk, self.MODIFIERS) for name, vk in self.CANDIDATES]
        for label, vk, modifiers in candidates:
            if self.api.RegisterHotKey(None, self.ID, modifiers, vk):
                self.label = label
                self.available = True
                app.installNativeEventFilter(self)
                self.installed = True
                return True
        return False

    def nativeEventFilter(self, event_type, message):
        if self.available and bytes(event_type) in (b'windows_generic_MSG', b'windows_dispatcher_MSG'):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x0312 and msg.wParam == self.ID:
                QTimer.singleShot(0, self._activate)
                return True, 0
        return False, 0

    def _activate(self):
        if self.available:
            self.callback()

    def close(self):
        if self.installed:
            QApplication.instance().removeNativeEventFilter(self)
            self.installed = False
        if self.available and self.api is not None:
            self.api.UnregisterHotKey(None, self.ID)
        self.available = False
