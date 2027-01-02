"""Three-layer scaffold composition and option constraints for ``webcompy init``."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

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
    raise NotImplementedError


def allowed_routers(mode: DeployMode) -> tuple[RouterMode, ...]:
    """Return allowed router modes for the given deployment mode.

    Args:
        mode: Selected deployment mode.

    Returns:
        Tuple of allowed router mode identifiers.

    """
    raise NotImplementedError


def is_pwa_allowed(mode: DeployMode) -> bool:
    """Return whether PWA configuration is allowed for the deployment mode.

    Args:
        mode: Selected deployment mode.

    Returns:
        True when PWA configuration is compatible with ``mode``.

    """
    raise NotImplementedError


def default_pyodide_serving_for(mode: DeployMode) -> PyodideServing:
    """Return the default Pyodide serving mode for a deployment mode.

    Args:
        mode: Selected deployment mode.

    Returns:
        Default Pyodide serving mode identifier.

    """
    raise NotImplementedError


def default_router_for(mode: DeployMode, boilerplate: BoilerplateLevel) -> RouterMode:
    """Return the default router mode for a deployment mode and boilerplate level.

    Args:
        mode: Selected deployment mode.
        boilerplate: Selected boilerplate size.

    Returns:
        Default router mode identifier.

    """
    raise NotImplementedError


def validate_init_options(options: InitOptions) -> None:
    """Validate resolved options against single-source compatibility rules.

    Args:
        options: Resolved options to validate.

    """
    raise NotImplementedError


def build_scaffold_plan(options: InitOptions, *, base_dir: Path | None = None) -> ScaffoldPlan:
    """Compose a complete three-layer scaffold plan for ``options``.

    Args:
        options: Resolved options describing the target project.
        base_dir: Optional base directory for resolving relative paths; uses
            the current working directory when omitted.

    Returns:
        Pure :class:`ScaffoldPlan` containing files and directories to create.

    """
    raise NotImplementedError


def format_reproduce_command(options: InitOptions) -> str:
    """Format a single-line non-interactive ``webcompy init`` command.

    Args:
        options: Resolved options to encode as CLI flags.

    Returns:
        Shell-friendly command string reproducing the same configuration.

    """
    raise NotImplementedError


def format_completion_summary(plan: ScaffoldPlan) -> str:
    """Format post-scaffold summary, next steps, and reproduce command.

    Args:
        plan: Generated scaffold plan.

    Returns:
        Human-readable multi-line completion message.

    """
    raise NotImplementedError
