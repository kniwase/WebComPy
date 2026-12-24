"""Invariant tests for reactive_view fast path, caching, line tables, and closures."""

from __future__ import annotations

import ast
import importlib.util
import inspect
import sys
import traceback
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from webcompy.components import ComponentContext, WebComPyComponentException, define_component
from webcompy.html import div
from webcompy_testing import TestRenderer


def _load_temp_module(tmp_path: Path, name: str, source: str) -> ModuleType:
    path = tmp_path / f"{name}.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.spec("INV-RVIEW-001")
def test_component_without_reactive_view_skips_source_and_ast_parse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    real_parse = ast.parse
    real_getsource = inspect.getsource
    real_getsourcelines = inspect.getsourcelines

    def spy_parse(*args: Any, **kwargs: Any) -> Any:
        calls.append("parse")
        return real_parse(*args, **kwargs)

    def spy_getsource(*args: Any, **kwargs: Any) -> Any:
        calls.append("getsource")
        return real_getsource(*args, **kwargs)

    def spy_getsourcelines(*args: Any, **kwargs: Any) -> Any:
        calls.append("getsourcelines")
        return real_getsourcelines(*args, **kwargs)

    monkeypatch.setattr(ast, "parse", spy_parse)
    monkeypatch.setattr(inspect, "getsource", spy_getsource)
    monkeypatch.setattr(inspect, "getsourcelines", spy_getsourcelines)

    ns: dict[str, Any] = {
        "define_component": define_component,
        "ComponentContext": ComponentContext,
        "div": div,
    }
    exec(
        "@define_component('plain-no-rview')\n"
        "def PlainNoRview(context: ComponentContext[None]):\n"
        "    return div['ok']\n",
        ns,
    )
    assert calls == []
    with TestRenderer.render(ns["PlainNoRview"]) as result:
        assert "ok" in result.to_html()


@pytest.mark.spec("INV-RVIEW-001")
def test_closure_captured_reactive_view_in_freevars_is_transformed() -> None:
    def make_component(label: str) -> Any:
        from webcompy.reactive_view import reactive_view

        @define_component("freevar-rview-comp")
        def FreevarComp(context: ComponentContext[None]):
            with reactive_view:
                return div[label]

        return FreevarComp

    comp = make_component("captured")
    with TestRenderer.render(comp) as result:
        assert "captured" in result.to_html()


@pytest.mark.spec("INV-RVIEW-002")
def test_repeated_decoration_caches_code_and_preserves_traceback_location(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = (
        "from webcompy.components import define_component\n"
        "from webcompy.html import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "def make_raising(tag, message):\n"
        "    def fail():\n"
        "        raise ValueError(message)\n"
        "\n"
        "    @define_component(tag)\n"
        "    def RaisingComp(context):\n"
        "        with reactive_view:\n"
        "            return div[fail()]\n"
        "\n"
        "    return RaisingComp\n"
    )
    mod_name = "rview_cache_tb_mod"
    parse_calls: list[str] = []
    real_parse = ast.parse

    def spy_parse(src: Any, *args: Any, **kwargs: Any) -> Any:
        parse_calls.append(str(src))
        return real_parse(src, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", spy_parse)
    try:
        mod = _load_temp_module(tmp_path, mod_name, source)
        first = mod.make_raising("raising-comp-one", "first-boom")
        second = mod.make_raising("raising-comp-two", "second-boom")
        assert len(parse_calls) == 1

        with pytest.raises(ValueError, match="first-boom") as exc_first:
            with TestRenderer.render(first):
                pass
        frames = traceback.extract_tb(exc_first.value.__traceback__)
        matching = [f for f in frames if Path(f.filename) == tmp_path / f"{mod_name}.py" and f.name == "RaisingComp"]
        assert matching, f"Expected frame in {tmp_path / f'{mod_name}.py'}, got {frames}"
        assert matching[0].lineno == 12

        with pytest.raises(ValueError, match="second-boom"):
            with TestRenderer.render(second):
                pass
    finally:
        sys.modules.pop(mod_name, None)


@pytest.mark.spec("INV-RVIEW-005")
def test_module_namespace_untouched_and_no_wc_helpers_leaked(tmp_path: Path) -> None:
    source = (
        "from webcompy.components import define_component\n"
        "from webcompy.html import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "GLOBAL_LABEL = 'initial'\n"
        "\n"
        "@define_component('mod-global-rview')\n"
        "def ModGlobalComp(context):\n"
        "    with reactive_view:\n"
        "        return div[GLOBAL_LABEL]\n"
        "\n"
        "def make_nested():\n"
        "    @define_component('nested-mod-global-rview')\n"
        "    def NestedComp(context):\n"
        "        with reactive_view:\n"
        "            return div[GLOBAL_LABEL]\n"
        "    return NestedComp\n"
    )
    mod_name = "rview_globals_clean_mod"
    try:
        mod = _load_temp_module(tmp_path, mod_name, source)
        nested = mod.make_nested()
        with TestRenderer.render(mod.ModGlobalComp) as res1:
            assert "initial" in res1.to_html()
        mod.GLOBAL_LABEL = "rebound"
        with TestRenderer.render(mod.ModGlobalComp) as res2:
            assert "rebound" in res2.to_html()
        with TestRenderer.render(nested) as res3:
            assert "rebound" in res3.to_html()
        leaked = [k for k in mod.__dict__ if k.startswith("_wc_")]
        assert leaked == []
    finally:
        sys.modules.pop(mod_name, None)


@pytest.mark.spec("TEST-RVIEW-011")
def test_nested_component_and_helper_preserve_closures_defaults_annotations_and_globals(
    tmp_path: Path,
) -> None:
    source = (
        "from webcompy.components import define_component\n"
        "from webcompy.html import div, p\n"
        "from webcompy.reactive_view import reactive_view\n"
        "from webcompy.signal import Signal\n"
        "\n"
        "SHARED_TAG = 'v1'\n"
        "\n"
        "def build():\n"
        "    prefix = 'Item'\n"
        "    count = Signal(0)\n"
        "\n"
        "    @define_component('closure-counter-comp')\n"
        "    def Counter(context, step: int = 1, *, suffix: str = '!'):\n"
        "        with reactive_view:\n"
        "            return div[prefix, ':', str(step), ':', count, ':', SHARED_TAG, suffix]\n"
        "\n"
        "    @reactive_view\n"
        "    def label(n: int = 0, *, sep: str = '-') -> object:\n"
        "        return p[prefix, sep, str(n)]\n"
        "\n"
        "    return Counter, label, count\n"
    )
    mod_name = "rview_closures_meta_mod"
    try:
        mod = _load_temp_module(tmp_path, mod_name, source)
        counter_cls, label_fn, count = mod.build()
        assert label_fn.__name__ == "label"
        assert label_fn.__qualname__ == "build.<locals>.label"
        assert label_fn.__module__ == mod_name
        assert label_fn.__defaults__ == (0,)
        assert label_fn.__kwdefaults__ == {"sep": "-"}
        assert "n" in label_fn.__annotations__
        assert "sep" in label_fn.__annotations__
        assert "return" in label_fn.__annotations__

        mod.SHARED_TAG = "v2"
        with TestRenderer.render(counter_cls) as result:
            html_out = result.to_html()
            assert "Item:1:0:v2!" in html_out
            count.value = 5
            assert "Item:1:5:v2!" in result.to_html()

        @define_component("closure-label-host")
        def Host(context: ComponentContext[None]):
            return div[label_fn()]

        with TestRenderer.render(Host) as host_res:
            assert "Item-0" in host_res.to_html()
    finally:
        sys.modules.pop(mod_name, None)


@pytest.mark.spec("TEST-RVIEW-015")
def test_exec_defined_component_with_reactive_view_reports_missing_source() -> None:
    from webcompy.reactive_view import reactive_view

    ns: dict[str, Any] = {
        "define_component": define_component,
        "reactive_view": reactive_view,
        "div": div,
    }
    with pytest.raises(WebComPyComponentException) as exc_info:
        exec(
            "@define_component('exec-rview-comp')\n"
            "def ExecRviewComp(context):\n"
            "    with reactive_view:\n"
            "        return div['nope']\n",
            ns,
        )
    msg = str(exc_info.value)
    assert "ExecRviewComp" in msg
    assert ".py" in msg


@pytest.mark.spec("TEST-RVIEW-015")
def test_source_lookup_failure_reports_guidance_while_plain_exec_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.reactive_view import reactive_view

    ns_plain: dict[str, Any] = {"define_component": define_component, "div": div}
    exec(
        "@define_component('exec-plain-ok')\n"
        "def ExecPlainOk(context):\n"
        "    return div['fine']\n",
        ns_plain,
    )
    with TestRenderer.render(ns_plain["ExecPlainOk"]) as res:
        assert "fine" in res.to_html()

    def boom_source(*args: Any, **kwargs: Any) -> Any:
        raise OSError("source unavailable")

    monkeypatch.setattr(inspect, "getsourcelines", boom_source)
    monkeypatch.setattr(inspect, "getsource", boom_source)

    with pytest.raises(WebComPyComponentException) as exc_info:

        @define_component("forced-missing-src")
        def ForcedMissing(context: ComponentContext[None]):
            with reactive_view:
                return div["x"]

    msg = str(exc_info.value)
    assert "ForcedMissing" in msg
    assert ".py" in msg
