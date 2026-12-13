#!/usr/bin/env bash
# Run WebComPy browser test tier inside a real PyScript runtime.
#
# Usage:
#   scripts/run-browser-tests.sh                                   # all browser tests (wheel mode)
#   scripts/run-browser-tests.sh tests/browser/test_dom_browser.py # specific file
#   scripts/run-browser-tests.sh -k signal                         # keyword selector
#   scripts/run-browser-tests.sh --probes                          # only tests/browser/probes/**
#   scripts/run-browser-tests.sh --dual                            # + CPython-vs-PyScript sweep
#   scripts/run-browser-tests.sh --dual --runtime-mode micropython-worker
#
# Environment:
#   WEBCOMPY_BROWSER_SOURCE=1            mount framework sources instead of wheels
#   WEBCOMPY_BROWSER_RUNTIME_MODE        pyodide (default) or micropython-worker
#   WEBCOMPY_BROWSER_SENTINEL_TIMEOUT    readiness timeout in seconds (default 120)
#   WEBCOMPY_BROWSER_STRICT_CONSOLE=1    fail tests that emit console errors
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

export WEBCOMPY_RUN_BROWSER=1

target="tests/browser"
rest=()
has_path=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dual)
      export WEBCOMPY_RUN_DUAL=1
      shift
      ;;
    --probes)
      target="tests/browser/probes"
      shift
      ;;
    --runtime-mode)
      if [ $# -lt 2 ] || [ -z "$2" ]; then
        echo "error: --runtime-mode requires a value (pyodide or micropython-worker)" >&2
        exit 1
      fi
      case "$2" in
        pyodide|micropython-worker)
          export WEBCOMPY_BROWSER_RUNTIME_MODE="$2"
          ;;
        *)
          echo "error: invalid --runtime-mode '$2' (expected pyodide or micropython-worker)" >&2
          exit 1
          ;;
      esac
      shift 2
      ;;
    --runtime-mode=*)
      _mode="${1#--runtime-mode=}"
      case "$_mode" in
        pyodide|micropython-worker)
          export WEBCOMPY_BROWSER_RUNTIME_MODE="$_mode"
          ;;
        *)
          echo "error: invalid --runtime-mode '$_mode' (expected pyodide or micropython-worker)" >&2
          exit 1
          ;;
      esac
      shift
      ;;
    tests/*|/*|*::*)
      has_path=1
      rest+=("$1")
      shift
      ;;
    *)
      rest+=("$1")
      shift
      ;;
  esac
done

if [ "$has_path" -eq 1 ]; then
  exec uv run python -m pytest "${rest[@]}"
fi
exec uv run python -m pytest "$target" "${rest[@]}"
