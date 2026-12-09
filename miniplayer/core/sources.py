"""Источники звука: порядок (музыка → браузеры → остальное) и человеческие названия."""
from ..utils import norm
from .state import state

BROWSERS = ("chrome", "msedge", "firefox", "opera", "brave", "vivaldi", "browser")
MUSIC = ("music", "музык", "spotify", "itunes", "deezer", "tidal", "aimp",
         "foobar", "musicbee", "winamp", "zvuk", "звук")
LABELS = [("yandexbrowser", "Яндекс Браузер"), ("msedge", "Edge"), ("chrome", "Chrome"),
          ("firefox", "Firefox"), ("opera", "Opera"), ("brave", "Brave"),
          ("vivaldi", "Vivaldi"), ("spotify", "Spotify"), ("deezer", "Deezer"),
          ("tidal", "Tidal"), ("itunes", "iTunes"), ("vlc", "VLC")]


def rank(aid):
    """0 — музыкальные плееры, 1 — браузеры (YouTube и т.п.), 2 — всё остальное."""
    n = norm(aid)
    if any(b in n for b in BROWSERS):
        return 1
    if any(m in n for m in MUSIC):
        return 0
    return 2


def browser_family(aid):
    n=norm(aid)
    return next((b for b in BROWSERS if b in n),None)


def service_name(hint):
    """Only explicit service metadata; never guess from an artist or song title."""
    aliases={'яндексмузыка':'Яндекс Музыка','yandexmusic':'Яндекс Музыка',
             'musicyandexru':'Яндекс Музыка','musicyandexcom':'Яндекс Музыка',
             'spotify':'Spotify','openspotifycom':'Spotify','vkмузыка':'VK Музыка',
             'vkmusic':'VK Музыка','vkcommusic':'VK Музыка'}
    return aliases.get(norm(str(hint or '')),'')


def label(aid, hint=''):
    n = norm(aid)
    if ("yandex" in n or "яндекс" in n) and ("music" in n or "музык" in n):
        return "Яндекс Музыка"
    for key, name in LABELS:
        if key in n:
            service=service_name(hint)
            return service+' · '+name if service and browser_family(aid) else name
    base = (aid or "").split("!")[-1].replace(".exe", "").strip() or "Источник"
    return base[:1].upper() + base[1:]


def order_sessions(sessions):
    """[(id, session)] без дублей, отсортировано по приоритету."""
    seen, items = set(), []
    for i, s in enumerate(sessions):
        try:
            aid = s.source_app_user_model_id or ""
        except Exception:
            continue
        if aid in seen:
            continue
        seen.add(aid)
        items.append((rank(aid), i, aid, s))
    items.sort(key=lambda t: (t[0], t[1]))
    return [(a, s) for _, _, a, s in items]


def choose(items):
    """Выбранный пользователем источник, а если его нет — первый по приоритету."""
    if not items:
        return None
    for a, s in items:
        if a == state["pref"]:
            return a, s
    return items[0]
