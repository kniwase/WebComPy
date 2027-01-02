"""Three-layer scaffold composition and option constraints for ``webcompy init``."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._init_prompt import PromptOption

AuthoringStyle = Literal["elements", "reactive-view", "flow"]
BoilerplateLevel = Literal["minimal", "standard", "showcase"]
DeployMode = Literal["ssg", "ssr", "single-file"]
PyodideServing = Literal["local", "cdn"]
RouterMode = Literal["history", "hash", "none"]

AUTHORING_STYLE_OPTIONS: tuple[PromptOption, ...] = (
    PromptOption(
        value="elements",
        label="Elements",
        hint="HTML trees with explicit repeat() / switch() (no AST transform)",
        detail=(
            "Build views with lowercase webcompy.elements factories and explicit\n"
            "repeat()/switch() helpers: div[h1['Hi'], p[count]]."
        ),
    ),
    PromptOption(
        value="reactive-view",
        label="Reactive View",
        hint="HTML trees + Python if/for via `with reactive_view:`",
        detail=(
            "Build views with webcompy.elements and write reactive conditionals\n"
            "or comprehensions inside `with reactive_view:` blocks."
        ),
    ),
    PromptOption(
        value="flow",
        label="Flow UI",
        hint="Imperative, top-down widget builder (ui.heading, ui.slider, ui.card)",
        detail=(
            "Author components top-to-bottom with @define_flow_component() and\n"
            "FlowUI calls such as ui.columns(), ui.card(), ui.slider(), and ui.stat()."
        ),
    ),
)

BOILERPLATE_OPTIONS: tuple[PromptOption, ...] = (
    PromptOption(
        value="minimal",
        label="Minimal",
        hint="Single small screen to get started quickly",
        detail="Generates one minimal component with state and no extra demo pages.",
    ),
    PromptOption(
        value="standard",
        label="Standard",
        hint="Practical starter with input, list/widgets, and styling",
        detail="Generates a concise starter demonstrating state updates, inputs, and styles.",
    ),
    PromptOption(
        value="showcase",
        label="Showcase",
        hint="Multi-page starter with navigation, 404, and sample views",
        detail="Generates multiple pages (home, input, list/metrics, 404) showcasing features.",
    ),
)

MODE_OPTIONS: tuple[PromptOption, ...] = (
    PromptOption(
        value="ssg",
        label="SSG (Static Site)",
        hint="Pre-render routes to static files with `webcompy generate`",
        detail="Ideal for static hosts and CDNs; produces deployable HTML and assets.",
    ),
    PromptOption(
        value="ssr",
        label="SSR / Prebuild (ASGI)",
        hint="Serve via ASGI with `webcompy start` / `webcompy prebuild`",
        detail="Generates webcompy_config.py with prerender='static' for server deployments.",
    ),
    PromptOption(
        value="single-file",
        label="Single-File HTML",
        hint="Emit one self-contained HTML file with inline assets",
        detail="Uses CDN Pyodide and forbids history routing and PWA files.",
    ),
)

PYODIDE_SERVING_OPTIONS: tuple[PromptOption, ...] = (
    PromptOption(
        value="local",
        label="Local (Recommended)",
        hint="Pre-download and self-host Pyodide assets (standalone=True)",
        detail="First build downloads Pyodide once into local assets for reliable or offline loading.",
    ),
    PromptOption(
        value="cdn",
        label="CDN",
        hint="Load Pyodide runtime and WASM packages from the CDN (standalone=False)",
        detail="Keeps build outputs small by fetching Pyodide from the public CDN at runtime.",
    ),
)

ROUTER_OPTIONS: tuple[PromptOption, ...] = (
    PromptOption(
        value="history",
        label="History",
        hint="Clean URL paths using the History API (e.g. /about)",
        detail="Standard SPA routing for SSG and ASGI servers; unavailable in single-file mode.",
    ),
    PromptOption(
        value="hash",
        label="Hash",
        hint="Fragment-based URLs (e.g. #/about)",
        detail="Works without server rewrite rules and in single-file HTML builds.",
    ),
    PromptOption(
        value="none",
        label="None",
        hint="Single root component without a router",
        detail="Omits app/router.py for focused single-screen apps and widgets.",
    ),
)

OPTIONAL_FEATURE_OPTIONS: tuple[PromptOption, ...] = (
    PromptOption(
        value="pwa",
        label="PWA",
        hint="Add PWAConfig manifest setup in webcompy_config.py",
        detail="Configures web app manifest metadata for installable apps (unavailable in single-file).",
    ),
    PromptOption(
        value="worker",
        label="Web Worker sample",
        hint="Add app/workers/compute.py and register it on app.workers",
        detail="Scaffolds a typed Procedure handler bound with @worker.bind for background compute.",
    ),
    PromptOption(
        value="pyproject",
        label="Generate pyproject.toml",
        hint="Create a minimal pyproject.toml with webcompy-cli and browser group",
        detail="Skipped automatically when pyproject.toml already exists in the target directory.",
    ),
)


@dataclass(frozen=True)
class InitOptions:
    """Resolved options used to generate a WebComPy starter project.

    Attributes:
        directory: Target directory path (relative to CWD or absolute).
        style: Authoring style (``"elements"``, ``"reactive-view"``, or ``"flow"``).
        boilerplate: Template size (``"minimal"``, ``"standard"``, or ``"showcase"``).
        mode: Deployment mode (``"ssg"``, ``"ssr"``, or ``"single-file"``).
        pyodide_serving: Pyodide asset serving mode (``"local"`` or ``"cdn"``).
        router: Routing mode (``"history"``, ``"hash"``, or ``"none"``).
        pwa: Whether to include ``PWAConfig`` wiring in ``webcompy_config.py``.
        worker: Whether to include a sample Web Worker module and registration.
        pyproject: Whether to generate a minimal ``pyproject.toml`` file.
        port: Default development server port for ``WebComPyServerConfig``.

    """

    directory: str = "."
    style: AuthoringStyle = "elements"
    boilerplate: BoilerplateLevel = "standard"
    mode: DeployMode = "ssg"
    pyodide_serving: PyodideServing = "local"
    router: RouterMode = "history"
    pwa: bool = False
    worker: bool = False
    pyproject: bool = False
    port: int = 8080


@dataclass(frozen=True)
class ScaffoldPlan:
    """Pure in-memory plan of directories and files to create for a project.

    Attributes:
        root_dir: Resolved absolute target project directory.
        files: Mapping from destination file paths to UTF-8 text contents.
        directories: Directories to ensure exist (even when empty).
        options: Resolved :class:`InitOptions` used to build the plan.

    """

    root_dir: Path
    files: dict[Path, str]
    directories: tuple[Path, ...]
    options: InitOptions


def allowed_pyodide_servings(mode: DeployMode) -> tuple[PyodideServing, ...]:
    """Return allowed Pyodide serving modes for the given deployment mode.

    Args:
        mode: Selected deployment mode.

    Returns:
        Tuple of allowed Pyodide serving mode identifiers.

    """
    if mode == "single-file":
        return ("cdn",)
    return ("local", "cdn")


def allowed_routers(mode: DeployMode) -> tuple[RouterMode, ...]:
    """Return allowed router modes for the given deployment mode.

    Args:
        mode: Selected deployment mode.

    Returns:
        Tuple of allowed router mode identifiers.

    """
    if mode == "single-file":
        return ("hash", "none")
    return ("history", "hash", "none")


def is_pwa_allowed(mode: DeployMode) -> bool:
    """Return whether PWA configuration is allowed for the deployment mode.

    Args:
        mode: Selected deployment mode.

    Returns:
        True when PWA configuration is compatible with ``mode``.

    """
    return mode != "single-file"


def default_pyodide_serving_for(mode: DeployMode) -> PyodideServing:
    """Return the default Pyodide serving mode for a deployment mode.

    Args:
        mode: Selected deployment mode.

    Returns:
        Default Pyodide serving mode identifier.

    """
    return "cdn" if mode == "single-file" else "local"


def default_router_for(mode: DeployMode, boilerplate: BoilerplateLevel) -> RouterMode:
    """Return the default router mode for a deployment mode and boilerplate level.

    Args:
        mode: Selected deployment mode.
        boilerplate: Selected boilerplate size.

    Returns:
        Default router mode identifier.

    """
    if mode == "single-file" and boilerplate == "showcase":
        return "hash"
    if mode == "single-file" or boilerplate == "minimal":
        return "none"
    return "history"


def validate_init_options(options: InitOptions) -> None:
    """Validate resolved options against single-source compatibility rules.

    Args:
        options: Resolved options to validate.

    Raises:
        WebComPyCliException: If any option value or combination is invalid.

    """
    if options.style not in ("elements", "reactive-view", "flow"):
        raise WebComPyCliException(
            f"Invalid --style {options.style!r}. Expected one of: 'elements', 'reactive-view', 'flow'."
        )
    if options.boilerplate not in ("minimal", "standard", "showcase"):
        raise WebComPyCliException(
            f"Invalid --boilerplate {options.boilerplate!r}. Expected one of: 'minimal', 'standard', 'showcase'."
        )
    if options.mode not in ("ssg", "ssr", "single-file"):
        raise WebComPyCliException(f"Invalid --mode {options.mode!r}. Expected one of: 'ssg', 'ssr', 'single-file'.")
    if options.pyodide_serving not in allowed_pyodide_servings(options.mode):
        raise WebComPyCliException(
            f"Incompatible --pyodide-serving {options.pyodide_serving!r} for --mode {options.mode!r}: "
            "single-file HTML requires CDN Pyodide (--pyodide-serving cdn)."
        )
    if options.router not in allowed_routers(options.mode):
        raise WebComPyCliException(
            f"Incompatible --router {options.router!r} for --mode {options.mode!r}: "
            "single-file HTML requires --router hash or --router none."
        )
    if options.pwa and not is_pwa_allowed(options.mode):
        raise WebComPyCliException(
            f"Incompatible --pwa for --mode {options.mode!r}: "
            "PWA manifest and service worker files cannot be combined with single-file HTML."
        )
    if isinstance(options.port, bool) or not isinstance(options.port, int) or not (1 <= options.port <= 65535):
        raise WebComPyCliException(f"Invalid --port {options.port!r}: expected an integer between 1 and 65535.")


def build_scaffold_plan(options: InitOptions, *, base_dir: Path | None = None) -> ScaffoldPlan:
    """Compose a complete three-layer scaffold plan for ``options``.

    Args:
        options: Resolved options describing the target project.
        base_dir: Optional base directory for resolving relative paths; uses
            the current working directory when omitted.

    Returns:
        Pure :class:`ScaffoldPlan` containing files and directories to create.

    """
    validate_init_options(options)
    origin = Path.cwd().absolute() if base_dir is None else base_dir.absolute()
    target = Path(options.directory)
    root_dir = target.absolute() if target.is_absolute() else (origin / target).absolute()
    project_name = _normalize_project_name(root_dir.name)

    files: dict[Path, str] = {}
    directories: list[Path] = [root_dir / "app" / "static"]

    # Layer 1: project configuration and foundation
    files[root_dir / "__init__.py"] = ""
    files[root_dir / "webcompy_config.py"] = _render_webcompy_config(options, project_name)
    if options.pyproject:
        files[root_dir / "pyproject.toml"] = _render_pyproject_toml(project_name)

    # Layer 2: app skeleton and orthogonal features
    files[root_dir / "app" / "__init__.py"] = ""
    files[root_dir / "app" / "app.py"] = _render_app_py(options)
    if options.worker:
        directories.append(root_dir / "app" / "workers")
        files[root_dir / "app" / "workers" / "__init__.py"] = ""
        files[root_dir / "app" / "workers" / "compute.py"] = _render_worker_compute_py()

    # Layer 3: UI components (style x boilerplate) and optional router
    component_files, router_code = _render_ui_layer(options)
    for rel_path, content in component_files.items():
        files[root_dir / rel_path] = content
    if router_code is not None:
        files[root_dir / "app" / "router.py"] = router_code

    return ScaffoldPlan(
        root_dir=root_dir,
        files=files,
        directories=tuple(directories),
        options=options,
    )


def format_reproduce_command(options: InitOptions) -> str:
    """Format a single-line non-interactive ``webcompy init`` command.

    Args:
        options: Resolved options to encode as CLI flags.

    Returns:
        Shell-friendly command string reproducing the same configuration.

    """
    parts: list[str] = ["webcompy", "init"]
    if options.directory and options.directory != ".":
        parts.append(shlex.quote(options.directory))
    parts.extend(
        [
            "--style",
            options.style,
            "--boilerplate",
            options.boilerplate,
            "--mode",
            options.mode,
            "--pyodide-serving",
            options.pyodide_serving,
            "--router",
            options.router,
        ]
    )
    if options.pwa:
        parts.append("--pwa")
    if options.worker:
        parts.append("--worker")
    if options.pyproject:
        parts.append("--pyproject")
    if options.port != 8080:
        parts.extend(["--port", str(options.port)])
    parts.append("--yes")
    return " ".join(parts)


def format_completion_summary(plan: ScaffoldPlan) -> str:
    """Format post-scaffold summary, next steps, and reproduce command.

    Args:
        plan: Generated scaffold plan.

    Returns:
        Human-readable multi-line completion message.

    """
    options = plan.options
    lines: list[str] = [
        "",
        f"Scaffolded WebComPy project at {plan.root_dir}",
        (
            f"  Style: {options.style} | Boilerplate: {options.boilerplate} | "
            f"Mode: {options.mode} | Pyodide: {options.pyodide_serving} | Router: {options.router}"
        ),
        "",
        "Next steps:",
    ]
    if options.directory and options.directory != ".":
        lines.append(f"  cd {shlex.quote(options.directory)}")
    if options.pyproject:
        lines.append("  uv sync")
    lines.append("  webcompy start --dev")
    if options.mode == "ssg":
        lines.append("  webcompy generate")
    elif options.mode == "ssr":
        lines.append("  webcompy prebuild --prerender static")
    else:
        lines.append("  webcompy generate --single-file")
    if options.pyodide_serving == "local":
        lines.append("  Note: The first build downloads Pyodide assets locally for self-hosted/offline serving.")
    lines.extend(
        [
            "",
            "Reproduce non-interactively:",
            f"  {format_reproduce_command(options)}",
        ]
    )
    return "\n".join(lines)


def _normalize_project_name(raw_name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw_name).strip("-_").lower()
    return cleaned or "webcompy-app"


def _render_webcompy_config(options: InitOptions, project_name: str) -> str:
    config_imports = ["WebComPyBuildConfig", "WebComPyServerConfig"]
    if options.pwa:
        config_imports.insert(0, "ManifestConfig")
        config_imports.insert(1, "PWAConfig")
    if options.worker:
        config_imports.append("WorkerBuildConfig")

    import_line = f"from webcompy_cli.config import {', '.join(sorted(config_imports))}"
    standalone = options.pyodide_serving == "local"

    body_lines = [
        "    app_module,",
        "    dependencies=[],",
        "    dependencies_from=None,",
        f"    standalone={standalone},",
    ]
    if options.mode == "single-file":
        body_lines.append("    single_file=True,")
    elif options.mode == "ssr":
        body_lines.append('    prerender="static",')
    if options.pwa:
        body_lines.extend(
            [
                "    pwa=PWAConfig(",
                "        enabled=True,",
                f"        manifest=ManifestConfig(name={project_name!r}),",
                "    ),",
            ]
        )
    if options.worker:
        body_lines.append('    workers={"compute": WorkerBuildConfig(dependencies=[])},')
    body_lines.append(f"    server=WebComPyServerConfig(port={options.port}),")

    return (
        '"""Project build configuration."""\n\n'
        "import app.app as app_module\n\n"
        f"{import_line}\n\n"
        "config = WebComPyBuildConfig(\n" + "\n".join(body_lines) + "\n)\n"
    )


def _render_pyproject_toml(project_name: str) -> str:
    return (
        "[project]\n"
        f'name = "{project_name}"\n'
        'version = "0.1.0"\n'
        'requires-python = ">=3.12"\n'
        'dependencies = ["webcompy-cli"]\n\n'
        "[project.optional-dependencies]\n"
        "browser = []\n"
    )


def _render_app_py(options: InitOptions) -> str:
    lines = [
        '"""Application entry point."""',
        "",
        "from webcompy.app import WebComPyApp, WebComPyAppConfig",
        "",
        "from .components.root import AppRoot",
    ]
    if options.router != "none":
        lines.append("from .router import router")
    if options.worker:
        lines.append("from .workers.compute import worker")
    lines.extend(["", "app = WebComPyApp(", "    root_component=AppRoot,"])
    if options.router != "none":
        lines.append("    router=router,")
    lines.extend(
        [
            '    config=WebComPyAppConfig(base_url="/"),',
            ")",
        ]
    )
    if options.worker:
        lines.append("app.workers.register(worker)")
    lines.extend(
        [
            "app.set_head(",
            "    {",
            '        "title": "WebCompy Template",',
            '        "meta": {',
            '            "charset": {',
            '                "charset": "utf-8",',
            "            },",
            "        },",
            "    }",
            ")",
            "",
        ]
    )
    return "\n".join(lines)


def _render_worker_compute_py() -> str:
    return (
        '"""Sample Web Worker module."""\n\n'
        "from dataclasses import dataclass\n\n"
        "from webcompy.rpc import Procedure\n"
        "from webcompy.worker import WebWorker\n\n\n"
        "@dataclass\n"
        "class ComputeParams:\n"
        '    """Input payload for the sample compute procedure."""\n\n'
        "    value: int\n\n\n"
        "@dataclass\n"
        "class ComputeResult:\n"
        '    """Output payload returned by the sample compute procedure."""\n\n'
        "    doubled: int\n\n\n"
        'double_value = Procedure("compute.double", ComputeParams, ComputeResult)\n'
        'worker = WebWorker("compute", entrypoint="app.workers.compute:worker")\n\n\n'
        "@worker.bind(double_value)\n"
        "def _handle_double(params: ComputeParams) -> ComputeResult:\n"
        "    return ComputeResult(doubled=params.value * 2)\n"
    )


def _render_ui_layer(options: InitOptions) -> tuple[dict[str, str], str | None]:
    if options.style == "elements":
        return _render_elements_ui(options)
    if options.style == "reactive-view":
        return _render_reactive_view_ui(options)
    return _render_flow_ui(options)


def _render_router_py(mode: RouterMode, routes: list[tuple[str, str, str]]) -> str:
    imports = sorted({f"from .components.{module} import {symbol}" for _path, module, symbol in routes})
    lines = [
        '"""Application router configuration."""',
        "",
        "from webcompy.router import Router",
        "",
        *imports,
        "from .components.not_found import NotFound",
        "",
        "router = Router(",
    ]
    for path, _module, symbol in routes:
        lines.append(f'    {{"path": "{path}", "component": {symbol}}},')
    lines.extend(
        [
            "    default=NotFound,",
            f'    mode="{mode}",',
            '    base_url="",',
            ")",
            "",
        ]
    )
    return "\n".join(lines)


def _render_elements_ui(options: InitOptions) -> tuple[dict[str, str], str | None]:
    files: dict[str, str] = {"app/components/__init__.py": ""}
    has_router = options.router != "none"

    if options.boilerplate == "minimal":
        files["app/components/home.py"] = _elements_minimal_home(has_router=has_router)
        if not has_router:
            files["app/components/root.py"] = _elements_single_root("home", "HomePage")
            return files, None
        files["app/components/not_found.py"] = _template_not_found()
        files["app/components/root.py"] = _elements_router_root(nav=False)
        return files, _render_router_py(options.router, [("/", "home", "HomePage")])

    if options.boilerplate == "standard":
        files["app/components/home.py"] = _elements_standard_home(has_router=has_router)
        if not has_router:
            files["app/components/root.py"] = _elements_single_root("home", "HomePage")
            return files, None
        files["app/components/not_found.py"] = _template_not_found()
        files["app/components/root.py"] = _elements_router_root(nav=False)
        return files, _render_router_py(options.router, [("/", "home", "HomePage")])

    files["app/components/home.py"] = _template_home(has_router=has_router)
    files["app/components/input.py"] = _template_input(has_router=has_router)
    files["app/components/fizzbuzz.py"] = _elements_fizzbuzz(has_router=has_router)
    if not has_router:
        files["app/components/root.py"] = (
            '"""Root component combining showcase views without a router."""\n\n'
            "from webcompy.components import ComponentContext, define_component\n"
            "from webcompy.elements import div\n\n"
            "from .fizzbuzz import FizzbuzzPage\n"
            "from .home import HomePage\n"
            "from .input import InOutSample\n\n\n"
            "@define_component()\n"
            "def AppRoot(_: ComponentContext[None]):\n"
            "    return div[\n"
            "        HomePage(),\n"
            "        InOutSample(),\n"
            "        FizzbuzzPage(),\n"
            "    ]\n"
        )
        return files, None

    files["app/components/navigation.py"] = _template_navigation()
    files["app/components/not_found.py"] = _template_not_found()
    files["app/components/root.py"] = _elements_router_root(nav=True)
    return files, _render_router_py(
        options.router,
        [
            ("/", "home", "HomePage"),
            ("/fizzbuzz", "fizzbuzz", "FizzbuzzPage"),
            ("/input", "input", "InOutSample"),
        ],
    )


def _render_reactive_view_ui(options: InitOptions) -> tuple[dict[str, str], str | None]:
    files: dict[str, str] = {"app/components/__init__.py": ""}
    has_router = options.router != "none"

    if options.boilerplate == "minimal":
        files["app/components/home.py"] = _reactive_view_minimal_home(has_router=has_router)
        if not has_router:
            files["app/components/root.py"] = _elements_single_root("home", "HomePage")
            return files, None
        files["app/components/not_found.py"] = _template_not_found()
        files["app/components/root.py"] = _elements_router_root(nav=False)
        return files, _render_router_py(options.router, [("/", "home", "HomePage")])

    if options.boilerplate == "standard":
        files["app/components/home.py"] = _reactive_view_standard_home(has_router=has_router)
        if not has_router:
            files["app/components/root.py"] = _elements_single_root("home", "HomePage")
            return files, None
        files["app/components/not_found.py"] = _template_not_found()
        files["app/components/root.py"] = _elements_router_root(nav=False)
        return files, _render_router_py(options.router, [("/", "home", "HomePage")])

    files["app/components/home.py"] = _template_home(has_router=has_router)
    files["app/components/input.py"] = _template_input(has_router=has_router)
    files["app/components/fizzbuzz.py"] = _reactive_view_fizzbuzz(has_router=has_router)
    if not has_router:
        files["app/components/root.py"] = (
            '"""Root component combining showcase views without a router."""\n\n'
            "from webcompy.components import ComponentContext, define_component\n"
            "from webcompy.elements import div\n\n"
            "from .fizzbuzz import FizzbuzzPage\n"
            "from .home import HomePage\n"
            "from .input import InOutSample\n\n\n"
            "@define_component()\n"
            "def AppRoot(_: ComponentContext[None]):\n"
            "    return div[\n"
            "        HomePage(),\n"
            "        InOutSample(),\n"
            "        FizzbuzzPage(),\n"
            "    ]\n"
        )
        return files, None

    files["app/components/navigation.py"] = _template_navigation()
    files["app/components/not_found.py"] = _template_not_found()
    files["app/components/root.py"] = _elements_router_root(nav=True)
    return files, _render_router_py(
        options.router,
        [
            ("/", "home", "HomePage"),
            ("/fizzbuzz", "fizzbuzz", "FizzbuzzPage"),
            ("/input", "input", "InOutSample"),
        ],
    )


def _render_flow_ui(options: InitOptions) -> tuple[dict[str, str], str | None]:
    files: dict[str, str] = {"app/components/__init__.py": ""}
    has_router = options.router != "none"

    if options.boilerplate == "minimal":
        files["app/components/home.py"] = _flow_minimal_home(has_router=has_router)
        if not has_router:
            files["app/components/root.py"] = _flow_single_root("home", "HomePage")
            return files, None
        files["app/components/not_found.py"] = _flow_not_found()
        files["app/components/root.py"] = _flow_router_root(nav=False)
        return files, _render_router_py(options.router, [("/", "home", "HomePage")])

    if options.boilerplate == "standard":
        files["app/components/home.py"] = _flow_standard_home(has_router=has_router)
        if not has_router:
            files["app/components/root.py"] = _flow_single_root("home", "HomePage")
            return files, None
        files["app/components/not_found.py"] = _flow_not_found()
        files["app/components/root.py"] = _flow_router_root(nav=False)
        return files, _render_router_py(options.router, [("/", "home", "HomePage")])

    files["app/components/home.py"] = _flow_showcase_home(has_router=has_router)
    files["app/components/metrics.py"] = _flow_showcase_metrics(has_router=has_router)
    files["app/components/form_page.py"] = _flow_showcase_form(has_router=has_router)
    if not has_router:
        files["app/components/root.py"] = (
            '"""Flow root component combining showcase views without a router."""\n\n'
            "from webcompy.flow import FlowUI, define_flow_component\n\n"
            "from .form_page import FormPage\n"
            "from .home import HomePage\n"
            "from .metrics import MetricsPage\n\n\n"
            '@define_flow_component(display="block")\n'
            "def AppRoot(ui: FlowUI) -> None:\n"
            "    ui.mount(HomePage())\n"
            "    ui.mount(MetricsPage())\n"
            "    ui.mount(FormPage())\n"
        )
        return files, None

    files["app/components/navigation.py"] = _flow_navigation()
    files["app/components/not_found.py"] = _flow_not_found()
    files["app/components/root.py"] = _flow_router_root(nav=True)
    return files, _render_router_py(
        options.router,
        [
            ("/", "home", "HomePage"),
            ("/metrics", "metrics", "MetricsPage"),
            ("/form", "form_page", "FormPage"),
        ],
    )


def _ctx_sig(*, has_router: bool) -> tuple[str, str, str]:
    if has_router:
        return (
            "from webcompy.router import RouterContext\n",
            "context: ComponentContext[RouterContext]",
            '    context.set_title("WebCompy Template")\n\n',
        )
    return ("", "context: ComponentContext[None]", "")


def _elements_single_root(module: str, symbol: str) -> str:
    return (
        '"""Application root component."""\n\n'
        "from webcompy.components import ComponentContext, define_component\n\n"
        f"from .{module} import {symbol}\n\n\n"
        "@define_component()\n"
        "def AppRoot(_: ComponentContext[None]):\n"
        f"    return {symbol}()\n"
    )


def _elements_router_root(*, nav: bool) -> str:
    nav_import = "from .navigation import SiteNavigation\n\n" if nav else ""
    nav_call = "        SiteNavigation(),\n" if nav else ""
    return (
        '"""Template root component."""\n\n'
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import div\n"
        "from webcompy.router import RouterView\n\n"
        f"{nav_import}\n"
        "@define_component()\n"
        "def AppRoot(_: ComponentContext[None]):\n"
        "    return div[\n"
        f"{nav_call}"
        "        RouterView(),\n"
        "    ]\n"
    )


def _template_navigation() -> str:
    return (
        '"""Template navigation component."""\n\n'
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import li, nav, ul\n"
        "from webcompy.router import RouterLink\n\n\n"
        "@define_component()\n"
        "def SiteNavigation(context: ComponentContext[None]):\n"
        "    return nav[\n"
        "        ul[\n"
        '            li[RouterLink(to="/")["Home"]],\n'
        '            li[RouterLink(to="/fizzbuzz")["FizzBuzz"]],\n'
        '            li[RouterLink(to="/input")["Text Input Sample"]],\n'
        "        ]\n"
        "    ]\n"
    )


def _template_home(*, has_router: bool) -> str:
    r_import, sig, title_stmt = _ctx_sig(has_router=has_router)
    extra = f"{r_import}" if r_import else ""
    return (
        '"""Template home page component."""\n\n'
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import h3\n"
        f"{extra}\n\n"
        "@define_component()\n"
        f"def HomePage({sig}):\n"
        f"{title_stmt}"
        '    return h3["WebCompy Template"]\n'
    )


def _template_input(*, has_router: bool) -> str:
    r_import, sig, _ = _ctx_sig(has_router=has_router)
    title_stmt = '    context.set_title("Text Input Sample - WebCompy Template")\n\n' if has_router else ""
    return (
        '"""Template text input demo component."""\n\n'
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import DOMEvent, div, h4, input_, p\n"
        f"{r_import}"
        "from webcompy.signal import use_state\n\n\n"
        "@define_component()\n"
        f"def InOutSample({sig}):\n"
        f"{title_stmt}"
        '    text = use_state(lambda: "")\n\n'
        "    def on_input(ev: DOMEvent):\n"
        "        assert ev.target is not None\n"
        "        text.value = ev.target.value\n\n"
        "    return div[\n"
        '        h4["Text Input Sample"],\n'
        "        p[\n"
        '            "Input: ",\n'
        '            input_(type="text", on_input=on_input),\n'
        "        ],\n"
        "        p[\n"
        '            "Output: ",\n'
        "            text,\n"
        "        ],\n"
        "    ]\n"
    )


def _template_not_found() -> str:
    return (
        '"""Template not-found page component."""\n\n'
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import div, h3, pre\n"
        "from webcompy.router import RouterContext\n\n\n"
        "@define_component()\n"
        "def NotFound(context: ComponentContext[RouterContext]):\n"
        '    context.set_title("NotFound - WebCompy Template")\n\n'
        "    return div[\n"
        '        h3["NotFound"],\n'
        "        pre[context.props.path],\n"
        "    ]\n"
    )


def _elements_minimal_home(*, has_router: bool) -> str:
    r_import, sig, title_stmt = _ctx_sig(has_router=has_router)
    return (
        '"""Minimal counter component authored with webcompy.elements."""\n\n'
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import DOMEvent, button, div, h2, p\n"
        f"{r_import}"
        "from webcompy.signal import use_state\n\n\n"
        "@define_component()\n"
        f"def HomePage({sig}):\n"
        f"{title_stmt}"
        "    count = use_state(lambda: 0)\n\n"
        "    def increment(_ev: DOMEvent) -> None:\n"
        "        count.value += 1\n\n"
        "    return div[\n"
        '        h2["Hello WebComPy"],\n'
        '        p["Count: ", count],\n'
        '        button(on_click=increment)["+1"],\n'
        "    ]\n"
    )


def _elements_standard_home(*, has_router: bool) -> str:
    r_import, sig, title_stmt = _ctx_sig(has_router=has_router)
    return (
        '"""Standard starter authored with webcompy.elements and repeat()."""\n\n'
        "from typing import Any, ClassVar\n\n"
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.css import StyleSheet\n"
        "from webcompy.elements import DOMEvent, button, div, h2, input_, li, p, repeat, ul\n"
        f"{r_import}"
        "from webcompy.signal import use_reactive_list, use_state\n\n\n"
        "class StarterStyles(StyleSheet):\n"
        "    root: ClassVar[Any] = {\n"
        '        "ul": {"padding": "0.5em 0.5em 0.5em 1.5em", "border": "1px solid #cbd5e1"},\n'
        "    }\n\n\n"
        "@define_component(cls=StarterStyles.root)\n"
        f"def HomePage({sig}):\n"
        f"{title_stmt}"
        '    draft = use_state(lambda: "")\n'
        '    items = use_reactive_list(lambda: ["Design", "Build"])\n\n'
        "    def on_input(ev: DOMEvent) -> None:\n"
        "        assert ev.target is not None\n"
        "        draft.value = ev.target.value\n\n"
        "    def add_item(_ev: DOMEvent) -> None:\n"
        "        value = draft.value.strip()\n"
        "        if value:\n"
        "            items.append(value)\n"
        '            draft.value = ""\n\n'
        "    return div[\n"
        '        h2["WebComPy Elements Starter"],\n'
        "        p[\n"
        '            input_(type="text", value=draft, placeholder="Add item", on_input=on_input),\n'
        '            button(on_click=add_item)["Add"],\n'
        "        ],\n"
        "        ul[repeat(items, lambda item: li[item])],\n"
        "    ]\n"
    )


def _elements_fizzbuzz(*, has_router: bool) -> str:
    r_import, sig, _ = _ctx_sig(has_router=has_router)
    title_stmt = '    context.set_title("FizzBuzz - WebCompy Template")\n\n' if has_router else ""
    return (
        '"""FizzBuzz component authored with webcompy.elements repeat() and switch()."""\n\n'
        "from typing import Any, ClassVar\n\n"
        "from webcompy.components import ComponentContext, define_component, on_before_rendering\n"
        "from webcompy.css import StyleSheet\n"
        "from webcompy.elements import DOMEvent, button, div, h2, li, p, repeat, switch, ul\n"
        f"{r_import}"
        "from webcompy.signal import Signal, use_computed, use_state\n\n\n"
        "class FizzbuzzListStyles(StyleSheet):\n"
        "    root: ClassVar[Any] = {\n"
        '        "ul": {"border": "dashed 2px #668ad8", "background": "#f1f8ff", "padding": "0.5em 0.5em 0.5em 2em"},\n'
        '        "ul > li:nth-child(3n)": {"color": "red"},\n'
        '        "ul > li:nth-child(5n)": {"color": "blue"},\n'
        '        "ul > li:nth-child(15n)": {"color": "purple"},\n'
        "    }\n\n\n"
        "@define_component(cls=FizzbuzzListStyles.root)\n"
        "def FizzbuzzList(context: ComponentContext[Signal[int]]):\n"
        "    @use_computed\n"
        "    def numbers():\n"
        "        items: list[str] = []\n"
        "        for n in range(1, context.props.value + 1):\n"
        "            if n % 15 == 0:\n"
        '                items.append("FizzBuzz")\n'
        "            elif n % 5 == 0:\n"
        '                items.append("Fizz")\n'
        "            elif n % 3 == 0:\n"
        '                items.append("Buzz")\n'
        "            else:\n"
        "                items.append(str(n))\n"
        "        return items\n\n"
        "    return div[ul[repeat(numbers, lambda item: li[item])]]\n\n\n"
        "@define_component()\n"
        f"def FizzbuzzPage({sig}):\n"
        f"{title_stmt}"
        "    opened = use_state(lambda: True)\n"
        "    count = use_state(lambda: 10)\n\n"
        "    @use_computed\n"
        "    def toggle_button_text():\n"
        '        return "Hide" if opened.value else "Open"\n\n'
        "    @on_before_rendering\n"
        "    def reset_count():\n"
        "        count.value = 10\n\n"
        "    def add(ev: DOMEvent):\n"
        "        count.value += 1\n\n"
        "    def pop(ev: DOMEvent):\n"
        "        if count.value > 0:\n"
        "            count.value -= 1\n\n"
        "    def toggle(ev: DOMEvent):\n"
        "        opened.value = not opened.value\n\n"
        "    return div[\n"
        '        h2["FizzBuzz"],\n'
        "        p[\n"
        "            button(on_click=toggle)[toggle_button_text],\n"
        '            button(on_click=add)["Add"],\n'
        '            button(on_click=pop)["Pop"],\n'
        "        ],\n"
        '        p["Count: ", count],\n'
        "        switch(\n"
        '            {"case": opened, "generator": lambda: FizzbuzzList(count)},\n'
        '            default=lambda: div["FizzBuzz Hidden"],\n'
        "        ),\n"
        "    ]\n"
    )


def _reactive_view_minimal_home(*, has_router: bool) -> str:
    r_import, sig, title_stmt = _ctx_sig(has_router=has_router)
    return (
        '"""Minimal counter component authored with reactive_view."""\n\n'
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import DOMEvent, button, div, h2, p\n"
        "from webcompy.reactive_view import reactive_view\n"
        f"{r_import}"
        "from webcompy.signal import use_state\n\n\n"
        "@define_component()\n"
        f"def HomePage({sig}):\n"
        f"{title_stmt}"
        "    count = use_state(lambda: 0)\n\n"
        "    def increment(_ev: DOMEvent) -> None:\n"
        "        count.value += 1\n\n"
        "    with reactive_view() as parity:\n"
        "        if count.value % 2 == 0:\n"
        '            parity.set(p["Parity: even"])\n'
        "        else:\n"
        '            parity.set(p["Parity: odd"])\n\n'
        "    return div[\n"
        '        h2["Hello WebComPy"],\n'
        '        p["Count: ", count],\n'
        "        parity,\n"
        '        button(on_click=increment)["+1"],\n'
        "    ]\n"
    )


def _reactive_view_standard_home(*, has_router: bool) -> str:
    r_import, sig, title_stmt = _ctx_sig(has_router=has_router)
    return (
        '"""Standard starter authored with reactive_view and StyleSheet."""\n\n'
        "from typing import Any, ClassVar\n\n"
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.css import StyleSheet\n"
        "from webcompy.elements import DOMEvent, button, div, h2, input_, li, p, ul\n"
        "from webcompy.reactive_view import reactive_view\n"
        f"{r_import}"
        "from webcompy.signal import use_reactive_list, use_state\n\n\n"
        "class StarterStyles(StyleSheet):\n"
        "    root: ClassVar[Any] = {\n"
        '        "ul": {"padding": "0.5em 0.5em 0.5em 1.5em", "border": "1px solid #cbd5e1"},\n'
        "    }\n\n\n"
        "@define_component(cls=StarterStyles.root)\n"
        f"def HomePage({sig}):\n"
        f"{title_stmt}"
        '    draft = use_state(lambda: "")\n'
        '    items = use_reactive_list(lambda: ["Design", "Build"])\n\n'
        "    def on_input(ev: DOMEvent) -> None:\n"
        "        assert ev.target is not None\n"
        "        draft.value = ev.target.value\n\n"
        "    def add_item(_ev: DOMEvent) -> None:\n"
        "        value = draft.value.strip()\n"
        "        if value:\n"
        "            items.append(value)\n"
        '            draft.value = ""\n\n'
        "    with reactive_view() as list_view:\n"
        "        if len(items.value) > 0:\n"
        "            list_view.set(ul[[li[item] for item in items.value]])\n"
        "        else:\n"
        '            list_view.set(p["No items yet."])\n\n'
        "    return div[\n"
        '        h2["WebComPy Reactive View Starter"],\n'
        "        p[\n"
        '            input_(type="text", value=draft, placeholder="Add item", on_input=on_input),\n'
        '            button(on_click=add_item)["Add"],\n'
        "        ],\n"
        "        list_view,\n"
        "    ]\n"
    )


def _reactive_view_fizzbuzz(*, has_router: bool) -> str:
    r_import, sig, _ = _ctx_sig(has_router=has_router)
    title_stmt = '    context.set_title("FizzBuzz - WebCompy Template")\n\n' if has_router else ""
    return (
        '"""Template FizzBuzz demo component."""\n\n'
        "from typing import Any, ClassVar\n\n"
        "from webcompy.components import (\n"
        "    ComponentContext,\n"
        "    define_component,\n"
        "    on_before_rendering,\n"
        ")\n"
        "from webcompy.css import StyleSheet\n"
        "from webcompy.elements import DOMEvent, button, div, h2, li, p, ul\n"
        "from webcompy.reactive_view import reactive_view\n"
        f"{r_import}"
        "from webcompy.signal import Signal, use_computed, use_state\n\n\n"
        "class FizzbuzzListStyles(StyleSheet):\n"
        "    root: ClassVar[Any] = {\n"
        '        "ul": {"border": "dashed 2px #668ad8", "background": "#f1f8ff", "padding": "0.5em 0.5em 0.5em 2em"},\n'
        '        "ul > li:nth-child(3n)": {"color": "red"},\n'
        '        "ul > li:nth-child(5n)": {"color": "blue"},\n'
        '        "ul > li:nth-child(15n)": {"color": "purple"},\n'
        "    }\n\n\n"
        "@define_component(cls=FizzbuzzListStyles.root)\n"
        "def FizzbuzzList(context: ComponentContext[Signal[int]]):\n"
        "    @use_computed\n"
        "    def numbers():\n"
        "        items: list[str] = []\n"
        "        for n in range(1, context.props.value + 1):\n"
        "            if n % 15 == 0:\n"
        '                items.append("FizzBuzz")\n'
        "            elif n % 5 == 0:\n"
        '                items.append("Fizz")\n'
        "            elif n % 3 == 0:\n"
        '                items.append("Buzz")\n'
        "            else:\n"
        "                items.append(str(n))\n"
        "        return items\n\n"
        "    with reactive_view:\n"
        "        return div[ul[[li[s] for s in numbers.value]]]\n\n\n"
        "@define_component()\n"
        f"def FizzbuzzPage({sig}):\n"
        f"{title_stmt}"
        "    opened = use_state(lambda: True)\n"
        "    count = use_state(lambda: 10)\n\n"
        "    @use_computed\n"
        "    def toggle_button_text():\n"
        '        return "Hide" if opened.value else "Open"\n\n'
        "    @on_before_rendering\n"
        "    def reset_count():\n"
        "        count.value = 10\n\n"
        "    def add(ev: DOMEvent):\n"
        "        count.value += 1\n\n"
        "    def pop(ev: DOMEvent):\n"
        "        if count.value > 0:\n"
        "            count.value -= 1\n\n"
        "    def toggle(ev: DOMEvent):\n"
        "        opened.value = not opened.value\n\n"
        "    with reactive_view() as list_view:\n"
        "        if opened.value:\n"
        "            list_view.set(FizzbuzzList(count))\n"
        "        else:\n"
        '            list_view.set(div["FizzBuzz Hidden"])\n\n'
        "    return div[\n"
        '        h2["FizzBuzz"],\n'
        "        p[\n"
        "            button(on_click=toggle)[toggle_button_text],\n"
        '            button(on_click=add)["Add"],\n'
        '            button(on_click=pop)["Pop"],\n'
        "        ],\n"
        '        p["Count: ", count],\n'
        "        list_view,\n"
        "    ]\n"
    )


def _flow_single_root(module: str, symbol: str) -> str:
    return (
        '"""Flow application root component."""\n\n'
        "from webcompy.flow import FlowUI, define_flow_component\n\n"
        f"from .{module} import {symbol}\n\n\n"
        '@define_flow_component(display="block")\n'
        "def AppRoot(ui: FlowUI) -> None:\n"
        f"    ui.mount({symbol}())\n"
    )


def _flow_router_root(*, nav: bool) -> str:
    nav_import = "from .navigation import SiteNavigation\n\n" if nav else ""
    nav_mount = "    ui.mount(SiteNavigation())\n" if nav else ""
    return (
        '"""Flow application root component."""\n\n'
        "from webcompy.flow import FlowUI, define_flow_component\n"
        "from webcompy.router import RouterView\n\n"
        f"{nav_import}\n"
        '@define_flow_component(display="block")\n'
        "def AppRoot(ui: FlowUI) -> None:\n"
        f"{nav_mount}"
        "    ui.mount(RouterView())\n"
    )


def _flow_navigation() -> str:
    return (
        '"""Flow showcase navigation component."""\n\n'
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import li, nav, ul\n"
        "from webcompy.router import RouterLink\n\n\n"
        "@define_component()\n"
        "def SiteNavigation(_: ComponentContext[None]):\n"
        "    return nav[\n"
        "        ul[\n"
        '            li[RouterLink(to="/")["Home"]],\n'
        '            li[RouterLink(to="/metrics")["Metrics"]],\n'
        '            li[RouterLink(to="/form")["Parameter Form"]],\n'
        "        ]\n"
        "    ]\n"
    )


def _flow_not_found() -> str:
    return (
        '"""Flow not-found page component."""\n\n'
        "from webcompy.components import ComponentContext\n"
        "from webcompy.flow import FlowUI, define_flow_component\n"
        "from webcompy.router import RouterContext\n\n\n"
        '@define_flow_component(display="block")\n'
        "def NotFound(ui: FlowUI, context: ComponentContext[RouterContext]) -> None:\n"
        '    context.set_title("NotFound - WebCompy Template")\n'
        '    ui.heading("NotFound", level=2)\n'
        "    ui.text(context.props.path)\n"
    )


def _flow_minimal_home(*, has_router: bool) -> str:
    if has_router:
        return (
            '"""Minimal Flow UI component."""\n\n'
            "from webcompy.components import ComponentContext\n"
            "from webcompy.flow import FlowUI, define_flow_component\n"
            "from webcompy.router import RouterContext\n"
            "from webcompy.signal import use_computed, use_state\n\n\n"
            '@define_flow_component(display="block")\n'
            "def HomePage(ui: FlowUI, context: ComponentContext[RouterContext]) -> None:\n"
            '    context.set_title("WebCompy Template")\n'
            '    name = use_state(lambda: "WebComPy")\n'
            '    ui.heading("Hello Flow UI", level=2)\n'
            '    ui.text_input(value=name, placeholder="Your name", aria_label="Your name")\n'
            '    ui.text(use_computed(lambda: f"Hello, {name.value}!"))\n'
        )
    return (
        '"""Minimal Flow UI component."""\n\n'
        "from webcompy.flow import FlowUI, define_flow_component\n"
        "from webcompy.signal import use_computed, use_state\n\n\n"
        '@define_flow_component(display="block")\n'
        "def HomePage(ui: FlowUI) -> None:\n"
        '    name = use_state(lambda: "WebComPy")\n'
        '    ui.heading("Hello Flow UI", level=2)\n'
        '    ui.text_input(value=name, placeholder="Your name", aria_label="Your name")\n'
        '    ui.text(use_computed(lambda: f"Hello, {name.value}!"))\n'
    )


def _flow_standard_home(*, has_router: bool) -> str:
    r_import = (
        "from webcompy.components import ComponentContext\nfrom webcompy.router import RouterContext\n"
        if has_router
        else ""
    )
    sig = "ui: FlowUI, context: ComponentContext[RouterContext]" if has_router else "ui: FlowUI"
    title_stmt = '    context.set_title("WebCompy Template")\n' if has_router else ""
    return (
        '"""Standard Flow UI starter with columns, card, slider, and stat."""\n\n'
        f"{r_import}"
        "from webcompy.flow import FlowUI, define_flow_component\n"
        "from webcompy.signal import use_computed, use_state\n\n\n"
        '@define_flow_component(display="block")\n'
        f"def HomePage({sig}) -> None:\n"
        f"{title_stmt}"
        '    project = use_state(lambda: "Starter")\n'
        "    score = use_state(lambda: 50)\n"
        '    ui.heading("WebComPy Flow UI Starter", level=2)\n'
        "    with ui.columns(2):\n"
        "        with ui.card():\n"
        '            ui.text_input(value=project, placeholder="Project name", aria_label="Project name")\n'
        '            ui.slider(value=score, min=0, max=100, aria_label="Score")\n'
        "        with ui.card():\n"
        '            ui.stat(label="Readiness", value=use_computed(lambda: f"{score.value}%"))\n'
        '            ui.text(use_computed(lambda: f"Project: {project.value}"))\n'
    )


def _flow_showcase_home(*, has_router: bool) -> str:
    r_import = (
        "from webcompy.components import ComponentContext\nfrom webcompy.router import RouterContext\n"
        if has_router
        else ""
    )
    sig = "ui: FlowUI, context: ComponentContext[RouterContext]" if has_router else "ui: FlowUI"
    title_stmt = '    context.set_title("WebCompy Template")\n' if has_router else ""
    return (
        '"""Flow UI showcase home page."""\n\n'
        f"{r_import}"
        "from webcompy.flow import FlowUI, define_flow_component\n\n\n"
        '@define_flow_component(display="block")\n'
        f"def HomePage({sig}) -> None:\n"
        f"{title_stmt}"
        '    ui.heading("WebComPy Flow UI Showcase", level=2)\n'
        "    with ui.card():\n"
        '        ui.text("Explore Metrics and Parameter Form built with FlowUI.")\n'
    )


def _flow_showcase_metrics(*, has_router: bool) -> str:
    r_import = (
        "from webcompy.components import ComponentContext\nfrom webcompy.router import RouterContext\n"
        if has_router
        else ""
    )
    sig = "ui: FlowUI, context: ComponentContext[RouterContext]" if has_router else "ui: FlowUI"
    title_stmt = '    context.set_title("Metrics - WebCompy Template")\n' if has_router else ""
    return (
        '"""Flow UI showcase metrics and data table page."""\n\n'
        f"{r_import}"
        "from webcompy.flow import FlowUI, define_flow_component\n\n\n"
        '@define_flow_component(display="block")\n'
        f"def MetricsPage({sig}) -> None:\n"
        f"{title_stmt}"
        '    ui.heading("Metrics", level=2)\n'
        "    with ui.columns(2):\n"
        '        ui.stat(label="Active Users", value="128")\n'
        '        ui.stat(label="Latency", value="12 ms")\n'
        "    ui.data_table(\n"
        "        [\n"
        '            {"service": "web", "status": "ok"},\n'
        '            {"service": "worker", "status": "ok"},\n'
        "        ]\n"
        "    )\n"
    )


def _flow_showcase_form(*, has_router: bool) -> str:
    r_import = (
        "from webcompy.components import ComponentContext\nfrom webcompy.router import RouterContext\n"
        if has_router
        else ""
    )
    sig = "ui: FlowUI, context: ComponentContext[RouterContext]" if has_router else "ui: FlowUI"
    title_stmt = '    context.set_title("Parameter Form - WebCompy Template")\n' if has_router else ""
    return (
        '"""Flow UI showcase staged parameter form page."""\n\n'
        "from typing import Any\n\n"
        f"{r_import}"
        "from webcompy.flow import FlowUI, define_flow_component\n"
        "from webcompy.signal import use_state\n\n\n"
        '@define_flow_component(display="block")\n'
        f"def FormPage({sig}) -> None:\n"
        f"{title_stmt}"
        '    project = use_state(lambda: "WebComPy")\n'
        "    threshold = use_state(lambda: 3)\n"
        '    applied = use_state(lambda: "Not applied yet")\n\n'
        "    def _apply(values: dict[str, Any]) -> None:\n"
        "        applied.value = f\"Applied: {values['project']} (P{values['threshold']})\"\n\n"
        '    ui.heading("Parameter Form", level=2)\n'
        '    with ui.parameter_form(on_apply=_apply, apply_label="Apply"):\n'
        '        ui.text_input(value=project, name="project", placeholder="Project name", aria_label="Project name")\n'
        '        ui.slider(value=threshold, name="threshold", min=1, max=5, aria_label="Priority")\n'
        "    ui.text(applied)\n"
    )
