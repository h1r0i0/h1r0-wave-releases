"""Общее состояние: его пишет поток опроса Windows, читает интерфейс."""
import time

state = {
    "artist": "", "title": "", "playing": False,
    "position": 0.0, "duration": 0.0, "stamp": time.perf_counter(),
    "hold": 0.0,            # до этого момента позиции из Windows игнорируем (после перемотки)
    "app": "",              # id выбранного источника
    "sel": "",              # то же, для подсветки в интерфейсе
    "pref": None,           # источник, выбранный пользователем
    "sources": [],          # [{"id", "label", "playing"}] в порядке приоритета
    "cover": None, "cover_ver": 0,
    "fast": False,          # окно развёрнуто: опрашиваем Windows чаще
    "history_navigation": {"revision": 0, "status": "", "title": "", "artist": ""},
}

# якорь позиции трека (многие плееры обновляют таймлайн только при паузе/перемотке)
pst = {"key": None, "tries": 0, "ok": False, "rep": None, "pos": 0.0, "t": 0.0, "pl": None}
