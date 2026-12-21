"""Five White-relative inputs. Bundled Lichess DSC V2 checkpoint."""
import hashlib
import json
import math
import os
from pathlib import Path
import chess
from .helpers import center

MODE = os.getenv("CHESS_EVAL", "blended")
if MODE not in ("handcrafted", "learned", "blended"):
    raise ValueError("unknown CHESS_EVAL")
SHA256 = "40bf2d5bb3447a79ee3c6e72c6e412c1c1a7ffdcaff25ca01ed903cc0fb0155c"
RIDGE_WEIGHT = {"blended": 0.5, "learned": 1.0, "handcrafted": 0.0}[MODE]


def load_model(path):
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ValueError(f"Cannot read {path}. Restore workshop/weights.json and clear CHESS_WEIGHTS.") from exc
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError(f"Checkpoint mismatch at {path}. Restore the original workshop/weights.json.")
    return json.loads(data)


MODEL = load_model(Path(os.getenv("CHESS_WEIGHTS") or Path(__file__).with_name("weights.json"))) if RIDGE_WEIGHT else None
PROFILE = dict(evaluation=MODE, ridge_weight=RIDGE_WEIGHT, model_sha256=SHA256 if MODEL else None)


def require_hybrid():
    if MODE != "blended" or MODEL is None:
        raise ValueError("Live play requires blended scoring. Clear CHESS_EVAL and restart.")


CENTERS = sum(chess.BB_SQUARES[s] for s in center)


def features(b):
    rows = []
    for c in chess.COLORS:
        own = b.occupied_co[c]
        material = mobility = control = shape = 0
        for s in chess.scan_forward(own):
            t = b.piece_type_at(s)
            material += (0, 1, 3, 3, 5, 9, 0)[t]
            mask = b.attacks_mask(s)
            control += (mask & CENTERS).bit_count()
            if t not in (1, 6):
                mobility += (mask & ~own).bit_count()
        king = b.king(c)
        ring = chess.BB_KING_ATTACKS[king]
        front = (ring & (own & b.pawns) & chess.BB_RANKS[(king//8 + (1 if c else -1)) % 8])
        safety = front.bit_count() - sum(b.is_attacked_by(not c, s) for s in chess.scan_forward(ring))
        pawns = [(s%8, s//8) for s in b.pieces(1,c)]
        enemy = [(s%8, s//8) for s in b.pieces(1,not c)]
        files = {x for x,y in pawns}
        shape = len(files) - len(pawns)
        for x,y in pawns:
            if not ({x-1,x+1} & files):
                shape -= 1
            elif any(abs(x-f)==1 and abs(y-r)<=1 for f,r in pawns):
                shape += .5
            # V2 uses signed mailbox distance, including some adjacent same-rank pawns.
            if not any(abs(x-f)<=1 and ((10*(r-y)+f-x)*(1 if c else -1)>0) for f,r in enemy):
                shape += 2
        rows.append((material,mobility,control,safety,shape))
    return tuple(a-b for a,b in zip(*rows))


def ridge(x, model):
    total = model["intercept"]
    for value,mean,scale,w in zip(x,model["means"],model["scales"],model["weights"],strict=True):
        total += w*(value-mean)/scale
    return 100 * total * model["calibration"]


def breakdown(b, strategy, cap=60):
    x = features(b)
    hand = sum(a*w for a,w in zip(x,(100,3,6,25,6)))
    ml = ridge(x, MODEL) if MODEL else None
    base = hand if ml is None else (1-RIDGE_WEIGHT)*hand + RIDGE_WEIGHT*ml
    raw = strategy.position_bonus(b)
    if type(raw) not in (int, float) or (type(raw) is float and not math.isfinite(raw)):
        raise ValueError("position_bonus must return a finite numeric score")
    bonus = round(max(-cap, min(cap, raw)))
    return dict(features=x, hand_cp=hand, ridge_cp=ml, base_cp=round(base),
                raw_bonus=raw, bonus_cp=bonus, white_cp=round(base)+bonus)


