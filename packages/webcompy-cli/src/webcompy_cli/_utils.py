"""Shared utilities for config discovery and runtime directories."""

from __future__ import annotations

import dataclasses
import pathlib
from importlib import import_module

from webcompy_cli._exception import WebComPyCliException
from webcompy_cli.config._build_config import WebComPyBuildConfig, _Sentinel
from webcompy_cli.config._server_config import LockfileSyncConfig


def discover_config(module_path: str | None = None) -> WebComPyBuildConfig:
    """Discover and return the build configuration.

    If ``config.lockfile_sync_config`` is ``None`` and the config module
    defines a top-level ``lockfile_sync_config``, a copy of ``config`` with
    that value merged is returned.

    Args:
        module_path: Dotted import path of the config module. When
            ``None``, ``webcompy_config`` is imported.

    Returns:
        The ``WebComPyBuildConfig`` instance found in the module.

    Raises:
        WebComPyCliException: If the module cannot be imported, the
            ``config`` attribute is missing or has the wrong type, or a
            module-level ``lockfile_sync_config`` has the wrong type.

    """
    if module_path:
        try:
            config_module = import_module(module_path)
        except ModuleNotFoundError:
            raise WebComPyCliException(
                f"No python module named '{module_path}'",
            ) from None
    else:
        try:
            config_module = import_module("webcompy_config")
        except ModuleNotFoundError:
            raise WebComPyCliException(
                "No python module named 'webcompy_config'. Provide --config flag or create webcompy_config.py.",
            ) from None
    config = getattr(config_module, "config", None)
    if config is None:
        raise WebComPyCliException(
            "No 'config' attribute in config module. "
            "Define 'config = WebComPyBuildConfig(app_module, ...)' in the config file.",
        )
    if not isinstance(config, WebComPyBuildConfig):
        raise WebComPyCliException(
            "'config' is not a WebComPyBuildConfig instance",
        )
    if config.lockfile_sync_config is None:
        module_sync_config = getattr(config_module, "lockfile_sync_config", None)
        if module_sync_config is not None:
            if not isinstance(module_sync_config, LockfileSyncConfig):
                raise WebComPyCliException(
                    "'lockfile_sync_config' is not a LockfileSyncConfig instance",
                )
            return dataclasses.replace(
                config,
                lockfile_sync_config=module_sync_config,
                wasm_serving=None if isinstance(config._explicit_wasm_serving, _Sentinel) else config.wasm_serving,
                runtime_serving=(
                    None if isinstance(config._explicit_runtime_serving, _Sentinel) else config.runtime_serving
                ),
            )
    return config


def get_webcompy_packge_dir(path: pathlib.Path | None = None) -> pathlib.Path:
    import webcompy

    p = webcompy.__file__
    assert p is not None
    return pathlib.Path(p).parent


def ensure_webcompy_modules_dir(modules_dir: pathlib.Path) -> None:
    modules_dir.mkdir(parents=True, exist_ok=True)
    gitignore = modules_dir / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("*\n", encoding="utf-8")


def generate_app_version(app_version: str | None = None) -> str:
    if app_version is not None:
        return app_version
    return "0.0.0"
