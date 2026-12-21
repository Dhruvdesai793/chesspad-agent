import argparse
import getpass
import hashlib
import types
import re
from urllib.error import HTTPError, URLError
import json
from pathlib import Path
import shutil
import statistics
import time
import unittest
import chess
import chess.pgn
from . import starter, arena
from .engine import decide
from .eval import MODE, breakdown

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = json.loads((ROOT/"positions.json").read_text())


def inspect(turn, strategy):
    r = decide(turn,strategy)
    print("Legal candidates and ordering advisers", "prediction",r["prediction_active"],
          "endgame",r["endgame_active"])
    for m in chess.Board(turn["fen"]).legal_moves:
        print(m, r["advisers"].get(m.uci(),"not visited"))
    print("Mover score = search_cp + adviser_cp (up to 40 either way). Leaf details favor White.")
    for row in r["top"]:
        print(row)
    print("Observed reply",r["line"][1] if len(r["line"])>1 else "unavailable")
    print({k:r[k] for k in ("move","depth","search_cp","adviser_cp","score","elapsed_ms","timeout","fallback")})
    if r["timeout"]:
        print("Incomplete iteration discarded")


def duel(args, strategy):
    latencies = []
    counts = dict(wins=0, draws=0, losses=0, unfinished=0, timeouts=0, fallbacks=0, illegal=0)
    out = Path("duel-"+str(time.time_ns())+".pgn")
    for team in chess.COLORS:
        b = chess.Board(args.fen)
        game = chess.pgn.Game()
        game.setup(b)
        game.headers.update(White="Team" if team else "Starter",Black="Starter" if team else "Team")
        node = game
        for ply in range(args.plies):
            if b.is_game_over():
                break
            result = decide(dict(fen=b.fen(),ms=args.ms,depth=args.depth,full=not args.three,
                                 start=args.fen,history=[m.uci() for m in b.move_stack]),
                            strategy if team==b.turn else starter)
            latencies.append(result["elapsed_ms"])
            counts["timeouts"] += result["timeout"]
            counts["fallbacks"] += result["fallback"]
            m = chess.Move.from_uci(result["move"])
            if m not in b.legal_moves:
                counts["illegal"] += 1
                break
            b.push(m)
            node = node.add_variation(m)
        outcome = b.outcome()
        counts["unfinished" if not outcome else "draws" if outcome.winner is None else
               "wins" if outcome.winner==team else "losses"] += 1
        game.headers["Result"] = b.result()
        with out.open("a",encoding="utf8") as f:
            print(game,file=f,end="\n\n")
    print(out,counts,"mean ms",round(statistics.mean(latencies or [0]),2))


def load_agent(approved_sha256=None):
    path = ROOT / "my_agent.py"
    source = path.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    if approved_sha256 is not None and digest != approved_sha256.lower():
        raise SystemExit("Agent hash mismatch. Restore the exact approved my_agent.py and ask the organizer if needed.")
    agent = types.ModuleType("my_agent")
    agent.__file__ = str(path)
    exec(compile(source, str(path), "exec"), agent.__dict__)
    return agent, digest


def validate_agent(strategy):
    if MODE != "blended" or strategy.PREDICT is not True or strategy.ENDGAME is not True:
        raise ValueError("Competition requires blended scoring and both switches set to True.")
    opening = None
    for name, fen in EXAMPLES.items():
        legal = {m.uci() for m in chess.Board(fen).legal_moves}
        for depth, ms in ((1, 1200), (2, 30000)):
            try:
                result = decide(dict(fen=fen, depth=depth, ms=ms), strategy)
            except (ValueError, TypeError, ArithmeticError, AttributeError, RuntimeError) as exc:
                raise ValueError(f"{name}, depth {depth}: {exc}") from exc
            if result["timeout"] or not result["depth"]:
                raise ValueError(f"{name}: incomplete search at depth {depth}. Simplify your callbacks.")
            if result["move"] not in legal:
                raise ValueError(f"{name}: illegal move")
            if name == "start" and depth == 1:
                opening = result
        print(name, "OK", result["move"], "depth", result["depth"])
    return opening


def connect(args, strategy, agent_sha256=None):
    """Check credentials without logging them. Verify never joins a seat."""
    secret = getpass.getpass("Team key: ").strip()
    if not secret:
        raise SystemExit("Nothing entered. Paste the key at the hidden prompt and press Enter.")
    if not re.fullmatch(r"cp_[A-Za-z0-9_]+_(?:[a-f0-9]{6}|[a-f0-9]{32})", secret):
        raise SystemExit("Check the paste. Expected a ChessPad team key starting with cp_. Copy only the key, without quotes.")
    try:
        if args.command == "verify":
            team = arena.api("/teams/verify", {"team_key": secret})["team_id"]
            if args.team and team != args.team:
                raise SystemExit("This key belongs to another team.")
            print("Verified", team, "- no match joined.")
            return
        arena.play(args.position, secret, strategy, expected_team=args.team,
                   agent_sha256=agent_sha256)
    except HTTPError as exc:
        if exc.code == 401 and exc.url.endswith("/teams/verify"):
            raise SystemExit("ChessPad rejected this team key (401). No match joined. "
                             "Check the current key supplied by the organizer. If lost, ask the admin "
                             "to regenerate only that team's key.") from None
        raise SystemExit(f"ChessPad returned HTTP {exc.code} during {exc.url.rsplit('/',1)[-1]}. "
                         "Check the seat and match status before retrying.") from None
    except (TimeoutError, ConnectionError, URLError):
        raise SystemExit("ChessPad connection failed. Check the live board before retrying.") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command",choices="doctor inspect compare duel verify play test reset fingerprint".split())
    p.add_argument("--team", help="Expected public team ID for verify or play")
    p.add_argument("--approved-sha256", help="Organizer-approved my_agent.py SHA-256 for competition play")
    p.add_argument("position",nargs="?",default="start")
    p.add_argument("--three",action="store_true")
    p.add_argument("--ms",type=int)
    p.add_argument("--depth",type=int,help="Offline depth (duel defaults to 1, other commands to 2)")
    p.add_argument("--plies",type=int,default=80)
    args = p.parse_args()
    cmd = args.command
    if args.depth is None:
        args.depth = 1 if cmd == "duel" else 2
    if cmd=="reset":
        target = ROOT/"my_agent.py"
        if target.is_symlink():
            p.error("Refusing a linked agent")
        if target.exists():
            backup = target.with_suffix(f".{time.time_ns()}.bak")
            target.rename(backup)
            print("Backup",backup)
        shutil.copyfile(ROOT/"workshop/starter.py",target)
        return
    if cmd=="verify":
        return connect(args, None)
    if cmd == "fingerprint":
        print(hashlib.sha256((ROOT / "my_agent.py").read_bytes()).hexdigest())
        return
    if cmd=="test":
        suite = unittest.defaultTestLoader.loadTestsFromName("workshop.tests")
        raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
    if cmd == "play":
        if not args.team or not args.approved_sha256 or not re.fullmatch(r"[a-fA-F0-9]{64}", args.approved_sha256):
            p.error("Competition play requires --team TEAM_ID and --approved-sha256 APPROVED_HASH")
    my_agent, agent_sha256 = load_agent(args.approved_sha256 if cmd == "play" else None)
    if cmd=="doctor":
        print("chess",chess.__version__,"evaluation",MODE,"strategy",my_agent.__file__)
        print("agent_sha256", agent_sha256)
        try:
            r = validate_agent(my_agent)
        except (ValueError, TypeError, ArithmeticError, AttributeError, RuntimeError) as exc:
            raise SystemExit(f"Strategy validation failed: {exc}") from None
        print("ridge_evals",r["ridge_evals"],"ridge_weight",r["ridge_weight"],"model_sha256",r["model_sha256"])
        if not r["ridge_evals"]:
            raise SystemExit("Model did not evaluate the opening")
        print("Ready",r["move"])
        return
    if cmd=="play":
        if args.position=="start" or args.three or MODE!="blended" or my_agent.PREDICT is not True or my_agent.ENDGAME is not True:
            p.error("Supply a match ID with full advisers and blended scoring (clear CHESS_EVAL)")
        connect(args,my_agent,agent_sha256)
        return
    args.fen = EXAMPLES.get(args.position,args.position)
    b=chess.Board(args.fen)
    if not b.is_valid():
        p.error("Invalid FEN")
    if cmd=="duel":
        if args.ms is None:
            args.ms=1000
        duel(args,my_agent)
        return
    print(b, "\n",b.fen(), MODE)
    turn=dict(fen=args.fen,depth=args.depth,full=not args.three,ms=30000 if args.ms is None else args.ms)
    if cmd=="inspect":
        inspect(turn,my_agent)
    else:
        for name,s in (("starter",starter),("edited",my_agent)):
            r=decide(turn,s)
            print(name,{k:r[k] for k in ("move","line","search_cp","adviser_cp","score","depth","leaf","timeout")})
            after=b.copy()
            after.push_uci(r["move"])
            if not after.is_game_over():
                print("After move only, White view",breakdown(after,s))
            if r["timeout"]:
                raise SystemExit("Incomplete comparison. Reduce depth.")


if __name__=="__main__":
    main()
