"""Панель настроек: отрисовка, попадание мышью, действия."""
from pathlib import Path
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QApplication, QFileDialog

from ..config import (ACCENTS, DEVICE_ROWS, ROW0, ROW_LABELS, ROW_STEP, ROWS, SETTINGS_H, SL_X0, SL_X1, SLIDERS, TOGGLES, W)
from ..utils import ellipsize
from .anim import smooth
from .layouts import SHAPE_LABELS, SHAPE_ORDER
from .theme import hsv, mixc, qc
from .clipboard import copy_text
from .surface import paint_button
from .audio_settings import AudioSettings

from .customization import CHOICES, NEW_SECTIONS, paint_effect

NoPen = Qt.PenStyle.NoPen
SECTIONS = {
    'player':['shape','scale','animation_profile','equalizer','equalizer_real'],
    'appearance':['theme','dynamic','accent','background','bg_alpha','button_style','alpha_c','alpha_e'],
    'behavior':['monitor','delay','always_expanded','topmost','taskbar','autostart','click_through'],
    'audio_devices':['output_device','input_device'],
    'devices':DEVICE_ROWS,
    'obs': ['obs_enabled','obs_theme','obs_accent','obs_font','obs_cover','obs_hide_paused','obs_link','obs_preview','obs_help'],
    'hotkeys': ['key_click','key_play','key_prev','key_next','key_visible','key_audio','key_help'],
}
SECTIONS.update(NEW_SECTIONS)


def row_y(name):
    return ROW0 + ROW_STEP * ROWS.index(name)


def w_has_background(win):
    return bool(str(win.cfg.get("background_image", "")).strip())


class SettingsPanel:
    def __init__(self, win):
        self.w = win
        self.section = None
        self.scroll_offset = 0
        self._scroll_target = None
        self._sections={}
        self.status = ''
        self.copy_until = 0.
        self.copy_busy = False
        self.copy_error = False
        self.audio=AudioSettings(win)
        self.group_font=win.fonts.make(13,True)

    def copy_obs_link(self, attempt=0):
        w=self.w
        if attempt==0:
            if self.copy_busy:return
            self.copy_until=0
            self.copy_error=False
            w.cfg['obs_enabled']=True
            w.change('obs_enabled')
        if not w.obs.url:
            self.status=w.obs.error or 'Не удалось включить OBS'
            self.copy_error=True
            self.copy_busy=False
        elif copy_text(w.obs.url,int(w.winId())):
            self.copy_until=time.monotonic()+3
            self.copy_busy=False
            self.status='Ссылка скопирована · OBS 640 × 160'
            QTimer.singleShot(3100,w.update)
        elif attempt<5:
            self.copy_busy=True
            self.status='Копирование…'
            QTimer.singleShot(80,lambda:self.copy_obs_link(attempt+1) if not w.shutdown_started else None)
        else:
            self.copy_busy=False
            self.copy_error=True
            self.status='Буфер занят — нажмите «Повторить»'
        w.dirty=True

    def copy_label(self):
        if self.copy_busy:return 'Копирование…'
        if time.monotonic()<self.copy_until:return 'Скопировано'
        return 'Повторить' if self.copy_error else 'Копировать'

    def step(self,dt):
        moving=False
        for key in SECTIONS:
            old=self._sections.get(key,0.);goal=float(self.section==key)
            new=old+(goal-old)*min(1.,max(0.,dt)*18)
            if abs(goal-new)<.005:new=goal
            self._sections[key]=new;moving=moving or new!=old
        if self._scroll_target is not None:
            if not moving:
                self._scroll_target=min(self._scroll_target,max(0,self.raw_y('reset')-self.bottom()+10))
            delta=self._scroll_target-self.scroll_offset
            self.scroll_offset+=delta*min(1.,max(0.,dt)*16)
            if abs(delta)<.3:self.scroll_offset=self._scroll_target;self._scroll_target=None
            moving=True
        return moving

    def row_progress(self,name):
        for section,children in SECTIONS.items():
            if name in children:return self._sections.get(section,0.)
        return 1.

    def rows(self):
        rows = []
        for name in ROWS:
            rows.append(name)
            if name == self.section or self._sections.get(name,0.)>0:
                rows.extend(SECTIONS[name])
        return rows

    def bottom(self):
        return SETTINGS_H - 28

    def raw_y(self, name):
        y=ROW0-19
        for row in self.rows():
            height=(38 if row in SECTIONS else 60 if row in ('output_device','input_device') else ROW_STEP)*self.row_progress(row)
            if row==name:return y+height/2
            y+=height
        return -10000

    def scroll(self, delta):
        if delta:self._scroll_target=None
        if self.audio.kind:
            if delta:self.audio.scroll(delta,self.bottom())
            return
        maximum = max(0, self.raw_y('reset') - self.bottom() + 10)
        self.scroll_offset = max(0,min(maximum,self.scroll_offset+delta))
        self.w.dirty = True

    def row_y(self, name):
        return self.raw_y(name) - self.scroll_offset

    # ---------- значения ----------
    def value(self, name):
        w = self.w
        return w.sl_tmp.get(name, w.cfg[name])

    @staticmethod
    def _frac(x, x0, x1):
        return max(0.0, min(1.0, (x - x0) / (x1 - x0)))

    def value_from_x(self, name, x):
        lo, hi, step, _f = SLIDERS[name]
        v = lo + self._frac(x, SL_X0, SL_X1) * (hi - lo)
        v = round(v / step) * step
        return round(max(lo, min(hi, v)), 2)

    # ---------- мышь ----------
    def hit(self, x, y):
        if self.audio.kind:return self.audio.hit(x,y,self.bottom())
        if not ROW0-12 <= y <= self.bottom():
            return None
        for name in self.rows():
            if self.row_progress(name)<.95:continue
            cy = self.row_y(name)
            radius=17 if name in SECTIONS else 24 if name in ('output_device','input_device') else 12
            if abs(y - cy) > radius:
                continue
            if name in ('output_device','input_device') and 20<=x<=W-20:return 's:'+name
            if name in CHOICES or name in ('pattern_file','effect_preview','sound_preview'):
                if 18<=x<=W-14:return 's:'+name
                continue
            if name in SECTIONS or (name.startswith(('obs_','key_')) and name not in TOGGLES):
                if name not in ('obs_help','key_help') and 18 <= x <= W-14:
                    return 's:' + name
                continue
            if name == "theme":
                if W - 160 <= x < W - 89:
                    return "s:theme:dark"
                if W - 89 <= x <= W - 18:
                    return "s:theme:light"
            elif name == "accent":
                for j in range(len(ACCENTS)):
                    cx = W - 25 - (len(ACCENTS) - 1 - j) * 21
                    if (x - cx) ** 2 + (y - cy) ** 2 <= 81:
                        return f"s:accent:{j}"
            elif name in SLIDERS:
                if SL_X0 - 8 <= x <= SL_X1 + 8:
                    return "sl:" + name
            elif name == "background":
                if w_has_background(self.w) and W - 39 <= x <= W - 12:
                    return "s:background_clear"
                if W - 190 <= x <= W - (44 if w_has_background(self.w) else 14):
                    return "s:background"
            elif name in ("shape", "button_style", "animation_profile", "monitor", "devices", "battery_style"):
                if (18 if name == 'devices' else W - 190) <= x <= W - 14:
                    return "s:" + name
            elif name == "reset":
                if abs(x - W / 2) < 70:
                    return "s:reset"
            elif name in TOGGLES:
                if W - 54 <= x <= W - 16:
                    return "s:" + name
                if name in ('device_mouse','device_keyboard','device_headset') and 120<=x<W-60:
                    return 'device:'+name[7:]
        return None

    def press(self, h, x):
        w, cfg = self.w, self.w.cfg
        if h.startswith('audio:'):
            self.audio.press(h.split(':',1)[1])
            return
        key = h[2:] if h.startswith('s:') else ''
        if key in CHOICES:
            choices=list(CHOICES[key]);current=cfg.get(key)
            cfg[key]=choices[(choices.index(current)+1)%len(choices)] if current in choices else choices[0]
            w.change(key)
            if key == 'button_effect':
                w.motion.configure(cfg)
                w.motion.trigger('s:effect_preview')
                w.motion.trigger('s:button_effect')
                w.dirty=True
            return
        if key=='pattern_file':
            path,_=QFileDialog.getOpenFileName(w,'Выбрать рисунок','','Изображения (*.png *.jpg *.jpeg *.webp)')
            if path:cfg['pattern_file']=path;cfg['pattern']='custom';w.change('pattern_file')
            return
        if key=='effect_preview':
            w.motion.trigger(h);w.dirty=True;return
        if key=='sound_preview':
            w.sounds.play();return
        if key=='animation_profile':
            choices=('smooth','spring','minimal')
            current=cfg.get(key,'smooth')
            cfg[key]=choices[(choices.index(current)+1)%3] if current in choices else 'smooth'
            w.change(key)
            return
        if key in ('output_device','input_device'):
            self.audio.open(key.split('_')[0])
            return
        if key in SECTIONS:
            self.section = None if self.section == key else key
            self.audio.kind=None
            self.status=''
            w.device_settings_open=self.section=='devices'
            if self.section=='audio_devices':self.audio.refresh(True)
            # Bring the expanded section to the top without resizing the player.
            self._scroll_target = max(0,self.raw_y(key)-ROW0)
            w.dirty = True
            return
        if key.startswith('key_') and key != 'key_help':
            from .shortcuts import ShortcutDialog
            ShortcutDialog(w,key[4:]).exec()
            w.dirty = True
            return
        if key in ('obs_theme','obs_accent','obs_font'):
            choices = {'obs_theme':('dark','light','transparent'), 'obs_accent':tuple(range(6)),
                       'obs_font':(18,22,24,28,32,36)}[key]
            cfg[key] = choices[(choices.index(cfg[key])+1)%len(choices)] if cfg[key] in choices else choices[0]
            w.change(key)
            return
        if key in ('obs_link','obs_preview'):
            if key=='obs_link':
                self.copy_obs_link()
                return
            if w.obs.url:
                from PySide6.QtGui import QDesktopServices
                from PySide6.QtCore import QUrl
                if not QDesktopServices.openUrl(QUrl(w.obs.url)):
                    self.status='Не удалось открыть браузер — скопируйте ссылку'
            else:
                self.status = w.obs.error or 'Сначала включите оверлей'
            w.dirty = True
            return
        if h.startswith('device:'):
            kind=h.split(':',1)[1]
            choices=['']+[s.uid for s in w.device_panel.service.candidates if s.kind==kind]
            key='device_'+kind+'_id'
            current=cfg.get(key,'')
            cfg[key]=choices[(choices.index(current)+1)%len(choices)] if current in choices else ''
            w.change(key)
        elif h.startswith("s:theme:"):
            cfg["theme"] = h.split(":")[2]
            w.change("theme")
        elif h.startswith("s:accent:"):
            cfg["accent"] = int(h.split(":")[2])
            cfg["dynamic"] = False
            w.change("accent")
        elif h == "s:reset":
            w.reset_cfg()
        elif h == "s:shape":
            current = cfg.get("shape", "horizontal")
            index = SHAPE_ORDER.index(current) if current in SHAPE_ORDER else 0
            cfg["shape"] = SHAPE_ORDER[(index + 1) % len(SHAPE_ORDER)]
            w.change("shape")
        elif h == "s:background":
            path, _ = QFileDialog.getOpenFileName(
                w, "Выбрать фоновую картинку", "", "Изображения (*.png *.jpg *.jpeg *.bmp *.webp)"
            )
            if path:
                cfg["background_image"] = path
                w.change("background_image")
        elif h == "s:background_clear":
            cfg["background_image"] = ""
            w.change("background_image")
        elif h == "s:button_style":
            styles = ("glass", "minimal", "solid", "neon")
            current = cfg.get("button_style", "glass")
            index = styles.index(current) if current in styles else -1
            cfg["button_style"] = styles[(index + 1) % len(styles)]
            w.change("button_style")
        elif h == "s:monitor":
            w.next_monitor()
        elif h == "s:devices":
            self.section = None
            w.device_settings_open = not w.device_settings_open
            w.dirty = True
        elif h == "s:battery_style":
            styles = ('percent', 'battery', 'both')
            current = cfg.get('battery_style', 'both')
            cfg['battery_style'] = styles[(styles.index(current) + 1) % 3] if current in styles else 'both'
            w.change('battery_style')
        elif h.startswith("s:"):
            key = h[2:]
            cfg[key] = not cfg[key]
            w.change(key)
        elif h.startswith("sl:"):
            w.sl_drag = h[3:]
            self.drag(x)

    def drag(self, x):
        w = self.w
        name = w.sl_drag
        w.sl_tmp[name] = self.value_from_x(name, x)
        if name != "scale":                    # масштаб применяем после отпускания кнопки
            w.cfg[name] = w.sl_tmp[name]

    # ---------- отрисовка ----------
    def draw(self, p, v):
        if v < 0.01:
            return
        w, th, f = self.w, self.w.theme, self.w.fonts
        v*=.45+.55*smooth(w.motion.reveal)
        if self.audio.kind:
            self.audio.draw(p,v,self.bottom())
            return
        self.scroll(0) if self.scroll_offset > max(0,self.raw_y('reset')-self.bottom()+10) else None
        acc = th.cur["acc"]
        p.save()
        p.setClipRect(QRectF(10,ROW0-19,W-20,self.bottom()-(ROW0-19)), Qt.ClipOperation.IntersectClip)
        p.setOpacity(v)
        for name in self.rows():
            progress=self.row_progress(name)
            if progress<.85:continue
            p.setOpacity(v*progress)
            cy = self.row_y(name)
            half=16 if name in SECTIONS else 24 if name in ('output_device','input_device') else 10
            if cy-half < ROW0-19 or cy+half > self.bottom():
                continue
            if name == "reset":
                col = th.P("text" if w.hover == "s:reset" else "sub")
                f.text(p, "Сбросить настройки", W / 2, cy, f.row, col, center=True)
                continue
            if name in SECTIONS:
                active=name==self.section
                paint_button(p,QRectF(12,cy-16,W-24,32),w,w.hover=='s:'+name,active,key='s:'+name)
                f.text(p,ROW_LABELS[name],24,cy,self.group_font,th.P('text'))
                summaries={'player':SHAPE_LABELS.get(w.cfg.get('shape'),''),
                           'appearance':'Светлая' if w.cfg['theme']=='light' else 'Тёмная',
                           'behavior':'Окно и управление','audio_devices':'Ввод и вывод',
                           'devices':'Включено' if w.cfg['devices_enabled'] else 'Выключено',
                           'obs':'Включено' if w.cfg['obs_enabled'] else 'Выключено','hotkeys':'Назначить'}
                f.text(p,'Свернуть −' if active else summaries.get(name,'Настроить')+' ›',W-24,cy,f.small,th.P('sub'),right=True)
                continue
            if name in ('output_device','input_device'):
                self.audio.route_button(p,name.split('_')[0],cy)
                continue
            if w.motion.level('s:'+name)>.001:
                p.setPen(NoPen);p.setBrush(th.P('hov',.055*w.motion.level('s:'+name)))
                p.drawRoundedRect(QRectF(16,cy-12,W-32,24),7,7)
            f.text(p,ROW_LABELS[name],24,cy,f.row,th.P('text'))
            if name in CHOICES or name in ('pattern_file','effect_preview','sound_preview'):
                label=CHOICES[name].get(w.cfg.get(name),'—') if name in CHOICES else 'Нажмите' if name.endswith('preview') else 'Выбрать…'
                rect=QRectF(W-178,cy-11,160,22)
                paint_button(p,rect,w,key='s:'+name)
                f.text(p,ellipsize(label,f.fm(f.small),150),W-23,cy,f.small,th.P('sub'),right=True)
            elif name.startswith('key_') and name != 'key_help':
                f.text(p,w.shortcuts.bindings.get(name[4:]) or 'Назначить',W-18,cy,f.small,th.P('sub'),right=True)
            elif name == 'obs_theme':
                f.text(p,{'dark':'Тёмная','light':'Светлая','transparent':'Без фона'}.get(w.cfg[name],'Тёмная'),W-18,cy,f.small,th.P('sub'),right=True)
            elif name == 'obs_accent':
                from ..core.obs_overlay import COLORS
                p.setPen(NoPen);p.setBrush(QColor(COLORS[int(w.cfg[name])%len(COLORS)]));p.drawEllipse(QPointF(W-25,cy),7,7)
            elif name=='obs_font':
                f.text(p,str(w.cfg[name])+' px',W-18,cy,f.small,th.P('sub'),right=True)
            elif name in ('obs_link','obs_preview'):
                copied=name=='obs_link' and time.monotonic()<self.copy_until
                if name=='obs_link':
                    p.setPen(NoPen);p.setBrush(th.P('chip_sel') if copied else th.P('chip'))
                    p.drawRoundedRect(QRectF(W-139,cy-10,125,20),10,10)
                f.text(p,self.copy_label() if name=='obs_link' else 'Открыть',W-(39 if copied else 22),cy,f.small,th.P('text'),right=True)
                if copied:
                    p.setPen(QPen(th.P('text'),1.5))
                    p.drawLine(QPointF(W-32,cy),QPointF(W-28,cy+4))
                    p.drawLine(QPointF(W-28,cy+4),QPointF(W-22,cy-4))
            elif name == "theme":
                x0 = W - 160
                p.setPen(NoPen)
                p.setBrush(th.P("chip"))
                p.drawRoundedRect(QRectF(x0, cy - 10, 142, 20), 10, 10)
                p.setBrush(th.P("chip_sel"))
                p.drawRoundedRect(QRectF(x0 + 71 * th.lt + 1, cy - 9, 69, 18), 9, 9)
                f.text(p, "Тёмная", x0 + 35.5, cy, f.row, th.P("text" if th.lt < 0.5 else "sub"), center=True)
                f.text(p, "Светлая", x0 + 106.5, cy, f.row, th.P("text" if th.lt >= 0.5 else "sub"), center=True)
            elif name in TOGGLES:
                if name in ('device_mouse','device_keyboard','device_headset'):
                    selected=w.cfg.get(name+'_id','')
                    model=next((s.name for s in w.device_panel.service.candidates if s.uid==selected),'Не подключено') if selected else 'Авто'
                    f.text(p,ellipsize(model,f.fm(f.small),175),W-66,cy,f.small,th.P('sub'),right=True)
                if name == 'click_through':
                    f.text(p, w.hotkey.label, W-64, cy, f.small, th.P('sub'), right=True)
                t = smooth(w.tg.get(name, float(bool(w.cfg[name]))))
                off = th.rgb("track")
                p.setPen(NoPen)
                p.setBrush(qc(mixc(off, acc, t), 90 + 165 * t))
                p.drawRoundedRect(QRectF(W - 52, cy - 9, 34, 18), 9, 9)
                p.setBrush(QColor(255, 255, 255))
                p.drawEllipse(QPointF(W - 52 + 9 + 16 * t, cy), 7, 7)
            elif name in SLIDERS:
                lo, hi, _st, fmtf = SLIDERS[name]
                val = self.value(name)
                fx = SL_X0 + (SL_X1 - SL_X0) * (val - lo) / (hi - lo)
                p.setPen(NoPen)
                p.setBrush(th.P("track"))
                p.drawRoundedRect(QRectF(SL_X0, cy - 2, SL_X1 - SL_X0, 4), 2, 2)
                p.setBrush(qc(acc))
                p.drawRoundedRect(QRectF(SL_X0, cy - 2, max(fx - SL_X0, 0.5), 4),
                                  min(2.0, max(0.1, (fx - SL_X0) / 2)), min(2.0, max(0.1, (fx - SL_X0) / 2)))
                p.setBrush(th.P("knob"))
                kr = 5.5 if w.sl_drag == name else 4.6
                p.drawEllipse(QPointF(fx, cy), kr, kr)
                f.text(p, fmtf(val), W - 18, cy, f.small, th.P("sub"), right=True)
            elif name == "accent":
                for j, hue in enumerate(ACCENTS):
                    cx = W - 25 - (len(ACCENTS) - 1 - j) * 21
                    p.setPen(NoPen)
                    p.setBrush(qc(hsv(hue, 0.7, 1.0)))
                    p.drawEllipse(QPointF(cx, cy), 7, 7)
                    if not w.cfg["dynamic"] and j == int(w.cfg["accent"]) % len(ACCENTS):
                        p.setBrush(Qt.BrushStyle.NoBrush)
                        p.setPen(QPen(th.P("text"), 1.8))
                        p.drawEllipse(QPointF(cx, cy), 9.5, 9.5)
            elif name == "shape":
                f.text(p, SHAPE_LABELS.get(w.cfg.get("shape"), SHAPE_LABELS["horizontal"]),
                       W - 18, cy, f.small, th.P("sub"), right=True)
            elif name == 'devices':
                f.text(p, 'Свернуть' if w.device_settings_open else 'Настроить',
                       W - 34, cy, f.small, th.P('sub'), right=True)
                p.setPen(QPen(th.P('sub'), 1.5))
                direction = -1 if w.device_settings_open else 1
                p.drawLine(QPointF(W - 27, cy - direction * 2), QPointF(W - 23, cy + direction * 2))
                p.drawLine(QPointF(W - 23, cy + direction * 2), QPointF(W - 19, cy - direction * 2))
            elif name == 'battery_style':
                label = {'percent': 'Процент', 'battery': 'Батарея', 'both': 'Батарея + процент'}
                f.text(p, label.get(w.cfg.get(name), label['both']), W - 18, cy, f.small, th.P('sub'), right=True)
            elif name == "background":
                selected = w_has_background(w)
                value = Path(w.cfg.get("background_image", "")).name or "Выбрать файл…"
                text_right = W - (48 if selected else 18)
                f.text(p, ellipsize(value, f.fm(f.small), 146 if selected else 166),
                       text_right, cy, f.small, th.P("sub"), right=True)
                if selected:
                    hovered = w.hover == "s:background_clear"
                    p.setPen(QPen(th.P("text" if hovered else "sub"), 1.5))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(QRectF(W - 33, cy - 8, 16, 16))
                    p.drawLine(QPointF(W - 29, cy - 4), QPointF(W - 21, cy + 4))
                    p.drawLine(QPointF(W - 21, cy - 4), QPointF(W - 29, cy + 4))
            elif name == 'animation_profile':
                labels={'smooth':'Плавные','spring':'Упругие','minimal':'Минимальные'}
                f.text(p,labels.get(w.cfg.get(name),'Плавные'),W-18,cy,f.small,th.P('sub'),right=True)
            elif name == "button_style":
                labels = {"glass": "Стекло", "minimal": "Минимал", "solid": "Плотные", "neon": "Неон"}
                f.text(p, labels.get(w.cfg.get("button_style"), "Стекло"), W - 18, cy,
                       f.small, th.P("sub"), right=True)
            elif name == "monitor":
                screens = w.screen_names()
                index = int(w.cfg.get("monitor", 0))
                value = f"{index + 1}: {screens[index]}" if screens else "Монитор не найден"
                f.text(p, ellipsize(value, f.fm(f.small), 166), W - 18, cy, f.small,
                       th.P("sub"), right=True)
        p.restore()
        p.setOpacity(1.0)
        maximum = max(0,self.raw_y('reset')-self.bottom()+10)
        if maximum:
            track = self.bottom() - ROW0
            p.setPen(NoPen);p.setBrush(th.P('sub'))
            p.drawRoundedRect(QRectF(W-7,ROW0+(track-35)*self.scroll_offset/maximum,3,35),1.5,1.5)
        help_text='От звука: вкл. · декоративный: выкл.' if self.section=='player' else 'Выберите раздел · колесо мыши — прокрутка'
        message = self.status or getattr(self.w.obs,'error','') or (w.spectrum.error if w.cfg.get('equalizer_real') else '') or help_text
        f.text(p,ellipsize(message,f.fm(f.small),W-30),18,self.bottom()+10,f.small,th.P('sub'))
