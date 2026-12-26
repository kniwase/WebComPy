"""Acceptance tests for canonical webcompy.reactive_view import and singleton protocol."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

from webcompy.components import WebComPyComponentException

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]


def _run_python(code: str) -> dict[str, object]:
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(_REPO_ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Subprocess failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return json.loads(proc.stdout.strip())


@pytest.mark.spec("TEST-RVIEW-010")
def test_lazy_import_and_package_first_order() -> None:
    data = _run_python(
        "\n".join(
            [
                "import json, sys, webcompy",
                "loaded_before = 'webcompy.reactive_view' in sys.modules",
                "in_dir = 'reactive_view' in dir(webcompy)",
                "from webcompy import elements",
                "in_elements = hasattr(elements, 'reactive_view')",
                "from webcompy.reactive_view import reactive_view",
                "import webcompy.reactive_view as mod",
                "print(json.dumps({",
                "    'loaded_before': loaded_before,",
                "    'in_dir': in_dir,",
                "    'in_elements': in_elements,",
                "    'pkg_is_mod': webcompy.reactive_view is mod,",
                "    'singleton_match': mod.reactive_view is reactive_view,",
                "    'singleton_is_not_mod': reactive_view is not mod,",
                "}))",
            ]
        )
    )
    assert data == {
        "loaded_before": False,
        "in_dir": True,
        "in_elements": False,
        "pkg_is_mod": True,
        "singleton_match": True,
        "singleton_is_not_mod": True,
    }


@pytest.mark.spec("TEST-RVIEW-010")
def test_submodule_first_import_order() -> None:
    data = _run_python(
        "\n".join(
            [
                "import json",
                "from webcompy.reactive_view import reactive_view",
                "import webcompy",
                "import webcompy.reactive_view as mod",
                "from webcompy import elements",
                "print(json.dumps({",
                "    'pkg_is_mod': webcompy.reactive_view is mod,",
                "    'singleton_match': mod.reactive_view is reactive_view,",
                "    'in_dir': 'reactive_view' in dir(webcompy),",
                "    'in_elements': hasattr(elements, 'reactive_view'),",
                "}))",
            ]
        )
    )
    assert data == {
        "pkg_is_mod": True,
        "singleton_match": True,
        "in_dir": True,
        "in_elements": False,
    }


@pytest.mark.spec("TEST-RVIEW-010")
def test_untransformed_return_block_raises_guidance() -> None:
    from webcompy.reactive_view import reactive_view

    def plain() -> None:
        with reactive_view:
            pass

    with pytest.raises(WebComPyComponentException) as exc_info:
        plain()
    msg = str(exc_info.value)
    assert "@define_component()" in msg
    assert "@reactive_view" in msg


@pytest.mark.spec("TEST-RVIEW-010")
def test_untransformed_handle_block_raises_guidance() -> None:
    from webcompy.reactive_view import ReactiveViewSlot, reactive_view

    def plain() -> None:
        with reactive_view() as box:
            assert isinstance(box, ReactiveViewSlot)

    with pytest.raises(WebComPyComponentException) as exc_info:
        plain()
    msg = str(exc_info.value)
    assert "@define_component()" in msg
    assert "@reactive_view" in msg
