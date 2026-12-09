#!/usr/bin/env python3
"""Pick a chess move with Stockfish at a chosen strength.

Position input (one of):
  --fen "<FEN>"                 exact position
  --moves "e4 e5 Nf3 Nc6 ..."   move list from the start (SAN or UCI, move numbers/annotations ignored)
  --pgn file.pgn                PGN file (main line; use "-" for stdin)

Strength (one of):
  --elo 1800                    1320..3190 (UCI_LimitStrength). Default 1800.
  --skill 10                    Stockfish Skill Level 0..20
  --full                        full strength (all cores, big hash, longer default think time)

Search budget (strongest wins: whichever limit is given):
  --time 0.5                    seconds to think (default 0.5; 2.0 with --full)
  --depth 24                    search to a fixed depth instead of a time limit
  --nodes 20000000              search a fixed number of nodes (reproducible)

Machine use (auto-detected; override only if needed):
  --threads N                   search threads (default: cores-1 at full strength, 1 when limited)
  --hash MB                     transposition table (default: ~25% of RAM at full strength)
  --syzygy DIR                  Syzygy tablebase folder (or set SYZYGY_PATH) - perfect endgames
  --book file.bin               Polyglot opening book, used while the position is in it

Analysis:
  --multipv 3                   show the best N moves with evaluations and plans
  --check                       only print the position (to compare with the screen), no move

Click helper (optional):
  --box x0 y0 x1 y1             pixel box of the 8x8 squares only (no coordinate labels)
  --bottom white|black          which side is at the bottom of the screen board

Other:
  --json                        machine-readable output
  --engine-info                 print which engine binary and settings are in use, then exit
"""
import argparse
import json
import os
import platform
import re
import shutil
import sys

try:
    import chess
    import chess.engine
    import chess.pgn
except ImportError:
    sys.exit("python-chess missing. Run: pip install chess  (or scripts/setup.sh / setup.ps1)")

try:
    import chess.polyglot
    HAVE_BOOK = True
except ImportError:
    HAVE_BOOK = False

IS_WIN = platform.system() == "Windows"


# ---------------------------------------------------------------- engine lookup

def find_stockfish():
    """Locate a Stockfish binary on Windows, macOS or Linux."""
    names = ["stockfish.exe", "stockfish"] if IS_WIN else ["stockfish"]
    cands = [os.environ.get("STOCKFISH_PATH")]
    for n in names:
        cands.append(shutil.which(n))
    home = os.path.expanduser("~")
    cands += [
        os.path.join(home, "stockfish", "stockfish.exe"),
        os.path.join(home, "stockfish", "stockfish"),
        os.path.join(home, ".local", "bin", "stockfish"),
        r"C:\Program Files\Stockfish\stockfish.exe",
        r"C:\Program Files (x86)\Stockfish\stockfish.exe",
        os.path.join(home, "scoop", "apps", "stockfish", "current", "stockfish.exe"),
        "/usr/games/stockfish", "/usr/bin/stockfish", "/usr/local/bin/stockfish",
        "/opt/homebrew/bin/stockfish",
    ]
    for c in cands:
        if not c:
            continue
        c = os.path.expanduser(c)
        if os.path.isfile(c) and (IS_WIN or os.access(c, os.X_OK)):
            return c
    sys.exit("Stockfish not found. Run scripts/setup.ps1 (Windows) or scripts/setup.sh, "
             "or set STOCKFISH_PATH to the binary.")


def total_ram_mb():
    try:  # Linux / macOS
        if hasattr(os, "sysconf") and "SC_PAGE_SIZE" in os.sysconf_names:
            return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / (1024 ** 2))
    except (ValueError, OSError):
        pass
    if IS_WIN:
        try:
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            st = MS()
            st.dwLength = ctypes.sizeof(MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return int(st.ullTotalPhys / (1024 ** 2))
        except Exception:
            pass
    return 4096  # conservative fallback


def pick_threads(full, override):
    if override:
        return max(1, override)
    if not full:
        return 1  # limited strength must stay single-threaded to be consistent
    return max(1, (os.cpu_count() or 2) - 1)


def pick_hash(full, override, threads):
    if override:
        return max(1, override)
    if not full:
        return 64
    # ~25% of RAM, bounded; more hash only helps if the search is long enough to fill it
    mb = int(total_ram_mb() * 0.25)
    mb = max(256, min(mb, 4096))
    return 1 << (mb.bit_length() - 1)  # round down to a power of two


# ---------------------------------------------------------------- position input

_RESULTS = {"1-0", "0-1", "1/2-1/2", "1/2", "*"}


def board_from_moves(text):
    """Parse a move list copied from a notation panel. Tolerates move numbers,
    annotations (!?, +, #, ?!), NAGs ($1), {comments}, (variations) and 0-0 castling."""
    text = re.sub(r"\{[^}]*\}", " ", text)          # {comments}
    text = re.sub(r"\([^()]*\)", " ", text)         # (variations), one level
    text = re.sub(r";[^\n]*", " ", text)            # ; rest-of-line comment
    text = re.sub(r"\$\d+", " ", text)              # NAGs
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    board = chess.Board()
    for tok in re.split(r"\s+", text.strip()):
        tok = re.sub(r"^\d+\s*\.(\.\.)?", "", tok).strip()      # "12." / "12..."
        tok = re.sub(r"[!?]+$", "", tok)                        # !, ?, !?, ??
        tok = tok.rstrip("+#")
        if not tok or tok in _RESULTS or tok in {".", "..", "..."}:
            continue
        up = tok.upper().replace("0", "O")
        if up in {"O-O", "O-O-O"}:
            tok = up
        try:
            move = board.parse_san(tok)
        except (ValueError, AssertionError):
            try:
                move = chess.Move.from_uci(tok.lower())
                if move not in board.legal_moves:
                    raise ValueError
            except ValueError:
                sys.exit(f"Illegal or unreadable move '{tok}' at ply {board.ply() + 1}. "
                         f"Re-read that move from the notation panel. "
                         f"Position so far: {board.fen()}")
        board.push(move)
    return board


def board_from_pgn(path):
    fh = sys.stdin if path == "-" else open(path, encoding="utf-8-sig")
    try:
        game = last = None
        while True:
            game = chess.pgn.read_game(fh)
            if game is None:
                break
            last = game
    finally:
        if fh is not sys.stdin:
            fh.close()
    if last is None:
        sys.exit(f"No game found in {path}")
    return last.end().board()


# ---------------------------------------------------------------- click helper

def square_center(sq, box, bottom):
    x0, y0, x1, y1 = box
    w, h = (x1 - x0) / 8.0, (y1 - y0) / 8.0
    f, r = chess.square_file(sq), chess.square_rank(sq)
    col, row = (f, 7 - r) if bottom == "white" else (7 - f, r)
    return round(x0 + (col + 0.5) * w), round(y0 + (row + 0.5) * h)


def material(board):
    vals = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
    w = sum(len(board.pieces(p, chess.WHITE)) * v for p, v in vals.items())
    b = sum(len(board.pieces(p, chess.BLACK)) * v for p, v in vals.items())
    return w, b


def fmt_score(score, turn):
    pov = score.pov(turn)
    return f"mate in {pov.mate()}" if pov.is_mate() else f"{pov.score() / 100:+.2f}"


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(add_help=True)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--fen")
    g.add_argument("--moves")
    g.add_argument("--pgn")
    s = ap.add_mutually_exclusive_group()
    s.add_argument("--elo", type=int)
    s.add_argument("--skill", type=int)
    s.add_argument("--full", action="store_true")
    ap.add_argument("--time", type=float)
    ap.add_argument("--depth", type=int)
    ap.add_argument("--nodes", type=int)
    ap.add_argument("--threads", type=int)
    ap.add_argument("--hash", type=int)
    ap.add_argument("--syzygy")
    ap.add_argument("--book")
    ap.add_argument("--multipv", type=int)
    ap.add_argument("--box", type=float, nargs=4)
    ap.add_argument("--bottom", choices=["white", "black"])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--engine-info", action="store_true")
    a = ap.parse_args()

    if a.engine_info:
        path = find_stockfish()
        eng = chess.engine.SimpleEngine.popen_uci(path)
        th = pick_threads(True, a.threads)
        print(json.dumps({"path": path, "id": eng.id,
                          "auto_threads_at_full": th,
                          "auto_hash_mb_at_full": pick_hash(True, a.hash, th),
                          "cpu_count": os.cpu_count(), "ram_mb": total_ram_mb(),
                          "has_UCI_Elo": "UCI_Elo" in eng.options,
                          "syzygy": os.environ.get("SYZYGY_PATH") or None}, indent=1))
        eng.quit()
        return

    if not (a.fen or a.moves or a.pgn):
        sys.exit("Give a position: --fen, --moves or --pgn (see --help).")

    if a.fen:
        try:
            board = chess.Board(a.fen)
        except ValueError as e:
            sys.exit(f"Bad FEN: {e}")
    elif a.moves:
        board = board_from_moves(a.moves)
    else:
        board = board_from_pgn(a.pgn)

    if not board.is_valid():
        sys.exit(f"Position is not legal ({board.status()!r}). Re-read it: {board.fen()}")

    out = {"fen": board.fen(), "to_move": "white" if board.turn else "black",
           "in_check": board.is_check(), "legal_moves": board.legal_moves.count(),
           "material_white_black": material(board)}

    if board.is_game_over(claim_draw=True):
        o = board.outcome(claim_draw=True)
        out["game_over"] = board.result(claim_draw=True)
        out["reason"] = o.termination.name
    if a.check or "game_over" in out:
        report(out, board, a)
        return

    # ---- opening book (optional, instant and varied)
    if a.book and HAVE_BOOK and os.path.isfile(a.book):
        try:
            with chess.polyglot.open_reader(a.book) as reader:
                entries = list(reader.find_all(board))
            if entries:
                best = max(entries, key=lambda e: e.weight)
                finish(out, board, best.move, None, {"source": "opening book"}, a)
                return
        except (OSError, ValueError, KeyError):
            pass  # not in book / unreadable -> fall through to the engine

    # ---- strength and machine settings
    full = a.full
    threads = pick_threads(full, a.threads)
    hash_mb = pick_hash(full, a.hash, threads)
    syz = a.syzygy or os.environ.get("SYZYGY_PATH")

    engine = chess.engine.SimpleEngine.popen_uci(find_stockfish())
    try:
        conf = {"Threads": threads, "Hash": hash_mb}
        if "UCI_ShowWDL" in engine.options and not engine.options["UCI_ShowWDL"].is_managed():
            conf["UCI_ShowWDL"] = True
        if syz and os.path.isdir(syz) and "SyzygyPath" in engine.options:
            conf["SyzygyPath"] = syz
            out["syzygy"] = syz
        if full:
            strength = "full"
        elif a.skill is not None:
            conf["Skill Level"] = max(0, min(20, a.skill))
            strength = f"skill {a.skill}"
        else:
            elo = max(1320, min(3190, a.elo if a.elo is not None else 1800))
            conf["UCI_LimitStrength"] = True
            conf["UCI_Elo"] = elo
            strength = f"elo {elo}"
        engine.configure(conf)

        # ---- search limit
        if a.nodes:
            limit = chess.engine.Limit(nodes=a.nodes)
        elif a.depth:
            limit = chess.engine.Limit(depth=a.depth)
        else:
            limit = chess.engine.Limit(time=a.time if a.time else (2.0 if full else 0.5))

        multipv = a.multipv if a.multipv and a.multipv > 1 else None
        if multipv:
            infos = engine.analyse(board, limit, multipv=min(multipv, board.legal_moves.count()))
            move = infos[0]["pv"][0]
            info = infos[0]
            out["top_moves"] = [
                {"move_san": board.san(i["pv"][0]),
                 "eval_for_side_to_move": fmt_score(i["score"], board.turn) if i.get("score") else None,
                 "line": " ".join(board.variation_san(i["pv"][:8]).split())}
                for i in infos if i.get("pv")]
        else:
            res = engine.play(board, limit, info=chess.engine.INFO_ALL)
            move, info = res.move, res.info
    finally:
        engine.quit()

    out["strength"] = strength
    out["engine_settings"] = f"{threads} threads, {hash_mb} MB hash"
    finish(out, board, move, info, {}, a)


def finish(out, board, move, info, extra, a):
    out.update(extra)
    out["move_san"] = board.san(move)
    out["move_uci"] = move.uci()
    out["from"] = chess.square_name(move.from_square)
    out["to"] = chess.square_name(move.to_square)
    if move.promotion:
        out["promotion"] = chess.piece_name(move.promotion)
    notes = []
    if board.is_castling(move):
        notes.append("castling: click the king, then its destination square")
    if board.is_en_passant(move):
        notes.append("en passant capture")
    if board.is_capture(move):
        notes.append("capture")
    after = board.copy()
    after.push(move)
    if after.is_checkmate():
        notes.append("CHECKMATE - this move wins the game")
    elif after.is_check():
        notes.append("gives check")
    if notes:
        out["note"] = "; ".join(notes)
    if info:
        if info.get("score") is not None:
            out["eval_for_side_to_move"] = fmt_score(info["score"], board.turn)
            wdl = info.get("wdl")
            if wdl is not None:
                p = wdl.pov(board.turn)
                out["win_draw_loss_pct"] = [round(p.wins / 10), round(p.draws / 10),
                                            round(p.losses / 10)]
        if info.get("pv"):
            out["expected_line"] = " ".join(board.variation_san(info["pv"][:10]).split())
        out["searched"] = {k: info[k] for k in ("depth", "seldepth", "nodes", "nps", "time")
                           if info.get(k) is not None}
    if a.box and a.bottom:
        out["click_from"] = square_center(move.from_square, a.box, a.bottom)
        out["click_to"] = square_center(move.to_square, a.box, a.bottom)
    elif a.box or a.bottom:
        out["click_warning"] = "give both --box and --bottom to get click points"
    out["fen_after"] = after.fen()
    report(out, board, a)


def report(out, board, a):
    if a.json:
        print(json.dumps(out, ensure_ascii=False))
        return
    flip = a.bottom == "black" or (a.bottom is None and not board.turn)
    print("Uppercase = White, lowercase = Black. Shown as seen with "
          + ("Black" if flip else "White") + " at the bottom.")
    ranks = range(8) if flip else range(7, -1, -1)
    files = list(range(7, -1, -1)) if flip else list(range(8))
    for r in ranks:
        row = [(board.piece_at(chess.square(f, r)).symbol()
                if board.piece_at(chess.square(f, r)) else ".") for f in files]
        print(f"{r + 1}  " + " ".join(row))
    print("   " + " ".join(chess.FILE_NAMES[f] for f in files))
    for k, v in out.items():
        if k == "top_moves":
            print("top_moves:")
            for i, m in enumerate(v, 1):
                print(f"  {i}. {m['move_san']:7} {m['eval_for_side_to_move']:>10}   {m['line']}")
        else:
            print(f"{k}: {v}")


if __name__ == "__main__":
    main()
