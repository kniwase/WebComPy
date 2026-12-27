import types
from typing import Any, cast
from unittest.mock import patch

import pytest

from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._utils import (
    discover_config,
)
from webcompy_cli.config._build_config import WebComPyBuildConfig


class _FakeModule:
    def __init__(self):
        self.__file__ = __file__
        self.app = None


class TestDiscoverConfig:
    def test_uses_config_path_when_provided(self):
        build_config = WebComPyBuildConfig(app_module=cast("Any", _FakeModule()))
        with patch(
            "webcompy_cli._utils.import_module",
            return_value=types.SimpleNamespace(config=build_config),
        ) as mock:
            result = discover_config("my_app.webcompy_config")
        mock.assert_called_once_with("my_app.webcompy_config")
        assert result is build_config

    def test_raises_when_no_module_and_no_config_path(self):
        with (
            patch("webcompy_cli._utils.import_module", side_effect=ModuleNotFoundError),
            pytest.raises(WebComPyCliException, match="webcompy_config"),
        ):
            discover_config(None)

    def test_raises_when_no_config_in_module(self):
        mock_module = types.SimpleNamespace()
        with (
            patch("webcompy_cli._utils.import_module", return_value=mock_module),
            pytest.raises(WebComPyCliException, match="No 'config' attribute"),
        ):
            discover_config(None)

    def test_raises_when_wrong_config_type(self):
        mock_module = types.SimpleNamespace(config="not a config")
        with (
            patch("webcompy_cli._utils.import_module", return_value=mock_module),
            pytest.raises(WebComPyCliException, match="not a WebComPyBuildConfig"),
        ):
            discover_config(None)

    def test_merges_module_level_lockfile_sync_config_when_unset(self):
        from webcompy_cli.config._server_config import LockfileSyncConfig

        build_config = WebComPyBuildConfig(app_module=cast("Any", _FakeModule()))
        sync_cfg = LockfileSyncConfig(requirements_path="../requirements.txt")
        mock_module = types.SimpleNamespace(config=build_config, lockfile_sync_config=sync_cfg)
        with patch("webcompy_cli._utils.import_module", return_value=mock_module):
            result = discover_config(None)
        assert result is not build_config
        assert build_config.lockfile_sync_config is None
        assert result.lockfile_sync_config == sync_cfg

    def test_merged_lockfile_sync_config_preserves_standalone_override_semantics(self):
        from webcompy_cli.config._server_config import LockfileSyncConfig

        sync_cfg = LockfileSyncConfig(requirements_path="../requirements.txt")
        implicit_cfg = WebComPyBuildConfig(app_module=cast("Any", _FakeModule()), standalone=False)
        with patch(
            "webcompy_cli._utils.import_module",
            return_value=types.SimpleNamespace(config=implicit_cfg, lockfile_sync_config=sync_cfg),
        ):
            merged_implicit = discover_config(None)
        merged_implicit.standalone = True
        merged_implicit.resolve_standalone()
        assert merged_implicit.wasm_serving == "local"
        assert merged_implicit.runtime_serving == "local"

        implicit_standalone = WebComPyBuildConfig(app_module=cast("Any", _FakeModule()), standalone=True)
        with patch(
            "webcompy_cli._utils.import_module",
            return_value=types.SimpleNamespace(config=implicit_standalone, lockfile_sync_config=sync_cfg),
        ):
            merged_standalone = discover_config(None)
        merged_standalone.standalone = False
        merged_standalone.resolve_standalone()
        assert merged_standalone.wasm_serving == "cdn"
        assert merged_standalone.runtime_serving == "cdn"

        explicit_cfg = WebComPyBuildConfig(
            app_module=cast("Any", _FakeModule()), standalone=False, wasm_serving="local"
        )
        with patch(
            "webcompy_cli._utils.import_module",
            return_value=types.SimpleNamespace(config=explicit_cfg, lockfile_sync_config=sync_cfg),
        ):
            merged_explicit = discover_config(None)
        merged_explicit.standalone = False
        merged_explicit.resolve_standalone()
        assert merged_explicit.wasm_serving == "local"
        assert merged_explicit.runtime_serving == "cdn"

    def test_explicit_config_lockfile_sync_config_takes_precedence(self):
        from webcompy_cli.config._server_config import LockfileSyncConfig

        explicit = LockfileSyncConfig(requirements_path="explicit.txt")
        module_cfg = LockfileSyncConfig(requirements_path="module.txt")
        build_config = WebComPyBuildConfig(app_module=cast("Any", _FakeModule()), lockfile_sync_config=explicit)
        mock_module = types.SimpleNamespace(config=build_config, lockfile_sync_config=module_cfg)
        with patch("webcompy_cli._utils.import_module", return_value=mock_module):
            result = discover_config(None)
        assert result is build_config
        assert result.lockfile_sync_config == explicit

    def test_raises_on_invalid_module_level_lockfile_sync_config(self):
        build_config = WebComPyBuildConfig(app_module=cast("Any", _FakeModule()))
        mock_module = types.SimpleNamespace(config=build_config, lockfile_sync_config="bad")
        with (
            patch("webcompy_cli._utils.import_module", return_value=mock_module),
            pytest.raises(WebComPyCliException, match="not a LockfileSyncConfig"),
        ):
            discover_config(None)


@pytest.mark.parametrize("module_name", ["webcompy.testing", "webcompy.cli", "webcompy.cli.config"])
def test_removed_empty_legacy_shims_raise_import_error(module_name: str) -> None:
    import importlib

    with pytest.raises(ImportError):
        importlib.import_module(module_name)
