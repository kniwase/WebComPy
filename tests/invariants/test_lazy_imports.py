# browser-dualrun: skip
"""Tests for PEP 562 lazy top-level imports, circular-import safety, and startup deferrals."""

from __future__ import annotations

import concurrent.futures
import json
import pathlib
import subprocess
import sys

import pytest

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_WEBCOMPY_SRC_DIR = _REPO_ROOT / "packages" / "webcompy" / "src" / "webcompy"


def _run_python(code: str) -> str:
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(_REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Subprocess failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout.strip()


pytestmark = pytest.mark.spec("INV-ARCH-012")


def test_import_webcompy_does_not_eagerly_load_optional_subsystems() -> None:
    out = _run_python(
        "\n".join(
            [
                "import json, sys, webcompy",
                "wc = sorted(k for k in sys.modules if k == 'webcompy' or k.startswith('webcompy.'))",
                "print(json.dumps({'total': len(sys.modules), 'wc': wc, 'has_importlib': 'importlib' in webcompy.__dict__}))",
            ]
        )
    )
    data = json.loads(out)
    assert data["has_importlib"] is False
    loaded = data["wc"]
    assert len(loaded) < 15, f"Expected minimal modules on import webcompy, got {loaded}"
    assert "webcompy.resources" not in loaded
    for optional in (
        "webcompy.data",
        "webcompy.flow",
        "webcompy.ui",
        "webcompy.rpc",
        "webcompy.realtime",
        "webcompy.forms",
        "webcompy.ajax",
        "webcompy.storage",
        "sqlite3",
    ):
        assert not any(m == optional or m.startswith(f"{optional}.") for m in loaded), (
            f"Optional subsystem {optional} loaded eagerly: {loaded}"
        )
    assert "sqlite3" not in _run_python("import json, sys, webcompy; print(json.dumps(sorted(sys.modules)))")


def test_minimal_app_init_defers_rpc_and_optional_subsystems() -> None:
    out = _run_python(
        "\n".join(
            [
                "import json, sys",
                "from webcompy.app import WebComPyApp, WebComPyAppConfig",
                "from webcompy.components import define_component",
                "@define_component('min-lazy-root')",
                "def MinLazyRoot(ctx):",
                "    from webcompy.elements import div",
                "    return div['ok']",
                "app = WebComPyApp(root_component=MinLazyRoot, config=WebComPyAppConfig(base_url='/'))",
                "wc_before = sorted(k for k in sys.modules if k == 'webcompy' or k.startswith('webcompy.'))",
                "rpc_before = not any(m == 'webcompy.rpc' or m.startswith('webcompy.rpc.') for m in wc_before)",
                "reg = app.rpc",
                "wc_after = sorted(k for k in sys.modules if k == 'webcompy' or k.startswith('webcompy.'))",
                "print(json.dumps({'rpc_before': rpc_before, 'rpc_type': type(reg).__name__, 'wc_before': wc_before, 'wc_after': wc_after}))",
            ]
        )
    )
    data = json.loads(out)
    assert data["rpc_before"] is True
    assert data["rpc_type"] == "ProcedureRegistry"
    for optional in (
        "webcompy.rpc",
        "webcompy.realtime",
        "webcompy.forms",
        "webcompy.ajax",
        "webcompy.storage",
        "webcompy.flow",
    ):
        assert not any(m == optional or m.startswith(f"{optional}.") for m in data["wc_before"]), (
            f"Optional subsystem {optional} loaded during minimal WebComPyApp.__init__"
        )
    assert any(m.startswith("webcompy.rpc") for m in data["wc_after"])


def test_all_top_level_exports_resolve_cache_and_list_in_dir() -> None:
    out = _run_python(
        "\n".join(
            [
                "import json, webcompy",
                "expected = sorted(webcompy.__all__)",
                "d = dir(webcompy)",
                "missing_in_dir = [n for n in expected if n not in d]",
                "assert not missing_in_dir, f'Missing in dir(): {missing_in_dir}'",
                "resolved = {}",
                "for name in expected:",
                "    val = getattr(webcompy, name)",
                "    assert name in webcompy.__dict__, f'{name} not cached in __dict__'",
                "    assert webcompy.__dict__[name] is val",
                "    resolved[name] = type(val).__name__",
                "print(json.dumps({'count': len(resolved)}))",
            ]
        )
    )
    data = json.loads(out)
    assert data["count"] >= 40


def test_unknown_top_level_attribute_raises_attribute_error() -> None:
    import webcompy

    unknown_symbol = "nonexistent_lazy_symbol_xyz"
    with pytest.raises(AttributeError):
        getattr(webcompy, unknown_symbol)


def test_webcompy_resources_submodule_resolves_lazily_and_is_listed_in_dir() -> None:
    out = _run_python(
        "\n".join(
            [
                "import json, sys, types, webcompy",
                "in_dir_before = 'resources' in dir(webcompy)",
                "loaded_before = 'webcompy.resources' in sys.modules",
                "mod = webcompy.resources",
                "is_module = isinstance(mod, types.ModuleType)",
                "cached = webcompy.__dict__.get('resources') is mod",
                "same_load_text = mod.load_text is webcompy.load_text",
                "same_load_bytes = mod.load_bytes is webcompy.load_bytes",
                "print(json.dumps({'in_dir_before': in_dir_before, 'loaded_before': loaded_before, 'is_module': is_module, 'cached': cached, 'same_load_text': same_load_text, 'same_load_bytes': same_load_bytes}))",
            ]
        )
    )
    data = json.loads(out)
    assert data == {
        "in_dir_before": True,
        "loaded_before": False,
        "is_module": True,
        "cached": True,
        "same_load_text": True,
        "same_load_bytes": True,
    }


def test_ports_package_exports_lazy_keys_without_eager_port_imports() -> None:
    out = _run_python(
        "\n".join(
            [
                "import json, sys, webcompy.ports as ports",
                "assert 'importlib' not in ports.__dict__",
                "assert all(n in dir(ports) for n in ports.__all__)",
                "key = ports.DOM_PORT_KEY",
                "assert key.name == 'webcompy-port-dom'",
                "wc = set(k for k in sys.modules if k.startswith('webcompy.ports.'))",
                "assert 'webcompy.ports._markdown' not in wc",
                "assert 'webcompy.ports._history' not in wc",
                "assert 'webcompy.ports._websocket' not in wc",
                "for name in ports.__all__:",
                "    val = getattr(ports, name)",
                "    assert name in ports.__dict__",
                "print(json.dumps({'ports_count': len(ports.__all__)}))",
            ]
        )
    )
    data = json.loads(out)
    assert data["ports_count"] >= 35


def test_every_webcompy_submodule_imports_in_isolated_subprocess_without_cycles() -> None:
    modules: list[str] = []
    for path in sorted(_WEBCOMPY_SRC_DIR.rglob("*.py")):
        rel = path.relative_to(_WEBCOMPY_SRC_DIR.parent)
        mod = ".".join(rel.parent.parts) if rel.name == "__init__.py" else ".".join((*rel.parent.parts, rel.stem))
        modules.append(mod)

    assert len(modules) > 200

    def _import_one(mod: str) -> tuple[str, int, str]:
        proc = subprocess.run(
            [sys.executable, "-c", f"import {mod}"],
            cwd=str(_REPO_ROOT),
            capture_output=True,
            text=True,
        )
        return (mod, proc.returncode, proc.stderr.strip())

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_import_one, modules))

    failures = [(mod, err) for mod, rc, err in results if rc != 0]
    assert not failures, "Isolated submodule imports failed:\n" + "\n\n".join(
        f"=== {mod} ===\n{err}" for mod, err in failures[:10]
    )


def test_data_and_ui_submodules_resolve_lazily_without_sqlite3() -> None:
    out = _run_python(
        "\n".join(
            [
                "import json, sys, types, webcompy",
                "d = dir(webcompy)",
                "result = {",
                "    'data_in_all': 'data' in webcompy.__all__,",
                "    'ui_in_all': 'ui' in webcompy.__all__,",
                "    'data_in_dir': 'data' in d,",
                "    'ui_in_dir': 'ui' in d,",
                "    'data_loaded_before': 'webcompy.data' in sys.modules,",
                "    'ui_loaded_before': 'webcompy.ui' in sys.modules,",
                "    'sqlite3_before': 'sqlite3' in sys.modules,",
                "}",
                "data_mod = webcompy.data",
                "ui_mod = webcompy.ui",
                "result.update({",
                "    'data_is_module': isinstance(data_mod, types.ModuleType),",
                "    'ui_is_module': isinstance(ui_mod, types.ModuleType),",
                "    'data_cached': webcompy.__dict__.get('data') is data_mod,",
                "    'ui_cached': webcompy.__dict__.get('ui') is ui_mod,",
                "    'sqlite3_after_data': 'sqlite3' in sys.modules,",
                "})",
                "print(json.dumps(result))",
            ]
        )
    )
    assert json.loads(out) == {
        "data_in_all": True,
        "ui_in_all": True,
        "data_in_dir": True,
        "ui_in_dir": True,
        "data_loaded_before": False,
        "ui_loaded_before": False,
        "sqlite3_before": False,
        "data_is_module": True,
        "ui_is_module": True,
        "data_cached": True,
        "ui_cached": True,
        "sqlite3_after_data": False,
    }


def test_webcompy_flow_submodule_resolves_lazily_and_is_listed_in_dir() -> None:
    out = _run_python(
        "\n".join(
            [
                "import json, sys, types, webcompy",
                "in_all_before = 'flow' in webcompy.__all__",
                "in_dir_before = 'flow' in dir(webcompy)",
                "in_submodules = 'flow' in webcompy._SUBMODULES",
                "loaded_before = 'webcompy.flow' in sys.modules",
                "mod = webcompy.flow",
                "is_module = isinstance(mod, types.ModuleType)",
                "cached = webcompy.__dict__.get('flow') is mod",
                "print(json.dumps({'in_all_before': in_all_before, 'in_dir_before': in_dir_before, 'in_submodules': in_submodules, 'loaded_before': loaded_before, 'is_module': is_module, 'cached': cached}))",
            ]
        )
    )
    data = json.loads(out)
    assert data == {
        "in_all_before": True,
        "in_dir_before": True,
        "in_submodules": True,
        "loaded_before": False,
        "is_module": True,
        "cached": True,
    }
