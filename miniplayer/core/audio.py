"""Громкость только того приложения, где играет музыка (а не всей системы)."""
import re

from pycaw.pycaw import AudioUtilities

from ..utils import norm
from .state import state
from .sources import browser_family

_vols = []
_app = None
_warned = None
_scope = ''


def current_app():
    return _app


def has_session():
    return bool(_vols)


def volume_notice():
    return 'Громкость всего браузера' if _app==state['app'] and _scope=='browser' else ''


def refresh(app_id=None):
    """Ищет звуковые сессии процессов, которые принадлежат выбранному источнику."""
    global _vols, _app, _warned, _scope
    aumid = state["app"] if app_id is None else app_id
    _app = aumid
    _scope = 'browser' if browser_family(aumid) else ''
    if not aumid:
        _vols = []
        return
    try:
        sessions = AudioUtilities.GetAllSessions()
    except Exception:
        sessions = []

    cand = []
    for ses in sessions:
        try:
            p = ses.Process
            if p is None:
                continue
            name = norm(p.name())
            try:
                path = norm(p.exe())
            except Exception:
                path = ""
            cand.append((ses, name, path))
        except Exception:
            continue

    def pick(tokens):
        return [ses for ses, name, path in cand
                if any(t in name or t in path or (len(name) >= 4 and name in t) for t in tokens)]

    full = norm(aumid)
    toks = {t for t in (norm(x) for x in re.split(r"[!_\\/]", aumid)) if len(t) >= 4}
    if len(full) >= 4:
        toks.add(full)
    browser=browser_family(aumid)
    if browser:
        aliases={'msedge':{'msedge'},'browser':{'browser'},'chrome':{'chrome'},
                 'firefox':{'firefox'},'opera':{'opera'},'brave':{'brave'},'vivaldi':{'vivaldi'}}
        found=[ses for ses,name,path in cand if name in aliases.get(browser,{browser})]
    elif ('yandex' in full or 'яндекс' in full) and ('music' in full or 'музык' in full):
        found=[ses for ses,name,path in cand if name in ('yandexmusic','яндексмузыка')]
    elif 'spotify' in full:
        found=[ses for ses,name,path in cand if name=='spotify']
    else:
        found = pick(toks) if toks else []

    vols = []
    for ses in found:
        try:
            vols.append(ses.SimpleAudioVolume)
        except Exception:
            pass
    _vols = vols

    if not vols and aumid and _warned != aumid:
        _warned = aumid
        print(f"[громкость] не нашёл звуковую сессию для приложения {aumid!r}")
        print("[громкость] процессы со звуком:", sorted({c[1] for c in cand}))


def get_volume():
    vals = []
    for v in _vols:
        try:
            vals.append(float(v.GetMasterVolume()))
        except Exception:
            pass
    return max(vals) if vals else None


def set_volume(frac, app_id=None):
    selected=state['app'] if app_id is None else app_id
    if _app != selected:refresh(selected)
    frac = max(0.0, min(1.0, frac))
    for v in _vols:
        try:
            v.SetMasterVolume(frac, None)
        except Exception:
            pass


def get_mute(app_id=None):
    selected=state['app'] if app_id is None else app_id
    if _app != selected:refresh(selected)
    try:return all(bool(v.GetMute()) for v in _vols) if _vols else None
    except Exception:return None


def toggle_mute(app_id=None):
    """Mute without changing saved volume; roll back partial grouped operations."""
    selected=state['app'] if app_id is None else app_id
    if _app != selected:refresh(selected)
    changed=[]
    try:
        if not _vols:return None
        before=[bool(v.GetMute()) for v in _vols]
        target=not all(before)
        for v,old in zip(_vols,before):
            v.SetMute(target,None);changed.append((v,old))
        return target
    except Exception:
        for v,old in reversed(changed):
            try:v.SetMute(old,None)
            except Exception:pass
        return None


class Service:
    """One COM owner; UI exchanges plain values, never COM pointers or waits."""
    def __init__(self):
        import threading
        self._condition=threading.Condition()
        self._pending={};self._closed=False;self._thread=None
        self._snapshot=('',None,None,False)
        self._serial=0
        self.revision=0

    def _request(self,kind,value=None):
        import threading
        with self._condition:
            if self._closed:return
            app=state['app']
            # Coalesce slider moves/refreshes; changing source discards stale commands.
            if self._pending.get('app')!=app:self._pending={'app':app}
            if kind in ('volume','mute'):self._serial+=1
            self._pending['serial']=self._serial
            self._pending[kind]=value
            if self._thread is None:
                self._thread=threading.Thread(target=self._run,name='h1r0-volume',daemon=True)
                self._thread.start()
            self._condition.notify()

    def _run(self):
        global _vols, _app
        import comtypes
        from ..log import log_exc
        comtypes.CoInitializeEx(0)
        try:
            while True:
                with self._condition:
                    self._condition.wait_for(lambda:self._closed or bool(self._pending))
                    if self._closed:return
                    request,self._pending=self._pending,{}
                selected=request.pop('app')
                try:
                    if _app!=selected or 'refresh' in request:refresh(selected)
                    # Never apply a queued control to a source selected since the click.
                    if state['app']!=selected:continue
                    if 'volume' in request:set_volume(request['volume'],selected)
                    if 'mute' in request:
                        desired=request['mute']
                        if desired is None or get_mute(selected)!=desired:toggle_mute(selected)
                    snapshot=(selected,get_volume(),get_mute(selected),has_session())
                    with self._condition:
                        if not self._closed and state['app']==selected and request['serial']==self._serial:
                            if snapshot!=self._snapshot:self._snapshot=snapshot;self.revision+=1
                except Exception:
                    log_exc('audio-worker')
        finally:
            _vols=[];_app=None
            comtypes.CoUninitialize()

    def current_app(self):return self._snapshot[0]
    def has_session(self):return self._snapshot[0]==state['app'] and self._snapshot[3]
    def refresh(self):self._request('refresh')
    def get_volume(self):
        self._request('poll')
        return self._snapshot[1] if self.current_app()==state['app'] else None
    def get_mute(self):return self._snapshot[2] if self.current_app()==state['app'] else None
    def volume_notice(self):return 'Громкость всего браузера' if browser_family(state['app']) else ''
    def set_volume(self,value):self._request('volume',max(0.,min(1.,float(value))))
    def toggle_mute(self):
        current=self.get_mute()
        with self._condition:
            pending=self._pending.get('mute',current)
            desired=None if pending is None else not pending
            self._request('mute',desired)
            if desired is not None:
                self._snapshot=(state['app'],self._snapshot[1],desired,self._snapshot[3]);self.revision+=1
        return desired
    def close(self):
        with self._condition:
            self._closed=True;self._pending.clear();self._condition.notify()
        if self._thread:self._thread.join(.3)
