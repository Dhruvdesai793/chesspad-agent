# ChessPad strategy playbook

**First experiment:** Would you risk a knight to take a pawn? Try the safety rule in strategy 3. Then check whether the opponent can actually take your knight.

Edit only `my_agent.py`. Keep the starter imports and leave `PREDICT` and `ENDGAME` set to `True`. Make one change per experiment.

| If your agent… | Try | Difficulty |
|---|---|---|
| Looks at risky captures first | 1. Tune the weights | Beginner |
| Overlooks a forcing move | 2. Check first | Beginner |
| Risks a queen as readily as a pawn | 3. Protect valuable pieces | Beginner |
| Leaves knights and bishops at home | 4. Develop early | Beginner |
| Gives up the center | 5. Hold central squares | Beginner |
| Leaves pieces undefended | 6. Spot loose pieces | Intermediate |
| Misses double attacks | 7. Find knight forks | Intermediate |
| Keeps its king far from the action late in the game | 8. Activate the king | Intermediate |

## How your agent thinks

**Which move gets searched first?** The starter combines three rules. A capture earns 30 priority points, an attacked destination costs 25, and landing on d4, e4, d5 or e5 earns 12. Each rule has a weight from 0 to 5. A higher total moves a candidate up the search order. The engine still examines replies before choosing a move.

**Which position looks better?** At the end of a search line, `position_bonus` adjusts the engine’s evaluation. Use White’s points minus Black’s points. A positive bonus favors White. One pawn is worth 100 centipawns (cp), and ChessPad caps your combined bonus at ±60 cp. A checkmate or automatic draw bypasses the bonus.

**Where does the code go?** Replace the function with the same name. Strategies 2 and 7 both replace `tactics`. Strategies 5, 6 and 8 each replace `position_bonus`. Python uses the last definition if you paste two with the same name.

## Beginner strategies

### 1. Tune the weights

Start with the controller or edit the existing `WEIGHTS` line. Pick one row. The order is tactics, safety, development.

| Style | Weights | Attacked capture in the center | Safe move to the center |
|---|---|---:|---:|
| Starter | 2, 2, 1 | +22 | +12 |
| Captures first | 5, 2, 1 | +112 | +12 |
| Safety first | 2, 5, 1 | −53 | +12 |
| Center first | 2, 2, 5 | +70 | +60 |

```python
WEIGHTS = dict(tactics=2, safety=5, development=1)
```

**Try it.** Raise safety from 2 to 3. The attacked capture drops to 60 − 75 + 12 = −3. The safe move stays at +12. What happens if the risky capture also gives check?

### 2. Check first

A check forces the opponent to respond. Search checking moves earlier, especially when they also capture something.

```python
def tactics(board, move):
    points = 30 if board.is_capture(move) else 0
    if board.gives_check(move):
        points += 15
    return points
```

**Try it.** Run `python -m workshop inspect tactical --three`. Look for a checking move with 15 raw tactics points. A check that loses your queen still earns those points.

### 3. Protect valuable pieces

The starter charges the same penalty for every attacked destination. Make the penalty depend on what you might lose. Give a smaller penalty when a teammate can defend the square.

```python
def safety(after, move, mover):
    sq = move.to_square
    if not threatened(after, sq, mover):
        return 0
    cost = {chess.PAWN: 10, chess.KNIGHT: 30,
            chess.BISHOP: 30, chess.ROOK: 50,
            chess.QUEEN: 90}
    risk = cost.get(after.piece_type_at(sq), 0)
    if after.is_attacked_by(mover, sq):
        risk //= 3
    return -risk
```

**Try it.** An attacked queen with no defender gets −90. With a defender it gets −30. Would you still trade your queen for a pawn? A defender alone cannot tell you whether the exchange is worthwhile.

### 4. Develop early

A knight or bishop that leaves its starting row can reach more of the board. Keep the starter’s center reward and add a small reward for moving one out.

```python
def development(after, move, mover):
    sq = move.to_square
    points = 12 if sq in center else 0
    home = 0 if mover == chess.WHITE else 7
    minor = after.piece_type_at(sq) in (chess.KNIGHT, chess.BISHOP)
    if minor and chess.square_rank(move.from_square) == home:
        if chess.square_rank(sq) != home:
            points += 14
    return points
```

**Try it.** Run `python -m workshop inspect start --three`. The knight move b1–c3 earns 14, while the pawn move e2–e4 earns 12. The rule also rewards a knight moving to the edge. How could you distinguish c3 from a3?

### 5. Hold central squares

Reward pawns that remain in the center after the opponent replies. Keep the starter’s reward for developed knights and bishops.

```python
def position_bonus(board):
    def score(c):
        pawns = board.pieces(chess.PAWN, c)
        central = len(center.intersection(pawns))
        return 10 * developed(board, c) + 15 * central

    return score(chess.WHITE) - score(chess.BLACK)
```

**Try it.** White plays e4 and earns +15 cp. Black answers e5 and the pawn bonus returns to zero. Run `python -m workshop compare positional` to see what Black chooses. A central pawn can still be vulnerable.

## Build a team strategy

**A good first combination** is strategy 4 for development and strategy 6 for loose pieces. One gets your pieces moving. The other checks what you leave behind. Install each separately first, then try both together.

**For a more tactical agent**, combine strategy 7 with strategy 3. Check whether the fork bonus still puts the knight move near the top when its landing square is attacked.

The numbers here are starting points. A team can improve a rule by finding one position where it fails and changing the smallest thing that fixes it.

## Test before you submit

Run these in the extracted participant folder after setup. Keep a spare copy of the original kit.

```powershell
python -m workshop doctor
python -m workshop inspect start --three
python -m workshop compare start
python -m workshop compare defensive
python -m workshop compare tactical
python -m workshop compare endgame
python -m workshop duel start --plies 12
python -m workshop test
```

- **Inspect** shows the adviser points. Use it to check that your rule fires.
- **Compare** searches with the original starter and your edited agent. Compare the move, reply, depth and score. A score can change even if the move stays the same.
- **Duel** swaps colors for two games. A game still running after 12 half-moves is unfinished. A short duel alone cannot establish that your agent is stronger.
- **Test** checks the workshop software. Also run your own examples to verify the strategy.

**Explain your agent in one sentence:** “We reward ___ because ___. It can backfire when ___.”

Submit only `my_agent.py`.
