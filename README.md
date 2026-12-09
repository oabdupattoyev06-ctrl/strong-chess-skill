<div align="center">

# ♟ Strong Chess — a Claude Code skill

**Claude stops guessing at chess and starts calculating.**

Every move comes from a real engine running on your machine — all your cores, a hash table
sized to your RAM, and perfect endgames if you want them. Or dial it down to 1350 Elo and
let your nephew win.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Engine: Stockfish 19](https://img.shields.io/badge/engine-Stockfish%2019-brightgreen.svg)](https://stockfishchess.org/)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](#install)
[![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-8A63D2.svg)](https://docs.claude.com/en/docs/claude-code/skills)

</div>

---

## Why this exists

Ask any LLM to play chess and it will play a decent opening, then hallucinate a knight
through a pawn around move 20. The fix is not a bigger model — it is to never let the model
pick the move.

This skill gives Claude one job: **read the position correctly, ask the engine, click the
right squares.** The chess itself is Stockfish's.

<div align="center">
  <img src="assets/demo.gif" alt="The skill playing the Open Berlin on a Lichess analysis board" width="720">
</div>

Eight plies of the Ruy López, Open Berlin — played on a Lichess analysis board. Each move is
read back off the board, chosen by the engine, and clicked. Castling included: the skill
clicks the king, then g1.

Here is the real, unedited output for move 4 — the castle in the clip:

```
$ python scripts/engine.py --moves "1. e4 e5 2. Nf3 Nc6 3. Bb5 Nf6" --full \
      --box 495 52 1037 595 --bottom white

8  r . b q k b . r
7  p p p p . p p p
6  . . n . . n . .
5  . B . . p . . .
4  . . . . P . . .
3  . . . . . N . .
2  P P P P . P P P
1  R N B Q K . . R
   a b c d e f g h
fen: r1bqkb1r/pppp1ppp/2n2n2/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4
to_move: white
legal_moves: 32
strength: full
engine_settings: 7 threads, 1024 MB hash
move_san: O-O
note: castling: click the king, then its destination square
eval_for_side_to_move: +0.20
win_draw_loss_pct: [4, 95, 1]
expected_line: 4. O-O Nxe4 5. Re1 Nd6 6. Nxe5 Be7 7. Bf1 Nxe5 8. Rxe5 O-O
searched: {'depth': 23, 'seldepth': 37, 'nodes': 2799601, 'nps': 1393529, 'time': 2.009}
click_from: (800, 561)
click_to: (935, 561)
fen_after: r1bqkb1r/pppp1ppp/2n2n2/1B2p3/4P3/5N2/PPPP1PPP/RNBQ1RK1 b kq - 5 4
```

Note `expected_line`: the engine predicted `4. O-O Nxe4`, and that is exactly what the clip
goes on to play.

---

## What you get

|  | |
|---|---|
| **Full engine strength by default** | Every core but one, hash sized to your RAM, 2 s per move. Superhuman. |
| **Or any level you ask for** | `--elo 1350` … `--elo 3190`, or `--skill 0` for an absolute beginner. Limited levels run single-threaded so the chosen level stays *consistent* instead of randomly spiking. |
| **Reads the board three ways** | FEN, the site's notation panel, or a PGN file. Handles `1.`, `0-0`, `!?`, `{comments}`, `(variations)` — paste the panel as-is. |
| **Cross-check before moving** | `--check` prints the board as the engine understands it, from your side of the screen, so you can compare it square by square with the screenshot. Misreading the position is the #1 source of blunders, not the engine. |
| **Pixel click points** | Give it the board's bounding box and it returns the exact pixel centres to click — works with any board on screen, any site, any zoom. |
| **Human-readable evaluations** | Centipawns *and* win/draw/loss percentages, plus the line the engine expects. |
| **Perfect endgames** | Point `--syzygy` at tablebases and every ≤7-piece position is played perfectly. |
| **Reproducible analysis** | `--nodes` gives the identical move every run, whatever else your CPU is doing. |
| **Fair play, built in** | The skill refuses to play rated games on chess.com / Lichess human accounts. Casual games, bot accounts and analysis only. |

---

## Install

**1. Get the skill**

```bash
git clone https://github.com/oabdupattoyev06-ctrl/strong-chess-skill.git
```

Copy the `SKILL.md` and `scripts/` into a skill folder:

| Scope | Path |
|---|---|
| Personal (all projects) | `~/.claude/skills/strong-chess/` |
| One project | `<project>/.claude/skills/strong-chess/` |

<details>
<summary>One-liner per platform</summary>

```powershell
# Windows (PowerShell)
$d="$env:USERPROFILE\.claude\skills\strong-chess"
New-Item -ItemType Directory -Force "$d\scripts" | Out-Null
Copy-Item SKILL.md $d -Force; Copy-Item scripts\* "$d\scripts" -Force
```

```bash
# macOS / Linux
mkdir -p ~/.claude/skills/strong-chess
cp -r SKILL.md scripts ~/.claude/skills/strong-chess/
```
</details>

**2. Install the engine (once)**

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1   # Windows
```
```bash
bash scripts/setup.sh                                        # macOS / Linux
```

This installs `python-chess` and the **official** Stockfish build — distro packages are
often several versions behind. If it can't install automatically, grab a binary from
[stockfishchess.org/download](https://stockfishchess.org/download/) and set
`STOCKFISH_PATH`.

**3. Check it**

```bash
python scripts/engine.py --engine-info
```
```json
{
 "path": "C:\\Users\\you\\stockfish\\stockfish.exe",
 "id": {"name": "Stockfish 19"},
 "auto_threads_at_full": 7,
 "auto_hash_mb_at_full": 1024,
 "cpu_count": 8, "ram_mb": 7956
}
```

Then just talk to Claude: *"play a game of chess with me"*, *"what's the best move here?"*,
*"analyse this position"*. The skill loads itself.

---

## Using it

### Strength

```bash
python scripts/engine.py --fen "<FEN>" --full          # default: maximum
python scripts/engine.py --fen "<FEN>" --elo 1800      # strong club player
python scripts/engine.py --fen "<FEN>" --skill 2       # beginner
```

| You want | Flag |
|---|---|
| Strongest (default) | `--full` |
| Very strong | `--elo 2400` |
| Club player | `--elo 1800` – `2000` |
| Medium | `--elo 1600` |
| Easy | `--elo 1350` |
| Beginner | `--skill 0` – `3` |

### Reading the position

```bash
# 1. FEN — most reliable, use it whenever the site shows one
python scripts/engine.py --fen "r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 5 4" --full

# 2. The notation panel, pasted as-is
python scripts/engine.py --moves "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6!? {Noah's ark} 4. Ba4" --full

# 3. A PGN file (or - for stdin)
python scripts/engine.py --pgn game.pgn --full
```

### Cross-check before you move

```bash
python scripts/engine.py --moves "1.d4 d5 2.c4 e6 3.Nc3 Nf6" --check --bottom black
```
```
Uppercase = White, lowercase = Black. Shown as seen with Black at the bottom.
1  R N B K Q B . R
2  P P P P . . P P
3  . . . . . N . .
4  . . . . P P . .
5  . . . . p . . .
6  . . n p . . . .
7  p p p . . p p p
8  r . b k q b n r
   h g f e d c b a
fen: rnbqkb1r/ppp2ppp/4pn2/3p4/2PP4/2N5/PP2PPPP/R1BQKBNR w KQkq - 2 4
to_move: white
legal_moves: 33
```

Compare that with your screenshot. If a single square differs, the move list was misread —
fix it *before* moving.

### Clicking on a real board

```bash
python scripts/engine.py --moves "<moves>" --full --box 420 180 1060 820 --bottom black
```

`--box` is the pixel rectangle of the 64 squares only (no coordinate labels): top-left
corner of the top-left square, bottom-right corner of the bottom-right square.
`--bottom` is whichever colour sits at the bottom of *your* screen — read it off the board
edge (`h g f e d c b a` along the bottom means Black).

Output adds `click_from` / `click_to` — the pixel centres to click.

### Analysis

```bash
python scripts/engine.py --fen "<FEN>" --full --depth 26 --multipv 3
```
```
top_moves:
  1. O-O      +0.38   5. O-O Be7 6. Re1 b5 7. Bb3 O-O 8. c3 d5
  2. Nc3      +0.18   5. Nc3 Bd6 6. d3 h6
  3. d3       +0.18   5. d3 Bc5 6. O-O d6 7. c3 Ba7 8. Re1 b5
```

### All options

| Flag | What it does |
|---|---|
| `--fen` / `--moves` / `--pgn` | the position (one of these) |
| `--full` | maximum strength (default) |
| `--elo N` | 1320–3190, limited strength |
| `--skill N` | Stockfish Skill Level 0–20 |
| `--time S` | seconds per move (2 s with `--full`) |
| `--depth N` | fixed depth instead of a time limit |
| `--nodes N` | fixed node count — identical result every run |
| `--threads N` / `--hash MB` | auto-sized; override only if the machine is busy |
| `--syzygy DIR` | Syzygy tablebases → perfect ≤7-piece endgames |
| `--book file.bin` | Polyglot opening book |
| `--multipv N` | best N moves with evals and lines |
| `--box x0 y0 x1 y1` + `--bottom` | pixel click points |
| `--check` | print the board only, no move |
| `--json` | machine-readable output |
| `--engine-info` | which binary and settings are in use |

---

## Fair play

The skill will **refuse** to play for you in rated or ranked games on chess.com, Lichess or
similar sites from a normal human account. That breaks their terms and gets accounts banned.

It is built for:
- casual games where your opponent knows an engine is playing (a Telegram chess bot, a
  friend who agreed to it),
- Lichess **BOT** accounts,
- analysis boards, puzzles and practice.

Use it accordingly.

---

## Measurements

Benchmarked on an i3-12100 (4 cores / 8 threads, 8 GB RAM), 12 mixed positions:

| Config | Threads / hash | Nodes/sec |
|---|---|---|
| Stockfish defaults | 1 / 16 MB | 1.26 M |
| This skill at `--full` | 7 / 1024 MB | **5.28 M** (4.2×) |

At 2 s per move `--full` reaches **depth 47** on average.

A 12-game head-to-head between the two configs finished **6.5 – 5.5** with 11 draws — both
are far above human level, so they mostly neutralise each other. The node-rate gain is real
but worth only tens of Elo *between engines*; what actually matters for a human opponent is
that the default is full strength rather than a throttled level, and that the position is
read correctly every move.

---

## Requirements

- Python 3.9+ and `pip`
- [python-chess](https://python-chess.readthedocs.io/) (installed by the setup script)
- Stockfish (installed by the setup script)
- Claude Code, or any agent that reads `SKILL.md` skills

---

## Notes

- **Stockfish is GPL-3.0** and is *not* bundled here — the setup script downloads the
  official build from the Stockfish project. This skill's own code is MIT.
- The engine process starts and stops per move, so nothing is left running between turns.
- `--threads` defaults to `cores − 1` so your machine stays usable while it thinks.

## License

MIT — see [LICENSE](LICENSE).
