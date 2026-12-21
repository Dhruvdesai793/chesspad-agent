"""Outbound ChessPad player. No registration or admin actions."""
import json
import re
import time
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from .engine import decide
from .eval import PROFILE, require_hybrid

BASE = "https://chesspad.onrender.com"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def api(path, body=None, token=None):
    headers = {"Content-Type":"application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request(BASE+"/api"+path, json.dumps(body).encode() if body else None, headers)
    with build_opener(NoRedirect).open(req, timeout=12) as response:
        return json.load(response)


def path(mid):
    if not re.fullmatch("[A-Za-z0-9_-]{1,96}", mid):
        raise ValueError("Expected a match ID")
    return "/matches/"+mid


def trace(r, context, file="moves.jsonl"):
    record = {k:r[k] for k in ("move","depth","score","elapsed_ms","timeout","fallback","line",
                              "evaluation","ridge_weight","model_sha256","ridge_evals",
                              "search_cp","adviser_cp","prediction_active","endgame_active")}
    if r["leaf"] is not None:
        record["leaf"] = {k:r["leaf"][k] for k in ("hand_cp","ridge_cp","base_cp","bonus_cp","white_cp")}
    record.update(context)
    print(json.dumps(record), flush=True)
    with open(file, "a", encoding="utf8") as f:
        print(json.dumps(record), file=f)


def final_result(state):
    winner = state.get("winner")
    winner_team = state.get(winner, {}).get("team_id") if winner in ("white", "black") else None
    print("Official result", state["match_id"], state["result"], state.get("termination"),
          "winning team", winner_team, flush=True)
    return state


def play(mid, secret, strategy, request=api, log=trace,
         expected_team=None, agent_sha256=None):
    require_hybrid()
    if strategy.PREDICT is not True or strategy.ENDGAME is not True:
        raise ValueError("Keep the prebuilt prediction and endgame advisers enabled.")
    print("Lichess Ridge V2", json.dumps(PROFILE), flush=True)
    root = path(mid)
    team = request("/teams/verify", {"team_key":secret})["team_id"]
    if expected_team is not None and team != expected_team:
        raise ValueError("This key belongs to another team. No match joined.")
    state = request(root)
    seats = [s for s in ("white","black") if state[s]["team_id"] == team]
    if not team or len(seats)!=1:
        raise ValueError("Team must have exactly one assigned seat")
    join = {"team_key":secret, "side":seats[0]}
    if state["status"] in ("completed", "aborted"):
        return final_result(state)
    data = request(root+"/join", join)
    token, side, state = data["player_token"], data["side"], data["match"]
    if not token or side not in ("white","black") or side!=seats[0]:
        raise ValueError("Seat mismatch")
    current = root
    failures = 0
    while True:
        try:
            if state is None:
                state = request(current)
            if path(state["match_id"]) != current:
                raise ValueError("Wrong match")
            if state["status"] in ("completed","aborted"):
                if current != root:
                    parent = request(root)
                    if parent["status"] == "active" and parent.get("tiebreak_match_id"):
                        if path(parent["tiebreak_match_id"]) != current:
                            state, current = parent, root
                            continue
                        # The parent is authoritative. Poll again if resolution is still pending.
                        time.sleep(.15)
                        continue
                    return final_result(parent)
                return final_result(state)
            if state.get("tiebreak_match_id"):
                child = path(state["tiebreak_match_id"])
                nxt = request(child)
                if path(nxt["parent_match_id"]) != root:
                    raise ValueError("Unexpected tiebreak")
                side, = [s for s in ("white","black") if nxt[s]["team_id"]==team]
                print("Tiebreak", child, side, flush=True)
                state, current = nxt, child
                continue
            if state[side]["team_id"] != team:
                raise ValueError("Assignment changed")
            ply = state["ply"]
            if state["status"] == "waiting":
                time.sleep(1)
                state = None
            elif state["status"] != "active":
                raise ValueError("Unknown status")
            elif state["turn"] != side:
                state = request(current+f"/wait?since_ply={ply}&timeout=4")
            else:
                clock = state["clock"]
                left = 300000 if clock["untimed"] else clock[side+"_ms"]
                turn = dict(fen=state["fen"], turn=side, legal_moves_uci=state["legal_moves_uci"],
                            ms=max(0,min(1200,left//40,left-350)))
                if state.get("moves") and len(state["moves"])==ply:
                    turn.update(start=state["start_fen"], history=[m["uci"] for m in state["moves"]])
                result = decide(turn, strategy)
                state = request(current+"/moves", {"move":result["move"],"expected_ply":ply}, token)
                log(result, dict(root_match_id=mid, match_id=current.rsplit("/", 1)[-1],
                                 team_id=team, side=side, ply=ply, agent_sha256=agent_sha256))
            failures = 0
        except (HTTPError, URLError, TimeoutError, ConnectionError) as e:
            if isinstance(e, HTTPError) and e.code not in (409,429,500,502,503,504):
                raise
            failures += 1
            if failures > 4:
                raise
            state = None
            time.sleep(.15 * 2**(failures-1))
