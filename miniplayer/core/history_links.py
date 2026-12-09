"""Exact catalogue links, resolved only on a history click. No queue walking."""
import json
import os
import re
import time
import unicodedata
from urllib.parse import urlencode
from urllib.request import Request, urlopen

_cache = {}


def normalized(value):
    return ' '.join(unicodedata.normalize('NFKC', str(value or '')).casefold().split())


def valid_uri(uri):
    return isinstance(uri, str) and bool(re.fullmatch(
        r'(?:yandexmusic://album/\d+/track/\d+|https://music\.yandex\.ru/album/\d+/track/\d+|'
        r'spotify:track:[A-Za-z0-9]{22}|https://open\.spotify\.com/track/[A-Za-z0-9]{22})', uri))


def exact_yandex_track(rows, title, artist):
    matches = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        full_title = str(row.get('title') or '')
        if row.get('version'):
            full_title += ' (' + str(row['version']) + ')'
        names = [normalized(a.get('name')) for a in row.get('artists', []) if isinstance(a, dict)]
        if normalized(full_title) != normalized(title) or not names:
            continue
        expected = normalized(artist)
        if expected not in {', '.join(names), ' & '.join(names), '; '.join(names)}:
            continue
        track = str(row.get('id') or '')
        albums = row.get('albums') or []
        album = str(albums[0].get('id') or '') if albums and isinstance(albums[0], dict) else ''
        if track.isdecimal() and album.isdecimal():
            matches[track] = (album, track)
    return next(iter(matches.values())) if len(matches) == 1 else None


def resolve(row):
    saved = row.get('uri')
    if valid_uri(saved):
        return saved
    identity = normalized(str(row.get('app_id', '')) + ' ' + str(row.get('source_label', '')))
    if not any(s in identity for s in ('yandexmusic', 'яндексмузыка', 'яндекс музыка', 'yandex music')):
        return None
    title, artist = row.get('title', ''), row.get('artist', '')
    key = (identity, normalized(title), normalized(artist))
    cached = _cache.get(key)
    if cached and time.monotonic() < cached[0]:
        return cached[1]
    uri = None
    try:
        query = urlencode({'type': 'track', 'page': 0, 'text': f'{artist} {title}'})
        request = Request('https://api.music.yandex.net/search?' + query,
                          headers={'User-Agent': 'h1r0-wave/1.0', 'Accept': 'application/json'})
        with urlopen(request, timeout=4) as response:
            raw = response.read(2_000_001)
        if len(raw) <= 2_000_000:
            rows = json.loads(raw).get('result', {}).get('tracks', {}).get('results', [])
            match = exact_yandex_track(rows, title, artist)
            if match:
                album, track = match
                browser = any(s in identity for s in ('chrome', 'edge', 'firefox', 'opera', 'browser'))
                prefix = 'https://music.yandex.ru/' if browser else 'yandexmusic://'
                uri = f'{prefix}album/{album}/track/{track}'
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    if len(_cache) >= 100:
        _cache.pop(next(iter(_cache)))
    _cache[key] = (time.monotonic() + (3600 if uri else 60), uri)
    return uri


def open_track(uri):
    if not valid_uri(uri):
        return False
    try:
        os.startfile(uri)
        return True
    except OSError:
        return False
