"""Окно трея в стиле основного приложения: трек, кнопки плеера и меню (показать/настройки/выход)."""
import ctypes
import time

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QCursor, QGuiApplication, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPolygonF)
from PySide6.QtWidgets import QWidget

from ..core import media
from ..core.state import state
from ..log import log_exc
from ..utils import clamp, ellipsize
from . import anim
from .cover import make_tile
from .render import Renderer
from .theme import RED, WHITE, mixc, qc

PW, PH, RAD = 264, 254, 18
COVER, CVX, CVY = 48, 14, 14
BTN_CY = 98
BTN_X = {"prev": PW / 2 - 62, "play": PW / 2, "next": PW / 2 + 62}
BTN_R = {"prev": 19, "play": 22, "next": 19}
ITEMS = [("toggle", 159), ("settings", 193), ("quit", 227)]
NAMES = ("prev", "play", "next", "toggle", "settings", "quit")

NoPen = Qt.PenStyle.NoPen
Solid = Qt.PenStyle.SolidLine
Round = Qt.PenCapStyle.RoundCap
RJoin = Qt.PenJoinStyle.RoundJoin


class TrayPopup(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)

        f = win.fonts
        self.f_title, self.f_artist, self.f_item = f.make(15, True), f.make(12), f.make(13)
        self.sc = win.sc
        self.hover = None
        self.hv = {n: 0.0 for n in NAMES}
        self.pop = {n: 0.0 for n in NAMES}
        self.pk = 0.0
        self.tile = None
        self._img = None
        self._tkey = None
        self._shown = ("", "")
        self.t0 = self.last = 0.0
        self.base = QPoint()
        self.dir = 1

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self._tick)

    # ---------- показ ----------
    def show_at(self, pos):
        w = self.win
        self.sc = w.sc
        self.setFixedSize(round(PW * self.sc), round(PH * self.sc))
        self._img = None                               # пересоберём обложку под текущий масштаб
        self.hv = {n: 0.0 for n in NAMES}
        self.tile = None
        self.hover = None
        self.unsetCursor()
        self.pop = {n: 0.0 for n in NAMES}
        self.pk = 1.0 if state["playing"] else 0.0

        screen = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry()             # область без панели задач
        wd, ht = self.width(), self.height()
        x = clamp(pos.x() - wd / 2, avail.left() + 8, avail.right() - wd - 8)
        y = pos.y() - ht - 14                          # панель задач снизу: показываем над ней
        self.dir = 1
        if y < avail.top() + 8:                        # панель сверху: показываем под ней
            y = pos.y() + 14
            self.dir = -1
        y = clamp(y, avail.top() + 8, avail.bottom() - ht - 8)
        self.base = QPoint(int(x), int(y))

        self.t0 = self.last = time.perf_counter()
        self.setWindowOpacity(0.0)
        self.move(self.base.x(), self.base.y() + 10 * self.dir)
        self.show()
        self.raise_()
        self.timer.start(16)

    def close_popup(self):
        self.timer.stop()
        self.hide()

    def hideEvent(self, ev):
        self.timer.stop()
        super().hideEvent(ev)

    @staticmethod
    def _mouse_down():
        try:
            u = ctypes.windll.user32
            return any(u.GetAsyncKeyState(b) & 0x8000 for b in (0x01, 0x02, 0x04))
        except Exception:
            return False

    def _tick(self):
        try:
            now = time.perf_counter()
            anim.set_dt(clamp(now - self.last, 0.001, 0.05))
            # Include the first tick crossing the deadline, even after a delayed frame.
            if self.last - self.t0 < 0.18:
                k = anim.ease((now - self.t0) / 0.18)
                self.setWindowOpacity(k)
                self.move(self.base.x(), self.base.y() + round(10 * self.dir * (1 - k)))
            self.last = now
            for n in NAMES:
                self.hv[n] = anim.lerp_to(self.hv[n], 1.0 if self.hover == n else 0.0, 16)
                self.pop[n] = anim.decay(self.pop[n], 11)
            self.pk = anim.lerp_to(self.pk, 1.0 if state["playing"] else 0.0, 16)
            # закрываем по клику вне окна (окно не берёт фокус, поэтому следим за кнопками мыши сами)
            if now - self.t0 > 0.25 and self._mouse_down() and not self.geometry().contains(QCursor.pos()):
                self.close_popup()
                return
            self.update()
        except Exception:
            log_exc("tray-popup tick")

    # ---------- мышь ----------
    def _hit(self, x, y):
        for n, cx in BTN_X.items():
            if (x - cx) ** 2 + (y - BTN_CY) ** 2 <= BTN_R[n] ** 2:
                return n
        for n, cy in ITEMS:
            if 8 <= x <= PW - 8 and abs(y - cy) <= 16:
                return n
        return None

    def mouseMoveEvent(self, ev):
        pt = ev.position()
        self.hover = self._hit(pt.x() / self.sc, pt.y() / self.sc)
        self.setCursor(Qt.CursorShape.PointingHandCursor if self.hover else Qt.CursorShape.ArrowCursor)

    def leaveEvent(self, ev):
        self.hover = None

    def mousePressEvent(self, ev):
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        pt = ev.position()
        n = self._hit(pt.x() / self.sc, pt.y() / self.sc)
        if n is None:
            return
        self.pop[n] = 1.0
        w = self.win
        if n in ("prev", "next"):
            media.send(n)
        elif n == "play":
            state["playing"] = not state["playing"]         # мгновенный отклик, потом сверимся с Windows
            media.send("play")
        elif n == "toggle":
            self.close_popup()
            w.toggle_visible()
        elif n == "settings":
            self.close_popup()
            w.open_settings()
        elif n == "quit":
            self.close_popup()
            w.shutdown()

    # ---------- отрисовка ----------
    def paintEvent(self, _ev):
        p = QPainter(self)
        try:
            self._paint(p)
        except Exception:
            log_exc("tray-popup paint")
        p.end()

    def _icon(self, p, name, cx, cy, col):
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(col, 1.7, Solid, Round, RJoin))
        if name == "toggle":                                 # глаз (перечёркнутый, если окно скрыто)
            path = QPainterPath()
            path.moveTo(cx - 8, cy)
            path.quadTo(cx, cy - 8, cx + 8, cy)
            path.quadTo(cx, cy + 8, cx - 8, cy)
            p.drawPath(path)
            p.setBrush(col)
            p.drawEllipse(QPointF(cx, cy), 2.2, 2.2)
            if self.win.hidden_by_user:
                p.setPen(QPen(col, 1.7, Solid, Round))
                p.drawLine(QPointF(cx - 7, cy + 7), QPointF(cx + 7, cy - 7))
        elif name == "settings":
            Renderer._gear(p, cx, cy, col, 0)
        else:                                                # значок питания
            p.drawArc(QRectF(cx - 6, cy - 5.5, 12, 12), 125 * 16, 290 * 16)
            p.drawLine(QPointF(cx, cy - 8), QPointF(cx, cy - 1.5))

    def _paint(self, p):
        w, th, f = self.win, self.win.theme, self.win.fonts
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.scale(self.sc, self.sc)

        # --- карточка с тем же градиентом, что у основного окна ---
        card = QPainterPath()
        card.addRoundedRect(QRectF(0.5, 0.5, PW - 1, PH - 1), RAD, RAD)
        g = QLinearGradient(QPointF(0, 0), QPointF(PW, PH))
        g.setColorAt(0.0, qc(th.cur["tl"]))
        g.setColorAt(1.0, qc(th.cur["br"]))
        p.fillPath(card, QBrush(g))
        p.setClipPath(card)

        # --- обложка ---
        if w.cur_img is not self._img:
            self._img = w.cur_img
            self.tile = (make_tile(w.cur_img, COVER, 10, w.devicePixelRatioF() * self.sc)
                         if w.cur_img is not None else None)
        if self.tile is not None:
            p.drawPixmap(QPointF(CVX, CVY), self.tile)
        else:
            p.setPen(NoPen)
            p.setBrush(th.P("hov", 0.14))
            p.drawRoundedRect(QRectF(CVX, CVY, COVER, COVER), 10, 10)
            f.text(p, "♪", CVX + COVER / 2, CVY + COVER / 2, f.note, th.P("note"), center=True)

        # --- название и автор ---
        key = (state["artist"], state["title"])
        if key != self._tkey:
            self._tkey = key
            self._shown = (ellipsize(key[0], f.fm(self.f_artist), 180),
                           ellipsize(key[1], f.fm(self.f_title), 180))
        f.text(p, self._shown[0], 70, 30, self.f_artist, th.P("sub"))
        f.text(p, self._shown[1], 70, 50, self.f_title, th.P("text"))

        # --- кнопки плеера ---
        acc = th.cur["acc"]
        for n, cx in BTN_X.items():
            hv, pop = self.hv[n], self.pop[n]
            p.setPen(NoPen)
            if n == "play":
                r = 21 + 2 * hv + 3 * pop
                p.setBrush(qc(mixc(acc, WHITE, 0.3 * hv)))
                p.drawEllipse(QPointF(cx, BTN_CY), r, r)
                icon, pk = th.P("playicon"), self.pk
                if pk < 0.999:
                    p.setOpacity(1 - pk)
                    p.setBrush(icon)
                    p.setPen(QPen(icon, 2, Solid, Round, RJoin))
                    p.drawPolygon(QPolygonF([QPointF(cx - 4.5, BTN_CY - 7.5), QPointF(cx - 4.5, BTN_CY + 7.5),
                                             QPointF(cx + 8, BTN_CY)]))
                if pk > 0.001:
                    p.setOpacity(pk)
                    p.setPen(NoPen)
                    p.setBrush(icon)
                    p.drawRoundedRect(QRectF(cx - 7, BTN_CY - 8, 5, 16), 1.8, 1.8)
                    p.drawRoundedRect(QRectF(cx + 2, BTN_CY - 8, 5, 16), 1.8, 1.8)
                p.setOpacity(1.0)
            else:
                r = 18 + 3 * pop
                if hv > 0.02:
                    p.setBrush(th.P("hov", 0.12 * hv))
                    p.drawEllipse(QPointF(cx, BTN_CY), r, r)
                Renderer._skip_icon(p, n, cx, BTN_CY, qc(mixc(th.rgb("icon"), th.rgb("icon_h"), hv)))

        # --- разделитель ---
        p.setPen(QPen(th.P("track"), 1))
        p.drawLine(QPointF(16, 134), QPointF(PW - 16, 134))

        # --- пункты меню ---
        labels = {"toggle": "Показать окно" if w.hidden_by_user else "Скрыть окно",
                  "settings": "Настройки", "quit": "Выход"}
        for n, cy in ITEMS:
            hv = self.hv[n]
            if hv > 0.01:
                p.setOpacity(hv)
                p.setPen(NoPen)
                p.setBrush(th.P("hov", 0.10))
                p.drawRoundedRect(QRectF(8, cy - 16, PW - 16, 32), 10, 10)
                p.setOpacity(1.0)
            target = RED if n == "quit" else th.rgb("icon_h")
            self._icon(p, n, 29, cy, qc(mixc(th.rgb("icon"), target, hv)))
            tcol = qc(mixc(th.rgb("text"), RED, hv)) if n == "quit" else th.P("text")
            f.text(p, labels[n], 50, cy, self.f_item, tcol)

        # --- рамка ---
        p.setClipping(False)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(th.P("border"), 1))
        p.drawPath(card)
