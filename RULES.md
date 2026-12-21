# ChessPad knockout rules

## Before the draw

- Edit and submit **only my_agent.py**. Keep the supplied function signatures. Small pure helpers and constants inside that file are allowed.
- Use Python built-ins, the supplied chess board API and workshop.helpers. You may use coding assistance to develop your strategy before submission. Open this folder as the workspace so Codex sees [AGENTS.md](AGENTS.md).
- Set tactics, safety and development weights to integers from 0 to 5. Keep PREDICT and ENDGAME set to True. Return finite numbers from your scoring functions. Your three weighted advisers affect search order and contribute up to ±40 centipawns once per candidate. The separate position_bonus is clipped to ±60 centipawns at each evaluated position. Prediction and endgame are prebuilt.
- Use deterministic calculations from the supplied board, move and mover. Leave the board unchanged. Keep callbacks fast and independent of previous turns.

## Fair play during practice and competition

- No Stockfish or other chess engines, opening books, tablebases, extra models, precomputed moves or outside move recommendations. This includes advice from people, chatbots and websites.
- No direct API calls, network access, scraping, browser automation or manual move submission. Use the unmodified official client for verification and live play.
- No files, environment variables, secrets, subprocesses, extra packages, dynamic loading, background tasks or persistent state in strategy code.
- Leave the workshop runtime, evaluator, model weights, configuration, dependencies, tests, competition instructions, time limits and search untouched. Do not inject code, replace move selection or build a separate search.
- Respect other teams' files and seats. Do not copy the organizer agent or interfere with matches.

## Submission and knockout rounds

1. Run doctor, compare, duel and test. Submit my_agent.py through the organizer's channel before the deadline. Demonstrate a substantive strategy change (heuristic or evaluation improvement) and explain one before/after comparison, including the effect on both colors where relevant. A starter-only or cosmetic submission is not sufficient.
2. Organizers review the source, the demonstrated strategy change and its comparison results. If they request a correction, submit the corrected file before approval. Ask the organizer before changing an approved file.
3. After approval, use exactly the locked file in every round. The organizer records and supplies its SHA-256 fingerprint. Even a formatting change alters the file hash. The official client checks the supplied fingerprint before loading the strategy. The organizer also independently checks the file and supplied runtime at check-in.
4. Verify your assigned team privately. Run one official client for your seat. Keep your key off projectors and out of messages. Allow the agent to play autonomously.
5. Wait for the official parent-match result, including any linked tiebreak. Winners use the new match ID supplied for the next round. Report connection problems immediately.

## How the knockout is decided

- A decisive main game follows the server's chess result (including checkmate, resignation or time loss where applicable).
- A drawn main game goes to the team with the higher total capture points, using pawn = 1, knight/bishop = 3, rook = 5, queen = 9. En passant counts as a pawn capture.
- If capture points are equal, ChessPad starts a linked one-minute blitz game with no increment. The first decisive blitz result determines the parent-match winner. Another drawn blitz triggers a new blitz with the colors reversed. The client follows these automatically.
- Refer to the official parent-match result for advancement. A raw chess draw in local duel practice does not simulate the tournament's capture-point rule.

See [START_HERE.md](START_HERE.md) for commands and [CUSTOMIZATION.md](CUSTOMIZATION.md) for examples.
