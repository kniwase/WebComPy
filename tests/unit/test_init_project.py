# browser-dualrun: skip
from __future__ import annotations

import importlib.util
import sys
from typing import TYPE_CHECKING

from webcompy_cli._init_project import init_project
from webcompy_cli._static_files import get_static_files

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_init_project_creates_app_static_dir_matching_build_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    init_project()

    assert (tmp_path / "webcompy_config.py").is_file()
    assert (tmp_path / "app" / "app.py").is_file()
    assert (tmp_path / "app" / "router.py").is_file()
    assert (tmp_path / "app" / "static").is_dir()
    assert not (tmp_path / "static").exists()

    monkeypatch.syspath_prepend(str(tmp_path))
    for mod_name in [k for k in sys.modules if k == "app" or k.startswith("app.") or k == "_test_init_config"]:
        monkeypatch.delitem(sys.modules, mod_name, raising=False)

    spec = importlib.util.spec_from_file_location("_test_init_config", tmp_path / "webcompy_config.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["_test_init_config"] = module
    spec.loader.exec_module(module)

    static_dir = (module.config.app_package_path / module.config.static_files_dir).absolute()
    assert static_dir == (tmp_path / "app" / "static").resolve()
    assert get_static_files(static_dir) == ()
