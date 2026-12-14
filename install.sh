#!/bin/sh
# Install tgub on macOS / Linux:
#   curl -fsSL https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/install.sh | sh
# No git needed. Uses uv if present, else pipx, else installs pipx for the current user. Never uses sudo.
set -eu

SRC="${TGUB_SOURCE:-https://github.com/muhammadaminadd/telegram-ubot-ai/archive/refs/heads/main.zip}"

say() { printf '%s\n' "tgub: $*"; }
die() { printf '%s\n' "tgub: $*" >&2; exit 1; }

if command -v uv >/dev/null 2>&1; then
  say "installing with uv"
  uv tool install --force --python '>=3.10' "$SRC"
  uv tool update-shell >/dev/null 2>&1 || true
else
  PY=""
  for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
      PY="$c"; break
    fi
  done
  [ -n "$PY" ] || die "Python 3.10+ not found. Install it (https://www.python.org/downloads/ or 'brew install python') and run this again."

  if ! command -v pipx >/dev/null 2>&1 && ! "$PY" -m pipx --version >/dev/null 2>&1; then
    say "installing pipx for the current user"
    "$PY" -m pip install --user --quiet pipx 2>/dev/null \
      || "$PY" -m pip install --user --quiet --break-system-packages pipx \
      || die "could not install pipx. Install it yourself (https://pipx.pypa.io) and run this again."
  fi
  say "installing with pipx"
  "$PY" -m pipx install --force "$SRC"
  "$PY" -m pipx ensurepath >/dev/null 2>&1 || true
fi

say "done. Open a new terminal, then run: tgub --help"
