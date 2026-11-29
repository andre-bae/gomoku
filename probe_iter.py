"""g24 ход 6: огрызок итерации против полного результата."""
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
    G.COMPLETE_ITER_ONLY = flag
    DEBUG_LOG.clear()
    mv = get_best_move(build(), PLAYER_O)
    print("COMPLETE_ITER_ONLY=%s -> ход %s" % (flag, mv), flush=True)
    for ln in DEBUG_LOG:
        s = ln.strip()
        if (s.startswith("глубина") or s.startswith("углубление")
                or s.startswith("огрызок") or s.startswith("-> ВЫБРАН")):
            print("   ", s, flush=True)
G.COMPLETE_ITER_ONLY = True