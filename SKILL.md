---
name: strong-chess
description: Play chess at full Stockfish strength (or any weaker level on request). Reads the position from FEN, a move list or PGN, and turns the move into exact click points on a screen board. Use when asked to play chess, pick a move, or analyse a position.
---

# Chess with Stockfish

Never choose chess moves from your own judgement. Every move comes from
`scripts/engine.py`, which runs Stockfish. Your job is to read the position correctly,
run the script, and enter the move on the board without mistakes.

## 0. Fair play (check first)

Only play where an engine is allowed:
- a casual game where the opponent knows an AI is playing (e.g. a friend in a Telegram game bot),
- a Lichess BOT account,
- analysis boards and practice.

Never play for a person on a normal account in rated or ranked games on chess.com, Lichess
or similar sites. Engine help there breaks their rules and gets the account banned. If the
setup looks like that, say so and stop.

## 1. Setup (once per session)

```bash
# Windows
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
# Linux / macOS
bash scripts/setup.sh
```

Both install python-chess and the **official** Stockfish build (distro packages are often
older and weaker). If automatic install fails, download from
https://stockfishchess.org/download/ and set `STOCKFISH_PATH` to the binary.

Check what is in use at any time:

```bash
python scripts/engine.py --engine-info
```

## 2. Strength

**Default is full strength.** Do not weaken it unless the user asks.

```bash
python scripts/engine.py --fen "..." --full
```

`--full` uses every core but one, a hash table sized to the machine, and 2 s of thinking.
That is far above any human level. Weaken it only on request:

| User says | Flag |
|---|---|
| maximum / strongest (default) | `--full` |
| very strong | `--elo 2400` |
| strong club player | `--elo 1800` .. `--elo 2000` |
| medium | `--elo 1600` |
| easy | `--elo 1350` |
| very easy / beginner | `--skill 0` .. `--skill 3` |

Limited-strength modes run single-threaded on purpose, so the chosen level plays
consistently instead of randomly jumping in quality.

**Search budget.** `--full` already uses 2 s per move. For more:

- `--time 5` — slow game, more thinking per move.
- `--depth 26` — fixed depth; use for analysis you want comparable across positions.
- `--nodes 50000000` — fixed node count; identical result every run, independent of CPU load.

`--threads` and `--hash MB` are auto-sized; set them only if the machine is busy
(`--threads 2`) or the game is very fast (`--hash 256`).

**Perfect endgames (optional).** With Syzygy tablebases downloaded, every position with
≤7 pieces is played perfectly:

```bash
python scripts/engine.py --fen "..." --full --syzygy /path/to/syzygy   # or set SYZYGY_PATH
```

**Opening book (optional).** A Polyglot `.bin` book gives instant, varied opening moves:
`--book book.bin`. The engine takes over as soon as the position leaves the book.

## 3. Read the position: never from the picture alone

Pick the most reliable source, in this order:
1. **FEN**, if the site shows or exports one → `--fen "..."`
2. **Move list (notation panel)** → `--moves "1. e4 e5 2. Nf3 Nc6 ..."`
   Zoom in on the notation panel and copy every move. Move numbers, `0-0`/`o-o`,
   annotations (`!?`, `+`, `#`), `{comments}` and `(variations)` are all handled.
3. **PGN file** → `--pgn game.pgn` (or `--pgn -` for stdin)

Then **cross-check**: run with `--check --bottom <side>` and compare the printed board with
the screenshot, square by square. If they differ, the move list was misread. Fix it before
moving. If the script reports an illegal move, re-read that move from the notation.

Read the move list again from the start every turn. Do not keep the game in your head.
The other side (or the user) may have moved pieces you did not expect.

## 4. Get the move

```bash
python scripts/engine.py --moves "<moves>" --full \
    --box X0 Y0 X1 Y1 --bottom black
```

- `--box`: pixel corners of the 64 squares only (top-left of the top-left square,
  bottom-right of the bottom-right square), in the coordinate frame you will click in.
- `--bottom`: which colour sits at the bottom of the screen board. Read it from the rank
  numbers and file letters on the board edge (`h g f e d c b a` along the bottom means Black
  is at the bottom).

The output gives `move_san`, `from`, `to`, `click_from` and `click_to` (pixel centres),
`eval_for_side_to_move`, `win_draw_loss_pct`, `expected_line`, how deep it searched, and
`fen_after`. `note` flags castling, en passant, captures, check and checkmate.

Add `--json` when you only need to read fields out of the output.

## 5. Enter the move

1. Take a fresh screenshot right before moving. Game windows often move or resize
   (side menus, chat and notation panels open). If the board moved, measure `--box` again
   and rerun step 4.
2. Click `click_from`, then click `click_to`. Two clicks are more reliable than a drag.
3. Castling: click the king, then its destination (g- or c-file).
4. Promotion: the site shows a piece picker. Choose `promotion` from the output (usually a queen).
5. Take a screenshot and confirm that the notation panel shows `move_san` as the last move.
   If it does not, find out why before doing anything else.

## 6. Waiting for the opponent

Check every 10–20 seconds whether it is your turn: which clock is running, or whether the
notation has a new move. When it is, go back to step 3.

## 7. Analysis

```bash
python scripts/engine.py --fen "..." --full --depth 26 --multipv 3
```

`--multipv N` lists the best N moves with an evaluation and the expected line for each —
use it to explain why a move is best, or what the alternatives cost. For reviewing a
finished game, run each key position with `--depth 26` and explain the biggest evaluation
swings in plain language. `win_draw_loss_pct` is usually clearer to a human than a
centipawn number: say "winning in about 70% of games from here" rather than "+1.3".

## 8. Rules that prevent the usual mistakes

- One move per turn, and only on your own turn.
- If the user is also moving pieces on the same board, stop and ask who is playing.
  Two people moving at once causes blunders.
- Never "improve" Stockfish's move with your own idea.
- When the game ends (mate, resignation, draw, time), stop and report the result.
- If `engine_settings` in the output shows `1 threads` while you asked for `--full`,
  the machine reported one core — expect slightly weaker play and say so.
