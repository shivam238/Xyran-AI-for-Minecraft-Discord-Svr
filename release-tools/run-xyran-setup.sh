#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

find_python() {
  for bin in python3 python; do
    if command -v "$bin" >/dev/null 2>&1; then
      if "$bin" -c "import sys; assert sys.version_info >= (3, 10)" >/dev/null 2>&1; then
        echo "$bin"
        return 0
      fi
    fi
  done
  return 1
}

install_pkg_hint() {
  if command -v apt-get >/dev/null 2>&1; then
    echo "sudo apt-get update && sudo apt-get install -y python3 python3-tk python3-venv python3-pip"
  elif command -v dnf >/dev/null 2>&1; then
    echo "sudo dnf install -y python3 python3-tkinter python3-pip"
  elif command -v pacman >/dev/null 2>&1; then
    echo "sudo pacman -S --needed python tk"
  elif command -v zypper >/dev/null 2>&1; then
    echo "sudo zypper install -y python3 python3-tk python3-pip"
  else
    echo "Install Python 3.10+, Tkinter, and python3-venv using your distribution package manager."
  fi
}

PY_BIN="$(find_python || true)"
if [ -z "$PY_BIN" ] || ! "$PY_BIN" -c "import tkinter, venv, ensurepip" >/dev/null 2>&1; then
  HINT="$(install_pkg_hint)"
  echo "Python 3.10+, Tkinter, or venv support is missing on this system."
  echo "Suggested install command: $HINT"
  if [ -t 0 ] && command -v sudo >/dev/null 2>&1; then
    read -r -p "Install required system Python packages now? [Y/n] " ans
    if [ -z "$ans" ] || [ "$ans" = "y" ] || [ "$ans" = "Y" ]; then
      sh -c "$HINT"
      PY_BIN="$(find_python || true)"
    fi
  fi
fi

if [ -z "$PY_BIN" ] || ! "$PY_BIN" -c "import tkinter" >/dev/null 2>&1; then
  echo "ERROR: Python 3.10+ with Tkinter is required to launch Xyran AI Setup." >&2
  echo "Run: $(install_pkg_hint)" >&2
  exit 1
fi

VENV_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/xyran/venv"
VENV_PY="$VENV_DIR/bin/python"

if [ ! -x "$VENV_PY" ]; then
  echo "Creating isolated Python environment in $VENV_DIR..."
  "$PY_BIN" -m venv "$VENV_DIR"
fi

if ! "$VENV_PY" -c "import tkinter, yaml, cryptography" >/dev/null 2>&1; then
  echo "Installing Python dependencies (PyYAML, cryptography)..."
  "$VENV_PY" -m pip install --disable-pip-version-check --quiet pyyaml==6.0.2 cryptography==44.0.0
fi

exec "$VENV_PY" "$DIR/installer/app.py" "$@"
