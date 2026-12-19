"""A separate, draggable companion card. No polling or animation in paintEvent."""
import time
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ..core.devices import DeviceService
from .theme import qc
from .placement import companion_anchor, companion_rect


def adjacent_rect(player, size, screen, gap):
    """Prefer a free side; keep the complete panel inside the work area."""
    x, y, w, h = player
    sx, sy, sw, sh = screen
    pw, ph = min(size[0], sw), min(size[1], sh)
    left, right = x - sx, sx + sw - (x + w)
    px = x + w + gap if right >= pw + gap or right >= left else x - pw - gap
    return (max(sx, min(px, sx + sw - pw)), max(sy, min(y, sy + sh - ph)), pw, ph)


def battery_text(status, style):
    if status.battery_band is not None:
        return ('Пусто', 'Низкий', 'Средний', 'Полный')[status.battery_band]
    number = '—' if status.battery is None else str(status.battery)
    if style == 'percent' and status.battery is not None:
        number += '%'
    return number + (' ⚡' if status.charging is True else '')


def battery_color(status, theme):
    if status.charging is True:
        return QColor('#34c759')
    if status.battery_band in (0, 1) or status.battery is not None and status.battery <= 20:
        return QColor('#ff6464')
    return theme.P('text')


class DevicePanel(QWidget):
    def __init__(self, owner, service=None):
        super().__init__(owner, Qt.WindowType.Tool)
        self.owner = owner
        self.service = service or DeviceService()
        self.attached = True
        self._enabled = False
        self._drag = None
        self._anchor = None
        self._anchor_screen = None
        self._signature = None
        self._topmost = None
        self._appear = 0.
        self._content_revision = None
        self.animating = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle('h1r0 wave · Заряд устройств')
        self.setMouseTracking(True)

    def statuses(self):
        return tuple(s for s in self.service.snapshot if self.owner.cfg.get('device_' + s.kind, True))

    def sync(self):
        w, cfg = self.owner, self.owner.cfg
        enabled = bool(cfg.get('devices_enabled'))
        self.service.set_preferences({k:cfg.get('device_'+k+'_id','') for k in ('mouse','keyboard','headset')})
        if enabled and not self._enabled:
            self.attached = True
        self._enabled = enabled
        visible = enabled and w.isVisible() and not w.isMinimized() and not w.hidden_by_user and not w.closing
        self.service.set_enabled(visible)
        if not visible:
            self.animating = False
            self.hide()
            return
        topmost = (cfg['topmost'], bool(cfg.get('click_through')))
        if self._topmost != topmost:
            flags = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                     Qt.WindowType.WindowDoesNotAcceptFocus)
            if topmost[0]:
                flags |= Qt.WindowType.WindowStaysOnTopHint
            if topmost[1]:
                flags |= Qt.WindowType.WindowTransparentForInput
            self.setWindowFlags(flags)
            self._topmost = topmost
        screen = w._selected_screen() if self.attached else self._anchor_screen
        if screen not in QGuiApplication.screens():
            screen = None
        if screen is None:
            screen = w._selected_screen()
        if screen is None:
            return
        area = screen.availableGeometry()
        statuses = self.statuses()
        has_additional = any(s.kind in ('other', 'controller') for s in statuses)
        height = max(w.height(), round((12 + 37 * len(statuses)) * w.sc)) if has_additional else w.height()
        size = (round(126 * w.sc), min(height, area.height()))
        if self.attached:
            rect = QRect(*adjacent_rect(w.geometry().getRect(), size, area.getRect(), round(10 * w.sc)))
        else:
            if self._anchor is None or self._drag is not None:
                self._anchor = companion_anchor(self.geometry().getRect(),area.getRect())
            rect = QRect(*companion_rect(self._anchor,size,area.getRect()))
        if self.geometry() != rect:
            self.setGeometry(rect)
        if not self.isVisible():
            self._appear = time.monotonic()
            self.show()
        revision = (self.service.revision, cfg.get('battery_style'))
        if revision != self._content_revision:
            self._content_revision = revision
            self._appear = time.monotonic()
        duration = {'smooth':.18,'spring':.24,'minimal':.07}.get(cfg.get('animation_profile'),.18)
        progress = min(1., (time.monotonic()-self._appear)/duration)
        self.animating = progress < 1.
        opacity = max(0,w.alpha) * (.65+.35*progress*progress*(3-2*progress))
        if abs(self.windowOpacity() - opacity) > .004:
            self.setWindowOpacity(opacity)
        colors = tuple(round(v, 1) for values in w.theme.cur.values() for v in values)
        signature = (self.service.revision, self.size().toTuple(), w.sc, cfg.get('battery_style'),
                     tuple(cfg.get('device_' + k) for k in ('mouse', 'keyboard', 'headset')),
                     colors, round(w.theme.lt, 3))
        if signature != self._signature:
            if w.settings_open:
                w.dirty=True
            self._signature = signature
            self.setToolTip('\n\n'.join(f'{s.name}\n{s.label} · {battery_text(s, "percent")}\n{s.note}\n{s.provider}'.strip()
                                         for s in self.statuses()) + '\n\nПКМ — переместить панель')
            self.update()

    def shutdown(self):
        self.hide()
        self.service.stop()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self._drag = event.globalPosition().toPoint() - self.pos()
            self.attached = False
            self._anchor_screen = QGuiApplication.screenAt(self.geometry().center())
            self._anchor = None
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag is not None:
            pos = event.globalPosition().toPoint() - self._drag
            screen = QGuiApplication.screenAt(event.globalPosition().toPoint())
            if screen:
                self._anchor_screen = screen
                a = screen.availableGeometry()
                pos.setX(max(a.left(), min(pos.x(), a.right() + 1 - self.width())))
                pos.setY(max(a.top(), min(pos.y(), a.bottom() + 1 - self.height())))
            self.move(pos)
            if screen:self._anchor=companion_anchor(self.geometry().getRect(),screen.availableGeometry().getRect())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self._drag = None
            if self._anchor_screen:
                self._anchor=companion_anchor(self.geometry().getRect(),self._anchor_screen.availableGeometry().getRect())

    @staticmethod
    def icon(p, kind, x, y, color):
        p.save()
        p.translate(x, y)
        p.setPen(QPen(color, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if kind == 'mouse':
            p.drawRoundedRect(QRectF(-8, -12, 16, 24), 7, 7)
            p.drawLine(QPointF(0, -8), QPointF(0, -3))
        elif kind == 'keyboard':
            p.drawRoundedRect(QRectF(-14, -9, 28, 18), 3, 3)
            for yy in (-4, 1):
                for xx in (-9, -3, 3, 9):
                    p.drawPoint(QPointF(xx, yy))
            p.drawLine(QPointF(-6, 5), QPointF(6, 5))
        elif kind == 'controller':
            p.drawRoundedRect(QRectF(-13, -7, 26, 14), 5, 5)
            p.drawLine(QPointF(-9, 0), QPointF(-3, 0))
            p.drawLine(QPointF(-6, -3), QPointF(-6, 3))
            p.drawPoint(QPointF(5, -2))
            p.drawPoint(QPointF(8, 2))
        elif kind == 'other':
            p.drawRoundedRect(QRectF(-10, -8, 19, 16), 3, 3)
            p.drawLine(QPointF(11, -3), QPointF(11, 3))
        else:
            path = QPainterPath(QPointF(-11, 3))
            path.cubicTo(-11, -16, 11, -16, 11, 3)
            p.drawPath(path)
            p.drawRoundedRect(QRectF(-13, 0, 6, 11), 2, 2)
            p.drawRoundedRect(QRectF(7, 0, 6, 11), 2, 2)
        p.restore()

    def draw_battery(self, p, status, x, y, width=66):
        w, th = self.owner, self.owner.theme
        style = w.cfg.get('battery_style', 'both')
        color = battery_color(status, th)
        def label(text, center, ink):
            bolt = status.charging is True
            text = text.replace(' ⚡', '').replace('⚡', '')
            total = w.fonts.fm(w.fonts.row).horizontalAdvance(text) + (12 if bolt else 0)
            start = center - total / 2
            if text:
                w.fonts.text(p, text, start, y, w.fonts.row, ink)
            if bolt:
                bx = start + total - 9
                path = QPainterPath(QPointF(bx + 6, y - 8))
                for xx, yy in ((0, 1), (4, 1), (2, 8), (10, -2), (6, -2)):
                    path.lineTo(bx + xx, y + yy)
                path.closeSubpath()
                p.fillPath(path, ink)
        if style == 'percent' or status.battery_band is not None:
            label(battery_text(status, style), x + width/2, color)
            return
        body = QRectF(x, y - 12, width - 4, 24)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(th.P('track'))
        p.drawRoundedRect(body, 8, 8)
        p.setBrush(th.P('sub'))
        p.drawRoundedRect(QRectF(x + width - 2, y - 4, 2, 8), 1, 1)
        clip = QPainterPath()
        clip.addRoundedRect(body, 8, 8)
        p.save()
        p.setClipPath(clip, Qt.ClipOperation.IntersectClip)
        p.setBrush(color)
        level = status.battery
        filled = body.width() * (level or 0) / 100
        if level is not None:
            p.drawRect(QRectF(x, y - 12, filled, 24))
        text = battery_text(status, style) if style == 'both' or level is None else ('⚡' if status.charging is True else '')
        if text:
            # Draw the same glyphs with opposite contrast on each side of the fill.
            label(text, body.center().x(), th.P('text'))
            p.setClipRect(QRectF(x, y - 12, filled, 24), Qt.ClipOperation.IntersectClip)
            label(text, body.center().x(), QColor('#102316') if status.charging else th.P('playicon'))
        p.restore()

    def paintEvent(self, event):
        w, th = self.owner, self.owner.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(w.sc, w.sc)
        width, height = self.width()/w.sc, self.height()/w.sc
        rect = QRectF(.5, .5, width - 1, height - 1)
        gradient = QLinearGradient(0, 0, width, height)
        gradient.setColorAt(0, qc(th.cur['tl']))
        gradient.setColorAt(1, qc(th.cur['br']))
        p.setBrush(gradient)
        p.setPen(QPen(th.P('border'), 1))
        p.drawRoundedRect(rect, 18, 18)
        statuses = self.statuses()
        if not statuses:
            w.fonts.text(p, 'Выберите', width/2, height/2 - 7, w.fonts.small, th.P('sub'), center=True)
            w.fonts.text(p, 'устройства', width/2, height/2 + 7, w.fonts.small, th.P('sub'), center=True)
        if any(s.kind in ('other', 'controller') for s in statuses):
            # Keep rows readable on small displays; the tooltip lists every device.
            statuses = statuses[:max(1, int((height - 12) / 32))]
        row_h = (height - 12) / max(1, len(statuses))
        for i, status in enumerate(statuses):
            cy = 6 + row_h * (i + .5)
            if row_h >= 76:
                self.icon(p, status.kind, width/2, cy - 26, th.P('text'))
                self.draw_battery(p, status, (width - 66)/2, cy + 4)
                w.fonts.text(p, status.label, width/2, cy + 29, w.fonts.small, th.P('sub'), center=True)
            else:
                self.icon(p, status.kind, 26, cy - (7 if row_h >= 47 else 0), th.P('text'))
                self.draw_battery(p, status, 48, cy - (7 if row_h >= 47 else 0))
                if row_h >= 47:
                    w.fonts.text(p, status.label, width/2, cy + 16, w.fonts.small, th.P('sub'), center=True)
            if i < len(statuses) - 1 and row_h >= 47:
                p.setPen(QPen(th.P('border'), 1))
                p.drawLine(QPointF(15, 6 + row_h * (i + 1)), QPointF(width - 15, 6 + row_h * (i + 1)))
        p.end()
