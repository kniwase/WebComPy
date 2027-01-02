"""Internal helpers for zero-config single-script execution and generation."""

from __future__ import annotations

import importlib
import os
import re
import shutil
import sys
import tempfile
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, cast

from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._lockfile import LOCKFILE_NAME, _norm_pkg_name
from webcompy_cli._lockfile_sync import _parse_dependency_name
from webcompy_cli.config._build_config import WebComPyBuildConfig
from webcompy_cli.config._server_config import WebComPyServerConfig

SCRIPT_PACKAGE_NAME = "_wc_script_app"

_HOST_PACKAGES: frozenset[str] = frozenset(
    {
        _norm_pkg_name("webcompy"),
        _norm_pkg_name("webcompy-cli"),
        _norm_pkg_name("webcompy-server"),
        _norm_pkg_name("webcompy-testing"),
    }
)

_PEP723_BLOCK_RE = re.compile(r"(?m)^# /// (?P<type>[a-zA-Z0-9-]+)$\s(?P<content>(^#(| .*)$\s)+)^# ///$")

_SUPPORTED_TOOL_KEYS: frozenset[str] = frozenset(
    {
        "dist",
        "out",
        "single_file",
        "port",
        "serve_all_deps",
        "wasm_serving",
        "runtime_serving",
        "standalone",
        "wheel_mode",
    }
)

_SERVING_MODES: frozenset[str] = frozenset({"cdn", "local"})
_WHEEL_MODES: frozenset[str] = frozenset({"bundled", "split"})

_APP_WRAPPER_TEMPLATE = """from webcompy.app import WebComPyApp
from webcompy.components import ComponentGenerator

from . import _user_script

_TARGET_ATTR: str | None = {target_attr_literal}


def _is_defined_in_user_script(obj: object) -> bool:
    if not isinstance(obj, ComponentGenerator):
        return False
    setup_fn = getattr(obj, "_component_def", None)
    return getattr(setup_fn, "__module__", None) == _user_script.__name__


def _resolve_app() -> WebComPyApp:
    if _TARGET_ATTR is not None:
        if not hasattr(_user_script, _TARGET_ATTR):
            raise RuntimeError(
                f"Attribute '{{_TARGET_ATTR}}' was not found in the script."
            )
        target = getattr(_user_script, _TARGET_ATTR)
        if isinstance(target, WebComPyApp):
            return target
        if isinstance(target, ComponentGenerator):
            return WebComPyApp(root_component=target)
        raise RuntimeError(
            f"Attribute '{{_TARGET_ATTR}}' must be a WebComPyApp or ComponentGenerator."
        )
    explicit_app = getattr(_user_script, "app", None)
    if isinstance(explicit_app, WebComPyApp):
        return explicit_app
    candidates = [
        (name, value)
        for name, value in vars(_user_script).items()
        if not name.startswith("_") and _is_defined_in_user_script(value)
    ]
    if len(candidates) == 1:
        return WebComPyApp(root_component=candidates[0][1])
    if not candidates:
        raise RuntimeError(
            "No WebComPyApp ('app') or component (@define_flow_component / @define_component) found in script."
        )
    names = ", ".join(name for name, _ in candidates)
    raise RuntimeError(
        f"Multiple components found in script ({{names}}). Specify '<script.py>:<name>' or define 'app = WebComPyApp(...)'."
    )


app = _resolve_app()
"""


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


def _require_non_empty_str(table: Mapping[str, Any], key: str, script_path: Path) -> str | None:
    if key not in table:
        return None
    val = table[key]
    if not isinstance(val, str) or not val.strip():
        raise WebComPyCliException(f"Invalid [tool.webcompy].{key} in {script_path}: expected a non-empty string.")
    return val.strip()


def _require_bool(table: Mapping[str, Any], key: str, script_path: Path) -> bool | None:
    if key not in table:
        return None
    val = table[key]
    if not isinstance(val, bool):
        raise WebComPyCliException(f"Invalid [tool.webcompy].{key} in {script_path}: expected a boolean.")
    return val


def _require_choice(
    table: Mapping[str, Any],
    key: str,
    allowed: frozenset[str],
    script_path: Path,
) -> str | None:
    if key not in table:
        return None
    val = table[key]
    if not isinstance(val, str) or val not in allowed:
        options = ", ".join(sorted(repr(item) for item in allowed))
        raise WebComPyCliException(f"Invalid [tool.webcompy].{key} in {script_path}: expected one of {options}.")
    return val


def _require_port(table: Mapping[str, Any], script_path: Path) -> int | None:
    if "port" not in table:
        return None
    val = table["port"]
    if isinstance(val, bool) or not isinstance(val, int) or not (1 <= val <= 65535):
        raise WebComPyCliException(
            f"Invalid [tool.webcompy].port in {script_path}: expected an integer between 1 and 65535."
        )
    return val


def parse_script_target(raw: str) -> tuple[Path, str | None]:
    """Split and validate a single-script target specification.

    Args:
        raw: Script target string formatted as ``<script.py>`` or
            ``<script.py>:<attr>``. Windows drive letters are preserved.

    Returns:
        Tuple of the resolved script path and optional attribute name.

    Raises:
        WebComPyCliException: If the target path is empty, missing, not a
            ``.py`` file, or specifies an invalid attribute name.

    """
    if not raw or not raw.strip():
        raise WebComPyCliException("Script target must not be empty.")
    text = raw.strip()
    split_idx = text.rfind(".py:")
    if split_idx != -1:
        path_str = text[: split_idx + 3]
        attr_str: str | None = text[split_idx + 4 :]
        if not attr_str or not attr_str.isidentifier():
            raise WebComPyCliException(f"Invalid attribute name in script target {raw!r}: {attr_str!r}.")
    elif text.endswith(":"):
        raise WebComPyCliException(f"Missing attribute name after ':' in script target {raw!r}.")
    else:
        path_str = text
        attr_str = None

    script_path = Path(path_str)
    if script_path.suffix.lower() != ".py":
        raise WebComPyCliException(f"Script target must be a .py file: {path_str!r}.")
    if not script_path.exists():
        raise WebComPyCliException(f"Script file not found: {path_str!r}.")
    if not script_path.is_file():
        raise WebComPyCliException(f"Script target is not a file: {path_str!r}.")
    return script_path.resolve(), attr_str


def parse_pep723_metadata(source: str, script_path: Path) -> Pep723Metadata:
    """Parse PEP 723 ``# /// script`` dependencies and ``[tool.webcompy]`` config.

    Args:
        source: Full Python source text of the script.
        script_path: Path to the script, used in error messages.

    Returns:
        Parsed PEP 723 dependencies and validated ``[tool.webcompy]`` settings.

    Raises:
        WebComPyCliException: If multiple ``script`` blocks exist, TOML is
            malformed, ``dependencies`` is not a list of strings, or
            ``[tool.webcompy]`` contains unknown keys, invalid types, or both
            ``out`` and ``dist``.

    """
    normalized = source.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"

    matches = [m for m in _PEP723_BLOCK_RE.finditer(normalized) if m.group("type") == "script"]
    if not matches:
        return Pep723Metadata()
    if len(matches) > 1:
        raise WebComPyCliException(f"Multiple PEP 723 '# /// script' blocks found in {script_path}.")

    raw_content = matches[0].group("content")
    toml_lines = [line[2:] if line.startswith("# ") else line[1:] for line in raw_content.splitlines()]
    toml_text = "\n".join(toml_lines)
    try:
        parsed = tomllib.loads(toml_text)
    except tomllib.TOMLDecodeError as exc:
        raise WebComPyCliException(f"Invalid TOML in PEP 723 script block in {script_path}: {exc}") from exc

    raw_deps = parsed.get("dependencies", [])
    if not isinstance(raw_deps, list) or not all(isinstance(item, str) for item in raw_deps):
        raise WebComPyCliException(f"PEP 723 'dependencies' in {script_path} must be a list of strings.")
    dependencies = tuple(raw_deps)

    tool_section = parsed.get("tool")
    if tool_section is None:
        return Pep723Metadata(dependencies=dependencies)
    if not isinstance(tool_section, dict):
        raise WebComPyCliException(f"PEP 723 '[tool]' in {script_path} must be a TOML table.")

    webcompy_table = tool_section.get("webcompy")
    if webcompy_table is None:
        return Pep723Metadata(dependencies=dependencies)
    if not isinstance(webcompy_table, dict):
        raise WebComPyCliException(f"PEP 723 '[tool.webcompy]' in {script_path} must be a TOML table.")

    unknown_keys = sorted(set(webcompy_table) - _SUPPORTED_TOOL_KEYS)
    if unknown_keys:
        joined = ", ".join(repr(k) for k in unknown_keys)
        raise WebComPyCliException(f"Unknown key(s) in [tool.webcompy] in {script_path}: {joined}.")

    dist = _require_non_empty_str(webcompy_table, "dist", script_path)
    out = _require_non_empty_str(webcompy_table, "out", script_path)
    if dist is not None and out is not None:
        raise WebComPyCliException(f"[tool.webcompy] in {script_path} cannot specify both 'out' and 'dist'.")

    single_file = _require_bool(webcompy_table, "single_file", script_path)
    port = _require_port(webcompy_table, script_path)
    serve_all_deps = _require_bool(webcompy_table, "serve_all_deps", script_path)
    wasm_serving = cast(
        "Literal['cdn', 'local'] | None",
        _require_choice(webcompy_table, "wasm_serving", _SERVING_MODES, script_path),
    )
    runtime_serving = cast(
        "Literal['cdn', 'local'] | None",
        _require_choice(webcompy_table, "runtime_serving", _SERVING_MODES, script_path),
    )
    standalone = _require_bool(webcompy_table, "standalone", script_path)
    wheel_mode = cast(
        "Literal['bundled', 'split'] | None",
        _require_choice(webcompy_table, "wheel_mode", _WHEEL_MODES, script_path),
    )

    config = Pep723Config(
        dist=dist,
        out=out,
        single_file=single_file,
        port=port,
        serve_all_deps=serve_all_deps,
        wasm_serving=wasm_serving,
        runtime_serving=runtime_serving,
        standalone=standalone,
        wheel_mode=wheel_mode,
    )
    return Pep723Metadata(dependencies=dependencies, config=config)


def resolve_script_dependencies(
    pep723_deps: Sequence[str],
    cli_deps: Sequence[str] | None = None,
) -> list[str]:
    """Merge, deduplicate, and strip host packages from script dependencies.

    Args:
        pep723_deps: Dependency specifiers parsed from PEP 723 metadata.
        cli_deps: Optional extra dependency specifiers passed via ``--dep``.

    Returns:
        Order-preserving deduplicated list excluding host framework packages.

    """
    result: list[str] = []
    seen: set[str] = set()
    for raw in (*pep723_deps, *(cli_deps or ())):
        entry = raw.strip()
        if not entry:
            continue
        pkg_name = _parse_dependency_name(entry)
        norm = _norm_pkg_name(pkg_name)
        if norm in _HOST_PACKAGES or norm in seen:
            continue
        seen.add(norm)
        result.append(entry)
    return result


def resolve_script_cache_dir() -> Path:
    """Return the platform-appropriate user cache directory for single scripts.

    Returns:
        Cache directory path under the current user's OS cache location.

    """
    if sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA", "").strip()
        base = Path(local_app) if local_app else Path.home() / "AppData" / "Local"
        return base / "webcompy" / "script-cache"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "webcompy" / "script-cache"
    xdg_cache = os.environ.get("XDG_CACHE_HOME", "").strip()
    base = Path(xdg_cache) if xdg_cache else Path.home() / ".cache"
    return base / "webcompy" / "script-cache"


def _write_wrapper(staging_wrapper_path: Path, target_attr: str | None) -> None:
    content = _APP_WRAPPER_TEMPLATE.format(target_attr_literal=repr(target_attr))
    staging_wrapper_path.write_text(content, encoding="utf-8")


def create_script_staging(script_path: Path, target_attr: str | None = None) -> ScriptStaging:
    """Create an isolated temporary virtual package staging the user script.

    Args:
        script_path: Resolved path to the user's Python script.
        target_attr: Optional attribute name specifying the entrypoint.

    Returns:
        Staging metadata describing the created temporary directory layout.

    Raises:
        BaseException: Re-raised after removing the temporary staging
            directory if staging setup fails.

    """
    staging_root = Path(tempfile.mkdtemp(prefix="webcompy-script-"))
    try:
        package_dir = staging_root / SCRIPT_PACKAGE_NAME
        package_dir.mkdir(parents=True, exist_ok=True)
        (package_dir / "static").mkdir(parents=True, exist_ok=True)
        (package_dir / "__init__.py").write_text("", encoding="utf-8")
        user_script_path = package_dir / "_user_script.py"
        user_script_path.write_bytes(script_path.read_bytes())
        app_wrapper_path = package_dir / "app.py"
        _write_wrapper(app_wrapper_path, target_attr)
        return ScriptStaging(
            script_path=script_path,
            target_attr=target_attr,
            staging_root=staging_root,
            package_dir=package_dir,
            user_script_path=user_script_path,
            app_wrapper_path=app_wrapper_path,
            lockfile_path=staging_root / LOCKFILE_NAME,
            modules_dir=resolve_script_cache_dir(),
        )
    except BaseException:
        shutil.rmtree(staging_root, ignore_errors=True)
        raise


def refresh_script_staging(staging: ScriptStaging) -> None:
    """Refresh the staged copy of the user script and clear stale bytecode.

    Args:
        staging: Active staging descriptor to refresh.

    """
    pycache_dir = staging.package_dir / "__pycache__"
    if pycache_dir.exists():
        shutil.rmtree(pycache_dir, ignore_errors=True)
    staging.user_script_path.write_bytes(staging.script_path.read_bytes())
    _write_wrapper(staging.app_wrapper_path, staging.target_attr)


def cleanup_script_staging(staging: ScriptStaging) -> None:
    """Remove the temporary staging directory for a single script.

    Args:
        staging: Staging descriptor whose root directory should be removed.

    """
    shutil.rmtree(staging.staging_root, ignore_errors=True)


def validate_safe_dist_dir(dist_dir: Path) -> None:
    """Reject directory output targets that match CWD, an ancestor, or root.

    Args:
        dist_dir: Candidate output directory path before removal.

    Raises:
        WebComPyCliException: If ``dist_dir`` resolves to the current working
            directory, one of its ancestors, or the filesystem root.

    """
    resolved = dist_dir.resolve()
    cwd_resolved = Path.cwd().resolve()
    if resolved == resolved.parent:
        raise WebComPyCliException(f"Refusing to remove filesystem root as output directory: {dist_dir}")
    if resolved == cwd_resolved:
        raise WebComPyCliException(f"Refusing to remove the current working directory as output directory: {dist_dir}")
    if resolved in cwd_resolved.parents:
        raise WebComPyCliException(
            f"Refusing to remove an ancestor of the current working directory as output directory: {dist_dir}"
        )


def resolve_script_output_target(
    script_path: Path,
    *,
    pep723_config: Pep723Config,
    cli_args: Mapping[str, Any],
    single_file: bool,
) -> ResolvedOutputTarget:
    """Resolve the output path and mode for single-script generation.

    Args:
        script_path: Path to the source script file.
        pep723_config: Validated ``[tool.webcompy]`` settings.
        cli_args: Parsed CLI argument mapping.
        single_file: Effective ``single_file`` boolean after override resolution.

    Returns:
        Resolved output mode (``"file"`` or ``"dir"``) and absolute path.

    Raises:
        WebComPyCliException: If ``out`` and ``dist`` are both set in the same
            configuration source or if ``out`` resolves with ``single_file=False``.

    """
    cli_out = cli_args.get("out")
    cli_dist = cli_args.get("dist")
    if cli_out is not None and cli_dist is not None:
        raise WebComPyCliException("Cannot combine '--out' and '--dist'.")
    if pep723_config.out is not None and pep723_config.dist is not None:
        raise WebComPyCliException("[tool.webcompy] cannot specify both 'out' and 'dist'.")

    if cli_out is not None:
        mode: Literal["file", "dir"] = "file"
        raw_path = str(cli_out).strip()
        if not raw_path:
            raise WebComPyCliException("'--out' must be a non-empty file path.")
    elif cli_dist is not None:
        mode = "dir"
        raw_path = str(cli_dist).strip()
        if not raw_path:
            raise WebComPyCliException("'--dist' must be a non-empty directory path.")
    elif pep723_config.out is not None:
        mode = "file"
        raw_path = pep723_config.out
    elif pep723_config.dist is not None:
        mode = "dir"
        raw_path = pep723_config.dist
    elif single_file:
        mode = "file"
        raw_path = f"{script_path.stem}.html"
    else:
        mode = "dir"
        raw_path = "dist"

    if mode == "file" and not single_file:
        raise WebComPyCliException("'out' / '--out' requires single_file=True (pass '--single-file').")

    candidate = Path(raw_path)
    resolved = candidate.absolute() if candidate.is_absolute() else (Path.cwd() / candidate).absolute()
    return ResolvedOutputTarget(mode=mode, path=resolved)


def _clear_staged_sys_modules() -> None:
    for name in [k for k in sys.modules if k == SCRIPT_PACKAGE_NAME or k.startswith(f"{SCRIPT_PACKAGE_NAME}.")]:
        sys.modules.pop(name, None)


def _pick_value(cli_val: Any, pep_val: Any, default: Any) -> Any:
    if cli_val is not None:
        return cli_val
    if pep_val is not None:
        return pep_val
    return default


def load_staged_build_config(
    staging: ScriptStaging,
    *,
    pep723: Pep723Metadata,
    cli_args: Mapping[str, Any],
    locked_port: int | None = None,
    for_server: bool = False,
) -> tuple[WebComPyBuildConfig, ResolvedOutputTarget]:
    """Import the staged script app and construct its build configuration.

    Args:
        staging: Active staging descriptor for the script.
        pep723: Parsed PEP 723 metadata for the current script source.
        cli_args: Parsed CLI argument mapping.
        locked_port: Optional port locked at dev-server startup across reloads.
        for_server: When ``True``, ignore ``single_file=True`` from PEP 723
            metadata (printing a warning to stderr) and skip direct-file output
            target validation so ``webcompy run`` can serve single-file scripts.

    Returns:
        Tuple of the configured ``WebComPyBuildConfig`` and resolved output target.

    Raises:
        WebComPyCliException: If importing or resolving the script entrypoint fails.

    """
    _clear_staged_sys_modules()
    staging_root_str = str(staging.staging_root)
    inserted = False
    if staging_root_str not in sys.path:
        sys.path.insert(0, staging_root_str)
        inserted = True
    try:
        importlib.invalidate_caches()
        try:
            app_mod = importlib.import_module(f"{SCRIPT_PACKAGE_NAME}.app")
        except Exception as exc:
            raise WebComPyCliException(f"Failed to load script '{staging.script_path}': {exc}") from exc
    finally:
        if inserted and staging_root_str in sys.path:
            sys.path.remove(staging_root_str)

    cfg = pep723.config
    raw_single_file = bool(_pick_value(cli_args.get("single_file"), cfg.single_file, False))
    if for_server:
        if raw_single_file:
            print(
                "Warning: single_file=True applies only to 'webcompy generate'; "
                "ignoring single_file and continuing in standard server mode.",
                file=sys.stderr,
                flush=True,
            )
        single_file = False
        output_target = ResolvedOutputTarget(mode="dir", path=(Path.cwd() / "dist").absolute())
    else:
        single_file = raw_single_file
        output_target = resolve_script_output_target(
            staging.script_path,
            pep723_config=cfg,
            cli_args=cli_args,
            single_file=single_file,
        )

    resolved_deps = resolve_script_dependencies(pep723.dependencies, cli_args.get("dep"))
    normalized_deps = [_parse_dependency_name(dep).lower() for dep in resolved_deps]
    serve_all_deps = bool(_pick_value(cli_args.get("serve_all_deps"), cfg.serve_all_deps, True))
    wasm_serving = _pick_value(cli_args.get("wasm_serving"), cfg.wasm_serving, None)
    runtime_serving = _pick_value(cli_args.get("runtime_serving"), cfg.runtime_serving, None)
    standalone = bool(_pick_value(cli_args.get("standalone"), cfg.standalone, False))
    wheel_mode = _pick_value(cli_args.get("wheel_mode"), cfg.wheel_mode, "bundled")
    cli_port = cli_args.get("port")
    resolved_port = int(locked_port if locked_port is not None else _pick_value(cli_port, cfg.port, 8080))
    dist_str = str(output_target.path) if output_target.mode == "dir" else "dist"

    build_config = WebComPyBuildConfig(
        app_module=app_mod,
        dependencies=normalized_deps,
        serve_all_deps=serve_all_deps,
        wasm_serving=wasm_serving,
        runtime_serving=runtime_serving,
        standalone=standalone,
        single_file=single_file,
        wheel_mode=wheel_mode,
        dist=dist_str,
        server=WebComPyServerConfig(port=resolved_port, dev=True),
    )
    build_config._modules_dir = staging.modules_dir
    build_config._lockfile_path = staging.lockfile_path
    return build_config, output_target
