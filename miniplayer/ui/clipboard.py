"""Immediate Unicode clipboard ownership, independent of Qt/OLE COM apartments."""
import ctypes
from ctypes import wintypes

def copy_text(text, owner=0):
    user=ctypes.WinDLL('user32',use_last_error=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    user.OpenClipboard.argtypes=[wintypes.HWND];user.OpenClipboard.restype=wintypes.BOOL
    user.SetClipboardData.argtypes=[wintypes.UINT,wintypes.HANDLE];user.SetClipboardData.restype=wintypes.HANDLE
    user.GetClipboardData.argtypes=[wintypes.UINT];user.GetClipboardData.restype=wintypes.HANDLE
    kernel.GlobalAlloc.argtypes=[wintypes.UINT,ctypes.c_size_t];kernel.GlobalAlloc.restype=wintypes.HGLOBAL
    kernel.GlobalLock.argtypes=[wintypes.HGLOBAL];kernel.GlobalLock.restype=ctypes.c_void_p
    kernel.GlobalUnlock.argtypes=[wintypes.HGLOBAL]
    kernel.GlobalFree.argtypes=[wintypes.HGLOBAL];kernel.GlobalFree.restype=wintypes.HGLOBAL
    data=(str(text)+'\0').encode('utf-16-le')
    memory=kernel.GlobalAlloc(0x0002,len(data))
    if not memory:return False
    owned=False
    try:
        pointer=kernel.GlobalLock(memory)
        if not pointer:return False
        try:ctypes.memmove(pointer,data,len(data))
        finally:kernel.GlobalUnlock(memory)
        if not user.OpenClipboard(owner or None):return False
        try:
            if not user.EmptyClipboard():return False
            if not user.SetClipboardData(13,memory):return False
            owned=True
            check=user.GetClipboardData(13)
            pointer=kernel.GlobalLock(check)
            if not pointer:return False
            try:return ctypes.wstring_at(pointer)==str(text)
            finally:kernel.GlobalUnlock(check)
        finally:user.CloseClipboard()
    finally:
        if not owned:kernel.GlobalFree(memory)
