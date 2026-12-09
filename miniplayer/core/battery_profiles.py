"""Remember a working method, never an old battery percentage."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import time

METHODS={'windows','bluetooth','hid','wlmouse','vgn'}


@dataclass(frozen=True)
class BatteryReading:
    level: int
    charging: bool | None = None
    connected: bool = False


class BatteryProfiles:
    def __init__(self,path):
        self.path=Path(path)
        self.data={}
        try:
            saved=json.loads(self.path.read_text(encoding='utf-8'))
            if saved.get('version')==1:
                self.data={k:v for k,v in saved.get('devices',{}).items() if isinstance(k,str) and len(k)<1024
                           and isinstance(v,dict) and v.get('method') in METHODS
                           and type(v.get('learned')) in (int,float)}
        except (OSError,ValueError,AttributeError):
            pass

    def method(self,identity):
        return self.data.get(identity,{}).get('method')

    def remember(self,identity,method):
        if method not in METHODS or self.method(identity)==method: return
        self.data[identity]={'method':method,'learned':time.time()}
        self.data=dict(sorted(self.data.items(),key=lambda item:item[1]['learned'],reverse=True)[:256])
        temp=self.path.with_suffix(f'.{os.getpid()}.tmp')
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            temp.write_text(json.dumps({'version':1,'devices':self.data},ensure_ascii=False),encoding='utf-8')
            os.replace(temp,self.path)
        except OSError:
            # The current session can still use the learned method in read-only environments.
            pass


class BatteryResolver:
    def __init__(self,profiles):
        self.profiles=profiles
        self.retry_after = {}

    def reset_discovery(self):
        self.retry_after.clear()

    def resolve(self,identity,attempts,cancel=None):
        now = time.monotonic()
        preferred=self.profiles.method(identity)
        ordered=sorted(attempts,key=lambda item:item[0]!=preferred)
        fallback = None
        for name,read in ordered:
            if cancel and cancel.is_set(): break
            key = identity, name
            if now < self.retry_after.get(key, 0):
                continue
            try:
                value = read()
            except Exception:
                value = None
            if not (isinstance(value,BatteryReading) and type(value.level) is int and 0<=value.level<=100
                    and (value.charging is None or type(value.charging) is bool)):
                if name in ('bluetooth', 'hid') and not (cancel and cancel.is_set()):
                    self.retry_after[key] = now + 90
                continue
            self.retry_after.pop(key, None)
            if fallback is None:
                fallback = (value, name)
            # A level-only Windows/Bluetooth/HID result must not permanently hide
            # a charging flag returned by a vendor-specific interface.
            if value.charging is not None:
                self.profiles.remember(identity,name)
                return value,name
            # Generic providers cannot know the charging state, so only probe
            # other providers if one might actually expose it.
            if not any(key == 'wlmouse' for key, _ in ordered):
                break
        if fallback:
            self.profiles.remember(identity,fallback[1])
            return fallback
        return None,''


class PollSchedule:
    """Cheap connection checks do not trigger battery traffic on every wakeup."""
    interval=30.0
    def __init__(self):
        self.next_poll=0.0
        self.signature=None

    def due(self,now,signature,forced=False):
        if forced or now>=self.next_poll or signature!=self.signature:
            self.signature=signature
            self.next_poll=now+self.interval
            return True
        return False
