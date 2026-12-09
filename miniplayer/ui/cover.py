"""Обложка: скруглённая плитка нужного размера в физических пикселях (без размытия)."""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QBrush, QPainter, QPainterPath, QPixmap


class ImageLoader:
    """Bounded latest-only decoding. QPixmap and all widgets stay on the UI thread."""
    def __init__(self):
        import threading
        self._cv=threading.Condition();self._pending={};self._ready={};self._closed=False;self._thread=None

    def request(self,kind,revision,data):
        import threading
        with self._cv:
            if self._closed:return
            self._pending[kind]=(revision,data)
            self._ready.pop(kind,None)
            if self._thread is None:
                self._thread=threading.Thread(target=self._run,name='h1r0-images',daemon=True);self._thread.start()
            self._cv.notify()

    @staticmethod
    def decode(data,edge):
        from PySide6.QtCore import QByteArray,QBuffer,QIODevice,QSize
        from PySide6.QtGui import QImageReader
        import os
        if isinstance(data,bytes):
            if len(data)>10_000_000:return None
            buffer=QBuffer();buffer.setData(QByteArray(data));buffer.open(QIODevice.OpenModeFlag.ReadOnly)
            reader=QImageReader(buffer)
        else:
            if not data or os.path.getsize(data)>32_000_000:return None
            reader=QImageReader(str(data))
        size=reader.size()
        if size.width()<=0 or size.height()<=0 or size.width()*size.height()>16_000_000:return None
        reader.setScaledSize(size.scaled(QSize(edge,edge),Qt.AspectRatioMode.KeepAspectRatio))
        reader.setAutoTransform(True)
        image=reader.read()
        return None if image.isNull() else image

    def _run(self):
        from ..log import log_exc
        while True:
            with self._cv:
                self._cv.wait_for(lambda:self._closed or bool(self._pending))
                if self._closed:return
                kind=next(iter(self._pending));revision,data=self._pending.pop(kind)
            try:
                image=self.decode(data,256 if kind=='pattern' else 512 if kind=='cover' else 1536)
                if kind=='pattern' and image is not None:
                    from .customization import monochrome
                    image=monochrome(image)
            except Exception:log_exc('image-decode');image=None
            with self._cv:
                if not self._closed and kind not in self._pending:self._ready[kind]=(revision,image)

    def take(self):
        with self._cv:
            ready,self._ready=self._ready,{}
            return ready

    def close(self):
        with self._cv:
            self._closed=True;self._pending.clear();self._ready.clear();self._cv.notify()
        if self._thread:self._thread.join(.3)


def make_tile(img, size, radius, k):
    """img — QImage, size/radius — логические единицы, k — масштаб экрана * масштаб интерфейса."""
    px = max(1, int(round(size * k)))
    w, h = img.width(), img.height()
    m = min(w, h)
    sq = img.copy((w - m) // 2, (h - m) // 2, m, m).scaled(
        px, px, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    out = QPixmap(px, px)
    out.fill(Qt.GlobalColor.transparent)
    qp = QPainter(out)
    qp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, px, px), radius * k, radius * k)
    qp.fillPath(path, QBrush(sq))
    qp.end()
    out.setDevicePixelRatio(k)
    return out
