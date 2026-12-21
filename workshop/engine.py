"""One turn, one board, one deadline. Root scores are full-window results."""
from contextlib import contextmanager
from time import perf_counter
import chess
import math
from .eval import PROFILE, breakdown

MATE = 100000
ADVISER_CAP = 40
INF = 2 * MATE
VALUES = (0, 100, 300, 300, 500, 900, 0)


class Deadline(Exception):
    """Do not confuse a strategy failure with an expired search."""


@contextmanager
def played(board, move):
    board.push(move)
    try:
        yield
    finally:
        board.pop()


def gain(b, m):
    victim = chess.PAWN if b.is_en_passant(m) else b.piece_type_at(m.to_square)
    return VALUES[victim or 0] + VALUES[m.promotion or 0]


def decide(turn, strategy):
    start = perf_counter()
    ms = turn.get("ms", 900)
    depth = turn.get("depth", 5)
    if type(ms) is not int or not 0 <= ms <= 60000 or type(depth) is not int or not 1 <= depth <= 8:
        raise ValueError("Invalid time or depth")
    deadline = start + ms / 1000
    b = chess.Board(turn["fen"])
    if not b.is_valid() or b.is_game_over():
        raise ValueError("Invalid or finished position")
    if "start" in turn:
        replay = chess.Board(turn["start"])
        for u in turn["history"]:
            replay.push_uci(u)
        if replay != b or replay.is_game_over():
            raise ValueError("History mismatch")
        b = replay
    mover = b.turn
    legal = sorted(b.legal_moves, key=lambda m: m.uci())
    if "legal_moves_uci" in turn and sorted(turn["legal_moves_uci"]) != [m.uci() for m in legal]:
        raise ValueError("Stale or incomplete legal list")
    if turn.get("turn", chess.COLOR_NAMES[mover]) != chess.COLOR_NAMES[mover]:
        raise ValueError("Wrong side")
    weights = strategy.WEIGHTS
    if set(weights) != {"tactics","safety","development"} or any(
            type(w) is not int or not 0 <= w <= 5 for w in weights.values()):
        raise ValueError("Use three integer weights from 0 to 5")
    full = turn.get("full", True)
    predict = full and strategy.PREDICT
    ending = full and strategy.ENDGAME and not b.queens and b.occupied.bit_count() <= 10
    notes, cache = {}, {}
    nodes = ridge_evals = 0

    def tick():
        if perf_counter() >= deadline:
            raise Deadline

    def advise(m):
        tick()
        a = dict(tactics=strategy.tactics(b, m))
        tick()
        with played(b, m):
            a["safety"] = strategy.safety(b, m, mover)
            tick()
            a["development"] = strategy.development(b, m, mover)
            tick()
            a["prediction"] = None
            if predict:
                replies = []
                for reply in b.legal_moves:
                    tick()
                    replies.append((gain(b, reply), reply.uci()))
                if replies:
                    a["prediction"] = max(replies)[1]
            a["endgame"] = None
            if ending:
                tick()
                # Prefer king centralization and a pawn closer to promotion.
                king = b.king(mover)
                a["endgame"] = -5 * min(chess.square_distance(king, s) for s in chess.SquareSet(chess.BB_CENTER))
                if b.piece_type_at(m.to_square) == chess.PAWN:
                    a["endgame"] += 8
        # Only the three student advisers vote on the root move. No per-ply accumulation.
        for k in weights:
            if type(a[k]) not in (int, float) or (type(a[k]) is float and not math.isfinite(a[k])):
                raise ValueError(f"{k} must return a finite numeric score")
        vote = sum(weights[k]*a[k] for k in weights)
        if type(vote) is float and not math.isfinite(vote):
            raise ValueError("Weighted adviser score must be finite")
        a["priority"] = vote + (a["endgame"] or 0)
        a["adviser_cp"] = round(max(-2*ADVISER_CAP, min(2*ADVISER_CAP, vote)) / 2)
        return a

    def search(d, alpha, beta, ply, preferred=None):
        nonlocal nodes, ridge_evals
        tick()
        nodes += 1
        checked = b.is_check()
        if not any(b.legal_moves):
            return (-MATE+ply if checked else 0), [], None
        if b.is_insufficient_material() or b.halfmove_clock >= 150 or (
                b.halfmove_clock >= 16 and b.is_fivefold_repetition()):
            return 0, [], None
        best, line, leaf = -INF, [], None
        quiet = d <= 0 and not checked
        if quiet or d <= -4:
            key = (b.occupied_co[0], b.occupied_co[1], b.pawns, b.knights, b.bishops,
                   b.rooks, b.queens, b.kings, b.turn, b.castling_rights, b.ep_square,
                   b.halfmove_clock, b.fullmove_number)
            if key not in cache:
                tick()
                cache[key] = breakdown(b, strategy)
                ridge_evals += int(cache[key]["ridge_cp"] is not None)
                tick()
            leaf = cache[key]
            best = leaf["white_cp"] * (1 if b.turn else -1)
            if best >= beta or d <= -4:
                return best, [], leaf
            alpha = max(alpha, best)
        moves = []
        for m in b.legal_moves:
            tick()
            if not quiet or b.is_capture(m) or m.promotion:
                moves.append(m)
        moves.sort(key=lambda m: (m.uci()!=preferred, -gain(b,m), m.uci()))
        for m in moves:
            with played(b, m):
                score, pv, detail = search(d-1, -beta, -alpha, ply+1)
            if -score > best:
                best, line, leaf = -score, [m.uci()]+pv, detail
            alpha = max(alpha, best)
            if alpha >= beta:
                break
        return best, line, leaf

    fallback = max(legal, key=lambda m: gain(b,m)).uci()
    result = dict(move=fallback, depth=0, ridge_evals=0, line=[fallback], top=[], score=None,
                  search_cp=None, adviser_cp=0, leaf=None)
    try:
        for m in legal:
            notes[m.uci()] = advise(m)
        legal.sort(key=lambda m: -notes[m.uci()]["priority"])
        for level in range(1, depth+1):
            rows = []
            for m in legal:
                with played(b, m):
                    value, pv, leaf = search(level-1, -INF, INF, 1, notes[m.uci()]["prediction"])
                # A terminal principal variation has no evaluated leaf. Keep mate and draw exact.
                adjustment = notes[m.uci()]["adviser_cp"] if leaf is not None else 0
                rows.append(dict(move=m.uci(), score=-value+adjustment, search_cp=-value,
                                 adviser_cp=adjustment, line=[m.uci()]+pv, leaf=leaf))
            tick()
            rows.sort(key=lambda r: (-r["score"], r["move"]))
            result = dict(**rows[0], depth=level, ridge_evals=ridge_evals, top=rows[:3], scores={r["move"]:r["score"] for r in rows})
            if abs(result["score"]) >= MATE-100:
                break
        expired = False
    except Deadline:
        expired = True
    return dict(**PROFILE, **result, advisers=notes, prediction_active=bool(predict), endgame_active=bool(ending),
                timeout=expired, fallback=not result["depth"], nodes=nodes,
                elapsed_ms=round((perf_counter()-start)*1000, 2))

