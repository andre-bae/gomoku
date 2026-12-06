"""Gomoku — спайк APK (шаг 69).

Минимальное приложение: окно 15x15 в бесконечное поле, ход человека X
касанием клетки, один ответный ход ИИ O фоновым потоком. Цель спайка:
APK собирается в GitHub Actions и движок работает на телефоне.
Уровни, подсказки, отмена, зум — следующие шаги, здесь их нет.
"""
import re
import threading
import time

from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget

import gomoku

SIDE = 15          # клеток по стороне видимого окна
HALF = SIDE // 2   # окно показывает координаты центра +/- 7


class BoardView(Widget):
    """Поле: сетка, камни, касания. Перерисовка целиком (камней мало)."""

    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        self.bind(pos=self.redraw, size=self.redraw)

    def geom(self):
        s = min(self.width, self.height)
        cell = s / SIDE
        ox = self.x + (self.width - s) / 2.0
        oy = self.y + (self.height - s) / 2.0
        return ox, oy, cell

    def visible(self, gx, gy):
        vx, vy = self.app.view
        return abs(gx - vx) <= HALF and abs(gy - vy) <= HALF

    def cell_center(self, gx, gy):
        ox, oy, cell = self.geom()
        vx, vy = self.app.view
        return (ox + (gx - vx + HALF + 0.5) * cell,
                oy + (gy - vy + HALF + 0.5) * cell)

    def touch_to_cell(self, tx, ty):
        ox, oy, cell = self.geom()
        i = int((tx - ox) // cell)
        j = int((ty - oy) // cell)
        if not (0 <= i < SIDE and 0 <= j < SIDE):
            return None
        vx, vy = self.app.view
        return vx + i - HALF, vy + j - HALF

    def redraw(self, *_):
        self.canvas.clear()
        app = self.app
        ox, oy, cell = self.geom()
        s = cell * SIDE
        with self.canvas:
            Color(0.85, 0.73, 0.55, 1)
            Rectangle(pos=(ox, oy), size=(s, s))
            Color(0.35, 0.25, 0.15, 1)
            lo = ox + 0.5 * cell
            hi = ox + (SIDE - 0.5) * cell
            for k in range(SIDE):
                cx = ox + (k + 0.5) * cell
                cy = oy + (k + 0.5) * cell
                Line(points=[cx, oy + 0.5 * cell, cx, oy + (SIDE - 0.5) * cell], width=dp(0.8))
                Line(points=[lo, cy, hi, cy], width=dp(0.8))
            r = cell * 0.42
            for (gx, gy), p in app.board.grid.items():
                if not self.visible(gx, gy):
                    continue
                cx, cy = self.cell_center(gx, gy)
                if p == gomoku.PLAYER_X:
                    Color(0.05, 0.05, 0.05, 1)
                else:
                    Color(0.97, 0.97, 0.97, 1)
                Ellipse(pos=(cx - r, cy - r), size=(2 * r, 2 * r))
                if p == gomoku.PLAYER_O:
                    Color(0.3, 0.3, 0.3, 1)
                    Line(circle=(cx, cy, r), width=dp(0.8))
            if app.board.move_history:
                gx, gy, _ = app.board.move_history[-1]
                if self.visible(gx, gy):
                    cx, cy = self.cell_center(gx, gy)
                    m = cell * 0.10
                    Color(0.85, 0.1, 0.1, 1)
                    Rectangle(pos=(cx - m, cy - m), size=(2 * m, 2 * m))
            if app.ghost is not None and self.visible(*app.ghost):
                cx, cy = self.cell_center(*app.ghost)
                r = cell * 0.42
                Color(0.05, 0.05, 0.05, 0.45)
                Line(circle=(cx, cy, r), width=dp(2))
            if app.win:
                x1, y1 = app.win[0]
                x2, y2 = app.win[-1]
                if self.visible(x1, y1) and self.visible(x2, y2):
                    a = self.cell_center(x1, y1)
                    b = self.cell_center(x2, y2)
                    Color(0.85, 0.1, 0.1, 1)
                    Line(points=[a[0], a[1], b[0], b[1]], width=dp(2.5))

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        cell = self.touch_to_cell(*touch.pos)
        if cell is not None:
            self.app.touch_cell(*cell)
        return True


class GomokuSpikeApp(App):
    title = 'Gomoku spike'

    def build(self):
        self.board = gomoku.Board()
        self.view = (0, 0)   # центр окна в логических координатах
        self.thinking = False
        self.win = []
        self.winner = 0
        self.ghost = None
        root = BoxLayout(orientation='vertical')
        bar = BoxLayout(orientation='horizontal', size_hint_y=None,
                        height=dp(64), padding=dp(6), spacing=dp(6))
        texts = BoxLayout(orientation='vertical', spacing=dp(2))
        self.status = Label(text='Ваш ход: коснитесь клетки (X)',
                            halign='left', valign='middle', font_size=dp(14))
        self.status.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        self.stats = Label(text='', halign='left', valign='middle',
                           font_size=dp(12), color=(0.75, 0.85, 1, 1))
        self.stats.bind(size=lambda inst, val: setattr(inst, 'text_size', val))
        texts.add_widget(self.status)
        texts.add_widget(self.stats)
        btn = Button(text='Новая игра', size_hint_x=None, width=dp(100),
                     font_size=dp(14))
        btn.bind(on_release=self.new_game)
        bar.add_widget(texts)
        bar.add_widget(btn)
        root.add_widget(bar)
        self.view_widget = BoardView(self)
        root.add_widget(self.view_widget)
        Clock.schedule_once(self._apply_insets, 0.1)
        return root

    def _apply_insets(self, *_):
        try:
            from jnius import autoclass
            act = autoclass('org.kivy.android.PythonActivity').mActivity
            ins = act.getWindow().getDecorView().getRootWindowInsets()
            if ins is None:
                return
            bars = ins.getInsets(autoclass('android.view.WindowInsets$Type').systemBars())
            self.root.padding = [0, bars.top, 0, bars.bottom]
        except Exception:
            pass

    def set_status(self, text, stats=''):
        self.status.text = text
        self.stats.text = stats

    def new_game(self, *_):
        # Во время думанья ИИ ввод заблокирован — устаревших ходов быть не может
        # (аналог B-20 для спайка: один поиск за раз, доска не меняется).
        if self.thinking:
            return
        self.board = gomoku.Board()
        self.view = (0, 0)
        self.win = []
        self.winner = 0
        self.ghost = None
        self.set_status('Ваш ход: коснитесь клетки (X)')
        self.view_widget.redraw()

    def follow(self, gx, gy):
        vx, vy = self.view
        if abs(gx - vx) > HALF - 1 or abs(gy - vy) > HALF - 1:
            self.view = (gx, gy)

    def touch_cell(self, gx, gy):
        if self.thinking or self.winner or not self.board.is_empty(gx, gy):
            return
        if self.ghost == (gx, gy):
            self.ghost = None
            self.place_human(gx, gy)
        else:
            self.ghost = (gx, gy)
            self.set_status('Подтвердите ход: коснитесь клетки ещё раз')
            self.view_widget.redraw()

    def place_human(self, gx, gy):
        self.board.make_move(gx, gy, gomoku.PLAYER_X)
        self.follow(gx, gy)
        line = gomoku.win_line(self.board, gx, gy, gomoku.PLAYER_X)
        if line:
            self.finish(gomoku.PLAYER_X, line)
            return
        self.thinking = True
        self.set_status('ИИ думает…')
        self.view_widget.redraw()
        snapshot = self.board.copy()
        threading.Thread(target=self.ai_worker, args=(snapshot,), daemon=True).start()

    def ai_worker(self, snapshot):
        t0 = time.perf_counter()
        try:
            move = gomoku.get_best_move(snapshot, gomoku.PLAYER_O)
            stats = self.measure(t0)
        except Exception as exc:
            msg = f'{type(exc).__name__}: {exc}'
            Clock.schedule_once(lambda dt: self.ai_failed(msg), 0)
            return
        Clock.schedule_once(lambda dt: self.ai_done(move, stats), 0)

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

    def ai_failed(self, msg):
        self.thinking = False
        self.set_status('Ошибка ИИ: ', msg)
        self.view_widget.redraw()

    def ai_done(self, move, stats):
        self.thinking = False
        gx, gy = move
        if not self.board.make_move(gx, gy, gomoku.PLAYER_O):
            self.set_status('ИИ вернул занятую клетку! ', stats)
            self.view_widget.redraw()
            return
        self.follow(gx, gy)
        line = gomoku.win_line(self.board, gx, gy, gomoku.PLAYER_O)
        if line:
            self.finish(gomoku.PLAYER_O, line)
            return
        n = len(self.board.move_history)
        self.set_status(f'Ход {n}. Ваш ход (X)', f'ИИ: {stats}')
        self.view_widget.redraw()

    def finish(self, player, line):
        self.winner = player
        self.win = line
        n = self.board.count_stones(player)
        self.set_status(f'Победа {gomoku.player_name(player)} за {n} ходов!')
        self.view_widget.redraw()


if __name__ == '__main__':
    GomokuSpikeApp().run()