"""Кэш по позиции против честного пересчёта: ищем неверные попадания."""
import gomoku as G
import gomoku_analysis as ga
from gomoku import Board, PLAYER_X, PLAYER_O, get_best_move

orig = ga.analyze_threats
BAD = []


def checked(board, player):
    got = orig(board, player)
    ga.USE_POSITION_CACHE = False
    fresh = orig(board, player)
    ga.USE_POSITION_CACHE = True
    if set(got) != set(fresh):
        BAD.append((board.zhash, player, len(got), len(fresh),
                    tuple(sorted(board.grid.items()))))
    return fresh


ga.analyze_threats = checked
G.analyze_threats = checked

b = Board()
side = PLAYER_X
for i in range(12):
    mv = get_best_move(b, side)
    b.make_move(mv[0], mv[1], side)
    print("ход %2d %s %s — несовпадений %d"
          % (i + 1, "X" if side == PLAYER_X else "O", mv, len(BAD)), flush=True)
    side = PLAYER_O if side == PLAYER_X else PLAYER_X

print("ВСЕГО несовпадений кэш/пересчёт: %d" % len(BAD), flush=True)
for zh, p, ng, nf, sig in BAD[:3]:
    print("  zhash=%d сторона=%d кэш=%d угроз, пересчёт=%d" % (zh, p, ng, nf), flush=True)
    print("   позиция: %s" % (sig,), flush=True)