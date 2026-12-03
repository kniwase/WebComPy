#!/usr/bin/env python3
"""Validate and extract a version section from CHANGELOG.md.

Exit code 0 when a unique ``## [<version>]`` section with meaningful body
content exists (printed to stdout or written via ``--output``); exit code 1
when the section is absent, duplicated, empty/subheading-only, or (under
``--strict``) missing a valid `` - YYYY-MM-DD`` date suffix.

Usage:
    python3 scripts/changelog_section.py 0.0.14 --strict
    python3 scripts/changelog_section.py 0.0.14 --output .tmp/release-notes.md
    python3 scripts/changelog_section.py 0.0.14 --file path/to/CHANGELOG.md
"""

from __future__ import annotations

import argparse
import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CHANGELOG = ROOT / "CHANGELOG.md"

_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_LEVEL2_RE = re.compile(r"^## \[([^\]]+)\](.*)$")
_STRICT_DATE_RE = re.compile(r"^ - (\d{4})-(\d{2})-(\d{2})\s*$")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_SUBHEADING_RE = re.compile(r"^#{3,6}\s+.*$")


def _is_valid_date_suffix(suffix: str) -> bool:
    match = _STRICT_DATE_RE.match(suffix)
    if match is None:
        return False
    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
    try:
        datetime.date(year, month, day)
    except ValueError:
        return False
    return True


def _has_meaningful_content(body: str) -> bool:
    without_comments = _HTML_COMMENT_RE.sub("", body)
    for line in without_comments.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if _SUBHEADING_RE.match(stripped):
            continue
        return True
    return False


def find_section(text: str, version: str, *, strict: bool = False) -> tuple[str | None, str | None]:
    """Extract and validate the changelog section body for a version.

    Args:
        text: Full changelog markdown content.
        version: Target version string without a leading ``v``.
        strict: When True, require a valid `` - YYYY-MM-DD`` heading suffix.

    Returns:
        Tuple ``(body, error)``. On success ``body`` ends with a newline and
        ``error`` is ``None``; on failure ``body`` is ``None`` and ``error``
        explains the violation.

    """
    lines = text.splitlines()
    matches: list[tuple[int, str, list[str]]] = []
    in_fence: str | None = None
    current_index: int | None = None

    for line_no, line in enumerate(lines, start=1):
        fence_match = _FENCE_RE.match(line)
        if fence_match is not None:
            marker = fence_match.group(1)
            if in_fence is None:
                in_fence = marker[0] * len(marker)
            elif line.lstrip().startswith(in_fence[0] * len(in_fence)):
                in_fence = None
            if current_index is not None:
                matches[current_index][2].append(line)
            continue

        if in_fence is None and line.startswith("## "):
            current_index = None
            heading_match = _LEVEL2_RE.match(line)
            if heading_match is not None and heading_match.group(1) == version:
                matches.append((line_no, heading_match.group(2), []))
                current_index = len(matches) - 1
            continue

        if current_index is not None:
            matches[current_index][2].append(line)

    if not matches:
        return None, f"no '## [{version}]' section found"
    if len(matches) > 1:
        line_numbers = ", ".join(str(item[0]) for item in matches)
        return None, f"duplicate '## [{version}]' sections found at lines {line_numbers}"

    line_no, suffix, body_lines = matches[0]
    if strict and not _is_valid_date_suffix(suffix):
        return None, f"line {line_no}: heading '## [{version}]{suffix}' must match '## [{version}] - YYYY-MM-DD'"

    body = "\n".join(body_lines).strip()
    if not body or not _has_meaningful_content(body):
        return None, f"line {line_no}: '## [{version}]' section has no substantive content"
    return body + "\n", None


def main(argv: list[str] | None = None) -> int:
    """Entry point for the changelog section validator and extractor.

    Args:
        argv: Optional argument vector override.

    Returns:
        Process exit code: 0 on valid section, 1 on error.

    """
    parser = argparse.ArgumentParser(description="Validate and print the CHANGELOG.md section body for a version.")
    parser.add_argument("version", help="PEP 440 version whose section to extract (without leading v)")
    parser.add_argument(
        "--file", type=Path, default=DEFAULT_CHANGELOG, help="changelog file path (default: repo CHANGELOG.md)"
    )
    parser.add_argument("--strict", action="store_true", help="require valid ' - YYYY-MM-DD' date suffix on heading")
    parser.add_argument("--output", type=Path, help="write the section body to this file instead of stdout")
    args = parser.parse_args(argv)

    if not args.file.is_file():
        print(f"error: {args.file} not found", file=sys.stderr)
        return 1
    body, error = find_section(args.file.read_text(encoding="utf-8"), args.version, strict=args.strict)
    if body is None:
        print(f"error: {args.file}: {error}", file=sys.stderr)
        return 1
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(body, encoding="utf-8")
    else:
        sys.stdout.write(body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
