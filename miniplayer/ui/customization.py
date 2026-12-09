"""Finite button effects and cached decoration; no timers or window geometry."""
import math
from PySide6.QtCore import QRectF, QPointF, Qt
from PySide6.QtGui import QImage, QPainter, QPainterPath, QColor, QBrush

from ..customization_config import CHOICES, NEW_SECTIONS, LABELS, DEFAULTS, SLIDERS

# Original monochrome pixel geometry, never system emoji glyphs.
PIXELS={
 'heart':['01100110','11111111','11111111','01111110','00111100','00011000'],
 'banana':['00000010','00000110','00001110','10011100','11111000','01110000'],
 'pacman':['00111100','01111110','11111000','11100000','11111000','01111110','00111100'],
 'flower':['00011000','00111100','11011011','11111111','01111110','00011000','00011000','00110000'],
}

def effect_scale(cfg, pulse):
    amount=max(0,min(100,cfg.get('effect_intensity',50)))/100
    effect=cfg.get('button_effect','press')
    return 1-.045*amount*pulse if effect in ('press','bounce') else 1.

def paint_effect(p,rect,owner,key,ellipse=False):
    cfg=owner.cfg;effect=cfg.get('button_effect','press');motion=owner.motion
    if effect not in ('wave','glow'):return
    h=motion.level(key);age=motion.pulses.get(key)
    amount=cfg.get('effect_intensity',50)/100
    path=QPainterPath()
    if ellipse:path.addEllipse(rect)
    else:path.addRoundedRect(rect,10,10)
    p.save();p.setClipPath(path,Qt.ClipOperation.IntersectClip)
    color=QColor(owner.theme.P('text'))  # never mutate the theme's cached palette
    if effect=='glow':
        color.setAlpha(round(95*amount*max(h,abs(motion.pulse(key)))))
        p.fillPath(path,color)
    elif age is not None:
        t=min(1.,age/.32);color.setAlpha(round(88*amount*(1-t)))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(color)
        point=getattr(motion,'origins',{}).get(key)
        center=QPointF(*point) if point and rect.contains(QPointF(*point)) else rect.center()
        radius=max(rect.width(),rect.height())*t*1.5
        p.drawEllipse(center,radius,radius)
    p.restore()

def monochrome(image):
    import numpy as np

    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    if image.isNull():
        return image
    rgba = np.frombuffer(image.bits(), dtype=np.uint8).reshape(image.height(), image.width(), 4)
    gray = np.rint(.2126 * rgba[:, :, 0] + .7152 * rgba[:, :, 1] + .0722 * rgba[:, :, 2])
    rgba[:, :, :3] = gray[:, :, None]
    return image


class PatternLayer:
    def __init__(self):self.image=None;self.key=None;self.tile=None;self.revision=0
    def set_image(self,image):self.image=image;self.revision+=1;self.key=None
    def paint(self,p,rect,cfg,light):
        kind=cfg.get('pattern','none')
        if kind=='none' or not cfg.get('pattern_opacity',8):return
        key=(kind,cfg.get('pattern_size',24),cfg.get('pattern_density',70),cfg.get('pattern_gap',20),cfg.get('pattern_layout','offset'),light,self.revision)
        if key!=self.key:
            self.key=key;size=int(key[1]);gap=int(key[3]);step=round((size+gap)*100/max(20,key[2]))
            self.tile=QImage(step*2,step*2,QImage.Format.Format_ARGB32_Premultiplied);self.tile.fill(Qt.GlobalColor.transparent)
            q=QPainter(self.tile)
            for row in range(2):
                for col in range(-1,3):
                    x=col*step+(step//2 if row and key[4]=='offset' else 0);y=row*step
                    if kind=='custom' and self.image is not None:
                        img=self.image;ratio=min(size/img.width(),size/img.height())
                        dw,dh=img.width()*ratio,img.height()*ratio
                        q.drawImage(QRectF(x+(size-dw)/2,y+(size-dh)/2,dw,dh),img)
                    elif kind in PIXELS:
                        pixels=PIXELS[kind];unit=size/max(len(pixels),len(pixels[0]))
                        color=QColor('#16121e' if light else '#ffffff')
                        for yy,line in enumerate(pixels):
                            for xx,value in enumerate(line):
                                if value=='1':q.fillRect(QRectF(x+xx*unit,y+yy*unit,unit,unit),color)
            q.end()
        p.save();p.setOpacity(p.opacity()*cfg.get('pattern_opacity',8)/100)
        p.fillRect(rect,QBrush(self.tile));p.restore()
