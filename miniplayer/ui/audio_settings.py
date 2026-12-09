"""In-settings input/output chooser. Changes the Windows default for all roles."""
import time
from PySide6.QtCore import QRectF,QPointF,Qt
from PySide6.QtGui import QPen,QPainterPath
from ..core.audio_tools import AudioController
from ..config import W,ROW0
from ..utils import ellipsize
from .surface import paint_button
from .theme import qc

class AudioSettings:
    def __init__(self,owner):
        self.w=owner
        self.controllers={'output':AudioController(0),'input':AudioController(1)}
        self.kind=None;self.offset=0;self.last=0.;self.status=''
    def refresh(self,force=False):
        if not force and time.monotonic()-self.last<5:return
        self.last=time.monotonic()
        for c in self.controllers.values():c.refresh()
        self.w.dirty=True
    def open(self,kind):
        self.kind=kind;self.offset=0;self.status='';self.refresh(True)
    def caption(self,kind):
        c=self.controllers[kind]
        return next((d['name'] for d in c.outputs if d['id']==c.default),'Не выбрано')
    @staticmethod
    def icon(p,kind,x,y,color):
        p.save();p.translate(x,y)
        p.setPen(QPen(color,1.7,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if kind=='input':
            p.drawRoundedRect(QRectF(-4,-11,8,14),4,4)
            p.drawArc(QRectF(-8,-8,16,16),180*16,180*16)
            p.drawLine(QPointF(0,8),QPointF(0,12));p.drawLine(QPointF(-5,12),QPointF(5,12))
        else:
            path=QPainterPath(QPointF(-9,3));path.cubicTo(-9,-13,9,-13,9,3);p.drawPath(path)
            p.drawRoundedRect(QRectF(-11,0,5,10),2,2);p.drawRoundedRect(QRectF(6,0,5,10),2,2)
        p.restore()
    def route_button(self,p,kind,cy):
        w=self.w;th=w.theme;f=w.fonts
        rect=QRectF(20,cy-24,W-40,48)
        paint_button(p,rect,w,w.hover=='s:'+kind+'_device',key='s:'+kind+'_device')
        self.icon(p,kind,42,cy,th.P('text'))
        f.text(p,'Вывод звука' if kind=='output' else 'Микрофон',64,cy-9,f.small,th.P('sub'))
        f.text(p,ellipsize(self.caption(kind),f.fm(f.row),W-102),64,cy+10,f.row,th.P('text'))
    def capacity(self,bottom):return max(1,int((bottom-ROW0-60)/56))
    def hit(self,x,y,bottom):
        if ROW0-13<=y<=ROW0+15:
            if 18<=x<=115:return 'audio:back'
            if W-130<=x<=W-18:return 'audio:refresh'
        if 18<=x<=W-18 and ROW0+34<=y<ROW0+34+self.capacity(bottom)*56:
            index=self.offset+int((y-ROW0-34)//56)
            if index<len(self.controllers[self.kind].outputs):return 'audio:'+str(index)
        return None
    def press(self,target):
        if target=='back':self.kind=None;self.status=''
        elif target=='refresh':self.refresh(True)
        else:
            c=self.controllers[self.kind];index=int(target)
            if index<len(c.outputs):
                self.status='Устройство переключено' if c.select_output(c.outputs[index]['id'],communications=True) else c.error
        self.w.dirty=True
    def scroll(self,delta,bottom):
        c=self.controllers[self.kind]
        self.offset=max(0,min(max(0,len(c.outputs)-self.capacity(bottom)),self.offset+(1 if delta>0 else -1)))
        self.w.dirty=True
    def draw(self,p,v,bottom):
        w=self.w;th=w.theme;f=w.fonts;c=self.controllers[self.kind]
        p.save();p.setOpacity(v*(.45+.55*w.motion.reveal))
        paint_button(p,QRectF(18,ROW0-13,98,28),w,w.hover=='audio:back',key='audio:back')
        f.text(p,'‹ Назад',67,ROW0+1,f.row,th.P('text'),center=True)
        f.text(p,'Обновить',W-22,ROW0+1,f.small,th.P('sub'),right=True)
        for i,d in enumerate(c.outputs[self.offset:self.offset+self.capacity(bottom)]):
            y=ROW0+34+i*56;active=d['id']==c.default
            rect=QRectF(18,y,W-36,48)
            if active:
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(th.P('text',.9));p.drawRoundedRect(rect,22,22)
            else:paint_button(p,rect,w,w.hover=='audio:'+str(self.offset+i),key='audio:'+str(self.offset+i))
            ink=th.P('playicon') if active else th.P('text')
            self.icon(p,self.kind,42,y+24,ink)
            f.text(p,ellipsize(d['name'],f.fm(f.row),W-125),65,y+17,f.row,ink)
            f.text(p,'Используется' if active else 'Нажмите, чтобы выбрать',65,y+33,f.small,ink)
            if active:
                p.setPen(QPen(ink,2))
                p.drawLine(QPointF(W-50,y+25),QPointF(W-45,y+30))
                p.drawLine(QPointF(W-45,y+30),QPointF(W-37,y+19))
        if not c.outputs:f.text(p,'Нет подключённых устройств',20,ROW0+58,f.row,th.P('sub'))
        if len(c.outputs)>self.capacity(bottom):
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(th.P('sub'))
            track=self.capacity(bottom)*56
            p.drawRoundedRect(QRectF(W-9,ROW0+34+(track-24)*self.offset/max(1,len(c.outputs)-self.capacity(bottom)),3,24),1.5,1.5)
        message=self.status or c.error or 'Переключает звук Windows и устройство для связи'
        f.text(p,ellipsize(message,f.fm(f.small),W-36),18,bottom+10,f.small,th.P('sub'))
        p.restore()
    def close(self):
        for c in self.controllers.values():c.close()
