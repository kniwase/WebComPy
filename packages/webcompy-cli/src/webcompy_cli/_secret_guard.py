"""Fail-closed CLI secret and credential file guard for browser-packaged paths."""

from __future__ import annotations

import fnmatch
import os
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Final

from webcompy.exception import WebComPyException
from webcompy_cli._exception import WebComPyCliException

DEFAULT_FORBIDDEN_SECRET_PATTERNS: Final[tuple[str, ...]] = (
    "connections.toml",
    ".webcompy/**",
    ".env",
    ".env.*",
    "*.p8",
    "*.pem",
    "*.key",
    "*.pfx",
    "*.p12",
    "*credentials*.json",
)
"""Default file path patterns rejected from browser-packaged artifacts."""

_PRUNED_DIR_NAMES: Final[frozenset[str]] = frozenset(
    {"__pycache__", ".git", ".venv", "venv", ".webcompy_modules", ".webcompy-build"}
)
_FORBIDDEN_KEY_SUFFIXES: Final[tuple[str, ...]] = (".p8", ".pem", ".key", ".pfx", ".p12")


def _normalize_rel(rel_posix: str) -> str:
    return rel_posix.replace("\\", "/").lstrip("/")


def _matches_allow_pattern(rel_posix: str, pattern: str) -> bool:
    norm_rel = _normalize_rel(rel_posix)
    norm_pat = _normalize_rel(pattern)
    if not norm_pat:
        return False
    if norm_rel == norm_pat:
        return True
    if norm_pat.endswith("/**"):
        prefix = norm_pat[:-3].strip("/")
        if norm_rel == prefix or norm_rel.startswith(prefix + "/"):
            return True
    if norm_pat.startswith("**/"):
        suffix = norm_pat[3:]
        if fnmatch.fnmatchcase(norm_rel, suffix) or fnmatch.fnmatchcase(norm_rel.rsplit("/", 1)[-1], suffix):
            return True
        if "/" in suffix:
            parts = norm_rel.split("/")
            for i in range(1, len(parts)):
                if fnmatch.fnmatchcase("/".join(parts[i:]), suffix):
                    return True
    return fnmatch.fnmatchcase(norm_rel, norm_pat)


def adapt_allow_patterns_for_subdir(
    allow_patterns: Sequence[str],
    app_package_path: Path,
    subdir: Path,
) -> tuple[str, ...]:
    """Adapt ``allow_secret_like_files`` patterns for a subdirectory inside ``app_package_path``.

    Preserves all original patterns and, when ``subdir`` resides beneath
    ``app_package_path``, also strips the leading ``<subdir_rel>/`` prefix from
    matching patterns so an allow-list entry like
    ``"static/fixtures/mock_credentials.json"`` applies consistently when
    scanning ``static_files_dir`` directly.

    Args:
        allow_patterns: Original ``WebComPyBuildConfig.allow_secret_like_files``.
        app_package_path: Application package root directory.
        subdir: Target subdirectory (e.g. ``static_files_dir``).

    Returns:
        Deduplicated tuple of patterns suitable for scanning ``subdir``.

    """
    if not allow_patterns:
        return ()
    adapted: list[str] = list(allow_patterns)
    try:
        rel_prefix = subdir.resolve().relative_to(app_package_path.resolve()).as_posix().strip("/")
    except ValueError:
        return tuple(dict.fromkeys(adapted))
    if rel_prefix and rel_prefix != ".":
        prefix_slash = rel_prefix + "/"
        for pat in allow_patterns:
            norm_pat = _normalize_rel(pat)
            if norm_pat.startswith(prefix_slash):
                stripped = norm_pat[len(prefix_slash) :]
                if stripped:
                    adapted.append(stripped)
    return tuple(dict.fromkeys(adapted))


def is_forbidden_secret_path(
    rel_posix: str,
    *,
    allow_patterns: Sequence[str] = (),
    strip_top_dir: bool = False,
) -> bool:
    """Return whether ``rel_posix`` matches a forbidden secret or credential pattern.

    Args:
        rel_posix: POSIX-relative file path to inspect.
        allow_patterns: Optional pinpoint opt-out patterns from
            ``WebComPyBuildConfig.allow_secret_like_files``.
        strip_top_dir: When ``True``, also evaluate ``allow_patterns`` against
            ``rel_posix`` with its leading package directory segment removed
            (used for wheel/zip archive paths).

    Returns:
        ``True`` if ``rel_posix`` is forbidden and not explicitly allow-listed.

    """
    norm_rel = _normalize_rel(rel_posix)
    if not norm_rel:
        return False
    candidates = [norm_rel]
    if strip_top_dir and "/" in norm_rel:
        candidates.append(norm_rel.split("/", 1)[1])
    for pattern in allow_patterns:
        if any(_matches_allow_pattern(cand, pattern) for cand in candidates):
            return False

    parts = norm_rel.split("/")
    basename = parts[-1]
    lower_name = basename.lower()
    if lower_name == "connections.toml":
        return True
    if any(part.lower() == ".webcompy" for part in parts[:-1]):
        return True
    if lower_name == ".env" or lower_name.startswith(".env."):
        return True
    if lower_name.endswith(_FORBIDDEN_KEY_SUFFIXES):
        return True
    return "credentials" in lower_name and lower_name.endswith(".json")


def _is_pruned_dir(dir_name: str, rel_posix: str, extra_excluded_prefixes: tuple[str, ...]) -> bool:
    if dir_name in _PRUNED_DIR_NAMES:
        return True
    if dir_name.startswith(".staging-") or (dir_name.startswith(".") and ".staging-" in dir_name):
        return True
    return any(rel_posix == prefix or rel_posix.startswith(prefix + "/") for prefix in extra_excluded_prefixes)


def scan_directory_for_secrets(
    root: Path,
    *,
    label: str,
    allow_patterns: Sequence[str] = (),
    extra_excluded_prefixes: tuple[str, ...] = (),
) -> list[str]:
    """Walk ``root`` and return formatted findings for any forbidden secret files.

    Prunes non-shipped directories (``.venv``, ``venv``, ``.git``,
    ``__pycache__``, ``.webcompy_modules``, ``.webcompy-build``,
    ``.staging-*``, and configured build output prefixes).

    Args:
        root: Directory to scan recursively.
        label: Human-readable root label included in findings (e.g.
            ``"app_package_path"`` or ``"worker:chart"``).
        allow_patterns: Pinpoint opt-out patterns from
            ``WebComPyBuildConfig.allow_secret_like_files``.
        extra_excluded_prefixes: Additional relative directory prefixes beneath
            ``root`` to prune (such as ``dist`` or ``prebuild_dir``).

    Returns:
        Sorted list of ``"<label>:<rel_posix>"`` violation strings.

    """
    if not root.is_dir():
        return []
    violations: list[str] = []
    root_resolved = root.resolve()
    for current_root, dirs, files in os.walk(root_resolved):
        current_path = Path(current_root)
        kept_dirs: list[str] = []
        for d in sorted(dirs):
            dir_rel = (current_path / d).relative_to(root_resolved).as_posix()
            if not _is_pruned_dir(d, dir_rel, extra_excluded_prefixes):
                kept_dirs.append(d)
        dirs[:] = kept_dirs
        for filename in sorted(files):
            file_rel = (current_path / filename).relative_to(root_resolved).as_posix()
            if is_forbidden_secret_path(file_rel, allow_patterns=allow_patterns):
                violations.append(f"{label}: {file_rel}")
    return violations


def scan_paths_for_secrets(
    rel_paths: Iterable[str],
    *,
    label: str,
    allow_patterns: Sequence[str] = (),
    strip_top_dir: bool = False,
) -> list[str]:
    """Scan an iterable of POSIX-relative paths for forbidden secret patterns.

    Args:
        rel_paths: Relative paths to inspect.
        label: Human-readable label for violation reporting.
        allow_patterns: Pinpoint opt-out patterns.
        strip_top_dir: Whether to also match ``allow_patterns`` after stripping
            the first path component.

    Returns:
        Sorted list of violation strings.

    """
    violations: list[str] = []
    for rel in sorted(rel_paths):
        norm = _normalize_rel(rel)
        if is_forbidden_secret_path(norm, allow_patterns=allow_patterns, strip_top_dir=strip_top_dir):
            violations.append(f"{label}: {norm}")
    return violations


def _format_secret_error(violations: Sequence[str]) -> str:
    bullet_lines = "\n".join(f"  - {item}" for item in violations)
    return (
        "Forbidden secret or credential file(s) detected in browser-packaged directory or archive:\n"
        f"{bullet_lines}\n"
        "Move server secrets outside browser-packaged directories (for example, to the project root "
        "outside app_package_path or environment variables), or add intentional non-secret test "
        "fixtures to WebComPyBuildConfig.allow_secret_like_files."
    )


def assert_no_forbidden_secrets(violations: Sequence[str]) -> None:
    """Raise :class:`WebComPyCliException` when any secret guard violation exists.

    Args:
        violations: Violation strings collected by secret scanners.

    Raises:
        WebComPyCliException: If ``violations`` is non-empty.

    """
    if violations:
        raise WebComPyCliException(_format_secret_error(violations))


def assert_no_forbidden_archive_paths(
    archive_paths: Iterable[str],
    *,
    allow_patterns: Sequence[str] = (),
) -> None:
    """Validate wheel/zip archive member paths fail-closed before writing.

    Args:
        archive_paths: Archive member POSIX paths about to be written.
        allow_patterns: Pinpoint opt-out patterns from
            ``WebComPyBuildConfig.allow_secret_like_files``.

    Raises:
        WebComPyException: If any archive path matches a forbidden secret
            pattern and is not allow-listed.

    """
    violations = scan_paths_for_secrets(
        archive_paths,
        label="archive",
        allow_patterns=allow_patterns,
        strip_top_dir=True,
    )
    if violations:
        raise WebComPyException(_format_secret_error(violations))


__all__ = [
    "DEFAULT_FORBIDDEN_SECRET_PATTERNS",
    "adapt_allow_patterns_for_subdir",
    "assert_no_forbidden_archive_paths",
    "assert_no_forbidden_secrets",
    "is_forbidden_secret_path",
    "scan_directory_for_secrets",
    "scan_paths_for_secrets",
]
