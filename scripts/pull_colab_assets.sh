#!/usr/bin/env bash
set -euo pipefail

# Pull freshly baked 3D GPU assets (models/3d/) from a running Google Colab tunnel.
# Usage:
#   bash scripts/pull_colab_assets.sh https://your-tunnel.trycloudflare.com [OPTIONAL_BEARER_TOKEN]

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <COLAB_TUNNEL_URL> [OPTIONAL_TOKEN]" >&2
  exit 1
fi

URL="${1%/}"
TOKEN="${2:-}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
TARGET_DIR="$REPO_ROOT/models"

AUTH_ARGS=()
if [[ -n "$TOKEN" ]]; then
  AUTH_ARGS=(-H "Authorization: Bearer $TOKEN")
fi

echo "[1/3] Checking Colab GPU worker health at $URL/health ..."
curl -fsSL "${AUTH_ARGS[@]}" "$URL/health"
echo ""

echo "[2/3] Downloading baked 3D bundle from $URL/bundle.tar.gz ..."
TMP_TAR="$(mktemp /tmp/meridian-models-3d.XXXXXX.tar.gz)"
trap 'rm -f "$TMP_TAR"' EXIT
curl -fsSL "${AUTH_ARGS[@]}" -o "$TMP_TAR" "$URL/bundle.tar.gz"

echo "[3/3] Extracting into $TARGET_DIR/3d ..."
mkdir -p "$TARGET_DIR"
tar -xzf "$TMP_TAR" -C "$TARGET_DIR"

echo "Done! Current models/3d/manifest.json:"
cat "$TARGET_DIR/3d/manifest.json"
