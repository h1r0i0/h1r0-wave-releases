"""One-shot H1R0 branding overlay with offline, alpha-preserving playback."""
from hashlib import file_digest
from pathlib import Path
from queue import Empty, Full, Queue
import sys
from threading import Event, Thread
from time import perf_counter
from zipfile import BadZipFile, ZipFile

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QWidget

FPS = 60
FRAME_COUNT = 216
FRAME_SIZE = (885, 255)
# Letter bounds at the stable frame, measured separately from the glow.
LOGO_WIDTH = 685
LOGO_CENTER = (480.5 - 28, 270.5 - 137)
SCALE = 400 / LOGO_WIDTH
BRAND = 'H1R0_Startup_Transparent'
VIDEO_SHA256 = '39144c057df18fcc3fee7d4337facc638a2136b7f90250a45cbd1294a7d92b51'


class H1R0SplashScreen(QWidget):
    started = Signal()
    finished = Signal()

    def __init__(self, branding=None):
        flags = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                 | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.WindowDoesNotAcceptFocus
                 | Qt.WindowType.WindowTransparentForInput)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        root = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[2]))
        self._branding = branding if branding is not None else root / 'assets' / 'branding'
        self._timer = QTimer(self, timerType=Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._advance)
        self._frames = Queue(maxsize=6)
        self._stop = Event()
        self._failed = Event()
        self._image = QImage()
        self._pending = None
        self._started_at = None
        self._opened_at = None
        self._finished = False

    def start(self):
        if self._opened_at is not None or self._finished:
            return
        self._opened_at = perf_counter()
        screen = QGuiApplication.primaryScreen()
        if screen is None or not (self._branding / f'{BRAND}.webm').is_file():
            self.finish()
            return
        self._center(screen.geometry())
        Thread(target=self._decode, args=(self._frames,), name='h1r0-splash-frames', daemon=True).start()
        self._timer.start(8)

    def _center(self, screen):
        width, height = FRAME_SIZE
        self._target = QRectF(0, 0, width * SCALE, height * SCALE)
        self.resize(round(width * SCALE), round(height * SCALE))
        self.move(round(screen.x() + screen.width() / 2 - LOGO_CENTER[0] * SCALE),
                  round(screen.y() + screen.height() / 2 - LOGO_CENTER[1] * SCALE))

    def _decode(self, frames):
        try:
            with (self._branding / f'{BRAND}.webm').open('rb') as video:
                if file_digest(video, 'sha256').hexdigest() != VIDEO_SHA256:
                    raise ValueError('Invalid H1R0 splash video')
            with ZipFile(self._branding / f'{BRAND}.frames.zip') as archive:
                for number in range(FRAME_COUNT):
                    if self._stop.is_set():
                        return
                    payload = archive.read(f'{number:03}.png')
                    image = QImage.fromData(payload, 'PNG')
                    if (image.width(), image.height()) != FRAME_SIZE or not image.hasAlphaChannel():
                        raise ValueError('Invalid H1R0 splash frame')
                    while not self._stop.is_set():
                        try:
                            frames.put((number, image), timeout=.05)
                            break
                        except Full:
                            continue
        except (OSError, KeyError, ValueError, RuntimeError, EOFError, BadZipFile):
            self._failed.set()

    def _advance(self):
        now = perf_counter()
        if self._failed.is_set() or now - self._opened_at >= 5:
            self.finish()
            return
        if self._started_at is None:
            try:
                _, self._image = self._frames.get_nowait()
            except Empty:
                return
            self._started_at = now
            self.show()
            self.update()
            QTimer.singleShot(0, self, self.started.emit)
            return
        number = int((now - self._started_at) * FPS)
        if number >= FRAME_COUNT:
            self.finish()
            return
        updated = False
        while True:
            if self._pending is None:
                try:
                    self._pending = self._frames.get_nowait()
                except Empty:
                    break
            if self._pending[0] > number:
                break
            _, self._image = self._pending
            self._pending = None
            updated = True
        if updated:
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(self.rect(), Qt.GlobalColor.transparent)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(self._target, self._image)

    def finish(self):
        if self._finished:
            return
        self._finished = True
        self._timer.stop()
        self._stop.set()
        self.hide()
        self._image = QImage()
        self._pending = None
        self._frames = None
        self.finished.emit()
        self.deleteLater()
