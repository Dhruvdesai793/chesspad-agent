import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import chess
from . import arena, starter
from .engine import decide, played
from .eval import breakdown

F=json.loads((Path(__file__).resolve().parents[1]/"positions.json").read_text())


def custom(**kwargs):
    return SimpleNamespace(**{**vars(starter),**kwargs})


def choose(fen, s=starter, **kwargs):
    return decide({"fen":fen,"depth":2,"ms":15000,**kwargs},s)


class Workshop(unittest.TestCase):
    def test_weights_change_the_choice(self):
        base = choose(F["start"])
        dev = choose(F["start"], custom(WEIGHTS=dict(tactics=1,safety=2,development=5)))
        self.assertEqual((base["move"],dev["move"]),("b1c3","e2e4"))
        self.assertEqual(dev["adviser_cp"],30)
        self.assertEqual(dev["score"],dev["search_cp"]+30)
        self.assertEqual(dev["scores"]["e2e4"]-base["scores"]["e2e4"],24)
        self.assertTrue(dev["prediction_active"])

    def test_vote_cap_sign_and_terminal(self):
        for fen in [F["start"], F["positional"]]:
            neutral=choose(fen,depth=1,s=custom(WEIGHTS=dict(tactics=0,safety=0,development=0)))
            for sign in [-1,1]:
                s=custom(tactics=lambda b,m:sign*10000)
                r=choose(fen,s,depth=1)
                self.assertEqual(r["adviser_cp"],sign*40)
                self.assertEqual(r["score"],neutral["score"]+sign*40)
                self.assertEqual(r["search_cp"],neutral["score"])
        r=choose(F["tactical"],custom(tactics=lambda b,m:10000))
        self.assertEqual((r["score"], r["adviser_cp"],r["scores"]["f7e6"]),(99999,0,0))
        z=choose(F["endgame"],custom(WEIGHTS=dict(tactics=0,safety=0,development=0)))
        self.assertTrue(z["endgame_active"])
        self.assertTrue(all(a["adviser_cp"]==0 for a in z["advisers"].values()))

    def test_scoring_guards(self):
        for bad in [True,float("nan"),float("inf"),"30",None]:
            with self.assertRaisesRegex(ValueError,"finite"):
                choose(F["start"],custom(tactics=lambda b,m:bad))
        for name in ("PREDICT","ENDGAME"):
            with self.assertRaisesRegex(ValueError,"prebuilt"):
                arena.play("mock","dummy",custom(**{name:False}),request=lambda *args:self.fail("joined"))

    def test_hybrid(self):
        from . import eval as ev
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"weights.json"
            with self.assertRaises(ValueError):
                ev.load_model(path)
            path.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                ev.load_model(path)
        with patch.object(ev, "MODE", "handcrafted"):
            with self.assertRaisesRegex(ValueError, "blended"):
                arena.play("mock", "dummy", starter, request=lambda *a: self.fail("joined"))
        ev.require_hybrid()
        turn = dict(fen=chess.STARTING_FEN, depth=1, ms=5000)
        with patch.object(ev, "ridge", wraps=ev.ridge) as model:
            result = decide(turn, starter)
        self.assertEqual(result["ridge_evals"], 20)
        self.assertEqual(result["ridge_evals"], model.call_count)
        leaf = result["leaf"]
        self.assertNotEqual(leaf["hand_cp"], leaf["ridge_cp"])
        self.assertEqual(leaf["base_cp"], round((leaf["hand_cp"]+leaf["ridge_cp"])/2))
        self.assertEqual(result["score"], leaf["base_cp"]+leaf["bonus_cp"]+result["adviser_cp"])
        with patch.object(ev, "ridge", return_value=0):
            self.assertNotEqual(result["scores"], decide(turn, starter)["scores"])
        self.assertEqual(decide(dict(turn, ms=0), starter)["ridge_evals"], 0)

    def test_examples(self):
        for name,fen in F.items():
            b=chess.Board(fen)
            r=choose(fen)
            self.assertTrue(b.is_valid() and not r["timeout"])
            self.assertEqual(r["endgame_active"],name in ("endgame","forced","defensive"))
            for u in r["line"]:
                b.push_uci(u)

    def test_mate_both_colors_and_cap(self):
        for b in (chess.Board(F["tactical"]),chess.Board(F["tactical"]).mirror()):
            for n in (999999,-999999):
                s=custom(position_bonus=lambda b:n)
                self.assertEqual(abs(breakdown(b,s)["bonus_cp"]),60)
                r=choose(b.fen(),s)
                self.assertEqual(r["score"],99999)
                self.assertIsNone(r["leaf"])
                x=b.copy()
                x.push_uci(r["move"])
                self.assertTrue(x.is_checkmate())

    def test_only_and_unique_defense(self):
        self.assertEqual(choose(F["forced"])["move"],"h8g8")
        r=choose(F["defensive"])
        self.assertEqual(r["move"],"h7h6")
        self.assertEqual(r["scores"]["h8g8"],-99998)

    def test_stalemate_and_draw(self):
        b=chess.Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
        self.assertTrue(b.is_stalemate())
        with self.assertRaises(ValueError):
            choose(b.fen())
        self.assertEqual(choose(F["tactical"])["scores"]["f7e6"],0)

    def test_special_moves(self):
        for fen,u in [("7k/P7/8/8/8/8/8/7K w - - 0 1","a7a8q"),
                      ("7k/8/8/3pP3/8/8/8/7K w - d6 0 2","e5d6"),
                      ("4k3/8/8/8/8/8/8/4K2R w K - 0 1","e1g1")]:
            self.assertIn(u,choose(fen,depth=1)["scores"])

    def test_invalid(self):
        for kw in (dict(legal_moves_uci=["a1a8"]),dict(turn="black"),dict(ms=-1)):
            with self.assertRaises(ValueError):
                choose(F["start"],**kw)
        with self.assertRaises(ValueError):
            choose(F["start"],custom(WEIGHTS={"bad":4}))

    def test_deadline_and_restore(self):
        r=choose(F["start"],ms=0)
        self.assertTrue(r["fallback"] and r["timeout"])
        self.assertEqual(r["move"],"a2a3")
        b=chess.Board()
        with self.assertRaises(RuntimeError):
            with played(b,chess.Move.from_uci("e2e4")):
                raise RuntimeError
        self.assertEqual(b,chess.Board())
        for n in (3,4,5,6,12,60):
            with patch("workshop.engine.perf_counter",side_effect=[0]*n+[100]*10):
                self.assertTrue(choose(F["endgame"])["timeout"])

    def test_last_complete_iteration(self):
        from . import engine
        b=chess.Board(F["start"])
        first=choose(b.fen(),depth=1)
        calls=0
        def timed_eval(board,s):
            nonlocal calls
            calls+=1
            if calls>20:
                raise engine.Deadline
            return breakdown(board,s)
        with patch("workshop.engine.breakdown",side_effect=timed_eval):
            r=choose(b.fen())
        self.assertTrue(r["timeout"] and not r["fallback"])
        self.assertEqual((r["depth"],r["move"]),(1,first["move"]))

    def test_black_sign_and_mover(self):
        seen=[]
        def safety(b,m,c):
            self.assertNotEqual(b.turn,c)
            self.assertEqual(b.color_at(m.to_square),c)
            seen.append(c)
            return 0
        r=choose(F["positional"],custom(safety=safety))
        self.assertEqual(set(seen),{False})
        self.assertEqual(r["score"],-r["leaf"]["white_cp"]+r["adviser_cp"])

    def test_tiebreak_stale_and_team(self):
        def state(mid,side):
            b=chess.Board(F["forced"])
            return dict(match_id=mid,status="active",white={"team_id":"X" if side=="white" else "Y"},
                        black={"team_id":"Y" if side=="white" else "X"},turn="black",ply=1,
                        clock={"untimed":False,"black_ms":50},fen=b.fen(),legal_moves_uci=["h8g8"])
        root=dict(state("m","white"),tiebreak_match_id="t")
        child=dict(state("t","black"),parent_match_id="m")
        calls=[]
        def api(path,body=None,token=None):
            calls.append(path)
            if path=="/teams/verify": return {"team_id":"X"}
            if path=="/matches/m": return root
            if path.endswith("/join"): return dict(match=root,side="white",player_token="dummy")
            if path=="/matches/t": return child
            self.assertEqual((path,body,token),("/matches/t/moves",dict(move="h8g8",expected_ply=1),"dummy"))
            if calls.count(path)==1:
                raise HTTPError(path,409,"stale",{},None)
            root.update(status="completed", result="1-0", winner="white")
            return dict(child,status="completed",result="0-1",winner="black")
        logs = []
        result = arena.play("m", "dummy", starter, request=api,
                            log=lambda r, context: logs.append(context), expected_team="X",
                            agent_sha256="a" * 64)
        self.assertEqual(calls[-4:-1],["/matches/t/moves","/matches/t","/matches/t/moves"])
        self.assertEqual((result["match_id"], result["winner"]), ("m", "white"))
        self.assertEqual(logs, [dict(root_match_id="m", match_id="t", team_id="X",
                                    side="black", ply=1, agent_sha256="a" * 64)])

    def test_exact_team_before_join(self):
        calls = []
        def request(path, *args):
            calls.append(path)
            return {"team_id": "alpha-beta"}
        with self.assertRaisesRegex(ValueError, "another team"):
            arena.play("m", "dummy", starter, request=request, expected_team="alpha")
        self.assertEqual(calls, ["/teams/verify"])

    def test_restart_completed_parent(self):
        root = dict(match_id="m", status="completed", result="1-0", winner="white",
                    white={"team_id": "A"}, black={"team_id": "B"})
        calls = []
        def request(path, *args):
            calls.append(path)
            return {"team_id": "A"} if path == "/teams/verify" else root
        self.assertEqual(arena.play("m", "dummy", starter, request=request,
                                    expected_team="A"), root)
        self.assertEqual(calls, ["/teams/verify", "/matches/m"])

    def test_approval_hash_checked_before_strategy_exec(self):
        import hashlib
        from tempfile import TemporaryDirectory
        from . import __main__ as cli
        with TemporaryDirectory() as tmp, patch.object(cli, "ROOT", Path(tmp)):
            source = b"raise RuntimeError('must not run')\n"
            path = Path(tmp) / "my_agent.py"
            path.write_bytes(source)
            with self.assertRaisesRegex(SystemExit, "hash mismatch"):
                cli.load_agent("0" * 64)
            path.write_bytes(b"VALUE = 7\n")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            agent, actual = cli.load_agent(digest.upper())
            self.assertEqual((agent.VALUE, actual), (7, digest))
            path.write_bytes(b"VALUE = 8\n")
            with self.assertRaisesRegex(SystemExit, "hash mismatch"):
                cli.load_agent(digest)

    def test_validated_strategy_covers_later_positions(self):
        from .__main__ import validate_agent
        strategy = custom(position_bonus=lambda b: 0 if b.fullmove_number <= 1 else float("nan"))
        with self.assertRaisesRegex(ValueError, "position_bonus.*finite"):
            validate_agent(strategy)
        for bad in (True, None, "3", float("inf"), float("nan")):
            with self.assertRaisesRegex(ValueError, "position_bonus.*finite"):
                breakdown(chess.Board(), custom(position_bonus=lambda b: bad))

    def test_trace_records_identity(self):
        from tempfile import TemporaryDirectory
        r = choose(F["start"], depth=1)
        context = dict(root_match_id="main", match_id="blitz", team_id="A", side="black",
                       ply=4, agent_sha256="b" * 64)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "moves.jsonl"
            arena.trace(r, context, path)
            record = json.loads(path.read_text())
        self.assertEqual({k: record[k] for k in context}, context)
        self.assertEqual(record["model_sha256"], r["model_sha256"])

    def test_participant_cli_has_no_passcode_or_local_server(self):
        import contextlib
        import io
        import sys
        from unittest.mock import patch
        from .__main__ import main
        output = io.StringIO()
        with patch.object(sys, 'argv', ['workshop', '--help']), contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as exit_status:
                main()
        self.assertEqual(exit_status.exception.code, 0)
        self.assertNotIn('--passcode', output.getvalue())
        self.assertNotIn('serve', output.getvalue())
        self.assertNotIn('--port', output.getvalue())
