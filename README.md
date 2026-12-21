# ChessPad participant kit

**[Start here](START_HERE.md)** for setup, team verification and knockout play. Windows users can double-click SETUP.bat after extracting the entire ZIP. Use Python 3.13.7 and chess 1.11.2 for the tested configuration.

Read [competition rules](RULES.md) and [customization examples](CUSTOMIZATION.md). Only **my_agent.py** is editable. Open this folder in Codex so it can read [AGENTS.md](AGENTS.md).

Run commands from the extracted folder. In each new PowerShell terminal after setup, run the first line to select your local Python. The remaining commands are also the manual alternative to preflight.ps1 if scripts are blocked.

~~~powershell
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python -m workshop doctor
python -m workshop test
python -m workshop compare start
~~~

## Lab without an assistant

| Minutes | Your task |
|---|---|
| 0–5 | Run doctor and inspect. Sketch the two best opening lines. Which color is the score for? |
| 5–10 | Read the three rules. Predict which moves gain priority when you increase development. Try it, then compare at depth two. |
| 10–19 | Edit position_bonus. Count a feature for each color and subtract Black from White. Try discouraging loose knights and bishops. Use a small penalty and explain one exception. |
| 19–24 | Compare start, positional and defensive. Check tactical too. Record a line, bonus and move before and after. A change in score can leave the move unchanged. |
| 24–30 | Run a reversed-color duel, test, and doctor. Leave both switches True. Submit only my_agent.py using your organizer's channel. Demonstrate one original strategy change and a before/after comparison. |

Use `python -m workshop inspect defensive` or replace defensive with
start, positional, tactical, forced or endgame. The exact FENs are in positions.json.
A quoted legal FEN also works. Try `--depth 1` for speed.
Compare uses two fresh searches, UCI alphabetical ties and a 30-second ceiling per search.
A timeout stops comparison. Inspect prints only completed root scores and flags discarded work.
Run `python -m workshop duel start --plies 12` for a quick check. Duel defaults to depth 1 with up to 1000 ms per move. For deeper practice add `--depth 2 --ms 2000`. Live search keeps its separate 1200 ms cap and depth ceiling of 5.
Duel saves both games in a timestamped PGN and reports team results.
Games still in progress at the ply limit count as unfinished. Use `--plies 300` for longer practice.

## Read a turn

1. The three student rules return priority points. tactics sees the board before moving.
   safety and development see the position after the move, when board.turn is already the opponent.
   Weights are integers 0–5. Higher priority visits a move earlier.
   The same three votes also affect the final choice. Multiply each callback by its weight,
   sum, divide by two, round to the nearest centipawn (ties to even) and clip to ±40.
   The engine adds this once to the searched move score, from the mover's perspective.
   Compare prints search_cp + adviser_cp = score. A terminal line keeps its exact score.
   A fallback gets no adjustment. Prediction and endgame are prebuilt and add no points to this vote.
2. In full mode prediction orders a legal reply by captured or promoted value with a UCI tie-break.
   It cannot see every threat. The observed reply is the next move on the searched line and can differ.
   Endgame priority favors a central king or pawn advance only with no queens and at most ten pieces.
   None means inactive or no reply. Use --three for teaching. Both switches must be on for competition.
3. workshop/eval.py adds position_bonus at nonterminal leaves, clipped to ±60 centipawns.
   A pawn is 100. White benefits from positive values. The five inputs are material, mobility,
   center attacks, king safety and pawn structure. The handcrafted coefficients are 100, 3, 6, 25 and 6.
   workshop/engine.py converts once to the player to move. Negamax reverses the sign each ply.
   Root score favors the original mover. Leaf and after-move detail favor White.
   The immediate snapshot is for explanation only. A leaf may follow several captures or check evasions.
   Mate scores near 100000 and automatic draws at zero bypass the bonus.
4. captures returns legal captures. center holds d4, e4, d5, e5. developed counts surviving
   bishops and knights off the back rank. threatened uses geometric attacks, including pinned pieces.
   It ignores recapture sequences. A defender alone does not make a sacrifice sound.
   Keep functions quick, deterministic and free of board mutations, files and network calls.

## Play an assigned knockout match

Follow [Start here](START_HERE.md) for the private team-key prompt, 401 recovery and match commands. Use only the organizer-assigned team key for live play. Use compare and duel for offline practice. Verify before the draw. Use the organizer's match ID, team ID and approved SHA-256 after approval. The client checks the exact verified team ID and the approved fingerprint before joining. The organizer independently verifies the approved file and official client at check-in. Live play requires internet access. Only project the public [spectator page](https://ieee-computer-nirma.github.io/chesspad/).

## Live hybrid scoring

Both agents load workshop/weights.json locally. The supplied Ridge V2 checkpoint identifies
September 2025 Lichess standard games as its source. No download or training is needed.
At each new static evaluation the five inputs are standardized with saved means and scales,
scored by Ridge and calibrated to centipawns. Search uses the following White-relative score at a nonterminal leaf.

    round(0.5 * hand_cp + 0.5 * ridge_cp) + bonus_cp

Edit my_agent.py to change the advisers and the bonus (limited to ±60 cp). Keep weights.json unchanged.
Run `python -m workshop doctor` and look for blended, ridge_weight 0.5 and positive ridge_evals.
Live play rejects single-evaluator modes and checks the checkpoint SHA-256 at startup. Doctor validates the edited callbacks on all six positions at depths one and two.
Clear old settings with `Remove-Item Env:CHESS_EVAL, Env:CHESS_WEIGHTS -ErrorAction SilentlyContinue`.
Restore the original file from the ZIP if verification fails.

After ChessPad accepts a move, the terminal and moves.jsonl show the parent match ID, current match ID, team ID, side, ply, approved agent SHA-256, model hash and ridge_evals.
This counts actual Ridge calls through the last completed search depth, excluding cache hits and
discarded deeper work. A timeout can still leave a complete result. A depth-zero fallback has zero
credited evaluations. Terminal positions use chess rules directly. When available, leaf shows the
chosen line's White-relative score components. Only the move and expected ply go to the moves endpoint.

## Recovery

- A missing chess module means the terminal needs the Path line and `python -m pip install -r requirements.txt` (or rerun SETUP.bat).
- If compare matches the starter, check the saved file path in doctor and the leaf bonus.
- If a credential fails, confirm the ID, assigned seat and current team key. Stop duplicate clients.
  On disconnection restart with the same parent match ID. Never paste keys into error reports.
- `python -m workshop reset` backs up my_agent.py to a timestamped .bak file beside it and restores
  the starter. It leaves PGNs and moves.jsonl alone. Backups may contain your work.
- The external chess package is GPL-3.0-or-later and installed separately. The supplied Ridge V2 weights are bundled. The training dataset is external.

## License

The DSC participant scaffold is available under the [MIT License](LICENSE). Teams entering the ChessPad competition must follow the [competition rules](RULES.md).
