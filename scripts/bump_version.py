#!/usr/bin/env python3
"""Set, verify, compare, or draft changelog entries for lockstep package versions.

Maintains the PEP 440 version declared across the four ``packages/*/pyproject.toml``
``[project].version`` fields, ``packages/webcompy/src/webcompy/_version.py``, and
all lockstep inter-package dependency/extra pins (``==<version>``). Stdlib-only
repository utility; not part of the framework CLI surface.

Usage:
    python3 scripts/bump_version.py 0.0.14
    python3 scripts/bump_version.py 0.0.14rc1
    python3 scripts/bump_version.py --next patch
    python3 scripts/bump_version.py --next rc
    python3 scripts/bump_version.py --check [--base-ref origin/main]
    python3 scripts/bump_version.py --ephemeral-dev 42
    python3 scripts/bump_version.py --list-changes [--since-tag v0.0.14]
    python3 scripts/bump_version.py --is-prerelease 0.0.14rc1
    python3 scripts/bump_version.py --is-greater 0.0.14 0.0.14rc1
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DISTRIBUTIONS = (
    "webcompy",
    "webcompy-server",
    "webcompy-cli",
    "webcompy-testing",
)
DISTRIBUTION_SET = frozenset(PACKAGE_DISTRIBUTIONS)
PYPROJECT_FILES = [ROOT / "packages" / name / "pyproject.toml" for name in PACKAGE_DISTRIBUTIONS]
VERSION_MODULE = ROOT / "packages" / "webcompy" / "src" / "webcompy" / "_version.py"

_RELEASE_VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:(a|b|rc)([1-9]\d*))?$")
_DEV_VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:(a|b|rc)([1-9]\d*))?(?:\.dev(0|[1-9]\d*))?$")
_STAGE_RANK = {"a": 0, "b": 1, "rc": 2}
_TABLE_HEADER_RE = re.compile(r"(?m)^\[([^\[\]]+)\]\s*(?:#.*)?$")
_PYPROJECT_VERSION_RE = re.compile(r'(?m)^version = "([^"]*)"$')
_MODULE_VERSION_RE = re.compile(r'(?m)^__version__ = "([^"]*)"$')
_DEP_NAME_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)")
_DEP_SPEC_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[A-Za-z0-9._,-]+\])?")
_INTERNAL_PIN_RE = re.compile(
    r'"(webcompy(?:-(?:server|cli|testing))?(?:\[[A-Za-z0-9._,-]+\])?)==([^";]*)(;[^"]*)?"'
)
_CONVENTIONAL_RE = re.compile(r"^([a-z]+)(?:\([^)]+\))?(!)?:\s*(.+)$", re.IGNORECASE)

_CHANGELOG_GROUPS = (
    ("feat", "Added"),
    ("fix", "Fixed"),
    ("perf", "Performance"),
    ("refactor", "Changed"),
    ("docs", "Documentation"),
    ("other", "Maintenance"),
)


@dataclass(frozen=True, slots=True)
class ParsedVersion:
    """Structured PEP 440 release or ephemeral dev version."""

    major: int
    minor: int
    patch: int
    pre_stage: str | None = None
    pre_num: int = 0
    dev_num: int | None = None

    @property
    def is_prerelease(self) -> bool:
        """Return True when the version carries a pre-release or dev suffix."""
        return self.pre_stage is not None or self.dev_num is not None

    @property
    def sort_key(self) -> tuple[int, int, int, int, int, int, int]:
        """Return an exact PEP 440 comparison key."""
        if self.pre_stage is not None:
            stage_rank = _STAGE_RANK[self.pre_stage]
            dev_rank = 0 if self.dev_num is not None else 1
            return (self.major, self.minor, self.patch, stage_rank, self.pre_num, dev_rank, self.dev_num or 0)
        if self.dev_num is not None:
            return (self.major, self.minor, self.patch, -1, 0, 0, self.dev_num)
        return (self.major, self.minor, self.patch, 3, 0, 1, 0)

    def __str__(self) -> str:
        base = f"{self.major}.{self.minor}.{self.patch}"
        if self.pre_stage is not None:
            base = f"{base}{self.pre_stage}{self.pre_num}"
        if self.dev_num is not None:
            base = f"{base}.dev{self.dev_num}"
        return base


def fail(message: str) -> NoReturn:
    """Print an error message to stderr and exit with code 1.

    Args:
        message: Human-readable error description.

    """
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(1)


def parse_version(text: str, *, allow_dev: bool = False) -> ParsedVersion | None:
    """Parse a strict PEP 440 version string.

    Args:
        text: Candidate version string.
        allow_dev: When True, also accept ephemeral ``.devN`` suffixes.

    Returns:
        A :class:`ParsedVersion`, or ``None`` if invalid.

    """
    pattern = _DEV_VERSION_RE if allow_dev else _RELEASE_VERSION_RE
    match = pattern.match(text)
    if match is None:
        return None
    major = int(match.group(1))
    minor = int(match.group(2))
    patch = int(match.group(3))
    pre_stage = match.group(4)
    pre_num = int(match.group(5)) if match.group(5) is not None else 0
    dev_raw = match.group(6) if allow_dev else None
    dev_num = int(dev_raw) if dev_raw is not None else None
    return ParsedVersion(major=major, minor=minor, patch=patch, pre_stage=pre_stage, pre_num=pre_num, dev_num=dev_num)


def compute_next(current: str, part: str) -> str:
    """Compute the next PEP 440 version from a current release version.

    Args:
        current: Valid current release version string.
        part: One of ``major``, ``minor``, ``patch``, ``a``, ``b``, ``rc``.

    Returns:
        The next version string.

    """
    parsed = parse_version(current)
    if parsed is None:
        fail(f"current version {current!r} is not a valid PEP 440 release version")
    if part in ("major", "minor", "patch"):
        if parsed.pre_stage is not None:
            final = f"{parsed.major}.{parsed.minor}.{parsed.patch}"
            fail(
                f"cannot apply --next {part} to pre-release {current}; "
                f"pass an explicit version (such as {final}) or --next {parsed.pre_stage}"
            )
        if part == "major":
            return f"{parsed.major + 1}.0.0"
        if part == "minor":
            return f"{parsed.major}.{parsed.minor + 1}.0"
        return f"{parsed.major}.{parsed.minor}.{parsed.patch + 1}"
    if part in _STAGE_RANK:
        if parsed.pre_stage is None:
            return f"{parsed.major}.{parsed.minor}.{parsed.patch + 1}{part}1"
        if parsed.pre_stage == part:
            return f"{parsed.major}.{parsed.minor}.{parsed.patch}{part}{parsed.pre_num + 1}"
        if _STAGE_RANK[part] > _STAGE_RANK[parsed.pre_stage]:
            return f"{parsed.major}.{parsed.minor}.{parsed.patch}{part}1"
        fail(f"cannot move backwards from {current} to pre-release stage {part!r}")
    fail(f"unsupported increment selector: {part!r}")


def _location(path: Path) -> str:
    return str(path.relative_to(ROOT))


def _normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _strip_marker(req: str) -> str:
    return req.split(";", 1)[0].strip()


def _replace_internal_pins(body: str, version: str) -> str:
    return _INTERNAL_PIN_RE.sub(lambda m: f'"{m.group(1)}=={version}{m.group(3) or ""}"', body)


def _single_match(text: str, pattern: re.Pattern[str]) -> str | None:
    matches = pattern.findall(text)
    if len(matches) != 1:
        return None
    return matches[0]


def _find_table_span(text: str, table_name: str) -> tuple[int, int] | None:
    headers = list(_TABLE_HEADER_RE.finditer(text))
    for index, match in enumerate(headers):
        if match.group(1).strip() == table_name:
            start = match.end()
            end = headers[index + 1].start() if index + 1 < len(headers) else len(text)
            return start, end
    return None


def _iter_internal_requirements(data: dict[str, object]) -> list[tuple[str, str]]:
    project = data.get("project")
    if not isinstance(project, dict):
        return []
    entries: list[tuple[str, str]] = []
    deps = project.get("dependencies", [])
    if isinstance(deps, list):
        for item in deps:
            entries.append(("dependencies", str(item).strip()))
    opt_deps = project.get("optional-dependencies", {})
    if isinstance(opt_deps, dict):
        for group, reqs in opt_deps.items():
            if isinstance(reqs, list):
                for item in reqs:
                    entries.append((f"optional-dependencies.{group}", str(item).strip()))
    internal: list[tuple[str, str]] = []
    for section, req in entries:
        match = _DEP_NAME_RE.match(req)
        if match is not None and _normalize_name(match.group(1)) in DISTRIBUTION_SET:
            internal.append((section, req))
    return internal


def read_tree_versions() -> dict[Path, str | None]:
    """Read the declared version from every package pyproject.toml and _version.py.

    Returns:
        Mapping of file path to version string, or ``None`` when unreadable.

    """
    versions: dict[Path, str | None] = {}
    for path in PYPROJECT_FILES:
        value: str | None = None
        if path.is_file():
            try:
                project: object = tomllib.loads(path.read_text(encoding="utf-8")).get("project")
                raw: object = project.get("version") if isinstance(project, dict) else None
            except tomllib.TOMLDecodeError:
                raw = None
            value = raw if isinstance(raw, str) else None
        versions[path] = value
    module_value: str | None = None
    if VERSION_MODULE.is_file():
        module_value = _single_match(VERSION_MODULE.read_text(encoding="utf-8"), _MODULE_VERSION_RE)
    versions[VERSION_MODULE] = module_value
    return versions


def pin_problems(expected_version: str) -> list[str]:
    """Validate that all inter-package dependencies pin ``==expected_version``.

    Args:
        expected_version: Agreed package version string.

    Returns:
        Human-readable list of lockstep pin mismatches.

    """
    problems: list[str] = []
    for path in PYPROJECT_FILES:
        if not path.is_file():
            continue
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError:
            continue
        for section, req in _iter_internal_requirements(data):
            head = _strip_marker(req)
            match = _DEP_SPEC_RE.match(head)
            if match is None:
                continue
            dep_name = _normalize_name(match.group(1))
            extras = match.group(2) or ""
            expected_req = f"{dep_name}{extras}=={expected_version}"
            if head != expected_req:
                problems.append(f"{_location(path)} [{section}]: expected {expected_req!r}, got {req!r}")
    return problems


def consistency_problems(versions: dict[Path, str | None], *, allow_dev: bool = False) -> tuple[list[str], str | None]:
    """Report presence, format, agreement, and internal-pin violations.

    Args:
        versions: Mapping returned by :func:`read_tree_versions`.
        allow_dev: When True, accept ephemeral ``.devN`` versions.

    Returns:
        Tuple of violation messages and the single agreed version (or ``None``).

    """
    problems: list[str] = []
    for path, value in versions.items():
        if value is None:
            problems.append(f"{_location(path)}: version missing or unreadable")
        elif parse_version(value, allow_dev=allow_dev) is None:
            problems.append(f"{_location(path)}: {value!r} is not a valid PEP 440 release version")
    present = {path: value for path, value in versions.items() if value is not None}
    distinct = sorted(set(present.values()))
    if len(distinct) > 1:
        report = ", ".join(f"{_location(path)}={value}" for path, value in present.items())
        problems.append(f"version locations disagree: {report}")
    current = distinct[0] if len(distinct) == 1 else None
    if current is not None:
        problems.extend(pin_problems(current))
    return problems, current


def read_base_version(ref: str) -> str | None:
    """Read the core distribution version at a git revision.

    Args:
        ref: Git revision reference accepted by ``git show``.

    Returns:
        Version string at ``ref``, or ``None`` if unavailable.

    """
    result = subprocess.run(
        ["git", "show", f"{ref}:packages/webcompy/pyproject.toml"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    try:
        project: object = tomllib.loads(result.stdout).get("project")
        raw: object = project.get("version") if isinstance(project, dict) else None
    except tomllib.TOMLDecodeError:
        return None
    return raw if isinstance(raw, str) else None


def _rewrite_pyproject(path: Path, version: str) -> None:
    text = path.read_text(encoding="utf-8")
    project_span = _find_table_span(text, "project")
    if project_span is None:
        fail(f"{_location(path)}: missing [project] table")
    p_start, p_end = project_span
    project_body = text[p_start:p_end]
    if len(_PYPROJECT_VERSION_RE.findall(project_body)) != 1:
        fail(f"{_location(path)}: expected exactly one version line inside [project]")
    new_project_body = _PYPROJECT_VERSION_RE.sub(f'version = "{version}"', project_body, count=1)
    new_project_body = _replace_internal_pins(new_project_body, version)
    new_text = text[:p_start] + new_project_body + text[p_end:]

    opt_span = _find_table_span(new_text, "project.optional-dependencies")
    if opt_span is not None:
        o_start, o_end = opt_span
        opt_body = new_text[o_start:o_end]
        new_opt_body = _replace_internal_pins(opt_body, version)
        new_text = new_text[:o_start] + new_opt_body + new_text[o_end:]

    try:
        parsed = tomllib.loads(new_text)
    except tomllib.TOMLDecodeError as exc:
        fail(f"{_location(path)}: rewritten TOML is invalid: {exc}")
    project_table = parsed.get("project")
    if not isinstance(project_table, dict) or project_table.get("version") != version:
        fail(f"{_location(path)}: rewritten version verification failed")
    for section, req in _iter_internal_requirements(parsed):
        head = _strip_marker(req)
        match = _DEP_SPEC_RE.match(head)
        assert match is not None
        dep_name = _normalize_name(match.group(1))
        extras = match.group(2) or ""
        if head != f"{dep_name}{extras}=={version}":
            fail(f"{_location(path)} [{section}]: failed to update internal dependency {req!r} to {version}")
    path.write_text(new_text, encoding="utf-8")


def _rewrite_module(path: Path, version: str) -> None:
    text = path.read_text(encoding="utf-8")
    if len(_MODULE_VERSION_RE.findall(text)) != 1:
        fail(f"{_location(path)}: expected exactly one __version__ line")
    new_text = _MODULE_VERSION_RE.sub(f'__version__ = "{version}"', text, count=1)
    if _single_match(new_text, _MODULE_VERSION_RE) != version:
        fail(f"{_location(path)}: version line not applied correctly")
    path.write_text(new_text, encoding="utf-8")


def write_versions(version: str) -> list[Path]:
    """Rewrite every version location and lockstep internal dependency pin.

    Args:
        version: Validated target version string.

    Returns:
        List of rewritten paths.

    """
    written: list[Path] = []
    for path in PYPROJECT_FILES:
        _rewrite_pyproject(path, version)
        written.append(path)
    _rewrite_module(VERSION_MODULE, version)
    written.append(VERSION_MODULE)
    return written


def run_check(base_ref: str | None) -> int:
    """Validate version consistency, internal pins, and optional base increase.

    Args:
        base_ref: Optional git ref whose core version the tree version must exceed.

    Returns:
        Process exit code: 0 when clean, 1 on any violation.

    """
    versions = read_tree_versions()
    problems, current = consistency_problems(versions)
    if base_ref is not None:
        current_parsed = parse_version(current) if current is not None else None
        if current_parsed is None:
            problems.append("cannot compare against base: versions are inconsistent or invalid")
        else:
            base_raw = read_base_version(base_ref)
            base_parsed = parse_version(base_raw) if base_raw is not None else None
            if base_raw is None:
                problems.append(f"cannot read core version at base ref {base_ref!r}")
            elif base_parsed is None:
                problems.append(f"base version {base_raw!r} at {base_ref!r} is not a valid PEP 440 release version")
            elif current_parsed.sort_key <= base_parsed.sort_key:
                problems.append(f"version {current} does not exceed base {base_ref} version {base_raw}")
    for path, value in versions.items():
        print(f"  {_location(path)}: {value if value is not None else 'MISSING'}")
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1
    print(f"OK: all {len(PYPROJECT_FILES) + 1} version locations and internal pins agree at {current}")
    return 0


def run_bump(target: str) -> int:
    """Update all version locations and internal pins to a strictly greater version.

    Args:
        target: Explicit PEP 440 release version to apply.

    Returns:
        Process exit code.

    """
    target_parsed = parse_version(target)
    if target_parsed is None:
        fail(f"{target!r} is not a valid PEP 440 release version (expected X.Y.Z or X.Y.Z[a|b|rc]N)")
    versions = read_tree_versions()
    problems, current = consistency_problems(versions)
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1
    current_parsed = parse_version(current) if current is not None else None
    if current_parsed is None:
        fail("current version locations are inconsistent; run --check for details")
    if target_parsed.sort_key <= current_parsed.sort_key:
        fail(f"new version {target} does not increase current {current}")
    for path in write_versions(target):
        print(f"updated {_location(path)} -> {target}")
    return 0


def run_ephemeral_dev(run_number: str) -> int:
    """Stamp an ephemeral ``<current>.dev<run_number>`` version for TestPyPI dry runs.

    Args:
        run_number: Non-negative integer run identifier.

    Returns:
        Process exit code.

    """
    if not re.fullmatch(r"0|[1-9]\d*", run_number):
        fail(f"invalid --ephemeral-dev run number: {run_number!r}")
    versions = read_tree_versions()
    problems, current = consistency_problems(versions)
    if problems or current is None:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1
    ephemeral = f"{current}.dev{run_number}"
    if parse_version(ephemeral, allow_dev=True) is None:
        fail(f"constructed ephemeral version {ephemeral!r} is invalid")
    write_versions(ephemeral)
    print(ephemeral)
    return 0


def _detect_latest_tag() -> str | None:
    result = subprocess.run(
        ["git", "describe", "--tags", "--abbrev=0", "--match", "v*"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    tag = result.stdout.strip()
    return tag or None


def run_list_changes(since_tag: str | None) -> int:
    """List commits since the previous release tag grouped for CHANGELOG drafting.

    Args:
        since_tag: Explicit git tag or ref lower bound; defaults to latest ``v*`` tag.

    Returns:
        Process exit code.

    """
    resolved_tag = since_tag or _detect_latest_tag()
    rev_range = f"{resolved_tag}..HEAD" if resolved_tag else "HEAD"
    args = ["git", "log", "--no-merges", "--format=%s", rev_range]
    if resolved_tag is None:
        args.extend(["-n", "50"])
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        fail(f"git log failed for {rev_range!r}: {result.stderr.strip()}")
    subjects = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not subjects:
        print(f"No commits found in range {rev_range}.")
        return 0

    grouped: dict[str, list[str]] = {key: [] for key, _ in _CHANGELOG_GROUPS}
    for subject in subjects:
        match = _CONVENTIONAL_RE.match(subject)
        if match is not None:
            commit_type = match.group(1).lower()
            bucket = commit_type if commit_type in grouped else "other"
            grouped[bucket].append(subject)
        else:
            grouped["other"].append(subject)

    header = (
        f"Changes since {resolved_tag}" if resolved_tag else "Recent changes (no v* tag found yet; last 50 commits)"
    )
    print(f"{header} (drafting aid only):")
    for key, heading in _CHANGELOG_GROUPS:
        items = grouped[key]
        if not items:
            continue
        print(f"\n### {heading}\n")
        for item in items:
            print(f"- {item}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point for the version utility.

    Args:
        argv: Optional argument vector override.

    Returns:
        Process exit code.

    """
    parser = argparse.ArgumentParser(
        description="Set, verify, or compare lockstep PEP 440 versions across WebComPy distributions.",
        epilog=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("version", nargs="?", help="explicit PEP 440 release version to set (e.g. 0.0.14 or 0.0.14rc1)")
    parser.add_argument(
        "--next",
        choices=("major", "minor", "patch", "a", "b", "rc"),
        help="increment a version or pre-release component",
    )
    parser.add_argument("--check", action="store_true", help="validate all version locations and pins without writing")
    parser.add_argument("--base-ref", help="git ref whose core version the checked version must exceed (--check only)")
    parser.add_argument(
        "--ephemeral-dev",
        metavar="RUN_NUMBER",
        help="stamp <current>.dev<RUN_NUMBER> across the working tree for TestPyPI dry runs",
    )
    parser.add_argument("--list-changes", action="store_true", help="list categorized changes since the last v* tag")
    parser.add_argument("--since-tag", help="explicit lower-bound tag/ref for --list-changes")
    parser.add_argument("--is-prerelease", metavar="VERSION", help="exit 0 if VERSION is a pre-release, 1 if final")
    parser.add_argument(
        "--is-greater",
        nargs=2,
        metavar=("A", "B"),
        help="exit 0 if PEP 440 version A > B, 1 otherwise",
    )
    args = parser.parse_args(argv)

    if args.base_ref and not args.check:
        parser.error("--base-ref is only valid with --check")
    if args.since_tag and not args.list_changes:
        parser.error("--since-tag is only valid with --list-changes")

    if args.is_prerelease is not None:
        parsed = parse_version(args.is_prerelease, allow_dev=True)
        if parsed is None:
            fail(f"invalid PEP 440 version: {args.is_prerelease!r}")
        return 0 if parsed.is_prerelease else 1

    if args.is_greater is not None:
        left = parse_version(args.is_greater[0], allow_dev=True)
        right = parse_version(args.is_greater[1], allow_dev=True)
        if left is None:
            fail(f"invalid PEP 440 version: {args.is_greater[0]!r}")
        if right is None:
            fail(f"invalid PEP 440 version: {args.is_greater[1]!r}")
        return 0 if left.sort_key > right.sort_key else 1

    if args.ephemeral_dev is not None:
        return run_ephemeral_dev(args.ephemeral_dev)
    if args.list_changes:
        return run_list_changes(args.since_tag)
    if args.check:
        return run_check(args.base_ref)
    if (args.version is None) == (args.next is None):
        parser.error("provide exactly one of an explicit version or --next")

    target = args.version
    if args.next is not None:
        versions = read_tree_versions()
        problems, current = consistency_problems(versions)
        if problems:
            for problem in problems:
                print(f"error: {problem}", file=sys.stderr)
            return 1
        if current is None:
            fail("cannot compute increment: current versions are inconsistent")
        target = compute_next(current, args.next)
    if target is None:
        fail("no target version")
    return run_bump(target)


if __name__ == "__main__":
    raise SystemExit(main())
