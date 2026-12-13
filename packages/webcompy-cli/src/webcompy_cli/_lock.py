"""``webcompy lock`` command implementation."""

from __future__ import annotations

import sys

from webcompy_cli._argparser import get_params
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._lockfile import LOCKFILE_NAME, resolve_lockfile
from webcompy_cli._lockfile_sync import (
    discover_project_root,
    discover_requirements_path,
    export_requirements,
    install_requirements,
    record_requirements_path,
    resolve_dependencies,
    resolve_worker_dependencies,
    resolve_worker_package_layouts,
    sync,
)
from webcompy_cli._utils import (
    discover_config,
    ensure_webcompy_modules_dir,
)
from webcompy_server._html import PYSCRIPT_VERSION


def lock_command() -> None:
    _, args = get_params()
    config = discover_config(args.get("config"))
    resolve_dependencies(config)
    assert config.dependencies is not None
    worker_layouts = resolve_worker_package_layouts(config, app=config.app)
    worker_dependencies = resolve_worker_dependencies(config, app=config.app)

    export_flag = args.get("export", False)
    sync_flag = args.get("sync", False)
    install_flag = args.get("install", False)

    if export_flag or sync_flag or install_flag:
        lockfile_path = config.app_package_path / LOCKFILE_NAME

        from webcompy_cli._lockfile import load_lockfile

        lockfile = load_lockfile(lockfile_path)
        if lockfile is None:
            print("Error: Lock file not found. Run 'webcompy lock' first.", file=sys.stderr)
            sys.exit(1)

        if export_flag:
            requirements_path = discover_requirements_path(config.app_package_path, config.lockfile_sync_config)
            export_requirements(lockfile, requirements_path)
            print(requirements_path)
            if config.lockfile_sync_config is None or config.lockfile_sync_config.requirements_path is None:
                record_requirements_path(config.app_package_path, requirements_path)
        elif sync_flag:
            try:
                project_root = discover_project_root(config.app_package_path)
            except WebComPyCliException:
                if not worker_layouts:
                    raise
                project_root = config.app_package_path
            report_lines = sync(
                lockfile,
                project_root,
                config.lockfile_sync_config.sync_group if config.lockfile_sync_config else None,
                worker_configs=config.workers,
                worker_layouts=worker_layouts or None,
                app_package_path=config.app_package_path,
            )
            for line in report_lines:
                print(line)
        elif install_flag:
            requirements_path = discover_requirements_path(config.app_package_path, config.lockfile_sync_config)
            install_requirements(lockfile, requirements_path)
    else:
        lockfile_path = config.app_package_path / LOCKFILE_NAME
        modules_dir = config.app_package_path / ".webcompy_modules"
        ensure_webcompy_modules_dir(modules_dir)
        _lockfile, errors, warnings = resolve_lockfile(
            config.dependencies,
            PYSCRIPT_VERSION,
            lockfile_path,
            modules_dir,
            wasm_serving=config.wasm_serving or "cdn",
            runtime_serving=config.runtime_serving or "cdn",
            standalone=config.standalone,
            worker_dependencies=worker_dependencies,
            include_micropython=config.runtime_mode == "micropython-worker",
        )
        for warning in warnings:
            print(f"Warning: {warning}", file=sys.stderr)
        if errors:
            for err in errors:
                print(f"Error: {err}", file=sys.stderr)
            sys.exit(1)
        print(lockfile_path)
