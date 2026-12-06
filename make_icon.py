"""Генератор иконки приложения (чистый stdlib).

Повторяет реальный интерфейс: ледяной светлый фон, стальная сетка КЛЕТОК,
синие крестики и зелёные нолики ВНУТРИ клеток, произвольная расстановка
без победной пятёрки; последний ход выделен красным кольцом с ореолом.
"""
import math
import struct
import zlib

S = 512
N = 6                  # клеток по стороне, на всю иконку
BG_TOP = (247, 250, 253)
BG_BOT = (232, 240, 248)
GRID = (185, 201, 217)
X_COL = (47, 128, 228)
O_COL = (39, 154, 95)
RED = (226, 59, 59)
PINK = (243, 185, 185)

cell = S / N
px = [[BG_TOP for _ in range(S)] for _ in range(S)]

# ледяной вертикальный градиент для глубины
for y in range(S):
    t = y / (S - 1)
    row = tuple(int(BG_TOP[k] + (BG_BOT[k] - BG_TOP[k]) * t) for k in range(3))
    for x in range(S):
        px[y][x] = row

# сетка по границам клеток
for i in range(N + 1):
    c = int(i * cell)
    for t in range(-1, 2):
        for x in range(S):
            if 0 <= c + t < S:
                px[c + t][x] = GRID
        for y in range(S):
            if 0 <= c + t < S:
                px[y][c + t] = GRID


def cell_rect(i, j):
    return i * cell, j * cell


def center(i, j):
    x0, y0 = cell_rect(i, j)
    return x0 + cell / 2, y0 + cell / 2


def seg_dist(x, y, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
    return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))


def cross(i, j):
    x0, y0 = cell_rect(i, j)
    a, b = 0.26 * cell, 0.74 * cell
    half = 0.07 * cell
    s1 = (x0 + a, y0 + a, x0 + b, y0 + b)
    s2 = (x0 + b, y0 + a, x0 + a, y0 + b)
    for y in range(int(y0), int(y0 + cell)):
        for x in range(int(x0), int(x0 + cell)):
            if min(seg_dist(x, y, *s1), seg_dist(x, y, *s2)) <= half:
                px[y][x] = X_COL


def ring(i, j, col, half):
    cx, cy = center(i, j)
    r = 0.30 * cell
    x0, y0 = cell_rect(i, j)
    for y in range(int(y0), int(y0 + cell)):
        for x in range(int(x0), int(x0 + cell)):
            if abs(math.hypot(x - cx, y - cy) - r) <= half:
                px[y][x] = col


def last_move(i, j):
    cx, cy = center(i, j)
    r = 0.30 * cell
    half = 0.07 * cell
    halo = 0.46 * cell
    x0, y0 = cell_rect(i, j)
    for y in range(int(y0), int(y0 + cell)):
        for x in range(int(x0), int(x0 + cell)):
            d = math.hypot(x - cx, y - cy)
            if d <= halo:
                a = ((halo - d) / halo) ** 2 * 0.85
                base = px[y][x]
                px[y][x] = tuple(int(base[k] + (PINK[k] - base[k]) * a)
                                 for k in range(3))
            if abs(d - r) <= half:
                px[y][x] = RED


# произвольная расстановка, как в живой партии (без пятёрки)
for i, j in ((1, 2), (1, 3), (1, 4)):
    ring(i, j, O_COL, 0.07 * cell)
for i, j in ((4, 1), (3, 2), (4, 2), (4, 3)):
    cross(i, j)
last_move(1, 1)

raw = b''.join(b'\x00' + b''.join(bytes(p) for p in row) for row in px)


def chunk(tag, data):
    return (struct.pack('>I', len(data)) + tag + data
            + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))


png = (b'\x89PNG\r\n\x1a\n'
       + chunk(b'IHDR', struct.pack('>IIBBBBB', S, S, 8, 2, 0, 0, 0))
       + chunk(b'IDAT', zlib.compress(raw, 9))
       + chunk(b'IEND', b''))
open('icon.png', 'wb').write(png)
print('icon.png written')