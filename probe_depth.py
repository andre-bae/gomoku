"""ШАГ 47: доходит ли поиск до глубины 7-8 и сколько это стоит."""
import time
import gomoku as G
from gomoku import Board, PLAYER_X, PLAYER_O, get_best_move, DEBUG_LOG

CHEAP = [((0, 0), PLAYER_X), ((-1, 0), PLAYER_O), ((1, 1), PLAYER_X),
         ((-1, -1), PLAYER_O), ((-1, 1), PLAYER_X), ((0, 1), PLAYER_O),
         ((1, -1), PLAYER_X), ((-2, 2), PLAYER_O), ((1, 0), PLAYER_X),
         ((1, 2), PLAYER_O), ((2, 3), PLAYER_X), ((-1, 2), PLAYER_O),
         ((0, 2), PLAYER_X)]                      # g43, ход 14 — дешёвая позиция

DEAR = [((0, 0), PLAYER_X), ((-1, 0), PLAYER_O), ((1, 1), PLAYER_X),
        ((-1, -1), PLAYER_O), ((2, 2), PLAYER_X)]  # g24, ход 6 — дорогая


def build(seq):
    b = Board()
    for (x, y), p in seq:
        b.make_move(x, y, p)
    return b


for name, seq in (("дешёвая g43", CHEAP), ("дорогая g24", DEAR)):
    for cap in (6, 8):
        G.MAX_SEARCH_DEPTH = cap
        DEBUG_LOG.clear()
        t0 = time.perf_counter()
        mv = get_best_move(build(seq), PLAYER_O)
        dt = time.perf_counter() - t0
        print("%s, потолок=%d -> ход %s за %.2f с" % (name, cap, mv, dt), flush=True)
        for ln in DEBUG_LOG:
            s = ln.strip()
            if s.startswith("глубина") or s.startswith("!!"):
                print("   ", s, flush=True)
G.MAX_SEARCH_DEPTH = 6