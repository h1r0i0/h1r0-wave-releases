"""Bounded diagnostic log in %APPDATA%/h1r0 wave; no exception values or locals."""
import os
import sys
import threading
import time
import traceback

from .settings import CFG_DIR

LOG_FILE = os.path.join(CFG_DIR, "error.log")
_recent = {}
_lock = threading.RLock()


def _write(text):
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        with _lock:
            if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 200_000:
                os.replace(LOG_FILE, LOG_FILE+'.1')
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {text[:16000]}\n")
    except Exception:
        pass


def _exception(tag, exc_type, tb):
    # Exception messages/locals can contain track titles, URLs, tokens and paths.
    frames = traceback.extract_tb(tb)
    text = '\n'.join(f'{os.path.basename(f.filename)}:{f.lineno} in {f.name}' for f in frames)
    text = f'{tag}: {exc_type.__name__}\n{text}'
    _limited(text, text)


def _limited(key, text):
    now=time.monotonic()
    with _lock:
        if now-_recent.get(key,-1e9)<30:return
        if len(_recent)>=64:_recent.pop(next(iter(_recent)))
        _recent[key]=now
    _write(text)


def log_exc(tag=""):
    exc_type, _, tb = sys.exc_info()
    if exc_type is not None:_exception(tag, exc_type, tb)


def log_slow(tag, elapsed):
    # A 35 ms UI callback is a hitch even in a high-FPS game.
    # Repeated identical events are rate-limited by _limited (30s).
    threshold = .035 if tag in ('UI tick', 'UI paint') else .1
    if elapsed >= threshold:
        _limited(('slow', tag), f'{tag}: slow callback {elapsed*1000:.0f} ms')


def install():
    """Ловит все необработанные ошибки (основной и фоновые потоки) в тот же журнал."""
    def hook(exc_type, exc, tb):
        _exception('Unhandled', exc_type, tb)

    sys.excepthook = hook
    threading.excepthook = lambda a: hook(a.exc_type, a.exc_value, a.exc_traceback)
