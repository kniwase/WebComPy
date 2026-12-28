#!/usr/bin/env python3
"""Warm the local Pyodide cache used by E2E CDN interception."""

from __future__ import annotations

import argparse
import pathlib

from webcompy_cli._runtime_downloader import download_runtime_assets
from webcompy_server._html import PYODIDE_VERSION


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Warm the Pyodide E2E cache directory.")
    parser.add_argument(
        "--dest",
        default=".tmp/pyodide-e2e-cache",
        help="Destination cache directory (default: .tmp/pyodide-e2e-cache)",
    )
    parser.add_argument(
        "--version",
        default=PYODIDE_VERSION,
        help=f"Pyodide version to cache (default: {PYODIDE_VERSION})",
    )
    parser.add_argument(
        "--print-version",
        action="store_true",
        help="Print the resolved Pyodide version and exit without downloading",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_version:
        print(args.version)
        return 0

    results = download_runtime_assets(args.version, modules_dir=pathlib.Path(args.dest))
    total_bytes = 0
    for rel_path in sorted(results):
        path, _ = results[rel_path]
        total_bytes += path.stat().st_size
        print(f"{rel_path} -> {path}")
    print(
        f"Cached {len(results)} Pyodide runtime asset(s) for version {args.version} "
        f"in {args.dest} ({total_bytes} bytes)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
