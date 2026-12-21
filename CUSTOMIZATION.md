# Make the starter play your way

Open **my_agent.py**. Keep an unchanged copy of the original ZIP for recovery. Run one experiment at a time.

~~~text
Board → legal moves → tactics, safety, development → search order
                                                        ↓
                                     search moves and replies
                                                        ↓
                    50% handcrafted + 50% Ridge → position_bonus
                                                        ↓
                                         add adviser vote once → move
~~~

## Experiment 1 · Change one weight and watch the opening

Run `python -m workshop inspect start --three`. Find a central pawn move such as e2e4. Then replace the existing WEIGHTS line and run the command again.

~~~python
WEIGHTS = dict(tactics=2, safety=2, development=5)
~~~

Run `python -m workshop compare start` at its default depth of two. With the original callbacks and bonus, the starter chooses **Nc3** and the edited agent chooses **e4**. Check the three numbers beside the chosen move.

- **search_cp** is the score after looking ahead, from the player's perspective.
- **adviser_cp** is half the sum of your three weighted opinions, rounded to the nearest integer and limited to ±40. The engine applies it once to each candidate. Mate and draw lines get zero adjustment.
- **score** is their sum. Higher wins. Other positions can keep the same best move.

For e4 the starter gives 12 development points and zero tactics and safety points. Raising development from 1 to 5 changes the priority from 12 to 60 and the adjustment from +6 to +30. A positive adjustment helps the player moving, including Black. Keep the prebuilt prediction and endgame advisers enabled. Neither needs a fourth weight.

Try (5, 1, 1) for captures or (1, 5, 2) for safety in the order tactics, safety, development. Return finite numbers from each function. A weight of zero silences that adviser's vote.

| Callback | Board you receive | Example question |
|---|---|---|
| tactics(board, move) | Before the move | Does this capture a valuable piece? |
| safety(after, move, mover) | After the move | Can the opponent attack the landing square? |
| development(after, move, mover) | After the move | Does the move improve control of the center? |
| position_bonus(board) | A position reached by search | Which side has developed more minor pieces? |

After a move, board.turn belongs to the opponent. Use mover to identify the player who just moved. Leave PREDICT and ENDGAME set to True. The teaching flag --three applies only to local inspection.

## Experiment 2 · Change the position score

Restore the original weights (2, 2, 1) first. Run `python -m workshop compare positional`. Then replace the existing position_bonus function with this version, save and compare again.

~~~python
def position_bonus(board):
    white = developed(board, chess.WHITE)
    black = developed(board, chess.BLACK)
    return 15 * (white - black)
~~~

One extra developed White knight or bishop earns +15 instead of +10. An extra Black minor earns −15. A pawn is 100 centipawns. The engine clips the total bonus to ±60. A positive bonus always helps White, even when you play Black.

~~~text
White developed 1   Black developed 2
             15 × (1 − 2) = −15
Base score −16 plus bonus −15 gives White −31
~~~

Compare **starter** with **edited**. The line score favors the player who started the search. The after-move snapshot uses White's perspective. The search may look several moves further, so those numbers can differ.

## Experiment 3 · Test a weakness

Try a small penalty for an undefended knight that is under attack. Use board.pieces(chess.KNIGHT, color) and board.is_attacked_by(color, square). Count both colors and subtract Black's assessment from White's. An attacked piece might still be safe if taking it loses more material.

~~~powershell
python -m workshop compare positional
python -m workshop inspect defensive
python -m workshop compare tactical
python -m workshop duel start --plies 12
python -m workshop test
python -m workshop doctor
~~~

Record one move, score and bonus before and after. Bring that comparison and an explanation of your substantive strategy improvement to submission screening. A better score on one board is only a starting point. Try both colors. A short duel is a smoke test and often ends unfinished. See [RULES.md](RULES.md) before submission.
