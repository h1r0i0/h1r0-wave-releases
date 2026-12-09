"""WASAPI render-loopback visualizer. Never captures microphones or saves audio."""
import ctypes, threading, time
from functools import lru_cache
from ctypes import POINTER, c_void_p, c_uint32, c_uint64, HRESULT
from comtypes import COMMETHOD, GUID, IUnknown

BANDS=28
class IAudioCaptureClient(IUnknown):
    _iid_=GUID('{c8adbd64-e71e-48a0-a4de-185c395cd317}')
    _methods_=[
        COMMETHOD([],HRESULT,'GetBuffer',(['out'],POINTER(c_void_p),'data'),
                  (['out'],POINTER(c_uint32),'frames'),(['out'],POINTER(c_uint32),'flags'),
                  (['out'],POINTER(c_uint64),'position'),(['out'],POINTER(c_uint64),'counter')),
        COMMETHOD([],HRESULT,'ReleaseBuffer',(['in'],c_uint32,'frames')),
        COMMETHOD([],HRESULT,'GetNextPacketSize',(['out'],POINTER(c_uint32),'frames'))]

@lru_cache(maxsize=8)
def _spectrum_plan(rate, bands):
    import numpy as np
    n=2048
    window=np.hanning(n).astype(np.float32)[:,None]
    window.flags.writeable=False
    edges=np.geomspace(35,min(18000,rate*.48),bands+1)
    indices=np.searchsorted(np.fft.rfftfreq(n,1/rate),edges)
    spans=tuple((max(1,int(lo)),min(n//2+1,max(max(1,int(lo))+1,int(hi))))
                for lo,hi in zip(indices[:-1],indices[1:]))
    return window,spans


def spectrum_levels(samples, rate, bands=BANDS):
    import numpy as np
    data=np.asarray(samples,dtype=np.float32)
    if data.ndim==1:data=data[:,None]
    if not data.size or not np.any(data):return [0.]*bands
    n=2048
    data=data[-n:]
    if len(data)<n:data=np.pad(data,((n-len(data),0),(0,0)))
    window,spans=_spectrum_plan(rate,bands)
    power=np.abs(np.fft.rfft(data*window,axis=0)).max(axis=1)*(4/n)
    amplitudes=np.fromiter((power[start:end].max(initial=0) for start,end in spans),dtype=np.float64,count=bands)
    return np.clip((20*np.log10(np.maximum(1e-8,amplitudes))+65)/65,0,1).tolist()

class Loopback:
    """All COM pointers are created, consumed and released on the worker thread."""
    def __init__(self):
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities
        from pycaw.api.audioclient import IAudioClient
        self.enum=AudioUtilities.GetDeviceEnumerator()
        self.device=self.enum.GetDefaultAudioEndpoint(0,1)
        self.device_id=self.device.GetId()
        self.client=self.device.Activate(IAudioClient._iid_,CLSCTX_ALL,None).QueryInterface(IAudioClient)
        fmt=self.client.GetMixFormat()
        try:
            self.rate=int(fmt.contents.nSamplesPerSec)
            self.channels=int(fmt.contents.nChannels)
            self.bits=int(fmt.contents.wBitsPerSample)
            self.block=int(fmt.contents.nBlockAlign)
            self.tag=int(fmt.contents.wFormatTag)
            if self.tag==0xfffe:
                raw=ctypes.string_at(fmt,18+fmt.contents.cbSize)
                self.tag=int.from_bytes(raw[24:28],'little')
            if not (self.tag==3 and self.bits==32 or self.tag==1 and self.bits in (16,24,32)):
                raise RuntimeError('Неподдерживаемый формат аудиовыхода')
            self.client.Initialize(0,0x20000,1_000_000,0,fmt,None)
        finally:
            free=ctypes.windll.ole32.CoTaskMemFree
            free.argtypes=[c_void_p];free(fmt)
        self.capture=self.client.GetService(IAudioCaptureClient._iid_).QueryInterface(IAudioCaptureClient)
        self.client.Start()

    def read(self):
        import numpy as np
        # Keep a bounded tail for the FFT. Don't concatenate all pending WASAPI
        # packets: large catch-up bursts can starve a game under high load.
        tail=np.empty((2048,self.channels),np.float32)
        used=0
        packets=0
        while self.capture.GetNextPacketSize():
            packets+=1
            if packets>64:break
            pointer,frames,flags,_,_=self.capture.GetBuffer()
            try:
                if flags&2 or not pointer:
                    data=np.zeros((frames,self.channels),np.float32)
                else:
                    raw=ctypes.string_at(pointer,frames*self.block)
                    if self.tag==3:data=np.frombuffer(raw,dtype='<f4').reshape(-1,self.channels)
                    elif self.bits==24:
                        b=np.frombuffer(raw,dtype=np.uint8).reshape(-1,3).astype(np.int32)
                        values=b[:,0]|(b[:,1]<<8)|(b[:,2]<<16)
                        data=((values^0x800000)-0x800000).reshape(-1,self.channels)/8388608.
                    else:
                        data=np.frombuffer(raw,dtype='<i'+str(self.bits//8)).reshape(-1,self.channels)/float(1<<(self.bits-1))
                n=min(2048,len(data))
                if n>=2048:
                    tail[:]=data[-2048:]
                    used=2048
                elif n:
                    if used+n>2048:
                        shift=used+n-2048
                        tail[:used-shift]=tail[shift:used]
                        used-=shift
                    tail[used:used+n]=data[-n:]
                    used+=n
            finally:self.capture.ReleaseBuffer(frames)
        return tail[:used].copy() if used else None

    def default_changed(self):
        return self.enum.GetDefaultAudioEndpoint(0,1).GetId()!=self.device_id

    def close(self):
        try:self.client.Stop()
        except Exception:pass
        self.capture=self.client=self.device=self.enum=None

class SpectrumService:
    def __init__(self):
        self.thread=None
        self.stop_event=None
        self.levels=(0.,)*BANDS
        self.revision=0
        self.error=''
        self.detail=''
        self.retry_at=0.

    def set_enabled(self,enabled):
        if not enabled:
            self.stop(wait=False)
            return
        if self.thread and self.thread.is_alive():return
        if time.monotonic()<self.retry_at:return
        self.stop_event=threading.Event()
        self.thread=threading.Thread(target=self._run,args=(self.stop_event,),name='h1r0-spectrum',daemon=True)
        self.thread.start()

    def _publish(self,levels):
        value=tuple(round(float(v),3) for v in levels)
        if value!=self.levels:self.levels=value;self.revision+=1

    def _run(self,stop):
        import comtypes
        source=None
        comtypes.CoInitializeEx(0)
        try:
            import numpy as np
            source=Loopback()
            from ..log import log_slow
            smooth=np.zeros(BANDS)
            self.error=''
            ring=np.zeros((2048,source.channels),np.float32)
            last_data=checked=time.monotonic()
            while not stop.wait(.05):
                frame_started=time.perf_counter()
                now=time.monotonic()
                data=source.read()
                if data is not None:
                    take=min(2048,len(data))
                    if take==2048:ring[:]=data[-take:]
                    else:
                        ring[:-take]=ring[take:]
                        ring[-take:]=data[-take:]
                    last_data=now
                elif now-last_data>.16:ring.fill(0)
                targets=np.asarray(spectrum_levels(ring,source.rate))
                smooth+=(targets-smooth)*np.where(targets>smooth,.72,.22)
                smooth[smooth<.003]=0
                self._publish(smooth)
                log_slow('Spectrum frame',time.perf_counter()-frame_started)
                if now-checked>2:
                    checked=now
                    if source.default_changed():break
        except Exception as exc:
            self.error='Звук недоступен · повтор через 5 с'
            self.detail=repr(exc)
            self.retry_at=time.monotonic()+5
        finally:
            if source:source.close()
            self._publish([0.]*BANDS)
            comtypes.CoUninitialize()

    def stop(self, wait=True):
        if self.stop_event:self.stop_event.set()
        if wait and self.thread and self.thread.is_alive():self.thread.join(.3)
        if not self.thread or not self.thread.is_alive():self.thread=None
        self._publish([0.]*BANDS)
