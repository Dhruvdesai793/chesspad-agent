"""ChessPad strategy. Scores are deterministic priorities in centipawn-like units."""
import chess
from workshop.helpers import center, developed

# Tactical and safety advice receive equal weight. This balances new threats
# against the material exposed by the move that creates them.
WEIGHTS = dict(tactics=3, safety=3, development=1)
PREDICT = True
ENDGAME = True

_PIECE_VALUE = {
    chess.PAWN: 100,
    chess.KNIGHT: 300,
    chess.BISHOP: 325,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20000,
}
_RAY_DIRECTIONS = {
    chess.BISHOP: ((1, 1), (1, -1), (-1, 1), (-1, -1)),
    chess.ROOK: ((1, 0), (-1, 0), (0, 1), (0, -1)),
    chess.QUEEN: (
        (1, 1), (1, -1), (-1, 1), (-1, -1),
        (1, 0), (-1, 0), (0, 1), (0, -1),
    ),
}


def _value_at(board, square):
    """Return the material value on square, or zero when it is empty."""
    piece_type = board.piece_type_at(square)
    return _PIECE_VALUE.get(piece_type, 0)


def _support(board, color, target):
    """Discard absolutely pinned pieces unless the target lies on the pin ray."""
    bit = chess.BB_SQUARES[target]
    return [sq for sq in board.attackers(color, target)
            if board.pin_mask(color, sq) & bit]


def _exposure(board, square, owner):
    """Static exchange risk in priority points. A cheap attack can beat support."""
    if board.piece_type_at(square) == chess.KING:
        return 0
    attacks = _support(board, not owner, square)
    if not attacks:
        return 0
    guards = _support(board, owner, square)
    value = _value_at(board, square)
    cheapest = min(_value_at(board, sq) for sq in attacks)
    if not guards or len(attacks) > len(guards):
        return min(32, 4 + value // 25)
    return min(32, max(0, value - cheapest) // 30)


def _pressure(before, after, mover, destination):
    """Reward answered attacks and penalize tactical exposure left behind."""
    threats = rescues = exposed = enemy_relief = 0
    pieces = after.occupied & ~after.kings & ~chess.BB_SQUARES[destination]
    for sq in chess.scan_forward(pieces):
        owner = after.color_at(sq)
        if before.color_at(sq) != owner:  # Castling rook
            continue
        if not (before.is_attacked_by(not owner, sq) or after.is_attacked_by(not owner, sq)):
            continue
        delta = _exposure(after, sq, owner) - _exposure(before, sq, owner)
        if delta == 0:
            continue
        points = min(6, max(1, abs(delta) // 5))
        if owner == mover:
            if delta > 0:
                exposed += points
            else:
                rescues += points
        elif delta > 0:
            threats += points
        else:
            enemy_relief += points
    return min(12, threats * 2) + min(8, rescues) - min(10, exposed) - min(8, enemy_relief)


def _new_pins(before, after, attacker):
    """Find enemy pieces newly pinned to their king by the candidate move."""
    enemy = not attacker
    result = []
    for square in chess.SquareSet(after.occupied_co[enemy]):
        if after.piece_type_at(square) == chess.KING:
            continue
        if after.is_pinned(enemy, square) and not before.is_pinned(enemy, square):
            result.append(square)
    return result


def _skewer_pairs(board, attacker):
    """Find aligned enemy pieces with a higher-value piece in front."""
    enemy = not attacker
    pairs = set()
    for piece_type, directions in _RAY_DIRECTIONS.items():
        for origin in board.pieces(piece_type, attacker):
            origin_file = chess.square_file(origin)
            origin_rank = chess.square_rank(origin)
            for file_step, rank_step in directions:
                file_index = origin_file + file_step
                rank_index = origin_rank + rank_step
                first_enemy = None
                while 0 <= file_index < 8 and 0 <= rank_index < 8:
                    square = chess.square(file_index, rank_index)
                    occupant = board.piece_at(square)
                    if occupant is not None:
                        if occupant.color != enemy:
                            break
                        if first_enemy is None:
                            first_enemy = square
                        else:
                            front_value = _value_at(board, first_enemy)
                            rear_value = _value_at(board, square)
                            if front_value > rear_value:
                                pairs.add((origin, first_enemy, square))
                            break
                    file_index += file_step
                    rank_index += rank_step
    return pairs


def _is_recapture(board, move):
    """Recognize a capture back onto the square of the previous capture."""
    if not board.move_stack or not board.is_capture(move):
        return False
    previous_move = board.peek()
    if previous_move.to_square != move.to_square:
        return False
    previous_position = board.copy(stack=1)
    previous_position.pop()
    return previous_position.is_capture(previous_move)


def _fork_targets(after, move, mover):
    """Count valuable enemy targets attacked by the moved piece itself."""
    sq = move.to_square
    attacks = after.attacks_mask(sq) & after.pin_mask(mover, sq)
    targets = attacks & after.occupied_co[not mover] & ~after.pawns
    return sum(1 for target in chess.scan_forward(targets)
               if after.piece_type_at(target) == chess.KING
               or _exposure(after, target, not mover) > 0)


def _fork_pressure(board, attacker):
    """Measure one-move fork threats by either side against valuable pieces."""
    enemy_targets = board.occupied_co[not attacker] & ~board.pawns
    pressure = 0
    for origin in chess.scan_forward(board.occupied_co[attacker]):
        attacked = (
            board.attacks_mask(origin)
            & board.pin_mask(attacker, origin)
            & enemy_targets
        )
        count = attacked.bit_count()
        if count >= 2:
            pressure += min(6, 2 * count)
    return min(18, pressure)


def _revealed_slider_targets(before, after, attacker):
    """Find valuable enemy targets newly exposed by an unmoved friendly slider."""
    enemy = not attacker
    revealed = set()
    for piece_type in _RAY_DIRECTIONS:
        origins = before.pieces(piece_type, attacker) & after.pieces(piece_type, attacker)
        for origin in chess.SquareSet(origins):
            old_attacks = before.attacks_mask(origin)
            new_attacks = after.attacks_mask(origin)
            targets = (
                new_attacks & ~old_attacks & after.occupied_co[enemy]
                & after.pin_mask(attacker, origin)
            )
            for target in chess.scan_forward(targets):
                if after.piece_type_at(target) == chess.KING or _value_at(after, target) >= 300:
                    revealed.add(target)
    return revealed


def _defender_pressure(before, after, attacker):
    """Reward attacking a sole defender or reducing support for a valuable target."""
    enemy = not attacker
    score = 0
    common_targets = before.occupied_co[enemy] & after.occupied_co[enemy]
    for target in chess.scan_forward(common_targets):
        value = _value_at(after, target)
        if value < 300 and after.piece_type_at(target) != chess.KING:
            continue

        old_attackers = set(_support(before, attacker, target))
        new_attackers = set(_support(after, attacker, target))
        old_guards = set(_support(before, enemy, target))
        new_guards = set(_support(after, enemy, target))
        value_bonus = min(2, value // 700)

        if len(new_attackers) > len(old_attackers) and len(new_guards) < len(old_guards):
            score += 1 + value_bonus

        # Pressure on a unique guard can overload or deflect it even before
        # the protected target itself becomes capturable.
        if len(old_guards) == 1:
            guard = next(iter(old_guards))
            if guard in new_guards:
                new_guard_attackers = _support(after, attacker, guard)
                old_guard_attackers = _support(before, attacker, guard)
                if new_guard_attackers and not old_guard_attackers:
                    score += 1 + value_bonus

        if score >= 6:
            return 6
    return min(6, score)


def _previous_move_was_capture(board):
    """Check the previous move using its actual pre-move position."""
    if not board.move_stack:
        return False
    previous_move = board.peek()
    previous_position = board.copy(stack=1)
    previous_position.pop()
    return previous_position.is_capture(previous_move)


def _has_safe_escape(board, square, color):
    """Return whether a non-king piece has an unattacked legal-ray escape."""
    destinations = (
        board.attacks_mask(square)
        & board.pin_mask(color, square)
        & ~board.occupied_co[color]
    )
    for destination in chess.scan_forward(destinations):
        if not _support(board, not color, destination):
            return True
    return False


def tactics(board, move):
    """Score captures and newly created forcing threats without searching replies."""
    mover = board.turn
    after = board.copy(stack=False)
    captured_value = 0
    if board.is_capture(move):
        victim_square = move.to_square
        if board.is_en_passant(move):
            victim_square += -8 if mover == chess.WHITE else 8
        captured_value = _value_at(board, victim_square)

    after.push(move)
    if after.is_checkmate():
        return 26

    # Credit material modestly since the search already sees the capture.
    gain = captured_value
    if move.promotion:
        gain += _PIECE_VALUE[move.promotion] - _PIECE_VALUE[chess.PAWN]
    score = min(18, 3 + gain // 50) if gain else 0
    if captured_value and _is_recapture(board, move):
        score += 2

    risk = _exposure(after, move.to_square, mover)
    if gain:
        # Offset the safety penalty when the captured material covers the risk.
        score += min(risk, gain // 25)
    old_risk = _exposure(board, move.from_square, mover)
    score += min(5, max(0, old_risk - risk) // 3)

    forcing = 0
    if after.is_check():
        forcing += 6 if len(after.checkers()) == 1 else 12
    if _fork_targets(after, move, mover) >= 2:
        forcing += 10
    own_pins = _new_pins(board, after, mover)
    enemy_pins = _new_pins(board, after, not mover)
    forcing += min(6, 3 * len(own_pins)) - min(6, 3 * len(enemy_pins))

    own_skewers = _skewer_pairs(after, mover) - _skewer_pairs(board, mover)
    enemy_skewers = _skewer_pairs(after, not mover) - _skewer_pairs(board, not mover)
    forcing += min(6, 3 * len(own_skewers)) - min(8, 4 * len(enemy_skewers))

    old_enemy_forks = _fork_pressure(board, not mover)
    new_enemy_forks = _fork_pressure(after, not mover)
    forcing += min(10, max(0, old_enemy_forks - new_enemy_forks))
    forcing -= min(10, max(0, new_enemy_forks - old_enemy_forks))

    # A quiet move can clear a ray or reveal a latent attack by a slider.
    revealed_targets = _revealed_slider_targets(board, after, mover)
    if revealed_targets:
        revealed_value = sum(
            2 if after.piece_type_at(square) == chess.KING
            else 1 + min(2, _value_at(after, square) // 500)
            for square in revealed_targets
        )
        forcing += min(7, revealed_value)

    # Removal, interference, deflection and overload all change the support
    # relationships around valuable targets or their unique defenders.
    forcing += _defender_pressure(board, after, mover)

    # Give a small tempo credit to a forcing in-between move after a capture.
    if not board.is_capture(move) and forcing > 0 and _previous_move_was_capture(board):
        forcing += min(3, 1 + forcing // 8)

    # Safety is scored separately, so retain tactical credit for sound
    # sacrifices and forcing moves. Search evaluates their actual outcomes.
    score += forcing
    score += _pressure(board, after, mover, move.to_square)
    return max(-26, min(score, 26 + min(risk, gain // 25)))


def safety(after, move, mover):
    """Charge for the moved piece's exposure, including pinned defenders."""
    square = move.to_square
    exposure = _exposure(after, square, mover)
    if exposure and after.piece_type_at(square) not in (chess.KING, chess.PAWN):
        if not _has_safe_escape(after, square, mover):
            exposure = min(40, exposure + 3)
    return -exposure


def development(after, move, mover):
    """Encourage early activation while major pieces remain."""
    sq = move.to_square
    points = 8 if sq in center else 0
    home = 0 if mover else 7
    if after.queens and after.piece_type_at(sq) in (chess.KNIGHT, chess.BISHOP):
        if chess.square_rank(move.from_square) == home and chess.square_rank(sq) != home:
            points += 10
    return points


def _side_bonus(board, color):
    """Cheap leaf features. Phase out development as heavy pieces disappear."""
    phase = min(4, 2 * board.queens.bit_count() + board.rooks.bit_count())
    score = 2 * phase * developed(board, color)
    if (board.bishops & board.occupied_co[color]).bit_count() >= 2:
        score += 12
    pieces = board.occupied_co[color] & ~(board.pawns | board.kings)
    for sq in chess.scan_forward(pieces):
        exposure = _exposure(board, sq, color)
        if exposure:
            score -= min(18, 2 + exposure // 2)
    return score


def position_bonus(board):
    """White-relative adjustment to the supplied blended evaluation."""
    return _side_bonus(board, chess.WHITE) - _side_bonus(board, chess.BLACK)
