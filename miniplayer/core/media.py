"""Чтение и управление медиа-сессиями Windows (работает в отдельном потоке с asyncio)."""
import asyncio
import threading
import time
from datetime import datetime, timezone

from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as MediaManager,
)
from winrt.windows.storage.streams import Buffer, DataReader, InputStreamOptions

from ..log import log_exc
from .sources import choose, label, order_sessions, service_name
from .state import pst, state

_loop = asyncio.new_event_loop()
_wake = None
_thread = None
_stopping = False
POLL_FAST, POLL_SLOW = 0.5, 1.2     # секунды: окно развёрнуто / свёрнуто


def _report_age(lu):
    """Сколько секунд прошло с момента, когда плеер последний раз сообщил позицию."""
    try:
        now = datetime.now(timezone.utc)
        if lu.tzinfo is None:
            now = now.replace(tzinfo=None)
        age = (now - lu).total_seconds()
        if 0 <= age < 6 * 3600:
            return age
    except Exception:
        pass
    return 0.0


async def _read_thumbnail(ref):
    stream = await ref.open_read_async()
    try:
        size = int(stream.size)
        if size <= 0 or size > 10_000_000:
            return None
        buf = Buffer(size)
        await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
        reader = DataReader.from_buffer(buf)
        data = bytearray(reader.unconsumed_buffer_length)
        reader.read_bytes(data)
        return bytes(data)
    finally:
        try:
            stream.close()
        except Exception:
            pass


async def _poll_once():
    mgr = await MediaManager.request_async()
    items = order_sessions(list(mgr.get_sessions()))

    srcs = []
    for aid, s in items:
        try:
            playing = s.get_playback_info().playback_status == 4
        except Exception:
            playing = False
        srcs.append({"id": aid, "label": label(aid), "playing": playing})
    state["sources"] = srcs

    ch = choose(items)
    if ch is None:
        state.update(artist="", title="Нет активного плеера", playing=False,
                     position=0.0, duration=0.0, app="", sel="")
        key = ("", "", "none")
        if pst["key"] != key:
            pst["key"] = key
            state["cover"] = None
            state["cover_ver"] += 1
        return

    aid, s = ch
    props = await s.try_get_media_properties_async()
    tl = s.get_timeline_properties()
    artist, title = props.artist or "", props.title or ""
    hint=service_name(getattr(props,'subtitle',''))
    for source in srcs:
        if source['id']==aid:source['label']=label(aid,hint)
    state['source_hint']=hint
    playing = s.get_playback_info().playback_status == 4

    state["app"] = aid
    state["sel"] = aid
    state["playing"] = playing
    state["duration"] = (tl.end_time - tl.start_time).total_seconds()
    state["artist"], state["title"] = artist, title

    key = (aid, artist, title)
    if key != pst["key"]:
        pst.update(key=key, tries=0, ok=False, rep=None)
        state["cover"] = None
        state["cover_ver"] += 1

    # Позицию ведём сами: запоминаем «якорь» и дальше считаем время, пока плеер не пришлёт новую.
    now_p = time.perf_counter()
    pos = tl.position.total_seconds()
    lu = tl.last_updated_time
    if pst["pl"] is not None and playing != pst["pl"]:
        pst["pos"] += (now_p - pst["t"]) if pst["pl"] else 0.0
        pst["t"] = now_p
    pst["pl"] = playing
    rep = (round(pos, 2), lu)
    if rep != pst["rep"]:                      # плеер прислал новую позицию
        pst["rep"] = rep
        pst["pos"] = pos + (_report_age(lu) if playing else 0.0)
        pst["t"] = now_p
    est = pst["pos"] + ((now_p - pst["t"]) if playing else 0.0)
    if state["duration"] > 0:
        est = min(est, state["duration"])
    if now_p >= state["hold"]:
        state["position"] = est
        state["stamp"] = now_p

    # обложка иногда приходит с задержкой, поэтому пробуем несколько раз (только для нового трека)
    if not pst["ok"] and pst["tries"] < 10:
        pst["tries"] += 1
        if props.thumbnail:
            try:
                data = await _read_thumbnail(props.thumbnail)
            except Exception:
                data = None
            if data:
                pst["ok"] = True
                state["cover"] = data
                state["cover_ver"] += 1


async def _poll_loop():
    global _wake
    _wake = asyncio.Event()
    while True:
        try:
            await _poll_once()
        except Exception:
            log_exc("poll")
        try:
            await asyncio.wait_for(_wake.wait(), POLL_FAST if state["fast"] else POLL_SLOW)
        except asyncio.TimeoutError:
            pass
        _wake.clear()


def wake():
    """Просит поток опроса обновить данные прямо сейчас (можно звать из любого потока)."""
    if _stopping or _loop.is_closed():
        return
    def _set():
        if _wake is not None:
            _wake.set()
    try:
        _loop.call_soon_threadsafe(_set)
    except RuntimeError:
        pass


async def _cmd(name, arg=None):
    mgr = await MediaManager.request_async()
    ch = choose(order_sessions(list(mgr.get_sessions())))
    if not ch:
        return
    s = ch[1]
    if name == "play":
        await s.try_toggle_play_pause_async()
    elif name == "next":
        await s.try_skip_next_async()
    elif name == "prev":
        await s.try_skip_previous_async()
    elif name == "seek":
        await s.try_change_playback_position_async(int(max(arg, 0) * 10_000_000))
    await asyncio.sleep(0.2)
    if _wake is not None:
        _wake.set()


def _set_history_status(revision, status, title, artist, **extra):
    current = state.get("history_navigation", {})
    if current.get("revision") != revision:
        return False
    state["history_navigation"] = {
        "revision": revision, "status": status, "title": title, "artist": artist, **extra,
    }
    return True


async def _navigate_history(app_id, title, artist, row, revision):
    """Open one exact track link; Windows sessions have no arbitrary queue jump."""
    from . import history_links
    title = str(title or "").strip()
    artist = str(artist or "").strip()

    def matches(props):
        return (str(props.title or "").strip().casefold() == title.casefold()
                and str(props.artist or "").strip().casefold() == artist.casefold())

    try:
        mgr = await MediaManager.request_async()
        sessions = dict(order_sessions(list(mgr.get_sessions())))
        session = sessions.get(app_id)
        try:
            props = await session.try_get_media_properties_async()
            if matches(props):
                ok = await session.try_play_async()
                _set_history_status(revision, "playing" if ok else "error", title, artist)
                return
        except Exception:
            pass
        uri = await asyncio.to_thread(history_links.resolve, row)
        if state.get("history_navigation", {}).get("revision") != revision or _stopping:
            return
        if not uri:
            _set_history_status(revision, "unsupported" if session else "source_missing", title, artist)
            return
        if not history_links.open_track(uri):
            _set_history_status(revision, "error", title, artist)
            return
        extra = {'uri': uri, 'event_id': row.get('event_id')}
        _set_history_status(revision, "opened", title, artist, **extra)
        for _ in range(6):
            await asyncio.sleep(0.5)
            if state.get("history_navigation", {}).get("revision") != revision:
                return
            try:
                session = dict(order_sessions(list(mgr.get_sessions()))).get(app_id)
                props = await session.try_get_media_properties_async()
                if matches(props):
                    ok = await session.try_play_async()
                    _set_history_status(revision, "playing" if ok else "opened", title, artist, **extra)
                    if _wake is not None:
                        _wake.set()
                    return
            except Exception:
                continue
    except Exception:
        log_exc("history-navigation")
        _set_history_status(revision, "error", title, artist)

    if _wake is not None:
        _wake.set()


def send(name, arg=None):
    """Команда выбранному плееру: 'play', 'next', 'prev' или 'seek' (arg — секунды)."""
    _submit(_cmd(name, arg))


def _submit(coroutine):
    """Observe command errors and close unscheduled coroutines during shutdown."""
    from concurrent.futures import CancelledError
    def completed(future):
        try:future.result()
        except CancelledError:pass
        except Exception:log_exc('media-command')
    try:
        if _stopping or not _loop.is_running():
            coroutine.close();return
        asyncio.run_coroutine_threadsafe(coroutine, _loop).add_done_callback(completed)
    except RuntimeError:
        coroutine.close()


def navigate_history(app_id, title, artist, row, revision):
    """Try direct playback without changing unrelated queue entries."""
    _submit(_navigate_history(app_id, title, artist, dict(row), revision))


def _run():
    asyncio.set_event_loop(_loop)
    if _stopping:
        _loop.close()
        return
    _loop.create_task(_poll_loop())
    try:
        _loop.run_forever()
    finally:
        pending = asyncio.all_tasks(_loop)
        for task in pending:
            task.cancel()
        if pending:
            _loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        _loop.close()


def start():
    global _thread
    if _stopping or (_thread is not None and _thread.is_alive()):
        return
    _thread = threading.Thread(target=_run, daemon=True, name="media-poll")
    _thread.start()


def stop(timeout=3.0):
    """Cancel media polling and join its worker before the application exits."""
    global _stopping
    _stopping = True
    thread = _thread
    if thread is not None and not _loop.is_closed():
        def _cancel_tasks():
            for task in asyncio.all_tasks(_loop):
                task.cancel()
            _loop.stop()
        try:
            _loop.call_soon_threadsafe(_cancel_tasks)
        except RuntimeError:
            pass
    if thread is not None and thread is not threading.current_thread():
        thread.join(timeout=max(0.0, float(timeout)))
