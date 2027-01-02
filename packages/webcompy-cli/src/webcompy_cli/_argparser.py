"""Command-line argument parsing for the ``webcompy`` CLI."""

import sys
from argparse import ArgumentParser
from typing import Any, Literal


def _add_build_override_args(parser: ArgumentParser) -> None:
    serve_all_deps_flags = parser.add_mutually_exclusive_group()
    serve_all_deps_flags.add_argument(
        "--serve-all-deps",
        action="store_true",
        default=None,
        dest="serve_all_deps",
        help="bundle all pure-Python deps into app wheel (default)",
    )
    serve_all_deps_flags.add_argument(
        "--no-serve-all-deps",
        action="store_false",
        dest="serve_all_deps",
        help="load CDN-available pure-Python deps from Pyodide CDN",
    )
    parser.add_argument(
        "--wasm-serving",
        choices=["cdn", "local"],
        default=None,
        help="WASM package serving mode: 'cdn' (default) or 'local'",
    )
    parser.add_argument(
        "--runtime-serving",
        choices=["cdn", "local"],
        default=None,
        help="Pyodide runtime serving mode: 'cdn' (default) or 'local'",
    )
    standalone_flags = parser.add_mutually_exclusive_group()
    standalone_flags.add_argument(
        "--standalone",
        action="store_true",
        default=None,
        dest="standalone",
        help="enable standalone mode (all assets served locally)",
    )
    standalone_flags.add_argument(
        "--no-standalone",
        action="store_false",
        dest="standalone",
        help="disable standalone mode (default)",
    )
    parser.add_argument(
        "--wheel-mode",
        choices=["bundled", "split"],
        default=None,
        help="wheel bundling mode: 'bundled' (default) or 'split'",
    )


def _add_shared_build_args(parser: ArgumentParser) -> None:
    parser.add_argument(
        "--config",
        type=str,
        help="Python import path for config module (e.g., my_project.webcompy_config)",
    )
    _add_build_override_args(parser)


def get_params() -> tuple[Literal["run", "start", "generate", "prebuild", "init", "lock", "inspect"], dict[str, Any]]:
    def _command(subcommand_name: str):
        return lambda: subcommand_name

    maincommand = "webcompy"
    parser = ArgumentParser(
        prog=maincommand,
        add_help=True,
        epilog="Documentation: https://webcompy.net/documents/ | LLM docs: https://webcompy.net/llms.txt",
    )
    subparsers = parser.add_subparsers()

    # run
    subcommand_name = "run"
    parser_run = subparsers.add_parser(
        subcommand_name,
        help=f"Runs a single Python script with dev reload. See `{maincommand} {subcommand_name} --help` for options.",
    )
    parser_run.add_argument(
        "target",
        type=str,
        help="script target formatted as <script.py> or <script.py>:<attr>",
    )
    parser_run.add_argument(
        "--no-reload",
        action="store_true",
        default=False,
        help="disable hot reload file watching",
    )
    parser_run.add_argument(
        "--port",
        type=int,
        default=None,
        help="server port (1-65535; overrides [tool.webcompy].port and default 8080)",
    )
    parser_run.add_argument(
        "--dep",
        action="append",
        default=None,
        help="extra browser dependency specifier (repeatable)",
    )
    _add_build_override_args(parser_run)
    parser_run.set_defaults(__command_getter__=_command(subcommand_name))

    # start
    subcommand_name = "start"
    parser_start = subparsers.add_parser(
        subcommand_name,
        help=f"Starts HTTP server. See `{maincommand} {subcommand_name} --help` for options.",
    )
    parser_start.add_argument(
        "--dev",
        action="store_true",
        help="launch dev server with hot-reload",
    )
    parser_start.add_argument(
        "--port",
        type=int,
        help="server port",
    )
    parser_start.add_argument(
        "--prebuilt",
        nargs="?",
        const="",
        default=None,
        metavar="DIR",
        help="serve from prebuilt artifacts without build-time resolution",
    )
    parser_start.add_argument(
        "--no-serve-assets",
        action="store_true",
        help="disable serving framework assets and static files (for CDN / asset offloading)",
    )
    _add_shared_build_args(parser_start)
    parser_start.set_defaults(__command_getter__=_command(subcommand_name))

    # generate
    subcommand_name = "generate"
    parser_generate = subparsers.add_parser(
        subcommand_name,
        help=f"Generates static html files. See `{maincommand} {subcommand_name} --help` for options.",
    )
    parser_generate.add_argument(
        "target",
        nargs="?",
        default=None,
        help="optional single-script target (<script.py> or <script.py>:<attr>)",
    )
    parser_generate.add_argument(
        "--dist",
        type=str,
        default=None,
        help="dist dir",
    )
    parser_generate.add_argument(
        "--out",
        type=str,
        default=None,
        help="output HTML file path for single-script --single-file mode",
    )
    parser_generate.add_argument(
        "--dep",
        action="append",
        default=None,
        help="extra browser dependency specifier for single-script mode (repeatable)",
    )
    parser_generate.add_argument(
        "--single-file",
        action="store_true",
        default=None,
        dest="single_file",
        help="emit a self-contained single HTML file with inline assets",
    )
    _add_shared_build_args(parser_generate)
    parser_generate.set_defaults(__command_getter__=_command(subcommand_name))

    # prebuild
    subcommand_name = "prebuild"
    parser_prebuild = subparsers.add_parser(
        subcommand_name,
        help=f"Materializes deployable prebuilt artifacts. See `{maincommand} {subcommand_name} --help` for options.",
    )
    parser_prebuild.add_argument(
        "--out",
        type=str,
        default=None,
        help="prebuild output directory (relative to CWD)",
    )
    parser_prebuild.add_argument(
        "--prerender",
        choices=["none", "static", "all"],
        default=None,
        help="prerender depth policy: 'none', 'static', or 'all'",
    )
    parser_prebuild.add_argument(
        "--emit-python",
        type=str,
        default=None,
        help="emit standalone Python module defining PREBUILD: PrebuildManifest",
    )
    embed_flags = parser_prebuild.add_mutually_exclusive_group()
    embed_flags.add_argument(
        "--embed-resources",
        action="store_true",
        default=None,
        dest="embed_resources",
        help="embed allow-listed resources into --emit-python output (default)",
    )
    embed_flags.add_argument(
        "--no-embed-resources",
        action="store_false",
        dest="embed_resources",
        help="omit in-memory resource bytes from --emit-python output",
    )
    _add_shared_build_args(parser_prebuild)
    parser_prebuild.set_defaults(__command_getter__=_command(subcommand_name))

    # init
    subcommand_name = "init"
    parser_init = subparsers.add_parser(
        subcommand_name,
        help=f"Scaffolds a new WebComPy project. See `{maincommand} {subcommand_name} --help` for options.",
    )
    parser_init.add_argument(
        "directory",
        nargs="?",
        default=None,
        help="target directory (defaults to '.' when omitted)",
    )
    parser_init.add_argument(
        "--style",
        choices=["elements", "reactive-view", "flow"],
        default=None,
        help=(
            "authoring style: 'elements' (explicit repeat()/switch(), default with --yes), "
            "'reactive-view' (elements + with reactive_view:), or 'flow' (top-down FlowUI builder)"
        ),
    )
    parser_init.add_argument(
        "--boilerplate",
        choices=["minimal", "standard", "showcase"],
        default=None,
        help="starter template size: 'minimal', 'standard' (default with --yes), or 'showcase'",
    )
    parser_init.add_argument(
        "--mode",
        choices=["ssg", "ssr", "single-file"],
        default=None,
        help="deployment mode: 'ssg' (default with --yes), 'ssr', or 'single-file'",
    )
    parser_init.add_argument(
        "--pyodide-serving",
        choices=["local", "cdn"],
        default=None,
        help=(
            "Pyodide asset delivery: 'local' (self-hosted, recommended for ssg/ssr) or 'cdn' (required for single-file)"
        ),
    )
    parser_init.add_argument(
        "--router",
        choices=["history", "hash", "none"],
        default=None,
        help="routing mode: 'history', 'hash', or 'none' ('history' is disallowed for single-file)",
    )
    pwa_flags = parser_init.add_mutually_exclusive_group()
    pwa_flags.add_argument(
        "--pwa",
        action="store_true",
        default=None,
        dest="pwa",
        help="include PWAConfig in webcompy_config.py (disallowed for single-file)",
    )
    pwa_flags.add_argument(
        "--no-pwa",
        action="store_false",
        dest="pwa",
        help="omit PWAConfig from webcompy_config.py",
    )
    worker_flags = parser_init.add_mutually_exclusive_group()
    worker_flags.add_argument(
        "--worker",
        action="store_true",
        default=None,
        dest="worker",
        help="include a sample Web Worker and register it on the app",
    )
    worker_flags.add_argument(
        "--no-worker",
        action="store_false",
        dest="worker",
        help="omit the sample Web Worker",
    )
    pyproject_flags = parser_init.add_mutually_exclusive_group()
    pyproject_flags.add_argument(
        "--pyproject",
        action="store_true",
        default=None,
        dest="pyproject",
        help="generate a minimal pyproject.toml (default when absent)",
    )
    pyproject_flags.add_argument(
        "--no-pyproject",
        action="store_false",
        dest="pyproject",
        help="do not generate pyproject.toml",
    )
    parser_init.add_argument(
        "--port",
        type=int,
        default=None,
        help="default dev server port written to WebComPyServerConfig (default: 8080)",
    )
    parser_init.add_argument(
        "-y",
        "--yes",
        action="store_true",
        default=False,
        help="accept defaults for omitted options and skip interactive prompts",
    )
    parser_init.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="overwrite existing project files without prompting",
    )
    parser_init.set_defaults(__command_getter__=_command(subcommand_name))

    # lock
    subcommand_name = "lock"
    parser_lock = subparsers.add_parser(
        subcommand_name,
        help="Generates or updates webcompy-lock.json.",
    )
    parser_lock.add_argument(
        "--config",
        type=str,
        help="Python import path for config module (e.g., my_project.webcompy_config)",
    )
    lock_flags = parser_lock.add_mutually_exclusive_group()
    lock_flags.add_argument(
        "--export",
        action="store_true",
        help="Export lock file dependencies to requirements.txt",
    )
    lock_flags.add_argument(
        "--sync",
        action="store_true",
        help="Compare lock file with requirements.txt/pyproject.toml",
    )
    lock_flags.add_argument(
        "--install",
        action="store_true",
        help="Export and install lock file dependencies",
    )
    parser_lock.set_defaults(__command_getter__=_command(subcommand_name))

    # inspect (delegates to _inspect.py for sub-subcommand parsing)
    subcommand_name = "inspect"
    parser_inspect = subparsers.add_parser(
        subcommand_name,
        help=f"Inspect a WebComPy application. See `{maincommand} {subcommand_name} --help` for subcommands.",
    )
    parser_inspect.set_defaults(__command_getter__=_command(subcommand_name))

    # parse
    args = parser.parse_args()
    if hasattr(args, "__command_getter__"):
        subcommand_name = args.__command_getter__()
        args_dict = {n: getattr(args, n) for n in dir(args) if not n.startswith("_")}
        if subcommand_name == "run" and args_dict.get("port") is not None:
            port_val = args_dict["port"]
            if not (1 <= port_val <= 65535):
                parser.error("--port must be between 1 and 65535")
        if subcommand_name == "generate":
            has_target = args_dict.get("target") is not None
            if has_target and args_dict.get("config") is not None:
                parser.error("Cannot combine a single-script target with --config")
            if not has_target and args_dict.get("out") is not None:
                parser.error("--out is only supported with a single-script target")
            if not has_target and args_dict.get("dep") is not None:
                parser.error("--dep is only supported with a single-script target")
            if args_dict.get("out") is not None and args_dict.get("dist") is not None:
                parser.error("Cannot combine --out and --dist")
        if (
            subcommand_name == "prebuild"
            and args_dict.get("embed_resources") is not None
            and not args_dict.get("emit_python")
        ):
            parser.error("--embed-resources and --no-embed-resources require --emit-python")
        if subcommand_name == "start" and args_dict.get("prebuilt") is not None:
            incompatible: list[tuple[str, bool]] = [
                ("--dev", bool(args_dict.get("dev"))),
                ("--serve-all-deps / --no-serve-all-deps", args_dict.get("serve_all_deps") is not None),
                ("--wasm-serving", args_dict.get("wasm_serving") is not None),
                ("--runtime-serving", args_dict.get("runtime_serving") is not None),
                ("--standalone / --no-standalone", args_dict.get("standalone") is not None),
                ("--wheel-mode", args_dict.get("wheel_mode") is not None),
            ]
            for flag_name, is_set in incompatible:
                if is_set:
                    parser.error(f"Cannot combine --prebuilt with {flag_name}")
        return subcommand_name, args_dict
    else:
        parser.print_help()
        sys.exit()
