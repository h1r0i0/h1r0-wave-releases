"""Native Windows/PnP and Bluetooth Battery Service. No PowerShell or new runtime."""
import ctypes as ct
import time
import uuid


class Guid(ct.Structure):
    _fields_=[('a',ct.c_uint32),('b',ct.c_uint16),('c',ct.c_uint16),('d',ct.c_ubyte*8)]
    def __init__(self,value=None):
        super().__init__()
        if value:
            ct.memmove(ct.addressof(self),uuid.UUID(value).bytes_le,16)
    def __str__(self):
        return str(uuid.UUID(bytes_le=bytes(self)))


class Key(ct.Structure):
    _fields_=[('guid',Guid),('pid',ct.c_ulong)]


def key(guid,pid):
    return Key(Guid(guid),pid)


NAME=key('a45c254e-df1c-4efd-8020-67d146a850e0',14)
DESC=key('a45c254e-df1c-4efd-8020-67d146a850e0',2)
CLASS=key('a45c254e-df1c-4efd-8020-67d146a850e0',9)
CONTAINER=key('8c7ed206-3f8a-4827-b3ab-ae9e1faefc6c',2)
CATEGORIES=key('78c34fc8-104a-4aca-9ea4-524d52996e57',90)
BATTERY_KEYS=(key('49cd1f76-5626-4b17-a4e8-18b4aa1a2213',10),
              key('104ea319-6ee2-4701-bd47-8ddbf425bbe5',2))


def decode_property(kind,data):
    data=bytes(data)
    if kind in (3,5,7,9) and len(data)=={3:1,5:2,7:4,9:8}[kind]:
        return int.from_bytes(data,'little')
    if kind==17 and len(data)==1:
        return data[0]!=0
    if kind in (18,0x2012) and len(data)%2==0:
        text=data.decode('utf-16-le').rstrip('\0')
        return text.split('\0') if kind==0x2012 and text else ([] if kind==0x2012 else text)
    if kind==13 and len(data)==16:
        return str(uuid.UUID(bytes_le=data))
    return None


def classify(name,device_class,categories):
    cats=' '.join(categories or []).lower()
    name=(name or '').lower()
    klass=(device_class or '').lower()
    if any(word in name for word in ('microphone','микрофон')) and not any(word in name for word in ('headset','гарнит')):
        return None
    if 'input.game' in cats or any(word in name for word in ('gamepad','xbox controller','dualsense','dualshock','геймпад')):
        return 'controller'
    if 'input.mouse' in cats or klass=='mouse': return 'mouse'
    if 'input.keyboard' in cats or klass=='keyboard': return 'keyboard'
    if ('audio.head' in cats or klass=='media' or
        any(word in name for word in ('headphone','headset','науш','гарнит','graphite'))): return 'headset'
    return None


def combine_nodes(nodes):
    groups={}
    for node in nodes:
        groups.setdefault(node['uid'],[]).append(node)
    result=[]
    for uid,items in groups.items():
        kinds={i.get('kind') for i in items}
        kind=next((k for k in ('mouse','keyboard','headset','controller','other') if k in kinds),None)
        if not kind:
            if not any(n.get('battery') is not None for n in items):
                continue
            kind = 'other'
        # Prefer an actual battery endpoint, then a descriptive peripheral node.
        best=max(items,key=lambda n:(n.get('battery') is not None,n.get('kind')==kind,
                                    not n['name'].lower().startswith(('hid-','hid ','usb ')),len(n['name'])))
        merged=dict(best,uid=uid,kind=kind)
        bluetooth=[i for i in items if i.get('transport')=='bluetooth']
        states={i.get('connection') for i in (bluetooth or items)}
        if bluetooth:
            merged['transport']='bluetooth'
        merged['connection']='connected' if 'connected' in states else 'unknown' if 'unknown' in states else 'offline'
        if merged['connection']=='offline':
            merged['battery']=merged['charging']=None
        result.append(merged)
    return result


def instance_from_path(path):
    text=path.decode('utf-8',errors='replace') if isinstance(path,bytes) else path
    parts=text.split('#')
    return '\\'.join((parts[0].removeprefix('\\\\?\\'),*parts[1:3])).upper() if len(parts)>=3 else text.upper()


def interfaces(guid):
    cm=ct.WinDLL('cfgmgr32')
    cm.CM_Get_Device_Interface_List_SizeW.argtypes=[ct.POINTER(ct.c_ulong),ct.POINTER(Guid),ct.c_wchar_p,ct.c_ulong]
    cm.CM_Get_Device_Interface_ListW.argtypes=[ct.POINTER(Guid),ct.c_wchar_p,ct.c_void_p,ct.c_ulong,ct.c_ulong]
    g=Guid(guid)
    for _ in range(3):
        count=ct.c_ulong()
        if cm.CM_Get_Device_Interface_List_SizeW(ct.byref(count),ct.byref(g),None,0): return []
        buffer=ct.create_unicode_buffer(count.value+1)
        code=cm.CM_Get_Device_Interface_ListW(ct.byref(g),None,buffer,len(buffer),0)
        if code==0: return [p for p in buffer[:].split('\0') if p]
        if code!=0x1A: break
    return []


class UuidValue(ct.Union):
    _fields_=[('short',ct.c_ushort),('long',Guid)]


class BleUuid(ct.Structure):
    _fields_=[('is_short',ct.c_ubyte),('value',UuidValue)]
    def matches(self,number):
        return self.value.short==number if self.is_short else str(self.value.long)==f'{number:08x}-0000-1000-8000-00805f9b34fb'


class GattCharacteristic(ct.Structure):
    _fields_=[('service',ct.c_ushort),('uuid',BleUuid),('attribute',ct.c_ushort),('value_handle',ct.c_ushort),
              ('broadcast',ct.c_ubyte),('readable',ct.c_ubyte),('writable',ct.c_ubyte),('write_without_response',ct.c_ubyte),
              ('signed',ct.c_ubyte),('notify',ct.c_ubyte),('indicate',ct.c_ubyte),('extended',ct.c_ubyte)]


def gatt_battery(path):
    """Read only standard 0x2A19 from a 0x180F service, directly from the device."""
    kernel=ct.WinDLL('kernel32',use_last_error=True)
    kernel.CreateFileW.argtypes=[ct.c_wchar_p,ct.c_ulong,ct.c_ulong,ct.c_void_p,ct.c_ulong,ct.c_ulong,ct.c_void_p]
    kernel.CreateFileW.restype=ct.c_void_p
    kernel.CloseHandle.argtypes=[ct.c_void_p]
    handle=kernel.CreateFileW(path,0x80000000,3,None,3,0x80,None)
    if handle in (None,ct.c_void_p(-1).value): return None
    try:
        api=ct.WinDLL('BluetoothApis')
        api.BluetoothGATTGetCharacteristics.argtypes=[ct.c_void_p,ct.c_void_p,ct.c_ushort,ct.POINTER(GattCharacteristic),ct.POINTER(ct.c_ushort),ct.c_ulong]
        api.BluetoothGATTGetCharacteristicValue.argtypes=[ct.c_void_p,ct.POINTER(GattCharacteristic),ct.c_ulong,ct.c_void_p,ct.POINTER(ct.c_ushort),ct.c_ulong]
        count=ct.c_ushort()
        api.BluetoothGATTGetCharacteristics(handle,None,0,None,ct.byref(count),0)
        if not 0<count.value<=64: return None
        chars=(GattCharacteristic*count.value)()
        if api.BluetoothGATTGetCharacteristics(handle,None,count,chars,ct.byref(count),0): return None
        for characteristic in chars:
            if not characteristic.readable or not characteristic.uuid.matches(0x2A19): continue
            value=ct.create_string_buffer(64)
            required=ct.c_ushort()
            # FORCE_READ_FROM_DEVICE prevents presenting a cached value as fresh.
            if api.BluetoothGATTGetCharacteristicValue(handle,ct.byref(characteristic),64,value,ct.byref(required),4)==0:
                length=int.from_bytes(value.raw[:4],'little')
                if length==1 and value.raw[4]<=100: return value.raw[4]
    finally:
        kernel.CloseHandle(handle)
    return None


def classic_connections():
    """Query existing pairing records, without scanning or requesting pairing."""
    class Device(ct.Structure):
        _fields_=[('size',ct.c_ulong),('address',ct.c_ulonglong),('device_class',ct.c_ulong),
                  ('connected',ct.c_int),('remembered',ct.c_int),('authenticated',ct.c_int),
                  ('times',ct.c_ushort*16),('name',ct.c_wchar*248)]
    class Search(ct.Structure):
        _fields_=[('size',ct.c_ulong),('authenticated',ct.c_int),('remembered',ct.c_int),('unknown',ct.c_int),
                  ('connected',ct.c_int),('inquiry',ct.c_int),('timeout',ct.c_ubyte),('radio',ct.c_void_p)]
    api=ct.WinDLL('BluetoothApis')
    api.BluetoothFindFirstDevice.argtypes=[ct.POINTER(Search),ct.POINTER(Device)]
    api.BluetoothFindFirstDevice.restype=ct.c_void_p
    api.BluetoothFindNextDevice.argtypes=[ct.c_void_p,ct.POINTER(Device)]
    api.BluetoothFindDeviceClose.argtypes=[ct.c_void_p]
    search=Search(ct.sizeof(Search),1,1,0,1,0,0,None)
    dev=Device()
    dev.size=ct.sizeof(Device)
    handle=api.BluetoothFindFirstDevice(ct.byref(search),ct.byref(dev))
    found={}
    if not handle: return found
    try:
        while True:
            cod=dev.device_class
            major=(cod>>8)&31
            kind=('mouse' if cod&0x80 else 'keyboard' if cod&0x40 else None) if major==5 else 'headset' if major==4 else None
            found[f'{dev.address:012X}']=(bool(dev.connected),dev.name,kind)
            if not api.BluetoothFindNextDevice(handle,ct.byref(dev)): break
    finally:
        api.BluetoothFindDeviceClose(handle)
    return found


class WindowsDevices:
    def __init__(self):
        self.nodes=[]
        self.by_instance={}
        self.next_scan=0
        self.battery_services=[]
        self.cm=ct.WinDLL('cfgmgr32')
        self.cm.CM_Locate_DevNodeW.argtypes=[ct.POINTER(ct.c_ulong),ct.c_wchar_p,ct.c_ulong]
        self.cm.CM_Get_DevNode_PropertyW.argtypes=[ct.c_ulong,ct.POINTER(Key),ct.POINTER(ct.c_ulong),ct.c_void_p,ct.POINTER(ct.c_ulong),ct.c_ulong]
        self.cm.CM_Get_Device_ID_List_SizeW.argtypes=[ct.POINTER(ct.c_ulong),ct.c_wchar_p,ct.c_ulong]
        self.cm.CM_Get_Device_ID_ListW.argtypes=[ct.c_wchar_p,ct.c_void_p,ct.c_ulong,ct.c_ulong]
        self.cm.CM_Get_DevNode_Status.argtypes=[ct.POINTER(ct.c_ulong),ct.POINTER(ct.c_ulong),ct.c_ulong,ct.c_ulong]

    def property(self,node,property_key):
        kind,size=ct.c_ulong(),ct.c_ulong(2048)
        buffer=ct.create_string_buffer(size.value)
        if self.cm.CM_Get_DevNode_PropertyW(node,ct.byref(property_key),ct.byref(kind),buffer,ct.byref(size),0): return None
        return decode_property(kind.value,buffer.raw[:size.value])

    def battery_level(self, node):
        for prop in BATTERY_KEYS:
            level = self.property(node, prop)
            if type(level) is int and 0 <= level <= 100:
                return level
        return None

    def scan(self):
        count=ct.c_ulong()
        # CM_GETIDLIST_FILTER_PRESENT, all enumerators.
        if self.cm.CM_Get_Device_ID_List_SizeW(ct.byref(count),None,0x100): return
        buffer=ct.create_unicode_buffer(count.value+1)
        if self.cm.CM_Get_Device_ID_ListW(None,buffer,len(buffer),0x100): return
        nodes=[]
        for instance in buffer[:].split('\0'):
            if not instance.upper().startswith(('BTH','USB\\','HID\\','SWD\\MMDEVAPI')): continue
            node=ct.c_ulong()
            if self.cm.CM_Locate_DevNodeW(ct.byref(node),instance,0): continue
            name=self.property(node,NAME) or self.property(node,DESC) or ''
            klass=self.property(node,CLASS) or ''
            categories=self.property(node,CATEGORIES) or []
            kind=classify(name,klass,categories)
            container=self.property(node,CONTAINER)
            uid=container if container and container!='00000000-0000-0000-0000-000000000000' else instance.upper()
            # Discover additional USB/HID battery properties during inventory scans.
            # Unclassified devices without a property are skipped between scans.
            if kind is None and instance.upper().startswith(('USB\\', 'HID\\')):
                if self.battery_level(node) is not None:
                    kind = 'other'
            nodes.append(dict(node=node.value,instance=instance.upper(),uid=uid,name=name,kind=kind,
                              transport='bluetooth' if instance.upper().startswith('BTH') else 'usb'))
        self.nodes=nodes
        self.by_instance={n['instance']:n for n in nodes}
        self.battery_services=interfaces('0000180f-0000-1000-8000-00805f9b34fb')
        for path in self.battery_services:
            endpoint = self.by_instance.get(instance_from_path(path))
            if endpoint:
                endpoint['transport'] = 'bluetooth'
                endpoint['kind'] = endpoint['kind'] or 'other'
        self.next_scan=time.monotonic()+60

    def identity(self,path):
        return self.by_instance.get(instance_from_path(path),{})

    def poll(self,cancel,force_scan=False):
        if force_scan or time.monotonic()>=self.next_scan: self.scan()
        try: bt=classic_connections()
        except OSError: bt={}
        rows=[]
        for record in self.nodes:
            if cancel.is_set(): break
            n=dict(record,battery=None,charging=None,connection='connected')
            flags,problem=ct.c_ulong(),ct.c_ulong()
            code=self.cm.CM_Get_DevNode_Status(ct.byref(flags),ct.byref(problem),n['node'],0)
            if code or flags.value&0x02000400 or not flags.value&8:
                n['connection']='offline'
            if n['transport']=='bluetooth':
                n['connection']='unknown' if n['connection']=='connected' else 'offline'
                match=next((value for address,value in bt.items() if address in n['instance']),None)
                if match:
                    connected,name,kind=match
                    n.update(connection='connected' if connected else 'offline',name=name or n['name'],kind=n['kind'] or kind)
            if n['kind'] or n['transport']=='bluetooth':
                n['battery'] = self.battery_level(n['node'])
            rows.append(n)
        return combine_nodes(rows)

    def read_battery_service(self,uid,cancel):
        for path in self.battery_services:
            if cancel.is_set(): break
            info=self.identity(path)
            if info.get('uid')!=uid: continue
            try: level=gatt_battery(path)
            except (OSError,ValueError): level=None
            if level is not None:
                return level
        return None
