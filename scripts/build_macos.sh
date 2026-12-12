#!/usr/bin/env bash
# Build the macOS .app bundle and a distributable zip.
# Usage: ./scripts/build_macos.sh [python3]
# Set UNIVERSAL=1 to request a universal2 build (requires a universal2 Python).

set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${1:-python3}"
"$PYTHON" -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ required"'

"$PYTHON" -m pip install --disable-pip-version-check -e '.[desktop]'

args=(--noconfirm --clean packaging/humanizer.spec)
if [ "${UNIVERSAL:-0}" = "1" ]; then
    args+=(--target-arch universal2)
fi
"$PYTHON" -m PyInstaller "${args[@]}"

app="dist/Humanizer Studio.app"
[ -d "$app" ] || { echo "missing $app" >&2; exit 1; }

zip="dist/Humanizer-Studio-macOS.zip"
rm -f "$zip"
ditto -c -k --sequesterRsrc --keepParent "$app" "$zip"

echo "Built $app"
echo "Packaged $zip"
