#!/usr/bin/env bash
set -euo pipefail

# Pull freshly baked 3D GPU assets (models/3d/ + continent panorama PNGs) from a running Google Colab tunnel.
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

echo "[1/4] Checking Colab GPU worker health at $URL/health ..."
curl -fsSL "${AUTH_ARGS[@]}" "$URL/health"
echo ""

echo "[2/4] Downloading baked 3D + continent panorama bundle from $URL/bundle.tar.gz ..."
TMP_TAR="$(mktemp /tmp/meridian-models-3d.XXXXXX.tar.gz)"
TMP_EXTRACT="$(mktemp -d /tmp/meridian-extract.XXXXXX)"
trap 'rm -rf "$TMP_TAR" "$TMP_EXTRACT"' EXIT
curl -fsSL "${AUTH_ARGS[@]}" -o "$TMP_TAR" "$URL/bundle.tar.gz"

echo "[3/4] Extracting models/3d/ into $TARGET_DIR/3d ..."
mkdir -p "$TARGET_DIR"
tar -xzf "$TMP_TAR" -C "$TMP_EXTRACT"
if [[ -d "$TMP_EXTRACT/3d" ]]; then
  rm -rf "$TARGET_DIR/3d"
  cp -a "$TMP_EXTRACT/3d" "$TARGET_DIR/3d"
fi

echo "[4/4] Syncing any Cycles-rendered continent panoramas into public/assets/biomes & assets/biomes ..."
if [[ -d "$TMP_EXTRACT/biomes_png" ]]; then
  mkdir -p "$REPO_ROOT/public/assets/biomes" "$REPO_ROOT/assets/biomes"
  cp -f "$TMP_EXTRACT/biomes_png/"*.png "$REPO_ROOT/public/assets/biomes/" 2>/dev/null || true
  cp -f "$TMP_EXTRACT/biomes_png/"*.png "$REPO_ROOT/assets/biomes/" 2>/dev/null || true
fi

echo "Done! Current models/3d/manifest.json:"
cat "$TARGET_DIR/3d/manifest.json"
