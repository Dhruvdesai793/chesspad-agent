"""Edit this file. Scores use centipawns (100 = one pawn)."""
import chess
from workshop.helpers import captures, threatened, center, developed

# Each weight is 0 to 5. Votes order moves and adjust their score by up to 40 cp.
WEIGHTS = dict(tactics=2, safety=2, development=1)
PREDICT = True
ENDGAME = True


def tactics(board, move):
    """Before moving, +30 priority points for a legal capture like exd5."""
    return 30 if move in captures(board) else 0


def safety(after, move, mover):
    """After moving, -25 priority points for landing on an attacked square like f7."""
    return -25 if threatened(after, move.to_square, mover) else 0


def development(after, move, mover):
    """After moving, +12 priority points for occupying a center square like e4."""
    return 12 if move.to_square in center else 0


def position_bonus(board):
    """White minus Black at a search leaf. One extra developed minor adds 10 cp."""
    # Exercise: what if a minor is attacked and has no defender?
    # Use board.pieces(chess.KNIGHT, color) and board.is_attacked_by(color, sq).
    return 10 * (developed(board, chess.WHITE) - developed(board, chess.BLACK))
