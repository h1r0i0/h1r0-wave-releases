"""Хранение настроек в %APPDATA%\\MiniPlayer и автозапуск."""
import json
import os
import sys
import colorsys
import tempfile
import time

from .config import APP_NAME, DEFAULTS

_APPDATA = os.environ.get("APPDATA") or os.path.expanduser("~")
CFG_DIR = os.path.join(_APPDATA, APP_NAME)
CFG_FILE = os.path.join(CFG_DIR, "settings.json")
HISTORY_FILE = os.path.join(CFG_DIR, "history.json")
LEGACY_DIR = os.path.join(_APPDATA, "MiniPlayer")      # старое название
LEGACY_NAME = "MiniPlayer"
_history_cache = None
_history_checked = 0.


def load_settings():
    cfg = dict(DEFAULTS)
    path = CFG_FILE
    if not os.path.exists(path):                           # переносим настройки из старой папки
        old = os.path.join(LEGACY_DIR, "settings.json")
        if os.path.exists(old):
            path = old
    try:
        with open(path, "r", encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            for k in DEFAULTS:
                if k in saved:
                    cfg[k] = saved[k]
            # Bring forward h1r0 settings from the previous MUPP-based build.
            if "alpha_e" not in saved and "opacity" in saved:
                cfg["alpha_e"] = saved["opacity"]
            if "alpha_c" not in saved and "collapsed_opacity" in saved:
                cfg["alpha_c"] = saved["collapsed_opacity"]
            if "bg_alpha" not in saved and "background_opacity" in saved:
                cfg["bg_alpha"] = saved["background_opacity"]
            if "dynamic" not in saved and "colors_from_cover" in saved:
                cfg["dynamic"] = bool(saved["colors_from_cover"])
            accent = cfg.get("accent")
            if isinstance(accent, str) and accent.startswith("#"):
                try:
                    r, g, b = (int(accent[i:i + 2], 16) / 255 for i in (1, 3, 5))
                    hue = colorsys.rgb_to_hsv(r, g, b)[0]
                    from .config import ACCENTS as HUES
                    cfg["accent"] = min(range(len(HUES)), key=lambda i: min((HUES[i] - hue) % 1, (hue - HUES[i]) % 1))
                except Exception:
                    cfg["accent"] = DEFAULTS["accent"]
    except Exception:
        pass
    return cfg


def save_settings(cfg):
    temp = None
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        # Close the complete file before replacing the profile on Windows.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=CFG_DIR,
                                         prefix="settings-", suffix=".tmp", delete=False) as f:
            temp = f.name
            json.dump(cfg, f, ensure_ascii=False)
        os.replace(temp, CFG_FILE)
        temp = None
    except Exception:
        pass
    finally:
        if temp is not None:
            try:
                os.unlink(temp)
            except OSError:
                pass


def load_history():
    global _history_cache, _history_checked
    now = time.monotonic()
    cached = _history_cache
    if cached and cached[0] == HISTORY_FILE and now - _history_checked < .5:
        return [dict(row) for row in cached[2]]
    _history_checked = now
    try:
        stat = os.stat(HISTORY_FILE)
        stamp = (stat.st_mtime_ns, stat.st_size)
        if cached and cached[:2] == (HISTORY_FILE, stamp):
            return [dict(row) for row in cached[2]]
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            rows = json.load(f)
        rows = [row for row in rows if isinstance(row, dict) and row.get("title") and row.get("app_id")][:100]
        _history_cache = (HISTORY_FILE, stamp, rows)
        return [dict(row) for row in rows]
    except Exception:
        _history_cache = (HISTORY_FILE, None, [])
        return []


def remember_history_uri(event_id, uri):
    from .core.history_links import valid_uri
    if not valid_uri(uri):
        return
    rows = load_history()
    for row in rows:
        if row.get('event_id') == event_id and row.get('uri') != uri:
            row['uri'] = uri
            _save_history(rows)
            break


def _save_history(rows):
    global _history_cache
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        temp = HISTORY_FILE + '.tmp'
        with open(temp, 'w', encoding='utf-8') as f:
            json.dump(rows[:100], f, ensure_ascii=False, indent=2)
        os.replace(temp, HISTORY_FILE)
        _history_cache = None
    except OSError:
        pass


def add_history(artist, title, app_id):
    title = str(title or "").strip()
    if not title:
        return
    try:
        from .core.state import state
        source = next((s.get("label", "") for s in state["sources"] if s.get("id") == app_id), "")
    except Exception:
        source = ""
    app_id = str(app_id or "").strip()
    if not app_id:
        return
    item = {"event_id": str(time.time_ns()), "artist": str(artist or "").strip(), "title": title,
            "app_id": app_id, "source_label": source}
    rows = load_history()
    previous = next((r for r in rows if all(r.get(k) == item[k] for k in ('app_id', 'title', 'artist'))), {})
    if previous.get('uri'):
        item['uri'] = previous['uri']
    rows.insert(0, item)
    _save_history(rows)


def set_autostart(on):
    """Добавляет/убирает запись в HKCU\\...\\Run (работает на Windows 10 и 11)."""
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                             winreg.KEY_SET_VALUE)
        try:                                                # убираем запись под старым названием
            winreg.DeleteValue(key, LEGACY_NAME)
        except FileNotFoundError:
            pass
        if on:
            if getattr(sys, "frozen", False):
                cmdline = f'"{sys.executable}"'
            else:
                py = sys.executable
                if py.lower().endswith("python.exe"):
                    py = py[:-10] + "pythonw.exe"
                cmdline = f'"{py}" "{os.path.abspath(sys.argv[0])}"'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmdline)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception:
        pass
