"""Шрифты и вывод текста по центру линии."""
from PySide6.QtCore import QPointF
from PySide6.QtGui import QFont, QFontMetrics

FONT = "Segoe UI"     # есть и в Windows 10, и в Windows 11


class Fonts:
    def __init__(self):
        self.artist = self._mk(12)
        self.title = self._mk(17, True)
        self.small = self._mk(10)
        self.chip = self._mk(11)
        self.note = self._mk(24)
        self.row = self._mk(12)
        self._fm = {id(f): QFontMetrics(f) for f in
                    (self.artist, self.title, self.small, self.chip, self.note, self.row)}
        # Resolve lazy Windows font/fallback loading before an interactive window
        # is visible, not inside the first animated paint.
        for metrics in self._fm.values():
            metrics.horizontalAdvance('h1r0 wave АБВ 00:00 ♪♫')

    @staticmethod
    def _mk(px, bold=False):
        f = QFont(FONT)
        f.setPixelSize(px)
        f.setBold(bold)
        return f

    def make(self, px, bold=False):
        """Новый шрифт, зарегистрированный для fm() и text()."""
        f = self._mk(px, bold)
        self._fm[id(f)] = QFontMetrics(f)
        return f

    def fm(self, font):
        return self._fm[id(font)]

    def text(self, p, text, x, cy, font, color, right=False, center=False):
        """Рисует текст так, чтобы его середина была на высоте cy."""
        fm = self._fm[id(font)]
        base = cy + (fm.ascent() - fm.descent()) / 2.0
        w = fm.horizontalAdvance(text)
        if right:
            x -= w
        elif center:
            x -= w / 2.0
        p.setFont(font)
        p.setPen(color)
        p.drawText(QPointF(x, base), text)
