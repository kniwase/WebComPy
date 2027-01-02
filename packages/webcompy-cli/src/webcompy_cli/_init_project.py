"""Project scaffolding and hybrid interactive ``webcompy init`` workflow."""

from __future__ import annotations

import pathlib
import sys
from typing import Any, cast

from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._init_prompt import (
    PromptBackend,
    _DefaultPromptBackend,
    confirm,
    multiselect,
    select,
    text,
)
from webcompy_cli._init_scaffold import (
    AUTHORING_STYLE_OPTIONS,
    BOILERPLATE_OPTIONS,
    MODE_OPTIONS,
    OPTIONAL_FEATURE_OPTIONS,
    PYODIDE_SERVING_OPTIONS,
    ROUTER_OPTIONS,
    AuthoringStyle,
    BoilerplateLevel,
    DeployMode,
    InitOptions,
    PyodideServing,
    RouterMode,
    ScaffoldPlan,
    allowed_pyodide_servings,
    allowed_routers,
    build_scaffold_plan,
    default_pyodide_serving_for,
    default_router_for,
    format_completion_summary,
    is_pwa_allowed,
    validate_init_options,
)


def _backward_compat_options() -> InitOptions:
    return InitOptions(
        directory=".",
        style="reactive-view",
        boilerplate="showcase",
        mode="ssg",
        pyodide_serving="local",
        router="history",
        pwa=False,
        worker=False,
        pyproject=False,
        port=8080,
    )


def _default_index(options: tuple[Any, ...], value: str) -> int:
    for idx, opt in enumerate(options):
        if opt.value == value:
            return idx
    return 0


def _write_plan(
    plan: ScaffoldPlan,
    *,
    force: bool,
    explicit_pyproject: bool,
    backend: PromptBackend | None,
) -> list[pathlib.Path]:
    pyproject_path = plan.root_dir / "pyproject.toml"
    files_to_write: dict[pathlib.Path, str] = {}
    for dest, content in plan.files.items():
        if dest == pyproject_path and dest.exists() and not (explicit_pyproject and force):
            continue
        files_to_write[dest] = content

    conflicts = [dest for dest in files_to_write if dest.exists()]
    if conflicts and not force:
        if backend is None or not backend.is_tty:
            conflict_list = ", ".join(str(p) for p in conflicts)
            raise WebComPyCliException(
                f"Target files already exist ({conflict_list}). Re-run with --force to overwrite."
            )
        for path in conflicts:
            print(path)
        if not confirm("Some files already exist. Will you overwrite them?", default=False, backend=backend):
            raise WebComPyCliException("Aborted without overwriting existing files.")

    plan.root_dir.mkdir(parents=True, exist_ok=True)
    for directory in plan.directories:
        directory.mkdir(parents=True, exist_ok=True)

    written: list[pathlib.Path] = []
    for dest, content in files_to_write.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        print(dest)
        written.append(dest)
    return written


def init_project(
    options: InitOptions | None = None,
    *,
    force: bool = False,
    explicit_pyproject: bool = False,
    backend: PromptBackend | None = None,
) -> ScaffoldPlan:
    """Scaffold a WebComPy project from resolved options.

    Calling this function with no arguments preserves backward compatibility by
    writing the non-interactive ``reactive-view`` ``showcase`` starter into the
    current working directory.

    Args:
        options: Resolved project options, or ``None`` for the legacy preset.
        force: Whether to overwrite existing files without confirmation.
            Ignored (treated as ``True``) when ``options`` is ``None`` to keep
            legacy zero-argument calls non-interactive.
        explicit_pyproject: Whether the caller explicitly requested overwriting
            an existing ``pyproject.toml`` when combined with ``force=True``.
        backend: Optional interactive prompt backend used only for overwrite
            confirmations when ``force=False`` and conflicts exist.

    Returns:
        The executed :class:`ScaffoldPlan`.

    """
    resolved = _backward_compat_options() if options is None else options
    plan = build_scaffold_plan(resolved)
    effective_force = True if options is None else force
    _write_plan(
        plan,
        force=effective_force,
        explicit_pyproject=explicit_pyproject,
        backend=backend,
    )
    return plan


def _has_missing_prompt(args: dict[str, Any], target_dir: pathlib.Path | None) -> bool:
    if any(args.get(key) is None for key in ("directory", "style", "boilerplate", "mode")):
        return True
    mode = cast("DeployMode", args["mode"])
    if args.get("pyodide_serving") is None and len(allowed_pyodide_servings(mode)) > 1:
        return True
    if args.get("router") is None:
        return True
    if args.get("pwa") is None and is_pwa_allowed(mode):
        return True
    if args.get("worker") is None:
        return True
    return bool(
        args.get("pyproject") is None and target_dir is not None and not (target_dir / "pyproject.toml").exists()
    )


def _resolve_options_from_args(args: dict[str, Any], backend: PromptBackend) -> tuple[InitOptions, bool]:
    yes = bool(args.get("yes"))
    directory_arg: str | None = args.get("directory")
    style_arg: AuthoringStyle | None = args.get("style")
    boilerplate_arg: BoilerplateLevel | None = args.get("boilerplate")
    mode_arg: DeployMode | None = args.get("mode")
    serving_arg: PyodideServing | None = args.get("pyodide_serving")
    router_arg: RouterMode | None = args.get("router")
    pwa_arg: bool | None = args.get("pwa")
    worker_arg: bool | None = args.get("worker")
    pyproject_arg: bool | None = args.get("pyproject")
    port_arg: int | None = args.get("port")
    explicit_pyproject = pyproject_arg is True

    if not yes and not backend.is_tty:
        probe_dir = (
            pathlib.Path.cwd() / directory_arg
            if directory_arg is not None and not pathlib.Path(directory_arg).is_absolute()
            else (pathlib.Path(directory_arg) if directory_arg is not None else None)
        )
        if _has_missing_prompt(args, probe_dir):
            raise WebComPyCliException(
                "Non-interactive terminal detected with omitted options. "
                "Pass --yes to accept defaults or specify explicit flags."
            )

    if directory_arg is None:
        directory = "." if yes else (text("Project directory", default=".", backend=backend) or ".")
    else:
        directory = directory_arg

    target_dir = pathlib.Path(directory)
    if not target_dir.is_absolute():
        target_dir = pathlib.Path.cwd() / target_dir
    pyproject_exists = (target_dir / "pyproject.toml").exists()

    if style_arg is None:
        style = (
            "elements"
            if yes
            else cast(
                "AuthoringStyle",
                select("Authoring style", AUTHORING_STYLE_OPTIONS, default_index=0, backend=backend),
            )
        )
    else:
        style = style_arg

    if boilerplate_arg is None:
        boilerplate = (
            "standard"
            if yes
            else cast(
                "BoilerplateLevel",
                select("Boilerplate level", BOILERPLATE_OPTIONS, default_index=1, backend=backend),
            )
        )
    else:
        boilerplate = boilerplate_arg

    if mode_arg is None:
        mode = (
            "ssg"
            if yes
            else cast(
                "DeployMode",
                select("Deployment mode", MODE_OPTIONS, default_index=0, backend=backend),
            )
        )
    else:
        mode = mode_arg

    allowed_servings = allowed_pyodide_servings(mode)
    if serving_arg is None:
        default_serving = default_pyodide_serving_for(mode)
        if yes or len(allowed_servings) == 1:
            pyodide_serving = default_serving
        else:
            filtered_servings = tuple(opt for opt in PYODIDE_SERVING_OPTIONS if opt.value in allowed_servings)
            pyodide_serving = cast(
                "PyodideServing",
                select(
                    "Pyodide asset serving",
                    filtered_servings,
                    default_index=_default_index(filtered_servings, default_serving),
                    backend=backend,
                ),
            )
    else:
        pyodide_serving = serving_arg

    allowed_router_modes = allowed_routers(mode)
    if router_arg is None:
        default_router = default_router_for(mode, boilerplate)
        if yes:
            router = default_router
        else:
            filtered_routers = tuple(opt for opt in ROUTER_OPTIONS if opt.value in allowed_router_modes)
            router = cast(
                "RouterMode",
                select(
                    "Routing mode",
                    filtered_routers,
                    default_index=_default_index(filtered_routers, default_router),
                    backend=backend,
                ),
            )
    else:
        router = router_arg

    optional_choices = []
    if pwa_arg is None and is_pwa_allowed(mode):
        optional_choices.append("pwa")
    if worker_arg is None:
        optional_choices.append("worker")
    if pyproject_arg is None and not pyproject_exists:
        optional_choices.append("pyproject")

    selected_features: set[str] = set()
    if optional_choices:
        if yes:
            if "pyproject" in optional_choices:
                selected_features.add("pyproject")
        else:
            filtered_features = tuple(opt for opt in OPTIONAL_FEATURE_OPTIONS if opt.value in optional_choices)
            defaults = ["pyproject"] if "pyproject" in optional_choices else []
            selected_features = set(
                multiselect(
                    "Optional features",
                    filtered_features,
                    defaults=defaults,
                    backend=backend,
                )
            )

    pwa = pwa_arg if pwa_arg is not None else ("pwa" in selected_features)
    worker = worker_arg if worker_arg is not None else ("worker" in selected_features)
    pyproject = pyproject_arg if pyproject_arg is not None else ("pyproject" in selected_features)
    port = 8080 if port_arg is None else port_arg

    options = InitOptions(
        directory=directory,
        style=style,
        boilerplate=boilerplate,
        mode=mode,
        pyodide_serving=pyodide_serving,
        router=router,
        pwa=pwa,
        worker=worker,
        pyproject=pyproject,
        port=port,
    )
    validate_init_options(options)
    return options, explicit_pyproject


def run_init_cli(args: dict[str, Any], *, backend: PromptBackend | None = None) -> None:
    """Execute the ``webcompy init`` CLI workflow.

    Args:
        args: Parsed CLI argument mapping from the argument parser.
        backend: Optional interactive prompt backend override for testing.

    Raises:
        SystemExit: On validation/conflict errors (code ``1``) or user
            interruption via ``Ctrl+C`` (code ``130``).

    """
    active_backend: PromptBackend = _DefaultPromptBackend() if backend is None else backend
    force = bool(args.get("force"))
    try:
        options, explicit_pyproject = _resolve_options_from_args(args, active_backend)
        plan = init_project(
            options,
            force=force,
            explicit_pyproject=explicit_pyproject,
            backend=active_backend,
        )
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        raise SystemExit(130) from None
    except WebComPyCliException as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(format_completion_summary(plan))
