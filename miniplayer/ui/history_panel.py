"""Recent-track panel added to the Drift-style player."""
from PySide6.QtCore import QRectF, Qt, QPointF
from PySide6.QtGui import QColor, QPen, QPolygonF
from .surface import paint_button
from .anim import smooth

from ..config import W
from ..settings import load_history
from ..utils import ellipsize
from ..core.state import state

HISTORY_H = 354
ROW_TOP = 94
ROW_STEP = 41
VISIBLE_ROWS = 6
BUTTON_MARGIN = 14
BUTTON_TOP = ROW_TOP - 18
BUTTON_HEIGHT = 37


class HistoryPanel:
    def __init__(self, win):
        self.win = win
        self.title_font = win.fonts.make(16, True)
        self.track_font = win.fonts.make(12,True)

    def hit(self, x, y):
        if not BUTTON_MARGIN <= x < W - BUTTON_MARGIN:
            return None
        visible, offset = divmod(y - BUTTON_TOP, ROW_STEP)
        if not (0 <= visible < VISIBLE_ROWS and offset < BUTTON_HEIGHT):
            return None
        row = int(visible) + self.win.history_scroll
        if 0 <= row < len(load_history()):
            return f"history:{row}"
        return None

    def draw(self, p, opacity=1.0):
        w, f, th = self.win, self.win.fonts, self.win.theme
        rows = load_history()
        p.save()
        p.setOpacity(opacity*(.45+.55*smooth(w.motion.reveal)))
        f.text(p, "История треков", 18, 34, self.title_font, th.P("text"))
        f.text(p, "Нажми на трек, чтобы вернуться к нему", 18, 55, f.small, th.P("sub"))
        p.setPen(QPen(th.P("border"), 1))
        p.drawLine(18, 70, W - 18, 70)
        start = w.history_scroll
        for visible, row in enumerate(rows[start:start + VISIBLE_ROWS]):
            index = start + visible
            y = ROW_TOP + visible * ROW_STEP
            key = row.get("event_id") or (row.get("title"), row.get("artist"), row.get("app_id"))
            selected=key==w.history_selection
            rect = QRectF(BUTTON_MARGIN, BUTTON_TOP + visible * ROW_STEP,
                          W - 2 * BUTTON_MARGIN, BUTTON_HEIGHT)
            paint_button(p,rect,w,w.hover==f'history:{index}',selected,key=f'history:{index}')
            title = ellipsize(str(row.get("title", "")), f.fm(self.track_font), W - 94)
            details = str(row.get("artist", ""))
            if row.get("source_label"):
                details = f"{details} · {row['source_label']}" if details else row["source_label"]
            details = ellipsize(details, f.fm(f.small), W - 94)
            f.text(p,title,28,y-6,self.track_font,th.P('text'))
            f.text(p,details,28,y+10,f.small,th.P('sub'))
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(th.P('text' if selected else 'sub'))
            p.drawPolygon(QPolygonF([QPointF(W-40,y-5),QPointF(W-40,y+5),QPointF(W-32,y)]))
        if not rows:
            f.text(p, "Здесь появятся недавно проигранные треки", 20, ROW_TOP,
                   f.small, th.P("sub"))
        nav = state.get("history_navigation", {})
        status = {
            "searching": "Переключаюсь к выбранному треку…",
            "playing": "Переключился к выбранному треку",
            "opened": "Трек открыт в источнике · нажми Play там",
            "unsupported": "Источник не предоставил прямую ссылку",
            "source_missing": "Источник этого трека не найден",
            "error": "Не удалось переключиться к треку",
        }.get(nav.get("status"), "")
        if status:
            p.setPen(QPen(th.P("border"), 1))
            p.drawLine(18, HISTORY_H - 30, W - 18, HISTORY_H - 30)
            f.text(p, ellipsize(status, f.fm(f.small), W - 36), 18, HISTORY_H - 13,
                   f.small, th.P("sub"))
        p.restore()
