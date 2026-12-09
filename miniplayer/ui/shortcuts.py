"""Validated, transactional global shortcut customization."""
from PySide6.QtCore import Qt,QRectF,QPropertyAnimation,QEasingCurve
from PySide6.QtGui import QKeySequence,QPainter
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout
from .surface import paint_surface

ACTIONS = {'click':'Клик сквозь виджет', 'play':'Пауза / воспроизведение',
           'prev':'Предыдущий трек', 'next':'Следующий трек',
           'visible':'Показать / скрыть', 'audio':'Устройства звука'}


def parse_shortcut(text):
    parts = str(text).split('+')
    if len(parts) != 3 or len(set(parts)) != 3:
        raise ValueError('Нужны две клавиши Ctrl / Alt / Shift и одна клавиша')
    bits = {'Ctrl':2, 'Alt':1, 'Shift':4}
    if any(p not in bits for p in parts[:2]):
        raise ValueError('Клавиша Windows не используется')
    key = parts[2].upper()
    if len(key) == 1 and key.isascii() and key.isalnum():
        vk = ord(key)
    elif key.startswith('F') and key[1:].isdigit() and 1 <= int(key[1:]) <= 11:
        vk = 0x70 + int(key[1:]) - 1
    else:
        raise ValueError('Выберите букву, цифру или F1–F11')
    # Avoid common Windows shortcuts and layout changes; Windows key/F12 excluded above.
    if set(parts[:2]) == {'Ctrl','Shift'} and key in ('N','T','W'):
        raise ValueError('Это сочетание часто используется Windows / браузером')
    return bits[parts[0]] | bits[parts[1]], vk


class ShortcutManager:
    def __init__(self, owner, callbacks):
        self.owner, self.callbacks = owner, callbacks
        self.handles = {'click':owner.hotkey}
        self.next_id = 0x5000
        saved = owner.cfg.get('shortcuts', {})
        saved = saved if isinstance(saved, dict) else {}
        self.bindings = {action:'' for action in ACTIONS}
        self.bindings['click'] = owner.hotkey.label if owner.hotkey.available else ''
        self.error = ''
        for action, key in saved.items():
            if action in ACTIONS and key:
                self.bind(action, key)
        owner.cfg['shortcuts'] = dict(self.bindings)

    def bind(self, action, text):
        from .hotkey import GlobalHotkey
        if action not in ACTIONS:
            return False
        if not text:
            if action == 'click':
                self.error = 'Клавишу возврата управления нельзя отключить'
                return False
            old = self.handles.pop(action, None)
            if old: old.close()
            self.bindings[action] = ''
            self.owner.cfg['shortcuts'] = dict(self.bindings)
            self.error = ''
            return True
        try:
            spec = parse_shortcut(text)
            for other, assigned in self.bindings.items():
                if other != action and assigned and parse_shortcut(assigned) == spec:
                    raise ValueError('Уже назначено другому действию')
        except ValueError as exc:
            self.error = str(exc)
            return False
        if self.bindings.get(action) == text:
            self.error = ''
            return True
        handle = GlobalHotkey(self.callbacks[action])
        handle.ID = self.next_id
        self.next_id += 1
        if not handle.register(text):
            self.error = 'Сочетание занято или недоступно. Прежнее сохранено.'
            return False
        old = self.handles.get(action)
        self.handles[action] = handle
        if old: old.close()
        self.bindings[action] = text
        if action == 'click':
            self.owner.hotkey = handle
        self.owner.cfg['shortcuts'] = dict(self.bindings)
        self.error = ''
        return True

    def close(self):
        for handle in self.handles.values():
            handle.close()
        self.handles.clear()


class ShortcutDialog(QDialog):
    def __init__(self, owner, action):
        super().__init__(owner)
        self.owner, self.action = owner, action
        self.setWindowTitle(ACTIONS[action])
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint,True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setFixedWidth(round(340 * owner.sc))
        ink=owner.theme.P('text').name()
        sub=owner.theme.P('sub').name()
        accent=owner.theme.P('chip_sel')
        fill=f'rgba({accent.red()},{accent.green()},{accent.blue()},{accent.alpha()})'
        border=owner.theme.P('border').name()
        self.setStyleSheet(f'QLabel{{background:transparent;color:{ink};padding:8px;font:12px "Segoe UI"}} QPushButton{{background:{fill};color:{ink};border:1px solid {border};border-radius:10px;padding:9px;font:12px "Segoe UI"}} QPushButton:hover{{color:{sub}}}')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18,14,18,18)
        title=QLabel(ACTIONS[action]);title.setStyleSheet(f'font:bold 16px "Segoe UI";color:{ink}')
        layout.addWidget(title)
        self.note = QLabel('Нажмите две клавиши Ctrl / Alt / Shift\nи букву, цифру или F1–F11.\nEsc — отмена.')
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        if action != 'click':
            clear = QPushButton('Отключить сочетание')
            clear.clicked.connect(lambda:self.assign(''))
            layout.addWidget(clear)
        cancel = QPushButton('Отмена')
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel)
        self.appear=QPropertyAnimation(self,b'windowOpacity',self)
        profile=owner.cfg.get('animation_profile','smooth')
        self.appear.setDuration({'smooth':180,'spring':240,'minimal':70}.get(profile,180))
        self.appear.setStartValue(.35);self.appear.setEndValue(1.)
        self.appear.setEasingCurve(QEasingCurve.Type.OutCubic)

    def showEvent(self,event):
        super().showEvent(event)
        self.appear.start()

    def paintEvent(self,event):
        painter=QPainter(self)
        paint_surface(painter,QRectF(.5,.5,self.width()-1,self.height()-1),self.owner)

    def assign(self, text):
        if self.owner.shortcuts.bind(self.action, text):
            self.owner.change('shortcuts')
            self.accept()
        else:
            self.note.setText(self.owner.shortcuts.error)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        if event.key() in (Qt.Key.Key_Control,Qt.Key.Key_Shift,Qt.Key.Key_Alt,Qt.Key.Key_Meta):
            return
        if not event.isAutoRepeat():
            self.assign(QKeySequence(event.keyCombination()).toString(QKeySequence.SequenceFormat.PortableText))
