"""Shared painted surface for companion windows; uses the player's live theme."""
from PySide6.QtCore import QRectF,Qt
from PySide6.QtGui import QPainterPath,QLinearGradient,QPen,QColor
from .theme import qc
from .customization import effect_scale, paint_effect

def paint_surface(p,rect,owner):
    th=owner.theme
    p.setRenderHint(p.RenderHint.Antialiasing)
    path=QPainterPath();path.addRoundedRect(rect,22,22)
    gradient=QLinearGradient(rect.topLeft(),rect.bottomRight())
    gradient.setColorAt(0,qc(th.cur['tl']));gradient.setColorAt(1,qc(th.cur['br']))
    p.fillPath(path,gradient)
    image=owner.bg_image
    if image is not None and not image.isNull() and owner.cfg.get('bg_alpha',0)>0:
        p.save();p.setClipPath(path);p.setOpacity(owner.cfg['bg_alpha']/100)
        scale=max(rect.width()/image.width(),rect.height()/image.height())
        sw,sh=rect.width()/scale,rect.height()/scale
        p.drawImage(rect,image,QRectF((image.width()-sw)/2,(image.height()-sh)/2,sw,sh))
        p.restore()
    p.setPen(QPen(th.P('border'),1));p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(path)

def paint_button(p,rect,owner,hover=False,selected=False,key=None):
    th=owner.theme;style=owner.cfg.get('button_style','glass')
    motion=getattr(owner,'motion',None)
    h=motion.level(key) if motion and key else float(hover)
    press=motion.pulse(key) if motion and key else 0.
    scale=effect_scale(owner.cfg,press)
    dx=rect.width()*(1-scale)/2;dy=rect.height()*(1-scale)/2
    rect=rect.adjusted(dx,dy,-dx,-dy)
    p.setPen(Qt.PenStyle.NoPen)
    if style=='solid' or selected:
        p.setBrush(th.P('chip_sel'));p.drawRoundedRect(rect,10,10)
    elif style!='minimal' or h:
        a,b=th.P('chip').getRgb(),th.P('chip_h').getRgb()
        color=QColor(*(round(x+(y-x)*h) for x,y in zip(a,b)))
        if style=='minimal':color.setAlpha(round(color.alpha()*h))
        p.setBrush(color);p.drawRoundedRect(rect,10,10)
    if style=='neon' or selected:
        p.setPen(QPen(qc(th.cur['acc'],180 if selected else 90),1))
        p.setBrush(Qt.BrushStyle.NoBrush);p.drawRoundedRect(rect,10,10)

    if key:paint_effect(p,rect,owner,key)
