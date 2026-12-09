"""Точка входа: python main.py  (она же используется для сборки exe)."""
import ctypes
import sys

# Порядок импортов важен: audio (pycaw/comtypes) должен инициализировать COM раньше Qt.
from miniplayer.core import audio  # noqa: F401

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from miniplayer.core.lifecycle import exit_guard

from miniplayer.config import APP_ID, APP_NAME
from miniplayer.log import install as install_logging
from miniplayer.ui.icon import make_app_icon
from miniplayer.ui.h1r0_splash import H1R0SplashScreen


def main():
    install_logging()
    try:    # свой значок и группа на панели задач (а не «python.exe»)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(make_app_icon())
    splash = H1R0SplashScreen()
    window = None
    animation_done = False
    initialization_started = False

    def show_player():
        window.apply_taskbar()
        window.show()
        QTimer.singleShot(400, window, window.apply_taskbar)

    def prepare_player():
        nonlocal window, initialization_started
        if initialization_started:
            return
        initialization_started = True
        try:
            from miniplayer.core import media
            from miniplayer.ui.window import Player

            media.start()
            window = Player()
            app.aboutToQuit.connect(window.shutdown)
            if animation_done:
                show_player()
        except Exception:
            sys.excepthook(*sys.exc_info())
            app.exit(1)

    def finish_splash():
        nonlocal animation_done
        animation_done = True
        if window is not None:
            show_player()
        elif not initialization_started:
            QTimer.singleShot(0, prepare_player)

    splash.started.connect(prepare_player)
    splash.finished.connect(finish_splash)
    QTimer.singleShot(0, splash, splash.start)
    result = app.exec()
    if window is not None:
        window.shutdown()
    exit_guard.finish(result)
    sys.exit(result)


if __name__ == "__main__":
    main()
