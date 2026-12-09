"""One lazily allocated, cached Qt sound effect. No polling or worker process."""
from pathlib import Path
import time

class InterfaceSounds:
    def __init__(self,owner):self.owner=owner;self.effect=None;self.source=None;self.last=-1.;self.error=''
    def configure(self):
        from PySide6.QtCore import QUrl
        key=self.owner.cfg.get('ui_sound','silent')
        volume=max(0,min(100,self.owner.cfg.get('sound_volume',35)))/100
        if key=='silent' or volume==0:
            if self.effect:self.effect.stop();self.effect.deleteLater();self.effect=None
            self.source=None;return
        if key not in ('moon_click','soft_tap','pixel_pop'):return
        if self.effect is None:
            from PySide6.QtMultimedia import QSoundEffect
            self.effect=QSoundEffect(self.owner)
        if key!=self.source:
            self.effect.stop();self.effect.setSource(QUrl.fromLocalFile(str(Path(__file__).resolve().parents[2]/'assets'/'sounds'/(key+'.wav'))));self.source=key
        self.effect.setVolume(volume)
    def play(self):
        self.configure()
        if self.effect is None:return
        from PySide6.QtMultimedia import QSoundEffect
        if self.effect.status()!=QSoundEffect.Status.Ready:
            self.owner.panel.status='Звук загружается' if self.effect.status()!=QSoundEffect.Status.Error else 'Не удалось загрузить звук'
            self.owner.dirty=True;return
        now=time.monotonic()
        if now-self.last<.065:return
        self.last=now;self.effect.stop();self.effect.play()
    def close(self):
        if self.effect:self.effect.stop();self.effect.deleteLater();self.effect=None
