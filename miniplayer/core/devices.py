"""Read-only peripheral status. Only verified model-specific GET commands are sent."""
import ctypes as ct
from dataclasses import dataclass, replace
import threading
import time
import uuid

import hid
from .standard_battery import StandardHidReader
from .xinput_battery import XInputBattery
from .windows_devices import WindowsDevices, instance_from_path
from .battery_profiles import BatteryProfiles, BatteryReading, BatteryResolver, PollSchedule
from ..settings import CFG_DIR
from pathlib import Path


@dataclass(frozen=True)
class DeviceStatus:
    kind: str
    name: str
    transport: str = ''
    connection: str = 'offline'
    battery: int | None = None
    charging: bool | None = None
    note: str = ''
    uid: str = ''
    provider: str = ''
    battery_band: int | None = None

    @property
    def label(self):
        if self.connection == 'offline':
            return 'Не подключено'
        if self.connection == 'receiver':
            return 'Приёмник'
        if self.connection == 'unknown':
            return 'Связь неизвестна'
        return {'xinput': 'XInput', 'wired': 'USB', 'radio': '2.4 ГГц', 'bluetooth': 'Bluetooth'}.get(self.transport, 'USB')


EMPTY = (DeviceStatus('mouse', 'Мышь'), DeviceStatus('keyboard', 'Клавиатура'),
         DeviceStatus('headset', 'Наушники'))


def choose_devices(candidates, preferences):
    chosen=[]
    for empty in EMPTY:
        wanted=preferences.get(empty.kind,'')
        rows=[s for s in candidates if s.kind==empty.kind]
        if wanted:
            chosen.append(next((s for s in rows if s.uid==wanted),replace(empty,uid=wanted)))
        elif rows:
            # Keep the user's existing Graphite choice in auto mode; other brands
            # remain selectable instead of being excluded from discovery.
            chosen.append(max(rows,key=lambda s:(
                'graphite' in s.name.lower() and s.connection!='offline' if s.kind=='headset' else False,
                s.name.startswith(('WLmouse','VGN')) and s.connection!='offline',s.battery is not None,
                s.connection=='connected')))
        else: chosen.append(empty)
    chosen.extend(s for s in candidates if s.kind in ('other', 'controller')
                  and (s.battery is not None or s.battery_band is not None))
    return tuple(chosen)


def parse_wlmouse_heartbeat(report):
    data=bytes(report or b'')
    for offset in (0,1):
        r=data[offset:]
        if len(r)>=4 and r[:2]==b'\x03\x00' and r[2]<=100 and r[3] in (0,1):
            return r[2],bool(r[3])
    return None,None


def parse_wlmouse(report):
    """0xA0 is only an acknowledgement; never interpret its zero bytes as charge."""
    data = bytes(report or b'')
    for offset in (0, 1):
        r = data[offset:]
        if (len(r) >= 8 and r[0] in (0xA1, 0xA2) and r[1:6] == b'\x00\x02\x02\x00\x83'
                and r[6] in (0, 1) and r[7] <= 100):
            return r[7], bool(r[6])
    return None, None


def parse_neon(report):
    r = bytes(report or b'')
    if len(r) == 65 and r[0] == 0:
        r = r[1:]
    return r[1] if len(r) >= 8 and r[0] == 0x82 and r[1] <= 100 else None


def read_wlmouse(infos,cancel):
    vendor=sorted((i for i in infos if i['usage_page']==0xFFFF),key=lambda i:i['usage']!=0)[:2]
    for info in vendor:
        dev=hid.device()
        try:
            dev.open_path(info['path'])
            dev.send_feature_report([0,0,0,2,2,0,0x83]+[0]*58)
            for _ in range(12):
                if cancel.wait(.05): return None,None
                for length in (65,64):
                    try: result=parse_wlmouse(dev.get_feature_report(0,length))
                    except (OSError,ValueError): continue
                    if result[0] is not None: return result
        except (OSError,ValueError):
            pass
        finally:
            dev.close()
    # Some receivers deliver the status only through their vendor input collection.
    for info in (i for i in infos if i['usage_page']>=0xFF00):
        if cancel.is_set(): break
        dev=hid.device()
        try:
            dev.open_path(info['path'])
            dev.set_nonblocking(True)
            deadline=time.monotonic()+.6
            while time.monotonic()<deadline and not cancel.wait(.04):
                result=parse_wlmouse_heartbeat(dev.read(64))
                if result[0] is not None: return result
        except (OSError,ValueError):
            pass
        finally:
            dev.close()
    return None,None


class _Guid(ct.Structure):
    _fields_ = [('raw', ct.c_ubyte * 16)]

    def __init__(self, value):
        super().__init__((ct.c_ubyte * 16).from_buffer_copy(uuid.UUID(value).bytes_le))


def interface_signature():
    """Enumerate interface paths without opening keyboards/mice on every poll."""
    cm = ct.WinDLL('cfgmgr32')
    guid = _Guid('4d1e55b2-f16f-11cf-88cb-001111000030')
    size = ct.c_ulong()
    cm.CM_Get_Device_Interface_List_SizeW.argtypes = [ct.POINTER(ct.c_ulong), ct.POINTER(_Guid), ct.c_wchar_p, ct.c_ulong]
    cm.CM_Get_Device_Interface_ListW.argtypes = [ct.POINTER(_Guid), ct.c_wchar_p, ct.c_wchar_p, ct.c_ulong, ct.c_ulong]
    for _ in range(3):
        if cm.CM_Get_Device_Interface_List_SizeW(ct.byref(size), ct.byref(guid), None, 0):
            return None
        buf = ct.create_unicode_buffer(size.value + 1)
        result = cm.CM_Get_Device_Interface_ListW(ct.byref(guid), None, buf, len(buf), 0)
        if result == 0:
            return tuple(sorted(x for x in ct.wstring_at(ct.addressof(buf), len(buf)).split('\0') if x))
        if result != 0x1A:
            return None
    return None


def windows_battery(path):
    """Windows Bluetooth battery property on the HID devnode or its parents."""
    class Key(ct.Structure):
        _fields_ = [('guid', _Guid), ('pid', ct.c_ulong)]
    try:
        text = path.decode() if isinstance(path, bytes) else path
        parts = text.split('#')
        if len(parts) < 3:
            return None
        instance = '\\'.join((parts[0].removeprefix('\\\\?\\'), parts[1], parts[2]))
        cm = ct.WinDLL('cfgmgr32')
        cm.CM_Locate_DevNodeW.argtypes = [ct.POINTER(ct.c_ulong), ct.c_wchar_p, ct.c_ulong]
        cm.CM_Get_Parent.argtypes = [ct.POINTER(ct.c_ulong), ct.c_ulong, ct.c_ulong]
        cm.CM_Get_DevNode_PropertyW.argtypes = [ct.c_ulong, ct.POINTER(Key), ct.POINTER(ct.c_ulong), ct.c_void_p, ct.POINTER(ct.c_ulong), ct.c_ulong]
        node = ct.c_ulong()
        if cm.CM_Locate_DevNodeW(ct.byref(node), instance, 0):
            return None
        key = Key(_Guid('104ea319-6ee2-4701-bd47-8ddbf425bbe5'), 2)
        for _ in range(5):
            kind, size, buf = ct.c_ulong(), ct.c_ulong(8), (ct.c_ubyte * 8)()
            if cm.CM_Get_DevNode_PropertyW(node, ct.byref(key), ct.byref(kind), buf, ct.byref(size), 0) == 0:
                if kind.value in (3, 5, 7) and size.value in (1, 2, 4):
                    level = int.from_bytes(bytes(buf[:size.value]), 'little')
                    return level if 0 <= level <= 100 else None
            parent = ct.c_ulong()
            if cm.CM_Get_Parent(ct.byref(parent), node, 0):
                break
            node = parent
    except (OSError, ValueError):
        pass
    return None


class DeviceReader:
    def __init__(self, profiles=None):
        self._signature = None
        self._inventory = []
        self._inventory_at = 0
        self.system=WindowsDevices()
        self.standard=StandardHidReader()
        self.xinput = XInputBattery()
        self.candidates=()
        self.preferences={}
        self._scan_changed=True
        self.resolver=BatteryResolver(profiles or BatteryProfiles(Path(CFG_DIR)/'device-methods.json'))

    def inventory(self, signature):
        now = time.monotonic()
        if signature != self._signature:
            self.resolver.reset_discovery()
        if signature != self._signature or now - self._inventory_at > 60:
            self._inventory = hid.enumerate()
            self._signature, self._inventory_at = signature, now
            self.standard.retain({i['path'] for i in self._inventory})
            self._scan_changed=True
        return self._inventory

    def _hid_reading(self, infos, cancel):
        for info in infos:
            if cancel.is_set(): break
            level=self.standard.read(info['path'])
            if level is not None: return BatteryReading(level)
        return None

    @staticmethod
    def _neon_reading(infos, cancel):
        for info in infos:
            if cancel.is_set(): break
            if (info['vendor_id'],info['product_id'],info['usage_page'],info['usage'])!=(0x3151,0x502F,0xFFFF,2): continue
            dev=hid.device()
            try:
                dev.open_path(info['path'])
                dev.send_feature_report([0,0x82,0,0,0,0,0,0,0x7D]+[0]*56)
                level=parse_neon(dev.get_feature_report(0,65))
                if level is not None: return BatteryReading(level,connected=True)
            except (OSError,ValueError): pass
            finally: dev.close()
        return None

    def _resolve(self, status, infos, windows_status, cancel):
        def windows():
            if windows_status and windows_status.connection!='offline' and windows_status.battery is not None:
                return BatteryReading(windows_status.battery,windows_status.charging)
        def bluetooth():
            level=self.system.read_battery_service(status.uid,cancel)
            return BatteryReading(level,connected=True) if level is not None else None
        def wlmouse():
            level,charge=read_wlmouse(infos,cancel)
            return BatteryReading(level,charge,True) if level is not None else None
        attempts=[('windows',windows)]
        if status.transport=='bluetooth' and status.connection!='offline':
            attempts.append(('bluetooth',bluetooth))
        if infos: attempts.append(('hid',lambda:self._hid_reading(infos,cancel)))
        if any(i['vendor_id']==0x36A7 and i['product_id'] in (0xA880,0xA881) for i in infos):
            attempts.append(('wlmouse',wlmouse))
        if any((i['vendor_id'],i['product_id'])==(0x3151,0x502F) for i in infos):
            attempts.append(('vgn',lambda:self._neon_reading(infos,cancel)))
        value,method=self.resolver.resolve(status.uid+'|'+status.transport,attempts,cancel)
        if value is None:
            return replace(status,battery=None,charging=None,provider='',note=status.note or 'Ни один доступный способ не вернул заряд.')
        connection='connected' if value.connected else status.connection
        if method=='windows' and windows_status: connection=windows_status.connection
        label={'windows':'Windows','bluetooth':'Bluetooth Battery Service','hid':'HID Battery Strength',
               'wlmouse':'WLmouse','vgn':'VGN'}[method]
        note='Показание Windows; связь не подтверждена.' if connection=='unknown' else 'Статус зарядки не передаётся.' if value.charging is None else ''
        return replace(status,battery=value.level,charging=value.charging,connection=connection,note=note,provider=label)

    def poll(self, cancel=None, signature=None):
        cancel=cancel or threading.Event()
        inventory=self.inventory(signature)
        try:
            records=self.system.poll(cancel,self._scan_changed)
            self._scan_changed=False
        except (OSError,ValueError): records=[]
        system={r['uid']:DeviceStatus(r['kind'],r['name'],r['transport'],r['connection'],r['battery'],
            r['charging'],uid=r['uid'],provider='Windows') for r in records}
        candidates=dict(system)
        groups={}
        for info in inventory:
            identity=self.system.identity(info['path'])
            uid=identity.get('uid') or f'hid:{info["vendor_id"]:04x}:{info["product_id"]:04x}:'+instance_from_path(info['path']).split('\\')[-1].split('&COL')[0]
            groups.setdefault(uid,[]).append(info)
        for uid,infos in groups.items():
            first=infos[0]
            vid,pid=first['vendor_id'],first['product_id']
            name=first.get('product_string') or ''
            lower=name.casefold()
            bt=any(i.get('bus_type')==2 or b'bth' in i['path'].lower() for i in infos)
            status=system.get(uid)
            if vid==0x36A7 and pid in (0xA880,0xA881):
                radio=pid==0xA880
                status=DeviceStatus('mouse','WLmouse Beast X Max','radio' if radio else 'wired',
                    'receiver' if radio else 'connected',note='Мышь не ответила; заряд неизвестен.',uid=uid)
            elif vid==0x3151 and pid==0x502F:
                status=DeviceStatus('keyboard',name.strip(),'wired','connected',uid=uid)
            elif vid==0x4C4A and pid==0x4155:
                status=DeviceStatus('headset',name.strip(),'radio','receiver',uid=uid,
                    note='Приёмник обнаружен. Доступные способы не вернули заряд; нужен протокол производителя.')
            elif status is None:
                kind=('mouse' if any((i['usage_page'],i['usage'])==(1,2) for i in infos) else
                      'keyboard' if any((i['usage_page'],i['usage'])==(1,6) for i in infos) else
                      'headset' if any(word in lower for word in ('headset','headphone','graphite')) else
                      'other' if any(i['usage_page'] in (0x84, 0x85) for i in infos) else None)
                if kind: status=DeviceStatus(kind,name or kind,'bluetooth' if bt else 'usb','unknown',uid=uid)
            if status:
                # A HID child may be a Bluetooth device even though its path starts with HID.
                if system.get(uid) and system[uid].transport=='bluetooth':
                    status=replace(status,transport='bluetooth',connection=system[uid].connection)
                candidates[uid]=status
        for uid,status in tuple(candidates.items()):
            if cancel.is_set(): break
            if status.connection == 'offline':
                continue
            candidates[uid]=self._resolve(status,groups.get(uid,[]),system.get(uid),cancel)
        for slot, band in self.xinput.levels(cancel):
            uid = f'xinput:{slot}'
            candidates[uid] = DeviceStatus(
                'controller', f'Геймпад XInput {slot + 1}', 'xinput', 'connected',
                note='XInput передаёт уровень, без точного процента.',
                uid=uid, provider='XInput', battery_band=band)
        self.candidates=tuple(candidates.values())
        return choose_devices(self.candidates,self.preferences)


class DeviceService:
    """One dormant worker, no subprocesses. Disabling the panel suspends polling."""
    def __init__(self, reader=None):
        self.reader = reader or DeviceReader()
        self.snapshot = EMPTY
        self.candidates=()
        self.revision = 0
        self.enabled = False
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread = None
        self._refresh=threading.Event()
        self.schedule=PollSchedule()

    def set_preferences(self, preferences):
        if preferences!=self.reader.preferences:
            self.reader.preferences=dict(preferences)
            # Select immediately from the last completed poll, then refresh.
            self.snapshot=choose_devices(self.candidates,preferences)
            self.revision+=1
            self._refresh.set()
            self._wake.set()

    def set_enabled(self, enabled):
        enabled = bool(enabled) and not self._stop.is_set()
        if enabled == self.enabled:
            return
        self.enabled = enabled
        if enabled: self._refresh.set()
        self._wake.set()
        if enabled and self._thread is None:
            self._thread = threading.Thread(target=self._run, name='device-status', daemon=True)
            self._thread.start()

    def _run(self):
        while not self._stop.is_set():
            self._wake.clear()
            if self.enabled:
                force=self._refresh.is_set()
                self._refresh.clear()
                try:
                    signature=interface_signature()
                except Exception:
                    signature=None
                if self.schedule.due(time.monotonic(),signature,force):
                    try:
                        snapshot=self.reader.poll(self._stop,signature)
                    except Exception:
                        snapshot=tuple(DeviceStatus(s.kind,s.name,note='Не удалось прочитать статус.') for s in EMPTY)
                    candidates=getattr(self.reader,'candidates',())
                    if candidates:
                        snapshot=choose_devices(candidates,self.reader.preferences)
                    if self.enabled and (snapshot!=self.snapshot or candidates!=self.candidates):
                        self.snapshot=snapshot
                        self.candidates=candidates
                        self.revision+=1
            self._wake.wait(10 if self.enabled else None)

    def stop(self):
        self.enabled = False
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=1.5)
