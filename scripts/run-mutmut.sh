#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

mkdir -p "$ROOT_DIR/src"
ln -sfn ../packages/webcompy/src/webcompy "$ROOT_DIR/src/webcompy"
ln -sfn ../packages/webcompy-data/src/webcompy_data "$ROOT_DIR/src/webcompy_data"

cleanup() {
  rm -f "$ROOT_DIR/src/webcompy" "$ROOT_DIR/src/webcompy_data"
  rmdir "$ROOT_DIR/src" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

uv run mutmut "$@"
