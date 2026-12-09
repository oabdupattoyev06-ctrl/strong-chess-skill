#!/usr/bin/env bash
# Installs what engine.py needs on Linux/macOS: python-chess and a Stockfish binary.
# On Windows use scripts/setup.ps1 instead.
set -e
PY=$(command -v python3 || command -v python)
[ -n "$PY" ] || { echo "Python 3 not found."; exit 1; }
"$PY" -m pip install -q chess 2>/dev/null || "$PY" -m pip install -q --break-system-packages chess

if command -v stockfish >/dev/null 2>&1 || [ -x /usr/games/stockfish ] || [ -x "$STOCKFISH_PATH" ]; then
  echo "Stockfish already installed."
  "$PY" "$(dirname "$0")/engine.py" --engine-info || true
  exit 0
fi

if command -v brew >/dev/null 2>&1; then
  brew install stockfish || true
elif command -v apt-get >/dev/null 2>&1; then
  (apt-get install -y -q stockfish >/dev/null 2>&1) || \
  (apt-get update -q >/dev/null 2>&1 && apt-get install -y -q stockfish >/dev/null 2>&1) || \
  (sudo apt-get install -y -q stockfish >/dev/null 2>&1) || true
elif command -v dnf >/dev/null 2>&1; then
  (sudo dnf install -y stockfish >/dev/null 2>&1) || true
elif command -v pacman >/dev/null 2>&1; then
  (sudo pacman -S --noconfirm stockfish >/dev/null 2>&1) || true
fi

# Fall back to the official release build (much stronger than some distro packages).
if ! command -v stockfish >/dev/null 2>&1 && [ ! -x /usr/games/stockfish ]; then
  if command -v curl >/dev/null 2>&1 && command -v tar >/dev/null 2>&1; then
    echo "Downloading the official Stockfish release..."
    mkdir -p "$HOME/stockfish"
    case "$(uname -s)" in
      Linux) ASSET="stockfish-ubuntu-x86-64-avx2.tar" ;;
      Darwin) ASSET="stockfish-macos-m1-apple-silicon.tar" ;;
      *) ASSET="" ;;
    esac
    if [ -n "$ASSET" ]; then
      URL=$(curl -fsSL https://api.github.com/repos/official-stockfish/Stockfish/releases/latest \
            | grep -o "https://[^\"]*${ASSET}" | head -1)
      if [ -n "$URL" ]; then
        curl -fsSL "$URL" -o /tmp/sf.tar && tar -xf /tmp/sf.tar -C /tmp
        BIN=$(find /tmp/stockfish -maxdepth 2 -type f -name 'stockfish*' -perm -u+x 2>/dev/null | head -1)
        [ -n "$BIN" ] && cp "$BIN" "$HOME/stockfish/stockfish" && chmod +x "$HOME/stockfish/stockfish"
      fi
    fi
  fi
fi

if command -v stockfish >/dev/null 2>&1 || [ -x /usr/games/stockfish ] || [ -x "$HOME/stockfish/stockfish" ]; then
  echo "Stockfish installed."
  "$PY" "$(dirname "$0")/engine.py" --engine-info || true
else
  echo "Could not install Stockfish automatically."
  echo "Download it from https://stockfishchess.org/download/ and set STOCKFISH_PATH to the binary."
  exit 1
fi
