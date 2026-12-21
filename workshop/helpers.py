import chess

center = {chess.D4, chess.E4, chess.D5, chess.E5}


def captures(board):
    return set(board.generate_legal_captures())


def threatened(board, square, owner):
    """Geometric attack. Pinned pieces count and recaptures are ignored."""
    return board.is_attacked_by(not owner, square)


def developed(board, color):
    """Surviving knights and bishops off their home rank."""
    minors = (board.knights | board.bishops) & board.occupied_co[color]
    return (minors & ~(chess.BB_RANK_1 if color else chess.BB_RANK_8)).bit_count()
