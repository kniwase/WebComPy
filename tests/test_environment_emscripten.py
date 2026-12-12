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


def _reload_env(
    monkeypatch: pytest.MonkeyPatch,
    system: str,
    find_spec_result: object,
    pyscript_mod: types.ModuleType | None = None,
) -> tuple[bool, bool, str]:
    monkeypatch.setattr(platform, "system", lambda: system)

    def fake_find_spec(name: str, package: str | None = None):
        if name == "pyscript":
            return find_spec_result
        return None

    monkeypatch.setattr(importlib.util, "find_spec", fake_find_spec)
    if pyscript_mod is not None:
        monkeypatch.setitem(sys.modules, "pyscript", pyscript_mod)
    else:
        monkeypatch.delitem(sys.modules, "pyscript", raising=False)
    reloaded = importlib.reload(env_mod)
    return reloaded.IS_EMSCRIPTEN, reloaded.IS_WORKER, reloaded.ENVIRONMENT


def test_environment_detection_four_runtime_modes(monkeypatch: pytest.MonkeyPatch):
    try:
        main_pyscript = types.ModuleType("pyscript")
        main_pyscript.RUNNING_IN_WORKER = False  # type: ignore[attr-defined]
        is_em, is_worker, env = _reload_env(monkeypatch, "Emscripten", object(), main_pyscript)
        assert is_em is True
        assert is_worker is False
        assert env == "pyscript"

        worker_pyscript = types.ModuleType("pyscript")
        worker_pyscript.RUNNING_IN_WORKER = True  # type: ignore[attr-defined]
        is_em, is_worker, env = _reload_env(monkeypatch, "Emscripten", object(), worker_pyscript)
        assert is_em is True
        assert is_worker is True
        assert env == "other"

        ctx_worker_pyscript = types.ModuleType("pyscript")
        ctx_worker_pyscript.context = types.SimpleNamespace(RUNNING_IN_WORKER=True)  # type: ignore[attr-defined]
        is_em, is_worker, env = _reload_env(monkeypatch, "Emscripten", object(), ctx_worker_pyscript)
        assert is_em is True
        assert is_worker is True
        assert env == "other"

        is_em, is_worker, env = _reload_env(monkeypatch, "Emscripten", None)
        assert is_em is True
        assert is_worker is False
        assert env == "other"
        assert "pyscript" not in sys.modules

        is_em, is_worker, env = _reload_env(monkeypatch, "Linux", None)
        assert is_em is False
        assert is_worker is False
        assert env == "other"
    finally:
        monkeypatch.undo()
        importlib.reload(env_mod)
        import webcompy.utils as utils_mod

        importlib.reload(utils_mod)


def test_utils_reexports_is_worker():
    from webcompy.utils import IS_WORKER

    assert IS_WORKER is env_mod.IS_WORKER


def test_has_pyscript_handles_value_error_from_find_spec(monkeypatch: pytest.MonkeyPatch):
    def raising_find_spec(name: str, package: str | None = None):
        raise ValueError("module.__spec__ is None")

    monkeypatch.setattr(platform, "system", lambda: "Emscripten")
    monkeypatch.setattr(importlib.util, "find_spec", raising_find_spec)

    main_mod = types.ModuleType("pyscript")
    main_mod.RUNNING_IN_WORKER = False  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pyscript", main_mod)
    assert env_mod._get_environment() == "pyscript"

    worker_mod = types.ModuleType("pyscript")
    worker_mod.RUNNING_IN_WORKER = True  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pyscript", worker_mod)
    assert env_mod._is_worker() is True
    assert env_mod._get_environment() == "other"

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

    class _WindowTrap:
        @property
        def window(self) -> object:
            raise AssertionError("pyscript.context.window must not be accessed inside a worker")

    fake_js = types.ModuleType("js")
    fake_js.console = _FakeConsole()  # type: ignore[attr-defined]
    fake_pyscript = types.ModuleType("pyscript")
    fake_pyscript.context = _WindowTrap()  # type: ignore[attr-defined]

    monkeypatch.setattr(env_mod, "ENVIRONMENT", "other")
    monkeypatch.setattr(env_mod, "IS_WORKER", True)
    monkeypatch.setitem(sys.modules, "js", fake_js)
    monkeypatch.setitem(sys.modules, "pyscript", fake_pyscript)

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
            monkeypatch.setattr(env_mod, "ENVIRONMENT", "pyscript")
            assert env_mod.is_live_client() is False
        finally:
            env_mod._live_client_cv.reset(token_false)

        assert env_mod.is_live_client() is True
    finally:
        env_mod._set_live_client_fallback(False)

    assert env_mod.is_live_client() is True

    monkeypatch.setattr(env_mod, "ENVIRONMENT", "other")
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
