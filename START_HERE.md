# ChessPad | Start here

Your goal is to improve the supplied agent and play a knockout match. The starter already plays legal chess. You only need to edit **my_agent.py**.

## 1. Set up before the event

1. Install Python 3.13 with pip. Extract the entire ZIP to a writable folder. Keep the workshop folder beside my_agent.py.
2. On Windows, double-click **SETUP.bat**. It creates a local .venv, installs chess, checks the model, runs tests and compares your agent with the starter. Wait for **READY**. Setup never needs a team key.
3. Open this extracted folder in your editor or Codex. Read [RULES.md](RULES.md). Open PowerShell here and run the following line once in each new terminal.

~~~powershell
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python -m workshop doctor
~~~

Expect `blended` scoring, all six positions to report `OK`, positive `ridge_evals`, `ridge_weight 0.5` and `Ready`. Check that the strategy path points at your file. Doctor tests your saved callbacks at depths one and two, with a 1.2-second ceiling for depth one.

**Manual setup** if batch files are blocked. Run these PowerShell commands from the extracted folder. No script policy changes are needed.

~~~powershell
python -m venv .venv
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python -m pip install -r requirements.txt
python -m workshop doctor
python -m workshop test
python -m workshop compare start
~~~

On macOS or Linux use `python3 -m venv .venv`, then `source .venv/bin/activate` in each terminal and run the pip and workshop commands above. Internet is needed for the first install, team verification and live play. Local exercises work offline after setup.

## 2. Try your first edit

Follow [CUSTOMIZATION.md](CUSTOMIZATION.md). Start by changing only development from 1 to 5. Run `python -m workshop compare start` to see the move change at depth two. Leave prediction and endgame enabled. Save my_agent.py, then run these commands. Your first comparison should match the starter until you change something.

~~~powershell
python -m workshop compare positional
python -m workshop duel start --plies 12
python -m workshop test
python -m workshop doctor
~~~

The short duel plays both colors for up to 12 half-moves each. Two unfinished games are normal. Tests check the runtime. Doctor checks your edited strategy on all six example positions. Use compare and duel to exercise your edits. Submit **only my_agent.py** to the organizer and demonstrate one substantive strategy change with a before/after comparison. The organizer will give you the approved SHA-256 fingerprint of your submitted file. Keep that exact file unchanged after approval. Run `python -m workshop fingerprint` to check the fingerprint at any time.

## 3. Verify your team before the draw

Use a private terminal. Replace TEAM_ID with your public team ID. You can omit `--team TEAM_ID` to display the team linked to your key.

~~~powershell
python -m workshop verify --team TEAM_ID
~~~

Paste your team's current key at the hidden prompt and press Enter once. Nothing appears as you type. Check the printed team ID. Verification does not join a match.

- **401** means the service rejected the key. Use the private team key provided by the organizer, without quotes. The admin password, match ID and team name cannot authenticate your team. Ask the organizer for a replacement if the key is lost or was regenerated.
- **Wrong team** means the public ID does not match the team identified by the server. Stop and check with the organizer.
- **429** means the service is limiting repeated attempts. Stop retrying and ask the organizer when to try again.
- Never share the key in code, screenshots, chats or command arguments.

## 4. Play when the organizer gives the signal

Replace all three placeholders with the values supplied by the organizer. The approved hash is a 64-character hexadecimal fingerprint, separate from your private team key. Start one client per team and enter your key privately again.

~~~powershell
python -m workshop play MATCH_ID --team TEAM_ID --approved-sha256 APPROVED_HASH
~~~

Keep the terminal open and the laptop awake. The client follows linked tiebreaks. After a disconnection check the board with the organizer before restarting with the same parent ID. Use the new ID for the next round, with the same approved hash. For a drawn main game, the server first uses capture points. Equal points trigger linked 1+0 blitz tiebreaks. Repeated blitz draws cause another tiebreak with swapped colors. The terminal reports the official parent match result and winning team.

**Stuck?** If Python is missing, install Python 3.13 and reopen the terminal. If chess is missing, repeat the Path line or rerun setup. If installation fails, check Wi-Fi and show only the non-secret error to a volunteer. See [README.md](README.md) for recovery and scoring details.
