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
from webcompy.elements import raw as html
from webcompy.elements.types._dynamic import _run_refresh_sync
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Signal
from webcompy_server._context import ServerRenderContext


def _reload_env(
    monkeypatch: pytest.MonkeyPatch,
    system: str,
    js_mod: types.ModuleType | None = None,
):
    monkeypatch.setattr(platform, "system", lambda: system)
    if js_mod is not None:
        monkeypatch.setitem(sys.modules, "js", js_mod)
    else:
        monkeypatch.delitem(sys.modules, "js", raising=False)
    reloaded = importlib.reload(env_mod)
    return (
        reloaded.IS_EMSCRIPTEN,
        reloaded.IS_BROWSER,
        reloaded.IS_BROWSER_MAIN,
        reloaded.IS_WORKER,
        reloaded.IS_SERVER,
        reloaded.ENVIRONMENT,
    )


def test_environment_detection_three_runtime_modes(monkeypatch: pytest.MonkeyPatch):
    try:
        main_js = types.ModuleType("js")
        main_js.window = object()  # type: ignore[attr-defined]
        main_js.document = object()  # type: ignore[attr-defined]
        assert _reload_env(monkeypatch, "Emscripten", main_js) == (
            True,
            True,
            True,
            False,
            False,
            "browser-main",
        )

        worker_host_js = types.ModuleType("js")
        worker_host_js.__webcompy_worker_host__ = object()  # type: ignore[attr-defined]
        assert _reload_env(monkeypatch, "Emscripten", worker_host_js) == (
            True,
            True,
            False,
            True,
            False,
            "browser-worker",
        )

        class _FakeWorkerGlobalScope:
            pass

        worker_scope_js = types.ModuleType("js")
        worker_scope_js.WorkerGlobalScope = _FakeWorkerGlobalScope  # type: ignore[attr-defined]
        worker_scope_js.globalThis = _FakeWorkerGlobalScope()  # type: ignore[attr-defined]
        assert _reload_env(monkeypatch, "Emscripten", worker_scope_js) == (
            True,
            True,
            False,
            True,
            False,
            "browser-worker",
        )

        assert _reload_env(monkeypatch, "Emscripten", None) == (
            True,
            False,
            False,
            False,
            True,
            "server",
        )

        assert _reload_env(monkeypatch, "Linux", None) == (
            False,
            False,
            False,
            False,
            True,
            "server",
        )
    finally:
        monkeypatch.undo()
        importlib.reload(env_mod)
        import webcompy.utils as utils_mod

        importlib.reload(utils_mod)


def test_utils_reexports_environment_flags():
    from webcompy.utils import IS_BROWSER, IS_BROWSER_MAIN, IS_SERVER, IS_WORKER

    assert IS_BROWSER is env_mod.IS_BROWSER
    assert IS_BROWSER_MAIN is env_mod.IS_BROWSER_MAIN
    assert IS_WORKER is env_mod.IS_WORKER
    assert IS_SERVER is env_mod.IS_SERVER


def test_detect_environment_worker_without_window(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(platform, "system", lambda: "Emscripten")
    fake_js = types.ModuleType("js")
    fake_js.WorkerGlobalScope = type("WorkerGlobalScope", (), {})  # type: ignore[attr-defined]
    fake_js.globalThis = object()  # type: ignore[attr-defined]
    fake_js.window = None  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "js", fake_js)
    assert env_mod._detect_environment() == "browser-worker"


@pytest.mark.asyncio
async def test_server_emscripten_drains_async_signal_callbacks_without_nest_asyncio(
    monkeypatch: pytest.MonkeyPatch,
):
    import nest_asyncio2

    monkeypatch.setattr(aio_mod, "IS_EMSCRIPTEN", True)
    monkeypatch.setattr(aio_mod, "IS_BROWSER_MAIN", False)
    monkeypatch.setattr(env_mod, "IS_EMSCRIPTEN", True)
    monkeypatch.setattr(env_mod, "IS_BROWSER_MAIN", False)
    monkeypatch.setattr(env_mod, "ENVIRONMENT", "server")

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


def test_worker_logging_uses_js_console_without_touching_window(monkeypatch: pytest.MonkeyPatch):
    import webcompy.logging as logging_mod

    recorded: list[tuple[str, str]] = []

    class _FakeConsole:
        def debug(self, msg: str) -> None:
            recorded.append(("debug", msg))

        def info(self, msg: str) -> None:
            recorded.append(("info", msg))

        def warn(self, msg: str) -> None:
            recorded.append(("warn", msg))

        def error(self, msg: str) -> None:
            recorded.append(("error", msg))

    fake_js = types.ModuleType("js")
    fake_js.console = _FakeConsole()  # type: ignore[attr-defined]

    monkeypatch.setattr(env_mod, "ENVIRONMENT", "browser-worker")
    monkeypatch.setattr(env_mod, "IS_WORKER", True)
    monkeypatch.setattr(env_mod, "IS_BROWSER_MAIN", False)
    monkeypatch.setitem(sys.modules, "js", fake_js)

    try:
        reloaded = importlib.reload(logging_mod)
        reloaded.debug("d", 1)
        reloaded.info("i", 2)
        reloaded.warn("w", 3)
        reloaded.warning("wg", 4)
        reloaded.error("e", 5)

        assert recorded == [
            ("debug", "d\t1"),
            ("info", "i\t2"),
            ("warn", "w\t3"),
            ("warn", "wg\t4"),
            ("error", "e\t5"),
        ]
    finally:
        monkeypatch.undo()
        importlib.reload(env_mod)
        importlib.reload(logging_mod)
        import webcompy.utils as utils_mod

        importlib.reload(utils_mod)


def test_utils_reexports_is_live_client():
    import webcompy.utils as utils_mod

    assert "is_live_client" in utils_mod.__all__
    assert utils_mod.is_live_client is env_mod.is_live_client


def test_is_live_client_precedence(monkeypatch: pytest.MonkeyPatch):
    assert env_mod.is_live_client() is False

    env_mod._set_live_client_fallback(True)
    try:
        assert env_mod.is_live_client() is True

        token_false = env_mod._live_client_cv.set(False)
        try:
            assert env_mod.is_live_client() is False
            monkeypatch.setattr(env_mod, "IS_BROWSER_MAIN", True)
            assert env_mod.is_live_client() is False
        finally:
            env_mod._live_client_cv.reset(token_false)

        assert env_mod.is_live_client() is True
    finally:
        env_mod._set_live_client_fallback(False)

    assert env_mod.is_live_client() is True

    monkeypatch.setattr(env_mod, "IS_BROWSER_MAIN", False)
    assert env_mod.is_live_client() is False

    token_true = env_mod._live_client_cv.set(True)
    try:
        assert env_mod.is_live_client() is True
    finally:
        env_mod._live_client_cv.reset(token_true)
    assert env_mod.is_live_client() is False


def test_reload_preserves_live_client_cv():
    import webcompy.utils as utils_mod

    cv_before = env_mod._live_client_cv
    try:
        reloaded = importlib.reload(env_mod)
        assert reloaded._live_client_cv is cv_before
    finally:
        importlib.reload(env_mod)
        importlib.reload(utils_mod)
