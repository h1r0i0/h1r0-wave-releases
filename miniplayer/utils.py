"""Мелкие вспомогательные функции без зависимости от Qt и Windows."""
import re
import zlib


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def norm(s):
    """Нижний регистр, без .exe и знаков: для сравнения имён приложений и треков."""
    s = (s or "").lower().replace(".exe", "")
    return re.sub(r"[^0-9a-zа-яё]", "", s)


def fmt(sec):
    sec = int(max(sec, 0))
    return f"{sec // 60}:{sec % 60:02d}"


def ellipsize(text, fm, maxw):
    """Обрезает текст по ширине и ставит «...» в конце."""
    if fm.horizontalAdvance(text) <= maxw:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if fm.horizontalAdvance(text[:mid].rstrip() + "...") <= maxw:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "..."


def hash_hue(key):
    """Стабильный оттенок из названия трека (если обложки нет)."""
    return (zlib.crc32(("|".join(key)).encode("utf-8")) % 360) / 360.0
