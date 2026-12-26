#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

target="$ROOT_DIR/src/webcompy"
if [ -e "$target" ] && [ ! -L "$target" ]; then
  echo "error: $target already exists and is not a symlink; refusing to overwrite" >&2
  exit 1
fi

mkdir -p "$ROOT_DIR/src"
printf '*\n' > "$ROOT_DIR/src/.gitignore"
ln -sfn ../packages/webcompy/src/webcompy "$ROOT_DIR/src/webcompy"

cleanup() {
  rm -f "$ROOT_DIR/src/.gitignore" "$ROOT_DIR/src/webcompy"
  rmdir "$ROOT_DIR/src" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

uv run mutmut "$@"
