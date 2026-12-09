"""Цвета: палитра тёмной/светлой темы, градиент под обложку, акцент."""
import colorsys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from ..config import ACCENTS
from . import anim

# палитра: (тёмная тема, светлая тема), RGBA
PAL = {
    "text":     ([255, 255, 255, 255], [28, 28, 36, 255]),
    "sub":      ([204, 206, 220, 255], [86, 88, 104, 255]),
    "icon":     ([208, 208, 220, 255], [72, 74, 92, 255]),
    "icon_h":   ([255, 255, 255, 255], [16, 16, 24, 255]),
    "track":    ([255, 255, 255, 60], [0, 0, 0, 46]),
    "knob":     ([255, 255, 255, 255], [32, 32, 42, 255]),
    "border":   ([255, 255, 255, 46], [0, 0, 0, 42]),
    "chip":     ([255, 255, 255, 22], [0, 0, 0, 16]),
    "chip_h":   ([255, 255, 255, 42], [0, 0, 0, 30]),
    "chip_sel": ([255, 255, 255, 66], [0, 0, 0, 46]),
    "dot_off":  ([255, 255, 255, 90], [0, 0, 0, 70]),
    "dot_on":   ([255, 255, 255, 235], [20, 20, 28, 235]),
    "hov":      ([255, 255, 255, 255], [0, 0, 0, 255]),
    "playicon": ([21, 21, 27, 255], [255, 255, 255, 255]),
    "note":     ([224, 224, 236, 255], [90, 92, 108, 255]),
    "grey":     ([120, 120, 130, 255], [150, 150, 160, 255]),
}
WHITE = [255.0, 255.0, 255.0]
RED = [255.0, 107.0, 107.0]


def hsv(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return [r * 255, g * 255, b * 255]


def mixc(a, b, t):
    t = max(0.0, min(1.0, t))
    return [a[i] + (b[i] - a[i]) * t for i in range(3)]


def qc(c, a=255):
    def cl(x):
        return int(max(0, min(255, x)))
    return QColor(cl(c[0]), cl(c[1]), cl(c[2]), cl(a))


def dominant(img):
    """(оттенок, насыщенность) самого «цветного» тона обложки (QImage)."""
    sm = img.scaled(24, 24, Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation)
    sr = sg = sb = sw = ssum = 0.0
    for y in range(24):
        for x in range(24):
            c = sm.pixelColor(x, y)
            r, g, b = c.red(), c.green(), c.blue()
            _, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            w = s * s * (0.2 + v) + 0.02
            sr += r * w
            sg += g * w
            sb += b * w
            sw += w
            ssum += s
    h, s, _ = colorsys.rgb_to_hsv(sr / sw / 255, sg / sw / 255, sb / sw / 255)
    if ssum / 576 < 0.1:          # почти чёрно-белая обложка
        return h, s * 0.5
    return h, min(1.0, max(0.5, s * 1.25))


class Theme:
    """Текущие цвета карточки; плавно перетекают к целевым (смена трека, темы, настроек)."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.hs = (0.62, 0.65)                 # оттенок/насыщенность от обложки
        self.lt = 1.0 if cfg["theme"] == "light" else 0.0     # 0 — тёмная, 1 — светлая
        self.tgt = {}
        self.cur = {}
        self._cache = {}
        self._cache_lt = None
        self.refresh()
        self.cur = {k: list(v) for k, v in self.tgt.items()}

    def set_hs(self, h, s):
        self.hs = (h, s)
        self.refresh()

    def refresh(self):
        h, s = self.hs
        if not self.cfg["dynamic"]:
            h, s = ACCENTS[int(self.cfg["accent"]) % len(ACCENTS)], 0.65
        if self.cfg["theme"] == "light":
            self.tgt = {
                "tl": hsv(h, s * 0.30, 0.97),
                "br": hsv(h + 0.07, s * 0.22, 0.90),
                "acc": hsv(h, min(0.9, 0.45 + 0.5 * s), 0.82),
            }
        else:
            gray = s < 0.12
            self.tgt = {
                "tl": hsv(h, s * 0.9, 0.36 if gray else 0.52),
                "br": hsv(h + 0.07, s * 0.8, 0.14),
                "acc": hsv(h, min(0.8, 0.2 + 0.6 * s), 1.0),
            }

    def step(self):
        """Один шаг плавного перехода. True — цвета ещё меняются (нужна перерисовка)."""
        moved = False
        target_lt = 1.0 if self.cfg["theme"] == "light" else 0.0
        if abs(self.lt - target_lt) > 0.002:
            self.lt = anim.lerp_to(self.lt, target_lt, 7)
            moved = True
        elif self.lt != target_lt:
            self.lt = target_lt
            moved = True
        for name in ("tl", "br", "acc"):
            cur, tgt = self.cur[name], self.tgt[name]
            for i in range(3):
                d = tgt[i] - cur[i]
                if abs(d) > 0.4:
                    cur[i] = anim.lerp_to(cur[i], tgt[i], 4.5)
                    moved = True
                elif d:
                    cur[i] = tgt[i]
                    moved = True
        return moved

    # --- палитра ---
    def rgb(self, name):
        a, b = PAL[name]
        t = self.lt
        return [a[i] + (b[i] - a[i]) * t for i in range(3)]

    def P(self, name, mul=1.0):
        """QColor из палитры для текущей темы (mul — множитель прозрачности)."""
        if self._cache_lt != self.lt:
            self._cache.clear()
            self._cache_lt = self.lt
        if mul == 1.0:
            c = self._cache.get(name)
            if c is not None:
                return c
        a, b = PAL[name]
        t = self.lt
        v = [a[i] + (b[i] - a[i]) * t for i in range(4)]
        col = QColor(int(v[0]), int(v[1]), int(v[2]), int(max(0, min(255, v[3] * mul))))
        if mul == 1.0:
            self._cache[name] = col
        return col
