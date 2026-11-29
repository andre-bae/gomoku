"""ШАГ 41: углубление по узлам против часов — полнота итераций и время."""
import time
import gomoku as G
from gomoku import Board, PLAYER_X, PLAYER_O, get_best_move, DEBUG_LOG

SEQ = [((0, 0), PLAYER_X), ((-1, 0), PLAYER_O),
       ((1, 1), PLAYER_X), ((-1, -1), PLAYER_O), ((2, 2), PLAYER_X)]


def build():
    b = Board()
    for (x, y), p in SEQ:
        b.make_move(x, y, p)
    return b


for flag in (False, True):
    G.NODE_DRIVEN_DEEPENING = flag
    DEBUG_LOG.clear()
    t0 = time.perf_counter()
    mv = get_best_move(build(), PLAYER_O)
    dt = time.perf_counter() - t0
    print("NODE_DRIVEN=%s -> ход %s за %.2f с" % (flag, mv, dt), flush=True)
    for ln in DEBUG_LOG:
        s = ln.strip()
        if (s.startswith("глубина") or s.startswith("углубление")
                or s.startswith("огрызок") or s.startswith("!!")):
            print("   ", s, flush=True)
G.NODE_DRIVEN_DEEPENING = True