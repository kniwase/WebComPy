# browser-dualrun: skip

from __future__ import annotations

import importlib
import importlib.util
import platform
import sys
import types

import pytest

import webcompy.aio._aio as aio_mod
import webcompy.utils._environment as env_mod
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements import html
from webcompy.elements.types._dynamic import _run_refresh_sync
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Signal
from webcompy_server._context import ServerRenderContext


def _reload_env(monkeypatch: pytest.MonkeyPatch, system: str, find_spec_result: object) -> tuple[bool, str]:
    monkeypatch.setattr(platform, "system", lambda: system)

    def fake_find_spec(name: str, package: str | None = None):
        if name == "pyscript":
            return find_spec_result
        return None

    monkeypatch.setattr(importlib.util, "find_spec", fake_find_spec)
    reloaded = importlib.reload(env_mod)
    return reloaded.IS_EMSCRIPTEN, reloaded.ENVIRONMENT


def test_environment_detection_three_runtime_modes(monkeypatch: pytest.MonkeyPatch):
    try:
        is_em, env = _reload_env(monkeypatch, "Emscripten", object())
        assert is_em is True
        assert env == "pyscript"

        is_em, env = _reload_env(monkeypatch, "Emscripten", None)
        assert is_em is True
        assert env == "other"

        is_em, env = _reload_env(monkeypatch, "Linux", None)
        assert is_em is False
        assert env == "other"
    finally:
        monkeypatch.undo()
        importlib.reload(env_mod)


def test_has_pyscript_handles_value_error_from_find_spec(monkeypatch: pytest.MonkeyPatch):
    def raising_find_spec(name: str, package: str | None = None):
        raise ValueError("module.__spec__ is None")

    monkeypatch.setattr(platform, "system", lambda: "Emscripten")
    monkeypatch.setattr(importlib.util, "find_spec", raising_find_spec)

    monkeypatch.setitem(sys.modules, "pyscript", types.ModuleType("pyscript"))
    assert env_mod._get_environment() == "pyscript"

    monkeypatch.setitem(sys.modules, "pyscript", None)  # type: ignore[arg-type]
    assert env_mod._get_environment() == "other"


@pytest.mark.asyncio
async def test_server_emscripten_drains_async_signal_callbacks_without_nest_asyncio(
    monkeypatch: pytest.MonkeyPatch,
):
    import nest_asyncio2

    monkeypatch.setattr(aio_mod, "IS_EMSCRIPTEN", True)
    monkeypatch.setattr(aio_mod, "ENVIRONMENT", "other")
    monkeypatch.setattr(env_mod, "IS_EMSCRIPTEN", True)
    monkeypatch.setattr(env_mod, "ENVIRONMENT", "other")

    def fail_apply(*_args, **_kwargs):
        raise AssertionError("nest_asyncio2.apply must not be called on Emscripten")

    monkeypatch.setattr(nest_asyncio2, "apply", fail_apply)

    sig = Signal("initial")
    events: list[str] = []

    async def on_sig(val: str) -> None:
        events.append(f"async:{val}")

    sig.on_after_updating(on_sig)

    refreshed: list[str] = []

    async def refresh_fn(arg: str) -> None:
        refreshed.append(arg)

    @define_component()
    def TestApp(_ctx: ComponentContext[None]):
        return html.DIV({}, "hello")

    app = WebComPyApp(root_component=TestApp, config=WebComPyAppConfig())
    app._render_context_class = ServerRenderContext
    ctx = app.create_render_context("/")
    try:
        with ctx.di_scope:
            sig.value = "updated"
            _run_refresh_sync(refresh_fn, "dyn")
            assert events == []
            assert refreshed == []
            scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            assert events == ["async:updated"]
            assert refreshed == ["dyn"]
    finally:
        ctx.dispose()
