#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "================================================================"
echo "  Chat2Local v1.1.0 - 1-Click Auto-Connect Installer"
echo "  (crypto-winter.xyz)"
echo "================================================================"
if ! command -v python3 >/dev/null 2>&1; then
  echo "[Error] Python 3.10+ is required. Install from https://www.python.org/downloads/"
  exit 1
fi
python3 "$SCRIPT_DIR/server/install_host.py" "$@"
