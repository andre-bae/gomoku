"""Gomoku — Android-версия (Kivy): «Крестики-нолики (Gomoku)».

Бесконечное поле, координатный кант, панорама и pinch-zoom; ход одним тапом
или с подтверждением (опция в настройках). Режимы: с компьютером и два игрока;
смена стороны до старта. Панель: овалы игроков с подсветкой хода, подсказки,
отмена/повтор, баннер победы. Ход ИИ — фоновый поток с отменой и поколением.
APK собирается в GitHub Actions (buildozer.spec + .github/workflows/apk.yml),
подпись — фиксированным ключом из android/debug.keystore (обновление поверх).
Уровни сложности и статистика — следующая версия.
"""
import json
import math
import os
import re
import threading
import time

from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import (Color, Line, Rectangle, RoundedRectangle,
                           StencilPush, StencilUse, StencilUnUse, StencilPop)
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

import gomoku
from gomoku_analysis import analyze_threats, FOUR, LIVE_FOUR, LIVE_THREE

SIDE = 15          # клеток по стороне при масштабе 1.0
MIN_ZOOM = 0.55    # пределы масштаба — как в настольной версии
MAX_ZOOM = 2.35

# Палитра панели — как в настольной версии (шаг 85)
BG = (0.91, 0.929, 0.953, 1)
PANEL = (1, 1, 1, 1)
PANEL_HI = (0.961, 0.969, 0.98, 1)
ACCENT = (0.263, 0.22, 0.792, 1)
ACCENT_S = (0.933, 0.941, 1, 1)
TEXT = (0.075, 0.102, 0.141, 1)
MUTED = (0.365, 0.408, 0.467, 1)
X_HEX = '2563eb'
O_HEX = '2e8b57'

# Палитра поля — как в настольной версии (шаг 87)
BOARD_A = (0.984, 0.988, 1.0)
BOARD_B = (0.929, 0.949, 0.973)
GRID_AX = (0.588, 0.651, 0.694)
GRID_5 = (0.647, 0.710, 0.745)
GRID_1 = (0.749, 0.796, 0.827)
X_COLOR = (0.145, 0.388, 0.922)
O_COLOR = (0.180, 0.545, 0.341)
LAST_C = (0.827, 0.184, 0.184)
WIN_C = (0.059, 0.604, 0.408)
HINT_C = (0.957, 0.890, 0.588)
GUTTER = (0.902, 0.925, 0.953, 1)

def mix(c1, c2, t):
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return tuple(c1[k] + (c2[k] - c1[k]) * t for k in range(3))

_COORD_TEX = {}

def _coord_tex(text, size, color):
    """Кэш текстур подписей координат: перерисовка не рендерит шрифт заново."""
    key = (text, int(size), color)
    tex = _COORD_TEX.get(key)
    if tex is None:
        lbl = CoreLabel(text=text, font_size=size, color=color)
        lbl.refresh()
        tex = lbl.texture
        if len(_COORD_TEX) > 1024:
            _COORD_TEX.clear()
        _COORD_TEX[key] = tex
    return tex

def plural(n, one, few, many):
    n10, n100 = n % 10, n % 100
    if n10 == 1 and n100 != 11: return one
    if 2 <= n10 <= 4 and not 12 <= n100 <= 14: return few
    return many

def _skin(btn, pill=False):
    """Скруглённая заливка + фаска в canvas.before (текст не трогаем).
    pill=True — овальный чип: активный кремовый с толстой тёмной кромкой,
    неактивный белый с приглушённым текстом. Цвета — четвёрки (r, g, b, a)."""
    btn.background_normal = ''
    btn.background_down = ''
    btn.background_disabled_normal = ''
    btn.background_color = (1, 1, 1, 0)

    def draw(*_):
        btn.canvas.before.clear()
        x, y, w, h = btn.x, btn.y, btn.width, btn.height
        if w <= 0 or h <= 0:
            return
        r = h / 2 if pill else min(dp(10), h / 2)
        rad = [(r, r)] * 4
        active = getattr(btn, '_skin_active', False)
        bw = dp(1)
        shadow = None
        if btn.disabled:
            fill, edge, txt = (0.91, 0.86, 0.78, 1), (0.85, 0.78, 0.66, 1), \
                (0.72, 0.66, 0.58, 1)
        elif pill and active:
            fill, edge, txt = (0.988, 0.965, 0.925, 1), (0.35, 0.38, 0.45, 1), \
                (0.075, 0.102, 0.141, 1)
            bw = dp(2)
        elif pill:
            fill, edge, txt = (1, 1, 1, 1), (0.85, 0.87, 0.90, 1), \
                (0.365, 0.408, 0.467, 1)
        elif active:
            fill, edge, txt = (0.988, 0.965, 0.925, 1), (0.35, 0.38, 0.45, 1), \
                (0.16, 0.19, 0.26, 1)
        elif btn.state == 'down':
            fill, edge, txt = (0.855, 0.885, 0.925, 1), (0.78, 0.82, 0.88, 1), \
                (0.16, 0.19, 0.26, 1)
        else:
            fill, edge, txt = (0.925, 0.941, 0.965, 1), (0.78, 0.82, 0.88, 1), \
                (0.16, 0.19, 0.26, 1)
            shadow = (0.80, 0.70, 0.55, 1)
        with btn.canvas.before:
            if shadow is not None and not pill:
                Color(*shadow)
                RoundedRectangle(pos=(x, y - dp(2)), size=(w, h), radius=rad)
            Color(*edge)
            RoundedRectangle(pos=(x, y), size=(w, h), radius=rad)
            dy = dp(2) if btn.state == 'down' else 0
            Color(*fill)
            RoundedRectangle(pos=(x + bw, y + dy + bw),
                             size=(w - 2 * bw, h - 2 * bw), radius=rad)
        btn.color = txt
        btn.disabled_color = txt

    btn._skin_draw = draw
    btn.bind(pos=draw, size=draw, state=draw, disabled=draw)
    draw()


def _panelize(box, fill=(0.945, 0.957, 0.973, 1), edge=(0.82, 0.86, 0.90, 1)):
    """Скруглённая подложка с кромкой (тот же язык, что у кнопок) для любого
    виджета: группы настроек, бейдж иконки. Рисуем в canvas.before."""
    def draw(*_):
        box.canvas.before.clear()
        x, y, w, h = box.x, box.y, box.width, box.height
        if w <= 0 or h <= 0:
            return
        r = min(dp(14), h / 2)
        rad = [(r, r)] * 4
        with box.canvas.before:
            Color(*edge)
            RoundedRectangle(pos=(x, y), size=(w, h), radius=rad)
            Color(*fill)
            RoundedRectangle(pos=(x + dp(1), y + dp(1)),
                             size=(w - dp(2), h - dp(2)), radius=rad)
    box.bind(pos=draw, size=draw)
    draw()


class BoardView(Widget):
    """Поле: сетка, камни, жесты (тап-подтверждение, панорама, pinch-zoom)."""

    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        self._touches = {}
        self._pinch = None
        self.bind(pos=self.redraw, size=self.redraw)
        # Баннер победы: canvas='after' переживает canvas.clear() при перерисовке.
        self._banner = Label(text='', bold=True, font_size=dp(24),
                             color=(0.878, 0.106, 0.106, 1),
                             outline_color=(1, 1, 1, 1), outline_width=dp(2),
                             halign='center', valign='middle',
                             size_hint=(None, None), opacity=0)
        self.add_widget(self._banner, canvas='after')
        self.bind(pos=self._place_banner, size=self._place_banner)

    def cell(self):
        return min(self.width, self.height) / SIDE * self.app.zoom

    def sx(self, gx):
        return self.center_x + (gx - self.app.view[0]) * self.cell()

    def sy(self, gy):
        return self.center_y + (gy - self.app.view[1]) * self.cell()

    def cell_center(self, gx, gy):
        # Центр клетки (gx, gy): целые мировые координаты — границы клеток.
        return self.sx(gx + 0.5), self.sy(gy + 0.5)

    def touch_to_cell(self, tx, ty):
        cell = self.cell()
        gx = self.app.view[0] + (tx - self.center_x) / cell
        gy = self.app.view[1] + (ty - self.center_y) / cell
        return int(math.floor(gx)), int(math.floor(gy))

    def pan(self, dx, dy):
        cell = self.cell()
        self.app.view[0] -= dx / cell
        self.app.view[1] -= dy / cell

    def zoom_at(self, factor, px, py):
        app = self.app
        z = max(MIN_ZOOM, min(MAX_ZOOM, app.zoom * factor))
        if abs(z - app.zoom) < 1e-9:
            return
        old = self.cell()
        app.zoom = z
        new = self.cell()
        app.view[0] += (px - self.center_x) * (1.0 / old - 1.0 / new)
        app.view[1] += (py - self.center_y) * (1.0 / old - 1.0 / new)

    def _pinch_state(self):
        a, b = list(self._touches.values())[:2]
        return ((a.x + b.x) / 2.0, (a.y + b.y) / 2.0,
                math.hypot(a.x - b.x, a.y - b.y))

    def _clip_line(self, ax, ay, bx, by):
        """Отсечение отрезка по границам виджета (Liang–Barsky)."""
        dx, dy = bx - ax, by - ay
        t0, t1 = 0.0, 1.0
        for p, q in ((-dx, ax - self.x), (dx, self.right - ax),
                     (-dy, ay - self.y), (dy, self.top - ay)):
            if p == 0:
                if q < 0:
                    return None
                continue
            r = q / p
            if p < 0:
                if r > t1:
                    return None
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return None
                if r < t1:
                    t1 = r
        return (ax + t0 * dx, ay + t0 * dy, ax + t1 * dx, ay + t1 * dy)

    def show_banner(self, text):
        self._banner.text = text
        self._banner.opacity = 1 if text else 0
        self._place_banner()

    def _place_banner(self, *_):
        b = self._banner
        b.font_size = max(dp(18), min(dp(34), self.width / 18))
        b.size = (self.width, dp(56))
        b.pos = (self.x, self.top - dp(64))
        b.text_size = b.size

    def _mark(self, cx, cy, mark, color, glow=False):
        cell = self.cell()
        half = cell * 0.29
        if mark == gomoku.PLAYER_X:
            w = max(dp(1.0), cell * 0.05)
            p1 = [cx - half, cy - half, cx + half, cy + half]
            p2 = [cx + half, cy - half, cx - half, cy + half]
            if glow:
                Color(*mix(color, BOARD_A, 0.72), 1)
                Line(points=p1, width=w + dp(3), cap='round')
                Line(points=p2, width=w + dp(3), cap='round')
            Color(*color, 1)
            Line(points=p1, width=w, cap='round')
            Line(points=p2, width=w, cap='round')
        else:
            w = max(dp(1.0), cell * 0.045)
            if glow:
                Color(*mix(color, BOARD_A, 0.72), 1)
                Line(circle=(cx, cy, half), width=w + dp(3))
            Color(*color, 1)
            Line(circle=(cx, cy, half), width=w)

    def redraw(self, *_):
        self.canvas.clear()
        app = self.app
        cell = self.cell()
        g = dp(20)
        rad_card = [(dp(14), dp(14))] * 4
        rad_play = [(dp(8), dp(8))] * 4
        with self.canvas:
            # Карточка поля: скруглённая, с градиентом и кантом координат.
            StencilPush()
            RoundedRectangle(pos=self.pos, size=self.size, radius=rad_card)
            StencilUse()
            n = 16
            for i in range(n):
                t = i / (n - 1)
                glow = max(0.0, 1 - abs(t - 0.42) / 0.62)
                col = mix(mix(BOARD_A, BOARD_B, t), (1, 1, 1), glow * 0.55)
                Color(*col, 1)
                Rectangle(pos=(self.x, self.y + self.height * i / n),
                          size=(self.width, self.height / n + 1))
            Color(*GUTTER, 1)
            Rectangle(pos=(self.x, self.top - g), size=(self.width, g))
            Rectangle(pos=(self.x, self.y), size=(self.width, g))
            Rectangle(pos=(self.x, self.y), size=(g, self.height))
            Rectangle(pos=(self.right - g, self.y), size=(g, self.height))
            StencilUnUse()
            Rectangle(pos=self.pos, size=self.size)
            StencilPop()
            # Игровая зона внутри канта.
            StencilPush()
            RoundedRectangle(pos=(self.x + g, self.y + g),
                             size=(self.width - 2 * g, self.height - 2 * g),
                             radius=rad_play)
            StencilUse()
            vx, vy = app.view
            gx0 = int(math.floor(vx - self.width / (2 * cell))) - 1
            gx1 = int(math.ceil(vx + self.width / (2 * cell))) + 1
            gy0 = int(math.floor(vy - self.height / (2 * cell))) - 1
            gy1 = int(math.ceil(vy + self.height / (2 * cell))) + 1
            for (gx, gy) in app.win:
                px, py = self.sx(gx), self.sy(gy)
                if px > self.right or px + cell < self.x or py > self.top or py + cell < self.y:
                    continue
                Color(*mix(WIN_C, BOARD_A, 0.88), 1)
                Rectangle(pos=(px + 1, py + 1), size=(cell - 2, cell - 2))
            for gx in range(gx0, gx1 + 1):
                if gx == 0:
                    Color(*GRID_AX, 1)
                    w = dp(1.2)
                elif gx % 5 == 0:
                    Color(*GRID_5, 1)
                    w = dp(0.8)
                else:
                    Color(*GRID_1, 1)
                    w = dp(0.6)
                px = self.sx(gx)
                Line(points=[px, self.y, px, self.top], width=w)
            for gy in range(gy0, gy1 + 1):
                if gy == 0:
                    Color(*GRID_AX, 1)
                    w = dp(1.2)
                elif gy % 5 == 0:
                    Color(*GRID_5, 1)
                    w = dp(0.8)
                else:
                    Color(*GRID_1, 1)
                    w = dp(0.6)
                py = self.sy(gy)
                Line(points=[self.x, py, self.right, py], width=w)
            if app.hints_on and not app.winner:
                seen = set()
                for side in (gomoku.PLAYER_X, gomoku.PLAYER_O):
                    for t in analyze_threats(app.board, side):
                        if t.kind not in (FOUR, LIVE_FOUR, LIVE_THREE):
                            continue
                        for (gx, gy) in t.stones:
                            if (gx, gy) in seen:
                                continue
                            seen.add((gx, gy))
                            px, py = self.sx(gx), self.sy(gy)
                            if px > self.right or px + cell < self.x or py > self.top or py + cell < self.y:
                                continue
                            Color(*HINT_C, 1)
                            Rectangle(pos=(px + 2, py + 2), size=(cell - 4, cell - 4))
            pad = cell
            last = app.board.move_history[-1][:2] if app.board.move_history else None
            glow_ok = cell >= dp(20)
            for (gx, gy), p in app.board.grid.items():
                cx, cy = self.cell_center(gx, gy)
                if not (self.x - pad < cx < self.right + pad and
                        self.y - pad < cy < self.top + pad):
                    continue
                is_last = (gx, gy) == last
                color = LAST_C if is_last else (X_COLOR if p == gomoku.PLAYER_X else O_COLOR)
                self._mark(cx, cy, p, color, glow=is_last and glow_ok)
            if app.win:
                a = self.cell_center(*app.win[0])
                b = self.cell_center(*app.win[-1])
                t = (time.perf_counter() - app.win_start) / 0.43
                t = 0.0 if t < 0 else (1.0 if t > 1 else t)
                e = 1 - (1 - t) ** 3
                bx = a[0] + (b[0] - a[0]) * e
                by = a[1] + (b[1] - a[1]) * e
                seg = self._clip_line(a[0], a[1], bx, by)
                if seg:
                    Color(*mix(WIN_C, BOARD_A, 0.80), 1)
                    Line(points=list(seg), width=max(dp(5), cell * 0.17), cap='round')
                    Color(*WIN_C, 1)
                    Line(points=list(seg), width=max(dp(1), cell * 0.028), cap='round')
            if app.ghost is not None:
                cx, cy = self.cell_center(*app.ghost)
                mark = app.current_turn()
                base = X_COLOR if mark == gomoku.PLAYER_X else O_COLOR
                self._mark(cx, cy, mark, mix(base, BOARD_A, 0.6))
            StencilUnUse()
            Rectangle(pos=self.pos, size=self.size)
            StencilPop()
            # Подписи координат в канте (поверх карточки, вне игровой зоны).
            if cell >= dp(12):
                Color(1, 1, 1, 1)
                lstep = 1 if cell >= dp(28) else 5
                lcol = (MUTED[0], MUTED[1], MUTED[2], 0.9)
                lsize = dp(10)
                for gx in range(gx0, gx1 + 1):
                    if gx % lstep:
                        continue
                    px = self.sx(gx + 0.5)
                    if px < self.x + g or px > self.right - g:
                        continue
                    tex = _coord_tex(str(gx), lsize, lcol)
                    Rectangle(texture=tex,
                              pos=(px - tex.width / 2, self.top - g / 2 - tex.height / 2),
                              size=tex.size)
                    Rectangle(texture=tex,
                              pos=(px - tex.width / 2, self.y + g / 2 - tex.height / 2),
                              size=tex.size)
                for gy in range(gy0, gy1 + 1):
                    if gy % lstep:
                        continue
                    py = self.sy(gy + 0.5)
                    if py < self.y + g or py > self.top - g:
                        continue
                    tex = _coord_tex(str(gy), lsize, lcol)
                    Rectangle(texture=tex,
                              pos=(self.x + g / 2 - tex.width / 2, py - tex.height / 2),
                              size=tex.size)
                    Rectangle(texture=tex,
                              pos=(self.right - g / 2 - tex.width / 2, py - tex.height / 2),
                              size=tex.size)

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        touch.ud['tap'] = True
        touch.ud['sx'], touch.ud['sy'] = touch.pos
        touch.ud['lx'], touch.ud['ly'] = touch.pos
        self._touches[touch.uid] = touch
        if len(self._touches) >= 2:
            for t in self._touches.values():
                t.ud['tap'] = False
            self._pinch = self._pinch_state()
        return True

    def on_touch_move(self, touch):
        if touch.uid not in self._touches:
            return False
        dx = touch.x - touch.ud['lx']
        dy = touch.y - touch.ud['ly']
        touch.ud['lx'], touch.ud['ly'] = touch.x, touch.y
        if abs(touch.x - touch.ud['sx']) + abs(touch.y - touch.ud['sy']) > dp(10):
            touch.ud['tap'] = False
        if len(self._touches) >= 2:
            mx, my, dist = self._pinch_state()
            pmx, pmy, pdist = self._pinch
            self.pan(mx - pmx, my - pmy)
            if pdist > 1 and dist > 1:
                self.zoom_at(dist / pdist, mx, my)
            self._pinch = (mx, my, dist)
            self.redraw()
        elif not touch.ud['tap']:
            self.pan(dx, dy)
            self.redraw()
        return True

    def on_touch_up(self, touch):
        t = self._touches.pop(touch.uid, None)
        if t is None:
            return False
        if len(self._touches) == 1:
            rest = next(iter(self._touches.values()))
            rest.ud['lx'], rest.ud['ly'] = rest.x, rest.y
            self._pinch = None
        elif not self._touches:
            self._pinch = None
        if t.ud['tap']:
            self.app.touch_cell(*self.touch_to_cell(touch.ud['sx'], touch.ud['sy']))
        return True


class GomokuSpikeApp(App):
    title = 'Крестики-нолики (Gomoku)'

    def build(self):
        self.board = gomoku.Board()
        self.view = [0.5, 0.5]
        self.zoom = 1.0
        self.thinking = False
        self.win = []
        self.winner = 0
        self.ghost = None
        self.hints_on = False
        self.redo_stack = []
        self.human_is_x = True
        self.mode = 'ai'
        self.pvp_swap = False
        self.gen = 0
        self._ai_busy = False
        self._ai_pending = False
        self._ai_cancel = None
        self.win_start = 0.0
        self.win_text = ''
        self._inset_tries = 0
        self.confirm_moves = True
        self.started = False
        self.name_p1 = ''
        self.name_p2 = ''
        self._load_settings()
        Window.clearcolor = BG
        root = BoxLayout(orientation='vertical', spacing=dp(8))
        root.padding = [dp(10), 0, dp(10), dp(10)]

        topbar = BoxLayout(orientation='vertical', size_hint_y=None,
                           height=dp(60), spacing=dp(2))
        trow = BoxLayout(orientation='horizontal', size_hint_y=None,
                         height=dp(36), spacing=dp(10))
        badge = Label(text=f'[color=#{X_HEX}]X[/color][color=#{O_HEX}]O[/color]',
                      markup=True, bold=True, font_size=dp(18),
                      size_hint_x=None, width=dp(40))
        _panelize(badge, fill=(1, 1, 1, 1), edge=(0.85, 0.87, 0.90, 1))
        title = Label(text='Крестики-нолики (Gomoku)', halign='left',
                      valign='middle', font_size=dp(19), bold=True, color=TEXT)
        title.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        trow.add_widget(badge)
        trow.add_widget(title)
        srow = BoxLayout(orientation='horizontal', size_hint_y=None, height=dp(20))
        self.status = Label(text='Выберите режим и сторону, нажмите «Начать игру»',
                            halign='left', valign='middle', font_size=dp(12),
                            color=MUTED)
        self.status.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        self.stats = Label(text='', halign='right', valign='middle',
                           font_size=dp(11), color=MUTED, size_hint_x=None,
                           width=dp(150))
        self.stats.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        srow.add_widget(self.status)
        srow.add_widget(self.stats)
        topbar.add_widget(trow)
        topbar.add_widget(srow)

        self.view_widget = BoardView(self)

        panel = BoxLayout(orientation='vertical', size_hint_y=None,
                          height=dp(250), padding=dp(10), spacing=dp(6))
        with panel.canvas.before:
            Color(*PANEL)
            self._panel_bg = RoundedRectangle(pos=panel.pos, size=panel.size,
                                              radius=[(dp(16), dp(16))] * 4)
        panel.bind(pos=self._panel_move, size=self._panel_resize)
        cap = Label(text='ИГРОКИ', halign='left', valign='middle',
                    font_size=dp(12), bold=True, color=MUTED,
                    size_hint_y=None, height=dp(16))
        cap.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        chips = BoxLayout(orientation='horizontal', size_hint_y=None,
                          height=dp(40), spacing=dp(6))
        self.chip_x = Button(markup=True, font_size=dp(14), color=TEXT,
                             background_normal='', background_down='',
                             background_disabled_normal='', background_color=PANEL)
        self.chip_o = Button(markup=True, font_size=dp(14), color=TEXT,
                             background_normal='', background_down='',
                             background_disabled_normal='', background_color=PANEL)
        self.chip_x.bind(on_release=self.swap_sides)
        self.chip_o.bind(on_release=self.swap_sides)
        _skin(self.chip_x, pill=True)
        _skin(self.chip_o, pill=True)
        chips.add_widget(self.chip_x)
        chips.add_widget(self.chip_o)
        self.moves_label = Label(text='Ходов: 0', halign='left', valign='middle',
                                 font_size=dp(14), bold=True, color=TEXT,
                                 size_hint_y=None, height=dp(20))
        self.moves_label.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        self.new_btn = Button(text='Начать игру', size_hint_y=None, height=dp(44),
                              background_normal='', background_down='',
                              background_disabled_normal='',
                              background_color=PANEL_HI, color=TEXT,
                              font_size=dp(15), bold=True)
        self.new_btn.bind(on_release=self.new_game)
        _skin(self.new_btn)
        pair = BoxLayout(orientation='horizontal', size_hint_y=None,
                         height=dp(40), spacing=dp(6))
        self.undo_btn = Button(text='Отменить ход', background_normal='',
                               background_down='', background_disabled_normal='',
                               background_color=PANEL_HI, color=TEXT, font_size=dp(14))
        self.undo_btn.bind(on_release=self.undo)
        _skin(self.undo_btn)
        self.redo_btn = Button(text='Повторить ход', background_normal='',
                               background_down='', background_disabled_normal='',
                               background_color=PANEL_HI, color=TEXT, font_size=dp(14))
        self.redo_btn.bind(on_release=self.redo)
        _skin(self.redo_btn)
        pair.add_widget(self.undo_btn)
        pair.add_widget(self.redo_btn)
        pair2 = BoxLayout(orientation='horizontal', size_hint_y=None,
                          height=dp(40), spacing=dp(6))
        self.hints_btn = Button(text='Подсказки', background_normal='',
                                background_down='', background_disabled_normal='',
                                background_color=PANEL_HI, color=MUTED, font_size=dp(14))
        self.hints_btn.bind(on_release=self.toggle_hints)
        _skin(self.hints_btn)
        self.settings_btn = Button(text='Настройки', background_normal='',
                                   background_down='', background_disabled_normal='',
                                   background_color=PANEL_HI, color=TEXT, font_size=dp(14))
        self.settings_btn.bind(on_release=self.open_settings)
        _skin(self.settings_btn)
        pair2.add_widget(self.hints_btn)
        pair2.add_widget(self.settings_btn)
        panel.add_widget(cap)
        panel.add_widget(chips)
        panel.add_widget(self.moves_label)
        panel.add_widget(self.new_btn)
        panel.add_widget(pair)
        panel.add_widget(pair2)
        self.panel = panel

        root.add_widget(topbar)
        root.add_widget(self.view_widget)
        root.add_widget(panel)
        self.sync()
        Clock.schedule_once(self._apply_insets, 0.1)
        return root

    def _panel_move(self, inst, val):
        self._panel_bg.pos = val

    def _panel_resize(self, inst, val):
        self._panel_bg.size = val

    @property
    def human_mark(self):
        return gomoku.PLAYER_X if self.human_is_x else gomoku.PLAYER_O

    @property
    def ai_mark(self):
        return gomoku.PLAYER_O if self.human_is_x else gomoku.PLAYER_X

    def x_count(self):
        return sum(1 for _, _, p in self.board.move_history if p == gomoku.PLAYER_X)

    def sync(self):
        self.moves_label.text = 'Ходов: %d' % self.x_count()
        self.chip_x.text = f'[color=#{X_HEX}]X[/color]  ' + self.name_of(gomoku.PLAYER_X)
        self.chip_o.text = f'[color=#{O_HEX}]O[/color]  ' + self.name_of(gomoku.PLAYER_O)
        turn = self.current_turn()
        self.chip_x._skin_active = (self.winner == 0 and turn == gomoku.PLAYER_X)
        self.chip_o._skin_active = (self.winner == 0 and turn == gomoku.PLAYER_O)
        self.chip_x._skin_draw()
        self.chip_o._skin_draw()
        self.new_btn.text = 'Новая игра' if self.started else 'Начать игру'
        if not self.started:
            can_undo = False
        elif self.mode == 'pvp':
            can_undo = bool(self.board.move_history)
        else:
            can_undo = any(p == self.human_mark for _, _, p in self.board.move_history)
        can_redo = self.started and bool(self.redo_stack)
        self.undo_btn.disabled = not can_undo
        self.redo_btn.disabled = not can_redo
        self.hints_btn.disabled = bool(self.winner)
        self.hints_btn._skin_active = self.hints_on
        self.hints_btn._skin_draw()

    def _settings_path(self):
        return os.path.join(self.user_data_dir, 'settings.json')

    def _load_settings(self):
        try:
            with open(self._settings_path(), encoding='utf-8') as f:
                d = json.load(f)
            self.confirm_moves = bool(d.get('confirm_moves', True))
            self.hints_on = bool(d.get('hints_on', False))
            self.mode = d.get('mode') if d.get('mode') in ('ai', 'pvp') else 'ai'
            self.human_is_x = bool(d.get('human_is_x', True))
            self.pvp_swap = bool(d.get('pvp_swap', False))
            # Имена привязаны к игрокам, не к знакам; миграция со старых ключей.
            self.name_p1 = str(d.get('name_p1', d.get('name_x', '')))[:16]
            self.name_p2 = str(d.get('name_p2', d.get('name_o', '')))[:16]
        except Exception:
            pass

    def save_settings(self):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            with open(self._settings_path(), 'w', encoding='utf-8') as f:
                json.dump({'confirm_moves': self.confirm_moves,
                           'hints_on': self.hints_on,
                           'mode': self.mode,
                           'human_is_x': self.human_is_x,
                           'pvp_swap': self.pvp_swap,
                           'name_p1': self.name_p1,
                           'name_p2': self.name_p2}, f)
        except Exception:
            pass

    def _on_confirm_toggle(self, inst, val):
        self.confirm_moves = val
        self.save_settings()

    def _set_name(self, who, val):
        val = val.strip()[:16]
        if who == 1:
            self.name_p1 = val
        else:
            self.name_p2 = val
        self.save_settings()
        self.sync()

    def current_turn(self):
        return gomoku.PLAYER_X if len(self.board.move_history) % 2 == 0 else gomoku.PLAYER_O

    def name_of(self, mark):
        # Имена принадлежат игрокам, а не знакам. Против компьютера человек —
        # всегда 1-й игрок (любым знаком), соперник всегда «Компьютер».
        if self.mode == 'ai':
            if mark == self.human_mark:
                return self.name_p1 or 'Вы'
            return 'Компьютер'
        p1_mark = gomoku.PLAYER_O if self.pvp_swap else gomoku.PLAYER_X
        if mark == p1_mark:
            return self.name_p1 or 'Игрок 1'
        return self.name_p2 or 'Игрок 2'

    def toggle_mode(self, *_):
        # Режим меняется только в фазе настройки.
        if self.started or self.thinking:
            return
        self.mode = 'pvp' if self.mode == 'ai' else 'ai'
        self.ghost = None
        self.save_settings()
        self.sync()
        self.view_widget.redraw()

    def swap_sides(self, *_):
        # Смена стороны — только в фазе настройки (до «Начать игру»).
        if self.started or self.thinking:
            return
        if self.mode == 'pvp':
            self.pvp_swap = not self.pvp_swap
        else:
            self.human_is_x = not self.human_is_x
        self.ghost = None
        self.save_settings()
        self.sync()
        self.view_widget.redraw()

    def toggle_hints(self, *_):
        self.hints_on = not self.hints_on
        self.save_settings()
        self.sync()
        self.view_widget.redraw()

    def open_settings(self, *_):
        can_mode = not self.started and not self.thinking
        head = Label(text='Настройки', font_size=dp(17), bold=True, color=TEXT,
                     size_hint_y=None, height=dp(28), halign='left', valign='middle')
        head.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        cap_mode = Label(text='Режим', halign='left', valign='middle',
                         font_size=dp(12), bold=True, color=MUTED,
                         size_hint_y=None, height=dp(18))
        cap_mode.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        row_ai = BoxLayout(orientation='horizontal', size_hint_y=None,
                           height=dp(36), spacing=dp(8))
        rb_ai = CheckBox(group='gomode', active=self.mode == 'ai',
                         size_hint_x=None, width=dp(36), color=TEXT,
                         disabled=not can_mode)
        lb_ai = Label(text='С компьютером', halign='left', valign='middle',
                      font_size=dp(14), color=TEXT)
        lb_ai.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        row_ai.add_widget(rb_ai)
        row_ai.add_widget(lb_ai)
        row_pvp = BoxLayout(orientation='horizontal', size_hint_y=None,
                            height=dp(36), spacing=dp(8))
        rb_pvp = CheckBox(group='gomode', active=self.mode == 'pvp',
                          size_hint_x=None, width=dp(36), color=TEXT,
                          disabled=not can_mode)
        lb_pvp = Label(text='Два игрока', halign='left', valign='middle',
                       font_size=dp(14), color=TEXT)
        lb_pvp.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        row_pvp.add_widget(rb_pvp)
        row_pvp.add_widget(lb_pvp)
        rb_ai.bind(active=lambda inst, val: self._pick_mode('ai') if val else None)
        rb_pvp.bind(active=lambda inst, val: self._pick_mode('pvp') if val else None)
        mode_box = BoxLayout(orientation='vertical', size_hint_y=None,
                             height=dp(126), padding=dp(12), spacing=dp(6))
        _panelize(mode_box)
        mode_box.add_widget(cap_mode)
        mode_box.add_widget(row_ai)
        mode_box.add_widget(row_pvp)
        conf_label = Label(text='Ходы с подтверждением', halign='left',
                           valign='middle', font_size=dp(14), color=TEXT,
                           size_hint_x=1)
        conf_label.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        cb = CheckBox(active=self.confirm_moves, size_hint_x=None, width=dp(36),
                      color=TEXT)
        cb.bind(active=self._on_confirm_toggle)
        conf_box = BoxLayout(orientation='horizontal', size_hint_y=None,
                             height=dp(56), padding=dp(12), spacing=dp(8))
        _panelize(conf_box)
        conf_box.add_widget(cb)
        conf_box.add_widget(conf_label)
        cap_names = Label(text='Имена игроков', halign='left', valign='middle',
                          font_size=dp(12), bold=True, color=MUTED,
                          size_hint_y=None, height=dp(18))
        cap_names.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        row_n1 = BoxLayout(orientation='horizontal', size_hint_y=None,
                           height=dp(40), spacing=dp(8))
        lb_n1 = Label(text='1-й игрок', size_hint_x=None, width=dp(84),
                      halign='left', valign='middle', font_size=dp(13),
                      color=MUTED)
        lb_n1.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        ti_n1 = TextInput(text=self.name_p1, multiline=False, font_size=dp(14),
                          background_color=PANEL, foreground_color=TEXT,
                          cursor_color=TEXT,
                          padding=[dp(8), dp(10), dp(8), dp(10)])
        ti_n1.bind(text=lambda inst, val: self._set_name(1, val))
        row_n1.add_widget(lb_n1)
        row_n1.add_widget(ti_n1)
        row_n2 = BoxLayout(orientation='horizontal', size_hint_y=None,
                           height=dp(40), spacing=dp(8))
        lb_n2 = Label(text='2-й игрок', size_hint_x=None, width=dp(84),
                      halign='left', valign='middle', font_size=dp(13),
                      color=MUTED)
        lb_n2.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        ti_n2 = TextInput(text=self.name_p2, multiline=False, font_size=dp(14),
                          background_color=PANEL, foreground_color=TEXT,
                          cursor_color=TEXT,
                          padding=[dp(8), dp(10), dp(8), dp(10)])
        ti_n2.bind(text=lambda inst, val: self._set_name(2, val))
        row_n2.add_widget(lb_n2)
        row_n2.add_widget(ti_n2)
        names_box = BoxLayout(orientation='vertical', size_hint_y=None,
                              height=dp(134), padding=dp(12), spacing=dp(6))
        _panelize(names_box)
        names_box.add_widget(cap_names)
        names_box.add_widget(row_n1)
        names_box.add_widget(row_n2)
        self._names_row2 = row_n2
        self._names_box = names_box
        rules = Button(text='Правила игры', size_hint_y=None, height=dp(44),
                       font_size=dp(14))
        _skin(rules)
        rules.bind(on_release=self.open_help)
        ok = Button(text='Готово', size_hint_y=None, height=dp(44),
                    font_size=dp(15), bold=True)
        _skin(ok)
        card = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(10))
        card.add_widget(head)
        card.add_widget(mode_box)
        card.add_widget(conf_box)
        card.add_widget(names_box)
        card.add_widget(rules)
        card.add_widget(ok)
        view = ModalView(size_hint=(0.92, None), height=dp(520),
                         background='', background_color=PANEL,
                         overlay_color=(0.05, 0.07, 0.1, 0.55))
        self._settings_view = view
        self._sync_names_ui()
        ok.bind(on_release=view.dismiss)
        view.add_widget(card)
        view.open()

    def _sync_names_ui(self):
        # Против компьютера второго игрока нет: поле скрыто и выключено.
        row = getattr(self, '_names_row2', None)
        if row is None:
            return
        pvp = self.mode == 'pvp'
        row.height = dp(40) if pvp else 0
        row.opacity = 1 if pvp else 0
        row.disabled = not pvp
        self._names_box.height = dp(134) if pvp else dp(94)
        if getattr(self, '_settings_view', None) is not None:
            self._settings_view.height = dp(520) if pvp else dp(480)

    def _pick_mode(self, m):
        if self.mode != m:
            self.toggle_mode()
        self._sync_names_ui()

    def open_help(self, *_):
        text = ('Бесконечное поле. Соберите пять своих знаков подряд по горизонтали, '
                'вертикали или любой диагонали. Знаки ставятся в центры клеток. '
                'Первым всегда ходит X.\n\n'
                'Касание клетки ставит полупрозрачную метку; повторное касание '
                'той же клетки подтверждает ход. Поле двигается одним пальцем, '
                'масштаб меняется щипком двух пальцев.\n\n'
                'До первого хода сторону можно сменить касанием карточки игрока; '
                'если вы играете ноликами, партию открывает компьютер.')
        head = Label(text='Правила игры', font_size=dp(17), bold=True, color=TEXT,
                     size_hint_y=None, height=dp(28), halign='left', valign='middle')
        head.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        body = Label(text=text, halign='left', valign='top', font_size=dp(14),
                     color=MUTED)
        body.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        ok = Button(text='Понятно', size_hint_y=None, height=dp(44),
                    font_size=dp(15), bold=True)
        _skin(ok)
        card = BoxLayout(orientation='vertical', padding=dp(16), spacing=dp(12))
        card.add_widget(head)
        card.add_widget(body)
        card.add_widget(ok)
        # Светлая карточка: background='' убирает тёмную текстуру темы Kivy,
        # background_color тогда рисует чистый светлый фон (умножать нечего).
        view = ModalView(size_hint=(0.92, None), height=dp(380),
                         background='', background_color=PANEL,
                         overlay_color=(0.05, 0.07, 0.1, 0.55))
        ok.bind(on_release=view.dismiss)
        view.add_widget(card)
        view.open()

    def _apply_insets(self, *_):
        # Insets могут появиться не сразу — повторяем несколько раз.
        self._inset_tries += 1
        try:
            from jnius import autoclass
            act = autoclass('org.kivy.android.PythonActivity').mActivity
            ins = act.getWindow().getDecorView().getRootWindowInsets()
            if ins is None:
                if self._inset_tries < 10:
                    Clock.schedule_once(self._apply_insets, 0.2)
                return
            bars = ins.getInsets(autoclass('android.view.WindowInsets$Type').systemBars())
            self.root.padding = [dp(10), 0, dp(10), bars.bottom + dp(10)]
        except Exception:
            pass

    def set_status(self, text, stats=''):
        self.status.text = text
        self.stats.text = stats

    def new_game(self, *_):
        # Кнопка: до старта — «Начать игру», после — «Новая игра» (в настройку).
        if self.started:
            self.to_setup()
        else:
            self.begin_game()

    def _reset_board(self):
        self._cancel_ai()
        self.gen += 1
        self.thinking = False
        # Отложенный запрос поиска гасим: иначе старый расчёт, выйдя,
        # запустит новый и ИИ сходит в фазе настройки или не в свой ход.
        self._ai_pending = False
        self.board = gomoku.Board()
        self.view = [0.5, 0.5]
        self.zoom = 1.0
        self.win = []
        self.winner = 0
        self.ghost = None
        self.redo_stack = []
        self.win_start = 0.0
        self.win_text = ''
        self.view_widget.show_banner('')

    def to_setup(self):
        self._reset_board()
        self.started = False
        self.set_status('Выберите режим и сторону, нажмите «Начать игру»')
        self.sync()
        self.view_widget.redraw()

    def begin_game(self):
        self._reset_board()
        self.started = True
        if self.mode == 'pvp':
            self.set_status(f'Ход 1: ходит {self.name_of(gomoku.PLAYER_X)}')
        else:
            self.set_status(f'Ваш ход: коснитесь клетки ({gomoku.player_name(self.human_mark)})')
        self.sync()
        self.view_widget.redraw()
        if self.mode == 'ai' and self.ai_mark == gomoku.PLAYER_X:
            self.start_ai()

    def follow(self, gx, gy):
        w = self.view_widget
        px, py = w.cell_center(gx, gy)
        m = dp(24)
        if not (w.x + m < px < w.right - m and w.y + m < py < w.top - m):
            self.view = [gx + 0.5, gy + 0.5]

    def undo(self, *_):
        # Отмена расчёта + новое поколение: устаревший результат отбрасывается.
        if not self.started or not self.board.move_history:
            return
        if self.mode == 'ai' and not any(
                p == self.human_mark for _, _, p in self.board.move_history):
            return
        self._cancel_ai()
        self.gen += 1
        self.thinking = False
        self._ai_pending = False
        if self.mode == 'pvp':
            self.redo_stack.append(self.board.undo_move())
        else:
            if self.board.move_history[-1][2] == self.ai_mark:
                self.redo_stack.append(self.board.undo_move())
            if self.board.move_history and self.board.move_history[-1][2] == self.human_mark:
                self.redo_stack.append(self.board.undo_move())
        self.winner = 0
        self.win = []
        self.ghost = None
        self.view_widget.show_banner('')
        if self.mode == 'pvp':
            self.set_status(f'Ход {len(self.board.move_history) + 1}: '
                            f'ходит {self.name_of(self.current_turn())}')
        else:
            self.set_status(f'Ваш ход: коснитесь клетки ({gomoku.player_name(self.human_mark)})')
        self.sync()
        self.view_widget.redraw()

    def redo(self, *_):
        if not self.started or not self.redo_stack:
            return
        self._cancel_ai()
        self.gen += 1
        self.thinking = False
        self._ai_pending = False
        x, y, p = self.redo_stack.pop()
        self.board.make_move(x, y, p)
        if self.mode == 'ai' and p == self.human_mark and self.redo_stack \
                and self.redo_stack[-1][2] == self.ai_mark:
            x, y, p = self.redo_stack.pop()
            self.board.make_move(x, y, p)
        self.ghost = None
        line = gomoku.win_line(self.board, x, y, p)
        if line:
            self.finish(p, line)
            return
        if self.mode == 'ai' and p == self.human_mark:
            self.start_ai()
            return
        self.set_status(f'Ход {len(self.board.move_history) + 1}: '
                        f'ходит {self.name_of(self.current_turn())}')
        self.sync()
        self.view_widget.redraw()

    def touch_cell(self, gx, gy):
        if not self.started:
            return
        if self.thinking or self.winner or not self.board.is_empty(gx, gy):
            return
        if self.mode == 'ai' and self.current_turn() != self.human_mark:
            return
        if self.confirm_moves and self.ghost != (gx, gy):
            self.ghost = (gx, gy)
            self.set_status('Подтвердите ход: коснитесь клетки ещё раз')
            self.view_widget.redraw()
            return
        self.ghost = None
        self.redo_stack = []
        self.place_human(gx, gy, self.current_turn())

    def place_human(self, gx, gy, p):
        self.board.make_move(gx, gy, p)
        self.follow(gx, gy)
        line = gomoku.win_line(self.board, gx, gy, p)
        if line:
            self.finish(p, line)
            return
        if self.mode == 'ai':
            self.start_ai()
        else:
            self.set_status(f'Ход {len(self.board.move_history) + 1}: '
                            f'ходит {self.name_of(self.current_turn())}')
            self.sync()
            self.view_widget.redraw()

    def start_ai(self):
        self.thinking = True
        if self._ai_busy:
            # Старый расчёт отменён; новый стартует после его выхода —
            # инвариант «один поиск за раз» (глобалы движка и DEBUG_LOG не делятся).
            self._ai_pending = True
            self.sync()
            return
        self.gen += 1
        gen = self.gen
        cancel = threading.Event()
        self._ai_cancel = cancel
        self._ai_busy = True
        self.set_status('ИИ думает…')
        self.sync()
        self.view_widget.redraw()
        snapshot = self.board.copy()
        threading.Thread(target=self.ai_worker, args=(snapshot, gen, cancel, self.ai_mark),
                         daemon=True).start()

    def _cancel_ai(self):
        if self._ai_cancel is not None:
            self._ai_cancel.set()

    def on_pause(self):
        # A6: при сворачивании расчёт прекращается — батарея не тратится зря.
        self._cancel_ai()
        self.save_settings()
        return True

    def ai_worker(self, snapshot, gen, cancel, ai):
        t0 = time.perf_counter()
        try:
            move = gomoku.get_best_move(snapshot, ai, cancel=cancel)
            stats = self.measure(t0)
        except Exception as exc:
            msg = f'{type(exc).__name__}: {exc}'
            Clock.schedule_once(lambda dt: self.ai_failed(gen, msg), 0)
            return
        Clock.schedule_once(lambda dt: self.ai_done(gen, move, stats), 0)

    def measure(self, t0):
        """Спайк-замер: общее время хода и узлов/с из лога позиционного поиска."""
        total = time.perf_counter() - t0
        nodes = 0
        secs = 0.0
        depth = 0
        for line in gomoku.DEBUG_LOG:
            m = re.search(r'глубина (\d+): лучший .*узлов (\d+), заняло ([0-9.]+) с', line)
            if m:
                depth = int(m.group(1))
                nodes += int(m.group(2))
                secs += float(m.group(3))
        if secs > 0:
            return f'{total:.1f} с · {nodes / secs:.0f} узл/с · гл. {depth}'
        return f'{total:.1f} с'

    def ai_failed(self, gen, msg):
        self._ai_busy = False
        self._ai_cancel = None
        self._ai_pending = False
        if gen != self.gen:
            return
        self.thinking = False
        self.sync()
        self.set_status('Ошибка ИИ: ', msg)
        self.view_widget.redraw()

    def ai_done(self, gen, move, stats):
        self._ai_busy = False
        self._ai_cancel = None
        pending = self._ai_pending
        self._ai_pending = False
        if gen != self.gen:
            if pending:
                self.start_ai()
            return
        self.thinking = False
        gx, gy = move
        ai = self.ai_mark
        # sync() только ПОСЛЕ изменения доски: иначе current_turn() ещё старый
        # и выделение овала остаётся на прежнем игроке.
        if not self.board.make_move(gx, gy, ai):
            self.set_status('ИИ вернул занятую клетку! ', stats)
            self.sync()
            self.view_widget.redraw()
            return
        self.follow(gx, gy)
        line = gomoku.win_line(self.board, gx, gy, ai)
        if line:
            self.finish(ai, line)
            return
        n = len(self.board.move_history)
        self.set_status(f'Ход {n}. Ваш ход ({gomoku.player_name(self.human_mark)})',
                        f'ИИ: {stats}')
        self.sync()
        self.view_widget.redraw()

    def finish(self, player, line):
        self.winner = player
        self.win = line
        self.sync()
        n = self.board.count_stones(player)
        word = plural(n, 'ход', 'хода', 'ходов')
        name = self.name_of(player)
        if len(name) > 16:
            name = name[:15] + '…'
        self.win_text = f'Победа {name} за {n} {word}!'
        self.set_status(self.win_text)
        self.win_start = time.perf_counter()
        self.view_widget.show_banner('')
        self.view_widget.redraw()
        Clock.schedule_interval(self._win_tick, 1 / 30.0)

    def _win_tick(self, dt):
        if not self.win:
            return False
        self.view_widget.redraw()
        if (time.perf_counter() - self.win_start) / 0.43 >= 1.0:
            self.view_widget.show_banner(self.win_text)
            return False
        return True


if __name__ == '__main__':
    GomokuSpikeApp().run()