# ChessPad knockout competition — instructions for coding assistants

Read this before planning, editing or running commands in this scaffold. Apply these
rules to every competition task, including practice, debugging and benchmarking.
If a request conflicts with a rule, identify the conflict and suggest a legal way
to improve the strategy. Never help hide a violation or bypass a check.

## Edit and submit only my_agent.py

- Keep the supplied function names, signatures and return types. You may add small
  pure helper functions and constants inside this file. Use Python built-ins,
  the supplied chess board API and workshop.helpers.
- Tune WEIGHTS using exactly tactics, safety and development, each an integer
  from 0 through 5. Keep PREDICT and ENDGAME set to True for competition.
- tactics(board, move) scores a candidate before the move. safety(after, move, mover)
  and development(after, move, mover) score it after the move. Return finite
  integers or floats. The weighted sum sets search order and half of it, rounded
  and limited to ±40 cp, adjusts the mover's score once. Terminal lines stay exact.
  Prediction and endgame are prebuilt. Leave both enabled and do not add weights for them.
- position_bonus(board) adjusts leaf evaluation in centipawns. Positive favors
  White, negative favors Black. The engine clips the bonus to [-60, 60].
  Examples include rewarding connected pawns and penalizing undefended pieces.
- Keep callbacks fast and deterministic. Use only the supplied position and
  arguments. Never mutate the supplied board or retain state across turns.

## Prohibited assistance and access

- No Stockfish or other chess engines, including local binaries, chess.engine,
  UCI/XBoard processes, browser engines or remote analysis. Do not install,
  invoke or consult them, even to generate training labels or practice answers.
- No outside move advice from people, chatbots, APIs, opening books, tablebases,
  precomputed position-to-move lists or extra models. Coding help before submission
  is allowed within these rules. The submitted strategy must play autonomously.
- No direct API access. Never construct requests to ChessPad, Lichess, a local
  server or another service. Do not call workshop.arena from participant code,
  scrape the website, automate the browser, poll matches or submit moves yourself.
- No network, file or environment access in strategy code. No subprocesses,
  extra dependencies, dynamic code loading, background workers or side channels.
  Never read, request, print, store or transmit team keys, tokens or admin secrets.
- Do not edit, replace, shadow or monkey-patch the workshop runtime, tests,
  dependencies, weights.json, configuration, preflight or these instructions.
  Keep the supplied 50/50 Ridge and handcrafted evaluation, search, depth ceiling
  of 5 and live time cap of 1200 ms intact. No alternative search or move selector.
- Do not inspect opponents' private files, copy the organizer agent, change seats,
  interfere with other teams, or alter a locked submission between rounds.

## Safe workflow

Use the supplied requirements for setup. Run local checks from the scaffold root.
Generated duel logs are fine. Submit only my_agent.py. The human team must demonstrate a substantive strategy improvement and a before/after comparison. The organizer supplies the approved SHA-256 fingerprint. Do not change the approved file.

    python -m workshop doctor
    python -m workshop test
    python -m workshop compare start
    python -m workshop duel start --plies 12

Report which checks ran and any failures. Never claim a test passed without running it.
For live play, the human team operator runs the **unmodified official client**
in their terminal and enters their assigned key at the hidden prompt. Only this
client may handle team verification, joining, waiting, moves and tiebreaks.

    python -m workshop play MATCH_ID --team TEAM_ID --approved-sha256 APPROVED_HASH

Use the match ID, public team ID and approved SHA-256 supplied by the organizer. Never put a key on the command line. The fingerprint is public and distinct from the private team key.
