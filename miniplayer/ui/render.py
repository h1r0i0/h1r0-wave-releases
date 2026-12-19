"""Отрисовка карточки: фон, обложка, текст, кнопки, полосы прогресса и громкости."""
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF

from ..config import (BTN_Y, C, CHIP_Y, CX, CY, HC, PROG_Y, PX0, PX1, R, TX0, VOL_Y,
                      VX0, VX1, W)
from ..core.state import state
from ..utils import ellipsize, fmt
from .anim import ease, smooth
from .customization import effect_scale, paint_effect
from .layouts import control_layout, volume_reveal, equalizer_rects, get_layout, header_geometry
from .theme import RED, WHITE, mixc, qc

NoPen = Qt.PenStyle.NoPen
Solid = Qt.PenStyle.SolidLine
Round = Qt.PenCapStyle.RoundCap
RJoin = Qt.PenJoinStyle.RoundJoin


class Renderer:
    def __init__(self, win):
        self.w = win
        self.fonts = win.fonts
        self.theme = win.theme

    def reveal(self, bottom):
        """0..1: насколько нижний край карточки уже «дорос» до элемента."""
        return smooth((self.w.h - bottom + 14) / 14.0)

    # ---------- главный метод ----------
    def paint(self, p):
        w, th = self.w, self.theme
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.scale(w.sc, w.sc)

        shape = w.cfg.get("shape", "horizontal")
        layout = get_layout(shape)
        panel_mode = w.settings_open or w.history_open or w.es > 0.02
        card_x, card_y, card_w, h = w.visible_card_rect
        p.translate(-card_x, -card_y)
        card = QPainterPath()
        card.addRoundedRect(QRectF(card_x + 0.5, card_y + 0.5, card_w - 1, h - 1), R, R)
        g = QLinearGradient(QPointF(card_x, card_y), QPointF(card_x + card_w, card_y + h))
        g.setColorAt(0.0, qc(th.cur["tl"]))
        g.setColorAt(1.0, qc(th.cur["br"]))
        p.fillPath(card, QBrush(g))
        p.setClipPath(card)                       # всё, что ниже края карточки, обрезается
        image = w.bg_image
        if image is not None and not image.isNull() and w.cfg.get("bg_alpha", 0) > 0:
            target_ratio = card_w / max(1.0, h)
            source_ratio = image.width() / max(1.0, image.height())
            if source_ratio > target_ratio:
                sw = image.height() * target_ratio
                source = QRectF((image.width() - sw) / 2, 0, sw, image.height())
            else:
                sh = image.width() / max(0.01, target_ratio)
                source = QRectF(0, (image.height() - sh) / 2, image.width(), sh)
            p.setOpacity(float(w.cfg["bg_alpha"]) / 100.0)
            p.drawImage(QRectF(card_x, card_y, card_w, h), image, source)
            p.setOpacity(1.0)

        w.pattern_layer.paint(p,QRectF(card_x,card_y,card_w,h),w.cfg,th.lt>.5)

        if w.showing_history:
            # The history owns the top area; don't paint the current track behind its header.
            pass
        elif w.settings_open:
            f=w.fonts;kind=w.panel.audio.kind
            title='Вывод звука' if kind=='output' else 'Микрофон' if kind=='input' else 'Настройки'
            f.text(p,title,22,39,f.title,th.P('text'))
            f.text(p,'Звук · выберите устройство' if kind else 'h1r0 wave · настройте под себя',22,63,f.small,th.P('sub'))
        elif w.cfg.get("shape", "horizontal") != "horizontal" and not panel_mode:
            self._shaped_header(p, layout, card_x, w.visible_card_rect)
        else:
            self._cover(p)
            self._texts(p)
            self._dots(p)

        self._corner_buttons(p, card_x, card_w)
        self._controls(p, (1.0 - smooth(w.es * 2.2)) * smooth((w.e - 0.35) / 0.65), w.visible_card_rect)
        panel_opacity = smooth((w.es - 0.35) / 0.65) * w.ctl
        if w.showing_history:
            w.history_panel.draw(p, panel_opacity)
        else:
            w.panel.draw(p, panel_opacity)

        if w.click_hint_visible:
            self._click_hint(p)
        p.setClipping(False)
        p.setOpacity(1.0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(th.P("border"), 1))
        p.drawPath(card)

    def _click_hint(self, p):
        """Small opaque badge in the compact card's free area; never takes input."""
        w, f = self.w, self.fonts
        x, y, width, height = w.visible_card_rect
        compact = w.e < .2
        shape = w.cfg.get('shape')
        if compact and shape == 'horizontal':
            rect, lines = QRectF(x + 92, y + 66, 164, 20), [w.hotkey.label + ' · управление']
        elif compact and shape == 'square':
            rect, lines = QRectF(x + 6, y + 58, width - 12, 28), [w.hotkey.label, 'Вернуть управление']
        elif compact and shape == 'vertical':
            parts = w.hotkey.label.split('+')
            rect, lines = QRectF(x + 5, y + height - 62, width - 10, 54), [' + '.join(parts[:-1]), parts[-1], 'Управление']
        else:
            rect, lines = QRectF(x + 10, y + height - 39, width - 20, 30), [w.hotkey.label, 'Вернуть управление']
        p.save()
        p.setOpacity(1)
        p.setPen(QPen(QColor(255, 255, 255, 100), .7))
        p.setBrush(QColor(19, 20, 32, 244))
        p.drawRoundedRect(rect, 7, 7)
        step = rect.height() / len(lines)
        for i, line in enumerate(lines):
            f.text(p, line, rect.center().x(), rect.y() + step * (i + .5), f.small, QColor('white'), center=True)
        p.restore()

    def _shaped_header(self, p, layout, offset, card_rect):
        w, th, f = self.w, self.theme, self.fonts
        cover, artist, title, text_width = header_geometry(w.cfg.get("shape"), w.e)
        x, y, size = cover
        self._draw_cover_box(p, QRectF(offset + x, y, size, size))
        for name, position, expanded_font, color in (
            ("artist", artist, f.artist, "sub"), ("title", title, f.title, "text"),
        ):
            # Scale one text layer continuously: crossfading two font sizes
            # produces visibly doubled letters halfway through the transition.
            compact_scale = f.small.pixelSize() / expanded_font.pixelSize()
            text_scale = compact_scale + (1 - compact_scale) * w.e
            text = ellipsize(w.txt[name]["show"], f.fm(expanded_font), text_width / text_scale)
            p.save()
            p.translate(offset + position[0], position[1])
            p.scale(text_scale, text_scale)
            p.setOpacity(smooth(w.txt[name]["t"]))
            f.text(p, text, 0, 0, expanded_font, th.P(color), center=layout["center_text"])
            p.restore()
        p.setOpacity(1.0)

    def _draw_cover_box(self, p, target):
        w, th, f = self.w, self.theme, self.fonts
        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(target, 12, 12)
        p.setClipPath(clip, Qt.ClipOperation.IntersectClip)

        def draw_tile(tile, opacity):
            p.setOpacity(opacity)
            if tile is None:
                p.fillPath(clip, QBrush(th.P("hov", 0.14)))
                f.text(p, "♪", target.center().x(), target.center().y(), f.note,
                       th.P("note"), center=True)
            else:
                p.drawPixmap(target, tile, QRectF(tile.rect()))

        if w.cv_k >= 1.0:
            draw_tile(w.cv_to, 1.0)
        else:
            draw_tile(w.cv_from, 1.0)
            draw_tile(w.cv_to, smooth(w.cv_k))
        p.setOpacity(1.0)
        p.restore()

    # ---------- обложка ----------
    def _tile(self, p, tile, k):
        if k <= 0.002:
            return
        th = self.theme
        p.setOpacity(k)
        if tile is None:                                 # заглушка с нотой
            p.setPen(NoPen)
            p.setBrush(th.P("hov", 0.14))
            p.drawRoundedRect(QRectF(CX, CY, C, C), 12, 12)
            self.fonts.text(p, "♪", CX + C / 2, CY + C / 2, self.fonts.note, th.P("note"), center=True)
        else:
            p.drawPixmap(QPointF(CX, CY), tile)
        p.setOpacity(1.0)

    def _cover(self, p):
        w = self.w
        if w.cv_k >= 1.0:
            self._tile(p, w.cv_to, 1.0)
        else:
            self._tile(p, w.cv_from, 1.0)
            self._tile(p, w.cv_to, smooth(w.cv_k))

    # ---------- название и автор ----------
    def _texts(self, p):
        w, th, f = self.w, self.theme, self.fonts
        for name, cy, font, ckey in (("artist", 33, f.artist, "sub"), ("title", 55, f.title, "text")):
            t = w.txt[name]
            p.setOpacity(smooth(t["t"]))
            f.text(p, t["show"], TX0, cy + (1 - ease(t["t"])) * 9, font, th.P(ckey))
        p.setOpacity(1.0)

    # ---------- точки источников на свёрнутой карточке ----------
    def _dots(self, p):
        srcs = state["sources"]
        if len(srcs) < 2:
            return
        vd = 1.0 - smooth(self.w.e * 2.5)
        if vd <= 0.01:
            return
        th = self.theme
        p.setOpacity(vd)
        p.setPen(NoPen)
        n = min(len(srcs), 4)
        y0 = HC / 2 - (n - 1) * 4.5
        for i in range(n):
            sel = srcs[i]["id"] == state["sel"]
            p.setBrush(th.P("dot_on" if sel else "dot_off"))
            p.drawEllipse(QPointF(W - 15, y0 + i * 9), 2.4, 2.4)
        p.setOpacity(1.0)

    # ---------- шестерёнка и крестик ----------
    def _corner_buttons(self, p, x_offset=0.0, width=W):
        w, th = self.w, self.theme
        v = w.ctl * smooth((w.e - 0.3) / 0.5)
        if v <= 0.01:
            return
        p.setOpacity(v)
        ic, ih = th.rgb("icon"), th.rgb("icon_h")
        gcol = qc(mixc(ic, ih, max(w.gear_h, w.es)))
        self._gear(p, x_offset + width - 48, 20, gcol, 90 * smooth(w.es))
        hcol = qc(mixc(ic, ih, w.history_h))
        p.setPen(QPen(hcol, 1.5, Solid, Round))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(x_offset + width - 77, 20), 6.5, 6.5)
        p.drawLine(QPointF(x_offset + width - 77, 20), QPointF(x_offset + width - 77, 15.5))
        p.drawLine(QPointF(x_offset + width - 77, 20), QPointF(x_offset + width - 73.5, 22))
        col = qc(mixc(ic, RED, w.close_h))
        p.setPen(QPen(col, 2, Solid, Round))
        p.drawLine(QPointF(x_offset + width - 25, 15), QPointF(x_offset + width - 15, 25))
        p.drawLine(QPointF(x_offset + width - 25, 25), QPointF(x_offset + width - 15, 15))
        p.setOpacity(1.0)

    @staticmethod
    def _gear(p, cx, cy, col, rot):
        p.save()
        p.translate(cx, cy)
        p.rotate(rot)
        p.setPen(QPen(col, 2.0, Solid, Round))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(0, 0), 4.4, 4.4)
        for k in range(8):
            a = math.radians(k * 45)
            p.drawLine(QPointF(math.cos(a) * 6.2, math.sin(a) * 6.2),
                       QPointF(math.cos(a) * 8.0, math.sin(a) * 8.0))
        p.restore()

    # ---------- кнопки, прогресс, громкость, источники ----------
    @staticmethod
    def _skip_icon(p, name, cx, y, col):
        p.setBrush(col)
        pen = QPen(col, 1.5, Solid, Round, RJoin)
        if name == "prev":
            bx, tri = cx - 8.5, [(cx + 6.5, y - 5.5), (cx + 6.5, y + 5.5), (cx - 4, y)]
        else:
            bx, tri = cx + 5.9, [(cx - 6.5, y - 5.5), (cx - 6.5, y + 5.5), (cx + 4, y)]
        p.setPen(NoPen)
        p.drawRoundedRect(QRectF(bx, y - 6, 2.6, 12), 1.3, 1.3)
        p.setPen(pen)
        p.drawPolygon(QPolygonF([QPointF(*pt) for pt in tri]))

    def _speaker_button(self,p,offset,y):
        w,th=self.w,self.theme
        hover=w.motion.level('mute');pulse=w.motion.pulse('mute')
        p.save();p.translate(offset+24,y)
        p.scale(1-.06*pulse,1-.06*pulse)
        p.setPen(NoPen);p.setBrush(th.P('hov',.06+.12*hover))
        p.drawRoundedRect(QRectF(-14,-13,29,26),8,8)
        col=th.P('icon_h' if hover>.5 else 'icon') if w.vol_ok else th.P('grey')
        p.setBrush(col);p.setPen(QPen(col,1.2,Solid,Round,RJoin))
        p.drawPolygon(QPolygonF([QPointF(-6,-3),QPointF(-2,-3),QPointF(4,-7.5),QPointF(4,7.5),QPointF(-2,3),QPointF(-6,3)]))
        p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(col,1.7,Solid,Round))
        if w.muted:
            p.drawLine(QPointF(-9,-10),QPointF(11,10))
        elif w.vol>.02:
            p.drawArc(QRectF(1,-5,10,10),-50*16,100*16)
        p.restore()

    def _controls(self, p, v_scale, card_rect):
        w, th, f = self.w, self.theme, self.fonts
        shape = w.cfg.get("shape", "horizontal")
        layout = get_layout(shape)
        panel_mode = w.settings_open or w.history_open or w.es > 0.02
        if shape != "horizontal" and not panel_mode:
            layout = control_layout(shape, card_rect[2])
            self._controls_shaped(p, layout, v_scale, card_rect[0], card_rect, shape)
            return
        ctl = w.ctl * v_scale
        acc = th.cur["acc"]

        # --- прогресс ---
        v = ctl * self.reveal(PROG_Y + 8)
        if v > 0.01:
            p.setOpacity(v)
            p.setPen(NoPen)
            p.setBrush(th.P("track"))
            p.drawRoundedRect(QRectF(PX0, PROG_Y - 2, PX1 - PX0, 4), 2, 2)
            px = PX0 + (PX1 - PX0) * w.frac
            if px - PX0 > 0.6:
                p.setBrush(qc(acc))
                rr = min(2.0, (px - PX0) / 2)
                p.drawRoundedRect(QRectF(PX0, PROG_Y - 2, px - PX0, 4), rr, rr)
            kr = 2.4 + 3.6 * w.prog_h
            p.setBrush(th.P("knob"))
            p.drawEllipse(QPointF(px, PROG_Y), kr, kr)
            dur = state["duration"]
            f.text(p, fmt(w.frac * dur) if dur > 0 else "0:00", 18, PROG_Y, f.small, th.P("sub"))
            f.text(p, fmt(dur) if dur > 0 else "–:––", W - 18, PROG_Y, f.small, th.P("sub"), right=True)
            p.setOpacity(1.0)

        # --- кнопки: назад / пауза / вперёд ---
        v = ctl * self.reveal(BTN_Y + 23)
        if v > 0.01:
            for b in w.buttons:
                cx, bh = b["cx"], b["h"]
                p.setOpacity(v)
                p.setPen(NoPen)
                if b["big"]:
                    r = 21 * effect_scale(w.cfg,w.motion.pulse(b["name"]))
                    style = w.cfg.get("button_style", "glass")
                    if style == "minimal":
                        p.setBrush(qc(acc, 18 + round(42 * bh)))
                        p.setPen(QPen(qc(acc, round(190 * bh)), 1.2) if bh > 0.03 else NoPen)
                    elif style == "solid":
                        p.setBrush(qc(acc, 238))
                        p.setPen(QPen(qc(WHITE, 60), 1))
                    elif style == "neon":
                        p.setBrush(qc(acc, 48))
                        p.setPen(QPen(qc(acc, 235), 1.6))
                    else:
                        p.setBrush(qc(mixc(acc, WHITE, 0.3 * bh)))
                    p.drawEllipse(QPointF(cx, BTN_Y), r, r)
                    pk, icon = w.pk, th.P("playicon")
                    if pk < 0.999:                                   # треугольник «play»
                        p.setOpacity(v * (1 - pk))
                        p.setBrush(icon)
                        p.setPen(QPen(icon, 2, Solid, Round, RJoin))
                        p.drawPolygon(QPolygonF([QPointF(cx - 4.5, BTN_Y - 7.5),
                                                 QPointF(cx - 4.5, BTN_Y + 7.5),
                                                 QPointF(cx + 8, BTN_Y)]))
                    if pk > 0.001:                                   # «пауза»
                        p.setOpacity(v * pk)
                        p.setPen(NoPen)
                        p.setBrush(icon)
                        p.drawRoundedRect(QRectF(cx - 7, BTN_Y - 8, 5, 16), 1.8, 1.8)
                        p.drawRoundedRect(QRectF(cx + 2, BTN_Y - 8, 5, 16), 1.8, 1.8)
                else:
                    r = 18 * effect_scale(w.cfg,w.motion.pulse(b["name"]))
                    style = w.cfg.get("button_style", "glass")
                    if style == "solid":
                        p.setBrush(qc(acc, 84))
                        p.drawEllipse(QPointF(cx, BTN_Y), r, r)
                    elif style == "neon" and bh > 0.02:
                        p.setBrush(qc(acc, 24))
                        p.setPen(QPen(qc(acc, round(190 * bh)), 1.2))
                        p.drawEllipse(QPointF(cx, BTN_Y), r, r)
                    elif style in ("glass", "minimal") and bh > 0.02:
                        p.setBrush(th.P("hov", 0.12 * bh))
                        p.drawEllipse(QPointF(cx, BTN_Y), r, r)
                    self._skip_icon(p, b["name"], cx, BTN_Y, qc(mixc(th.rgb("icon"), th.rgb("icon_h"), bh)))
                paint_effect(p,QRectF(cx-22,BTN_Y-22,44,44),w,b["name"],True)
            p.setOpacity(1.0)

        # --- громкость ---
        v = ctl * self.reveal(VOL_Y + 10)
        if v > 0.01:
            p.setOpacity(v)
            ok = w.vol_ok
            strong = "icon_h" if w.vol_h > 0.5 else "icon"
            p.setPen(NoPen)
            p.setBrush(th.P("track"))
            p.drawRoundedRect(QRectF(VX0, VOL_Y - 2, VX1 - VX0, 4), 2, 2)
            vx = VX0 + (VX1 - VX0) * w.vol
            if ok and vx - VX0 > 0.6:
                p.setBrush(th.P(strong))
                rr = min(2.0, (vx - VX0) / 2)
                p.drawRoundedRect(QRectF(VX0, VOL_Y - 2, vx - VX0, 4), rr, rr)
            if ok:
                vr = 2.4 + 3.6 * w.vol_h
                p.setBrush(th.P("knob"))
                p.drawEllipse(QPointF(vx, VOL_Y), vr, vr)
            self._speaker_button(p,0,VOL_Y)
            f.text(p, str(round(w.vol * 100)) if ok else "–", W - 18, VOL_Y, f.small, th.P("sub"), right=True)
            if w.volume_scope:f.text(p,w.volume_scope,VX0,VOL_Y+17,f.small,th.P('sub'))
            p.setOpacity(1.0)

        self._equalizer(p, card_rect, shape)

        # --- переключатель источников (если их два и больше) ---
        srcs = state["sources"]
        if len(srcs) >= 2 and w.ca > 0.01:
            v = ctl * self.reveal(CHIP_Y + 13) * smooth(w.ca)
            if v > 0.01:
                self._layout_chips(srcs, CHIP_Y, 18.0, W,
                                   58.0 if w.cfg.get("equalizer", True) else 18.0)
                for rect, txt, i in w.chip_rects:
                    sel = srcs[i]["id"] == state["sel"]
                    hov = w.hover == f"chip{i}"
                    p.setOpacity(v)
                    from .surface import paint_button
                    paint_button(p,rect,w,hov,sel,key=f'chip{i}')
                    p.setPen(NoPen)
                    p.setBrush(qc(acc) if srcs[i]["playing"] else th.P("dot_off"))
                    p.drawEllipse(QPointF(rect.x() + 11, rect.center().y()), 3, 3)
                    f.text(p, txt, rect.x() + 19, rect.center().y(), f.chip,
                           th.P("text") if sel else th.P("sub"))
                p.setOpacity(1.0)

    def _layout_chips(self, srcs, y=CHIP_Y, left=18.0, width=W, right_pad=18.0):
        fm = self.fonts.fm(self.fonts.chip)
        x, rects = float(left), []
        for i, s in enumerate(srcs[:4]):
            txt = ellipsize(s["label"], fm, 96)
            wd = fm.horizontalAdvance(txt) + 28
            right_limit = width - right_pad
            if x + wd > right_limit:
                break
            rects.append((QRectF(x, y - 12, wd, 24), txt, i))
            x += wd + 6
        self.w.chip_rects = rects

    def _equalizer(self, p, card_rect, shape):
        w = self.w
        if not w.cfg.get("equalizer", True) or w.es > 0.02 or w.settings_open or w.history_open:
            return
        card_x, card_y, _width, _height = card_rect
        accent = self.theme.cur["acc"]
        p.setPen(NoPen)
        glow, bars = QPainterPath(), QPainterPath()
        for x, y, width, height in equalizer_rects(shape, w.e, time.perf_counter(),
                                                  state["playing"], w.ca,
                                                  w.spectrum.levels if w.cfg.get('equalizer_real',True) else None):
            rect = QRectF(card_x + x, card_y + y, width, height)
            radius = min(2.0, width / 2, height / 2)
            glow.addRoundedRect(rect.adjusted(-2.2, -2.2, 2.2, 2.2), radius + 1.2, radius + 1.2)
            bars.addRoundedRect(rect, radius, radius)
        glow.setFillRule(Qt.FillRule.WindingFill)
        p.fillPath(glow, qc(accent, 62))
        p.fillPath(bars, qc(mixc(accent, WHITE, 0.22), 248))

    def _controls_shaped(self, p, layout, v_scale, offset, card_rect, shape):
        """Draw the same Drift controls on square and vertical player cards."""
        w, th, f = self.w, self.theme, self.fonts
        ctl = w.ctl * v_scale
        acc = th.cur["acc"]
        x0, x1, py = layout["progress"]
        x0, x1 = x0 + offset, x1 + offset
        ty = layout["time_y"]
        v = ctl * self.reveal(py + 8)
        if v > 0.01:
            p.setOpacity(v)
            p.setPen(NoPen)
            p.setBrush(th.P("track"))
            p.drawRoundedRect(QRectF(x0, py - 2, x1 - x0, 4), 2, 2)
            px = x0 + (x1 - x0) * w.frac
            if px - x0 > 0.6:
                p.setBrush(qc(acc))
                p.drawRoundedRect(QRectF(x0, py - 2, px - x0, 4), min(2.0, (px - x0) / 2), 2)
            p.setBrush(th.P("knob"))
            p.drawEllipse(QPointF(px, py), 2.4 + 3.6 * w.prog_h, 2.4 + 3.6 * w.prog_h)
            dur = state["duration"]
            f.text(p, fmt(w.frac * dur) if dur > 0 else "0:00", x0, ty, f.small, th.P("sub"))
            f.text(p, fmt(dur) if dur > 0 else "–:––", x1, ty, f.small, th.P("sub"), right=True)
            p.setOpacity(1.0)

        by = layout["buttons_y"]
        v = ctl * self.reveal(by + 23)
        if v > 0.01:
            centers = layout["buttons"]
            for b in w.buttons:
                cx, bh = centers[b["name"]] + offset, b["h"]
                p.setOpacity(v)
                p.setPen(NoPen)
                if b["name"] == "play":
                    radius = 21 * effect_scale(w.cfg,w.motion.pulse(b["name"]))
                    style = w.cfg.get("button_style", "glass")
                    if style == "solid":
                        p.setBrush(qc(acc, 238))
                    elif style == "neon":
                        p.setBrush(qc(acc, 48))
                        p.setPen(QPen(qc(acc, 235), 1.6))
                    elif style == "minimal":
                        p.setBrush(qc(acc, 18 + round(42 * bh)))
                        if bh > 0.03:
                            p.setPen(QPen(qc(acc, round(190 * bh)), 1.2))
                    else:
                        p.setBrush(qc(mixc(acc, WHITE, 0.3 * bh)))
                    p.drawEllipse(QPointF(cx, by), radius, radius)
                    playing = w.pk
                    icon = th.P("playicon")
                    if playing < 0.999:
                        p.setOpacity(v * (1 - playing))
                        p.setBrush(icon)
                        p.setPen(QPen(icon, 2, Solid, Round, RJoin))
                        p.drawPolygon(QPolygonF([QPointF(cx - 4.5, by - 7.5),
                                                 QPointF(cx - 4.5, by + 7.5), QPointF(cx + 8, by)]))
                    if playing > 0.001:
                        p.setOpacity(v * playing)
                        p.setPen(NoPen)
                        p.setBrush(icon)
                        p.drawRoundedRect(QRectF(cx - 7, by - 8, 5, 16), 1.8, 1.8)
                        p.drawRoundedRect(QRectF(cx + 2, by - 8, 5, 16), 1.8, 1.8)
                else:
                    radius = 18 * effect_scale(w.cfg,w.motion.pulse(b["name"]))
                    p.setBrush(th.P("hov", 0.12 * bh) if bh > 0.02 else Qt.BrushStyle.NoBrush)
                    if w.cfg.get("button_style") == "neon" and bh > 0.02:
                        p.setPen(QPen(qc(acc, round(190 * bh)), 1.2))
                    p.drawEllipse(QPointF(cx, by), radius, radius)
                    self._skip_icon(p, b["name"], cx, by,
                                    qc(mixc(th.rgb("icon"), th.rgb("icon_h"), bh)))
                paint_effect(p,QRectF(cx-22,by-22,44,44),w,b["name"],True)
            p.setOpacity(1.0)

        x0, x1, vy = layout["volume"]
        x0, x1 = x0 + offset, x1 + offset
        # Reveal volume only once the moving spectrum has passed the row.
        v = ctl * self.reveal(vy + 10) * smooth(volume_reveal(shape, w.e))
        if v > 0.01:
            p.setOpacity(v)
            ok = w.vol_ok
            p.setPen(NoPen)
            p.setBrush(th.P("track"))
            p.drawRoundedRect(QRectF(x0, vy - 2, x1 - x0, 4), 2, 2)
            vx = x0 + (x1 - x0) * w.vol
            if ok and vx > x0:
                p.setBrush(th.P("icon_h" if w.vol_h > 0.5 else "icon"))
                p.drawRoundedRect(QRectF(x0, vy - 2, vx - x0, 4), min(2.0, (vx - x0) / 2), 2)
                p.setBrush(th.P("knob"))
                p.drawEllipse(QPointF(vx, vy), 2.4 + 3.6 * w.vol_h, 2.4 + 3.6 * w.vol_h)
            self._speaker_button(p,offset,vy)
            f.text(p, str(round(w.vol * 100)) if ok else "–", offset + layout["width"] - 18,
                   vy, f.small, th.P("sub"), right=True)
            if w.volume_scope:
                f.text(p,ellipsize(w.volume_scope,f.fm(f.small),layout['width']-40),offset+20,
                       vy-17 if shape=='square' else vy+17,f.small,th.P('sub'))
            p.setOpacity(1.0)

        self._equalizer(p, card_rect, shape)
        srcs = state["sources"]
        if len(srcs) >= 2 and w.ca > 0.01:
            chips_y = layout["chips_y"]
            chip_width = layout["width"]
            chip_left = offset + 12
            self._layout_chips(srcs, chips_y, chip_left, offset + chip_width,
                               58.0 if w.cfg.get("equalizer", True) else 12.0)
            alpha = ctl * self.reveal(chips_y + 13) * smooth(w.ca)
            if alpha > 0.01:
                for rect, txt, i in w.chip_rects:
                    sel = srcs[i]["id"] == state["sel"]
                    p.setOpacity(alpha)
                    from .surface import paint_button
                    paint_button(p,rect,w,w.hover==f'chip{i}',sel,key=f'chip{i}')
                    p.setPen(NoPen)
                    p.setBrush(qc(acc) if srcs[i]["playing"] else th.P("dot_off"))
                    p.drawEllipse(QPointF(rect.x() + 11, rect.center().y()), 3, 3)
                    f.text(p, txt, rect.x() + 19, rect.center().y(), f.chip,
                           th.P("text") if sel else th.P("sub"))
                p.setOpacity(1.0)
