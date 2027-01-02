"""Internal helpers for zero-config single-script execution and generation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from webcompy_cli.config._build_config import WebComPyBuildConfig

SCRIPT_PACKAGE_NAME = "_wc_script_app"


@dataclass(frozen=True)
class Pep723Config:
    """Validated ``[tool.webcompy]`` settings from a PEP 723 script block."""

    dist: str | None = None
    out: str | None = None
    single_file: bool | None = None
    port: int | None = None
    serve_all_deps: bool | None = None
    wasm_serving: Literal["cdn", "local"] | None = None
    runtime_serving: Literal["cdn", "local"] | None = None
    standalone: bool | None = None
    wheel_mode: Literal["bundled", "split"] | None = None


@dataclass(frozen=True)
class Pep723Metadata:
    """Parsed metadata extracted from a PEP 723 ``# /// script`` block."""

    dependencies: tuple[str, ...] = ()
    config: Pep723Config = field(default_factory=Pep723Config)


@dataclass(frozen=True)
class ScriptStaging:
    """Filesystem locations for a staged single-script virtual package."""

    script_path: Path
    target_attr: str | None
    staging_root: Path
    package_dir: Path
    user_script_path: Path
    app_wrapper_path: Path
    lockfile_path: Path
    modules_dir: Path


@dataclass(frozen=True)
class ResolvedOutputTarget:
    """Resolved output path and mode for single-script generation."""

    mode: Literal["file", "dir"]
    path: Path


def parse_script_target(raw: str) -> tuple[Path, str | None]:
    """Split and validate a single-script target specification."""
    raise NotImplementedError


def parse_pep723_metadata(source: str, script_path: Path) -> Pep723Metadata:
    """Parse PEP 723 ``# /// script`` dependencies and ``[tool.webcompy]`` config."""
    raise NotImplementedError


def resolve_script_dependencies(
    pep723_deps: Sequence[str],
    cli_deps: Sequence[str] | None = None,
) -> list[str]:
    """Merge, deduplicate, and strip host packages from script dependencies."""
    raise NotImplementedError


def resolve_script_cache_dir() -> Path:
    """Return the platform-appropriate user cache directory for single scripts."""
    raise NotImplementedError


def create_script_staging(script_path: Path, target_attr: str | None = None) -> ScriptStaging:
    """Create an isolated temporary virtual package staging the user script."""
    raise NotImplementedError


def refresh_script_staging(staging: ScriptStaging) -> None:
    """Refresh the staged copy of the user script and clear stale bytecode."""
    raise NotImplementedError


def cleanup_script_staging(staging: ScriptStaging) -> None:
    """Remove the temporary staging directory for a single script."""
    raise NotImplementedError


def validate_safe_dist_dir(dist_dir: Path) -> None:
    """Reject directory output targets that match CWD, an ancestor, or root."""
    raise NotImplementedError


def resolve_script_output_target(
    script_path: Path,
    *,
    pep723_config: Pep723Config,
    cli_args: Mapping[str, Any],
    single_file: bool,
) -> ResolvedOutputTarget:
    """Resolve the output path and mode for single-script generation."""
    raise NotImplementedError


def load_staged_build_config(
    staging: ScriptStaging,
    *,
    pep723: Pep723Metadata,
    cli_args: Mapping[str, Any],
    locked_port: int | None = None,
) -> tuple[WebComPyBuildConfig, ResolvedOutputTarget]:
    """Import the staged script app and construct its build configuration."""
    raise NotImplementedError
