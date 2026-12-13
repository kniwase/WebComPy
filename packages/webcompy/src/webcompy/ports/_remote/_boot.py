"""Pyodide App Worker bootstrap handshake for hybrid worker-hosted applications."""

from __future__ import annotations

import asyncio
import contextlib
import sys
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from webcompy.exception import WebComPyException
from webcompy.ports._remote._transport import MessagePortRemoteTransport, RemoteTransport, _convert_js_value
from webcompy.utils._environment import IS_EMSCRIPTEN, IS_WORKER

if TYPE_CHECKING:
    from webcompy.app._app import WebComPyApp
    from webcompy.app._worker_context import WorkerAppRenderContext

_ACTIVE_APP_WORKERS: list[dict[str, Any]] = []


def _resolve_xworker() -> Any:
    try:
        from polyscript import xworker  # type: ignore[import-not-found]

        return xworker
    except ImportError:
        pass
    try:
        from pyscript import xworker  # type: ignore[import-not-found]

        return xworker
    except ImportError:
        return None


def _default_to_js(value: Any, **_kwargs: Any) -> Any:
    return value


def _default_create_proxy(fn: Any) -> Any:
    return fn


def run_app_worker(
    app: WebComPyApp,
    *,
    worker_global: Any = None,
    js_mod: Any = None,
    to_js: Any = None,
    create_proxy: Any = None,
) -> None:
    """Register the App Worker initialization listener and serve ``boot_app`` requests.

    Must run inside a PyScript Pyodide Web Worker runtime (or in tests supplying
    ``worker_global``). Listens once for the ``wc_init`` control handshake carrying
    the transferred host ``MessagePort``, wraps the port in
    :class:`~webcompy.ports._remote._transport.MessagePortRemoteTransport`,
    subscribes to inbound ``boot_app`` envelopes before signaling
    ``{"type": "__webcompy_ready__"}``, boots :class:`WorkerAppRenderContext`,
    and reports uncaught startup errors via ``{"type": "worker_error"}``.

    Args:
        app: Application instance hosted inside the Pyodide App Worker.
        worker_global: Optional worker global target overriding ``xworker`` /
            ``js.self`` (intended for CPython unit tests).
        js_mod: Optional ``js`` namespace override for testing.
        to_js: Optional ``pyodide.ffi.to_js`` override for testing.
        create_proxy: Optional ``pyodide.ffi.create_proxy`` override for testing.

    Raises:
        WebComPyException: If called outside a PyScript Web Worker runtime
            without an explicit ``worker_global`` override.

    """
    if worker_global is None and not (IS_EMSCRIPTEN and IS_WORKER):
        raise WebComPyException(
            "run_app_worker() requires a PyScript Web Worker runtime or an explicit worker_global override"
        )

    if js_mod is None:
        import js as _js  # type: ignore[import-not-found]

        js_mod = _js

    if worker_global is None:
        if to_js is None or create_proxy is None:
            from pyodide.ffi import create_proxy as _create_proxy  # type: ignore[import-not-found]
            from pyodide.ffi import to_js as _to_js  # type: ignore[import-not-found]

            if to_js is None:
                to_js = _to_js
            if create_proxy is None:
                create_proxy = _create_proxy
    else:
        if to_js is None:
            to_js = _default_to_js
        if create_proxy is None:
            create_proxy = _default_create_proxy

    state: dict[str, Any] = {
        "init_proxy": None,
        "detach_init": None,
        "transport": None,
        "boot_task": None,
        "context": None,
        "disposed": False,
    }
    _ACTIVE_APP_WORKERS.append(state)

    def _on_init(event: Any) -> None:
        if state["disposed"] or state["transport"] is not None:
            return
        raw_data = getattr(event, "data", None)
        payload = _convert_js_value(raw_data)
        if isinstance(payload, Mapping):
            msg_type = payload.get("type")
            msg_name = payload.get("name")
        else:
            msg_type = getattr(raw_data, "type", None)
            msg_name = getattr(raw_data, "name", None)
        if msg_type != "wc_init":
            return
        if msg_name is not None and str(msg_name) not in ("", "__app__"):
            return

        ports = getattr(event, "ports", None)
        port: Any = None
        if ports is not None:
            try:
                port_count = int(getattr(ports, "length", len(ports)))
            except Exception:
                port_count = 0
            if port_count >= 1:
                port = ports[0]
        if port is None:
            return

        detach = state.get("detach_init")
        if callable(detach):
            with contextlib.suppress(Exception):
                detach()
            state["detach_init"] = None

        transport: RemoteTransport = MessagePortRemoteTransport(
            port,
            js_mod=js_mod,
            to_js=to_js,
            create_proxy=create_proxy,
        )
        state["transport"] = transport

        boot_started = False
        unsub_boot: Callable[[], None] = lambda: None

        async def _execute_boot(boot_msg: Mapping[str, Any]) -> None:
            from webcompy.app._worker_context import boot_worker_app

            try:
                ctx: WorkerAppRenderContext = await boot_worker_app(
                    app,
                    transport,
                    boot_payload=boot_msg,
                )
                state["context"] = ctx
            except BaseException:
                return

        def _on_boot_done(task: asyncio.Task[None]) -> None:
            with contextlib.suppress(BaseException):
                task.exception()

        def _on_boot_control(msg: dict[str, Any], _transferred: Any) -> None:
            nonlocal boot_started
            if state["disposed"] or boot_started:
                return
            if msg.get("type") != "boot_app":
                return
            boot_started = True
            with contextlib.suppress(Exception):
                unsub_boot()
            try:
                loop = asyncio.get_running_loop()
                task = loop.create_task(_execute_boot(msg))
                task.add_done_callback(_on_boot_done)
                state["boot_task"] = task
            except BaseException as exc:
                with contextlib.suppress(Exception):
                    transport.send_control({"type": "worker_error", "error": str(exc)})

        unsub_boot = transport.on_control(_on_boot_control)
        transport.send_control({"type": "__webcompy_ready__"})

    init_proxy = create_proxy(_on_init)
    state["init_proxy"] = init_proxy

    target: Any
    use_onmessage: bool
    if worker_global is not None:
        target = worker_global
        has_add = callable(getattr(target, "addEventListener", None))
        has_onmessage = hasattr(target, "onmessage")
        use_onmessage = has_onmessage and not has_add
    else:
        xw = _resolve_xworker()
        if xw is not None:
            target = xw
            use_onmessage = True
            main_mod = sys.modules.get("__main__")
            if main_mod is not None and getattr(main_mod, "xworker", None) is None:
                main_mod.xworker = xw  # type: ignore[attr-defined]
        else:
            target = getattr(js_mod, "self", js_mod)
            use_onmessage = not callable(getattr(target, "addEventListener", None))

    if use_onmessage:
        target.onmessage = init_proxy

        def _detach_onmessage() -> None:
            target.onmessage = None
            proxy = state.get("init_proxy")
            if proxy is not None and hasattr(proxy, "destroy"):
                proxy.destroy()
            state["init_proxy"] = None

        state["detach_init"] = _detach_onmessage
    else:
        target.addEventListener("message", init_proxy)

        def _detach_listener() -> None:
            proxy = state.get("init_proxy")
            if proxy is not None:
                with contextlib.suppress(Exception):
                    target.removeEventListener("message", proxy)
                if hasattr(proxy, "destroy"):
                    proxy.destroy()
                state["init_proxy"] = None

        state["detach_init"] = _detach_listener


__all__ = ["run_app_worker"]
