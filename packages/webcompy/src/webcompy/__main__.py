"""Command-line entry point delegating to ``webcompy-cli``."""

import os
import sys


def main():
    cwd = os.getcwd()
    if cwd not in sys.path and "" not in sys.path:
        sys.path.insert(0, cwd)

    try:
        from webcompy_cli._argparser import get_params
        from webcompy_cli._generate import generate_static_site
        from webcompy_cli._init_project import run_init_cli
        from webcompy_cli._inspect import run_inspect
        from webcompy_cli._lock import lock_command
        from webcompy_cli._prebuild import run_prebuild
        from webcompy_cli._server import run_script_server, run_server
    except ImportError:
        print(
            "webcompy-cli is not installed. Install with: pip install webcompy[cli]",
            file=sys.stderr,
        )
        sys.exit(1)

    if len(sys.argv) > 1 and sys.argv[1] == "inspect":
        run_inspect()
        return

    import asyncio

    command, args = get_params()
    if command == "run":
        run_script_server()
    elif command == "start":
        run_server()
    elif command == "generate":
        asyncio.run(generate_static_site())
    elif command == "prebuild":
        run_prebuild()
    elif command == "init":
        run_init_cli(args)
    elif command == "lock":
        lock_command()


if __name__ == "__main__":
    main()
