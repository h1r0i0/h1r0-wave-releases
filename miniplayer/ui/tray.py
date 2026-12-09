"""Значок в системном трее: показать/скрыть окно, управление плеером, настройки, выход."""
from PySide6.QtGui import QAction, QCursor
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from ..config import APP_NAME
from ..core import media
from ..core.state import state
from ..log import log_exc


class Tray:
    def __init__(self, win):
        self.win = win
        self.icon = QSystemTrayIcon(QApplication.windowIcon(), win)
        self.icon.setToolTip(APP_NAME)

        menu = QMenu()
        self.a_toggle = self._action(menu, "Скрыть окно", win.toggle_visible)
        menu.addSeparator()
        self.a_play = self._action(menu, "Пауза", lambda: media.send("play"))
        self._action(menu, "Предыдущий трек", lambda: media.send("prev"))
        self._action(menu, "Следующий трек", lambda: media.send("next"))
        menu.addSeparator()
        self._action(menu, "Настройки", win.open_settings)
        self._action(menu, "Выход", win.shutdown)
        menu.aboutToShow.connect(self._refresh)
        self.menu = menu                      # держим ссылку, иначе меню удалится

        self.popup = None                     # стильное окно трея (создаётся при первом открытии)
        self.icon.activated.connect(self._on_activated)
        self.icon.show()

    @staticmethod
    def available():
        return QSystemTrayIcon.isSystemTrayAvailable()

    @staticmethod
    def _action(menu, text, slot):
        act = QAction(text, menu)
        act.triggered.connect(slot)
        menu.addAction(act)
        return act

    def _refresh(self):
        self.a_toggle.setText("Показать окно" if self.win.hidden_by_user else "Скрыть окно")
        self.a_play.setText("Пауза" if state["playing"] else "Играть")

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:      # левый клик
            self.win.toggle_visible()
        elif reason == QSystemTrayIcon.ActivationReason.Context:    # правый клик
            self._show_popup()

    def _show_popup(self):
        try:
            if self.popup is None:
                from .tray_popup import TrayPopup
                self.popup = TrayPopup(self.win)
            self.popup.show_at(QCursor.pos())
        except Exception:                      # если что-то пошло не так — обычное меню
            log_exc("tray-popup")
            self._refresh()
            self.menu.popup(QCursor.pos())

    def set_tooltip(self, artist, title):
        if title:
            text = f"{artist} — {title}" if artist else title
        else:
            text = APP_NAME
        self.icon.setToolTip(text[:120])       # Windows обрезает длинные подсказки

    def hide(self):
        if self.popup is not None:
            try:
                self.popup.close_popup()
            except Exception:
                log_exc("tray-shutdown")
        self.icon.hide()                       # иначе после выхода в трее может «висеть» призрак значка
