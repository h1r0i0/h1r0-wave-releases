"""Application and tray icon loader with a vector fallback."""
import os
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap, QPolygonF

C1, C2 = QColor(95, 44, 186), QColor(28, 18, 62)  # H1R0 Wave 2.0 fallback palette


def _pixmap(size):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size, size), 0.24 * size, 0.24 * size)
    g = QLinearGradient(QPointF(0, 0), QPointF(size, size))
    g.setColorAt(0.0, C1)
    g.setColorAt(1.0, C2)
    p.fillPath(path, QBrush(g))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255))
    p.drawPolygon(QPolygonF([QPointF(0.39 * size, 0.28 * size), QPointF(0.39 * size, 0.72 * size),
                             QPointF(0.74 * size, 0.50 * size)]))
    p.end()
    return pm


def make_app_icon():
    root = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    artwork = os.path.join(root, "assets", "app_icon.png")
    if os.path.isfile(artwork):
        icon = QIcon(artwork)
        if not icon.isNull():
            return icon
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(_pixmap(s))
    return icon
