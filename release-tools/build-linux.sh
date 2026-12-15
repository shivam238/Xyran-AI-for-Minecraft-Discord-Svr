#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PYINSTALLER_BIN="${PYINSTALLER_BIN:-$(command -v pyinstaller || echo "$HOME/.local/bin/pyinstaller")}"
if [ ! -x "$PYINSTALLER_BIN" ]; then
  echo "PyInstaller not found. Install pyinstaller or set PYINSTALLER_BIN." >&2
  exit 1
fi

for f in dist/worker.mjs dist/XyranBridge.jar dist/XyranSharing.jar; do
  if [ ! -f "$f" ]; then
    echo "Missing required build artifact: $f" >&2
    exit 1
  fi
done

WORK="$ROOT/.build/pyinstaller"
STAGE="$ROOT/.build/pyinstaller-stage"
rm -rf "$WORK" "$STAGE"
mkdir -p "$WORK" "$STAGE/dist" "$STAGE/deployment" "$STAGE/updater" "$STAGE/compatibility" "$STAGE/installer/assets"
cp -r "$ROOT/installer/assets/." "$STAGE/installer/assets/"

cp dist/worker.mjs dist/XyranBridge.jar dist/XyranSharing.jar "$STAGE/dist/"
cp deployment/controller.py deployment/preset.json deployment/protection.json "$STAGE/deployment/"
touch "$STAGE/deployment/__init__.py"
cp updater/release.py "$STAGE/updater/"
touch "$STAGE/updater/__init__.py"
cp -r compatibility/*.py compatibility/versions.json compatibility/dependencies compatibility/test-matrix "$STAGE/compatibility/"

"$PYINSTALLER_BIN" \
  --noconfirm \
  --clean \
  --onefile \
  --windowed \
  --name Xyran-Setup-linux-x64 \
  --workpath "$WORK/setup" \
  --specpath "$WORK" \
  --distpath "$ROOT/dist" \
  --paths "$STAGE" \
  --paths "$ROOT" \
  --add-data "$STAGE/deployment:deployment" \
  --add-data "$STAGE/updater:updater" \
  --add-data "$STAGE/compatibility:compatibility" \
  --add-data "$STAGE/installer/assets:installer/assets" \
  --add-data "$STAGE/dist:dist" \
  --hidden-import yaml \
  --hidden-import cryptography \
  --hidden-import deployment.controller \
  --hidden-import updater.release \
  --collect-submodules compatibility \
  --collect-submodules installer \
  "$ROOT/installer/app.py"

rm -rf "$WORK" "$STAGE"

(
  cd "$ROOT/dist"
  : > SHA256SUMS
  for art in $(ls -1 | sort); do
    if [ -f "$art" ] && [ "$art" != "SHA256SUMS" ] && [[ "$art" != *.sig ]]; then
      sha256sum "$art" >> SHA256SUMS
    fi
  done
  sha256sum -c SHA256SUMS
)

echo "Built Linux x64 binaries in dist/"
