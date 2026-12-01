"""1) Коллизии zhash. 2) Защиты VCT на позиции g13 при исправленном анализаторе."""
import gomoku as G
import gomoku_analysis as ga
from gomoku import Board, PLAYER_X, PLAYER_O, get_best_move

orig = ga.analyze_threats
SEEN = {}
COLL = []


def checked(board, player):
    sig = tuple(sorted(board.grid.items()))
    k = (board.zhash, player)
    s = SEEN.setdefault(k, set())
    if s and sig not in s:
        COLL.append((board.zhash, player, sorted(s)[0], sig))
    s.add(sig)
    return orig(board, player)


ga.analyze_threats = checked
G.analyze_threats = checked

b = Board()
side = PLAYER_X
for i in range(10):
    mv = get_best_move(b, side)
    b.make_move(mv[0], mv[1], side)
    side = PLAYER_O if side == PLAYER_X else PLAYER_X
print("позиций проверено: %d, КОЛЛИЗИЙ zhash: %d" % (len(SEEN), len(COLL)), flush=True)
for zh, p, s1, s2 in COLL[:2]:
    print("  zhash=%d сторона=%d" % (zh, p), flush=True)
    print("   позиция A: %s" % (s1,), flush=True)
    print("   позиция B: %s" % (s2,), flush=True)

ga.analyze_threats = orig
G.analyze_threats = orig

print("--- g13 ход 10: защиты VCT ---", flush=True)
b2 = Board()
for (x, y), p in [((1, 0), PLAYER_X), ((1, -2), PLAYER_O),
                  ((0, 1), PLAYER_X), ((2, -2), PLAYER_O),
                  ((-1, 2), PLAYER_X), ((2, -1), PLAYER_O),
                  ((1, 2), PLAYER_X), ((2, -3), PLAYER_O),
                  ((2, 0), PLAYER_X)]:
    b2.make_move(x, y, p)
G.DEBUG_LOG.clear()
d = G.find_vct_defense(b2, PLAYER_O, depth=4)
print("выбрана защита: %s" % (d,), flush=True)
for ln in G.DEBUG_LOG:
    if "опровергает VCT" in ln or "не помогает" in ln:
        print("   ", ln.strip(), flush=True)