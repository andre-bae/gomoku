"""g13 ход 10: выбор защиты VCT — статика против поиска."""
import gomoku as G
from gomoku import Board, PLAYER_X, PLAYER_O

SEQ = [((1, 0), PLAYER_X), ((1, -2), PLAYER_O),
       ((0, 1), PLAYER_X), ((2, -2), PLAYER_O),
       ((-1, 2), PLAYER_X), ((2, -1), PLAYER_O),
       ((1, 2), PLAYER_X), ((2, -3), PLAYER_O),
       ((2, 0), PLAYER_X)]


def build():
    b = Board()
    for (x, y), p in SEQ:
        b.make_move(x, y, p)
    return b


for flag in (False, True):
    G.VCT_DEFENSE_SEARCH_SCORE = flag
    G.DEBUG_LOG.clear()
    d = G.find_vct_defense(build(), PLAYER_O, depth=4)
    print("поиск-оценка=%s -> защита %s" % (flag, d), flush=True)
    for ln in G.DEBUG_LOG:
        if "опровергает VCT" in ln:
            print("   ", ln.strip(), flush=True)
G.VCT_DEFENSE_SEARCH_SCORE = False