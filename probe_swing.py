# probe_swing.py — ШАГ 51 (B-24): разброс оценки корневых ходов между глубинами
# при USE_QUIESCENCE OFF и ON. Запуск:
#   python probe_swing.py positions/g43_20261201.json 12
import json, sys, time
import gomoku as G

def load_board(path, ply):
    data = json.load(open(path, encoding="utf-8"))
    b = G.Board()
    for m in data["moves"][:ply]:
        p = G.PLAYER_X if str(m["player"]).strip().upper() == "X" else G.PLAYER_O
        b.make_move(int(m["x"]), int(m["y"]), p)
    return b

def root_scores(b, player, depth, budget=80000, nroots=12):
    cands = b.get_candidate_moves(radius=2)
    ordered = G._order_moves(b, player, cands)
    shortlist = [m for m, _ in ordered[:24]]
    opp = G.PLAYER_O if player == G.PLAYER_X else G.PLAYER_X
    scored = []
    for x, y in shortlist:
        b.make_move(x, y, player)
        s = G.evaluate_position(b, player, to_move=opp)
        b.undo_move()
        scored.append(((x, y), s))
    scored.sort(key=lambda t: (-t[1], t[0]))
    roots = [m for m, _ in scored[:nroots]]
    mm = [budget]; tt = {}; best = -float('inf'); out = []
    for (x, y) in roots:
        b.make_move(x, y, player)
        s = G.minimax(b, depth - 1, best, float('inf'), False, player, mm, tt)
        b.undo_move()
        out.append(((x, y), s))
        if s > best: best = s
    out.sort(key=lambda t: (-t[1], t[0]))
    return out, budget - mm[0]

def main():
    path = sys.argv[1]; ply = int(sys.argv[2])
    player = G.PLAYER_X if ply % 2 == 0 else G.PLAYER_O
    G.DEBUG_ENABLED = False
    for flag in (False, True):
        G.USE_QUIESCENCE = flag
        print(f"=== USE_QUIESCENCE={flag} ===")
        swings = []
        for d in (5, 6, 7):
            b = load_board(path, ply)
            G._Q_EXT[0] = 0; G._TRUNCATED[0] = 0
            t0 = time.perf_counter()
            out, used = root_scores(b, player, d)
            swings.append(out[0][1])
            print(f"  d{d}: лучший {out[0][0]} = {out[0][1]}, топ-3 {out[:3]}, "
                  f"узлов {used}, продлений {G._Q_EXT[0]}, {time.perf_counter()-t0:.1f}s")
        print(f"  разброс лучшей оценки d5..d7: {max(swings)-min(swings)}")

if __name__ == "__main__":
    main()