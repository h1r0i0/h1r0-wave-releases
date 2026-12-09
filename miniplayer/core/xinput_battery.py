"""Read the four XInput battery slots without starting a service."""
import ctypes as ct


class BatteryInfo(ct.Structure):
    _fields_ = [('type', ct.c_ubyte), ('level', ct.c_ubyte)]


class XInputBattery:
    def __init__(self):
        try:
            api = ct.WinDLL('xinput1_4.dll', winmode=0x800)
            self.query = api.XInputGetBatteryInformation
            self.query.argtypes = [ct.c_uint32, ct.c_ubyte, ct.POINTER(BatteryInfo)]
            self.query.restype = ct.c_uint32
        except (AttributeError, OSError):
            self.query = None

    def levels(self, cancel):
        if self.query is None:
            return
        for slot in range(4):
            if cancel.is_set():
                return
            info = BatteryInfo()
            # XInput reports four bands, never an exact percentage.
            if self.query(slot, 0, ct.byref(info)) == 0 and info.type in (2, 3) and info.level <= 3:
                yield slot, info.level
