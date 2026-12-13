"""In-page test runner executing browser test functions inside a real PyScript runtime."""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import inspect
import io
import json
import re
import sys
import time
import traceback
from contextlib import redirect_stderr, redirect_stdout, suppress
from dataclasses import dataclass
from types import ModuleType
from typing import TYPE_CHECKING, Any, cast

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.di import inject
from webcompy.ports._browser._ffi import BrowserFFIPort
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, FFI_PORT_KEY
from webcompy.utils._environment import IS_EMSCRIPTEN, IS_WORKER

if TYPE_CHECKING:
    from collections.abc import Mapping

    from webcompy.ports._remote._transport import RemoteTransport

_MANIFEST_URL = "/_webcompy-test/manifest.json"
_PARAM_SUFFIX_RE = re.compile(r"\[p(\d+)\]$")
_DISPLAY_ID_SUFFIX_RE = re.compile(r"\[[^\[\]]*\]$")
_FIXTURE_NAMES = ("app", "dom_root")
_TESTS_MOUNT_ROOT = "/home/pyodide/tests/browser/"
_WC_SRC_MOUNT_ROOT = "/home/pyodide/_wc_src/"
_TB_REWRITES: tuple[tuple[str, str], ...] = (
    (_TESTS_MOUNT_ROOT, "tests/browser/"),
    (f"{_WC_SRC_MOUNT_ROOT}webcompy/", "packages/webcompy/src/webcompy/"),
    (
        f"{_WC_SRC_MOUNT_ROOT}webcompy_testing/",
        "packages/webcompy-testing/src/webcompy_testing/",
    ),
    (
        f"{_WC_SRC_MOUNT_ROOT}webcompy_server/",
        "packages/webcompy-server/src/webcompy_server/",
    ),
)


class UnknownFixtureError(NameError):
    """Raised when a browser test declares a parameter outside the fixture registry."""

    def __init__(self, name: str) -> None:
        super().__init__(f"unknown fixture '{name}'; available fixtures: {', '.join(_FIXTURE_NAMES)}")


class _Skipped(Exception):
    pass


@dataclass
class _ShimMark:
    name: str
    args: tuple[Any, ...]


def _shim_parametrize(argnames: Any, values: list[Any]):
    def decorate(func):
        existing = getattr(func, "pytestmark", [])
        func.pytestmark = [*existing, _ShimMark("parametrize", (argnames, values))]
        return func

    return decorate


def _shim_skip(reason: str = "") -> None:
    raise _Skipped(reason or "skipped")


def _shim_fail(message: str = "") -> None:
    raise AssertionError(message)


def _build_pytest_shim() -> ModuleType:
    mark = ModuleType("pytest.mark")
    mark.parametrize = _shim_parametrize  # type: ignore[attr-defined]
    shim = ModuleType("pytest")
    shim.mark = mark  # type: ignore[attr-defined]
    shim.skip = _shim_skip  # type: ignore[attr-defined]
    shim.fail = _shim_fail  # type: ignore[attr-defined]
    return shim


def _ensure_pytest_shim() -> None:
    if not IS_EMSCRIPTEN:
        return
    if "pytest" in sys.modules or importlib.util.find_spec("pytest") is not None:
        return
    sys.modules["pytest"] = _build_pytest_shim()


@define_component()
def BrowserTestDefaultRoot(context):
    from webcompy.elements import html

    return html.DIV({})


def _make_default_app() -> WebComPyApp:
    """Create a fresh application instance for tests without a ``get_app`` hook.

    A new ``WebComPyApp`` per test keeps app-owned state (RPC procedure
    registry, deferred operations, plugin manager) from leaking between
    test executions sharing the harness interpreter.
    """
    return WebComPyApp(
        root_component=BrowserTestDefaultRoot,
        config=WebComPyAppConfig(),
    )


class _TrackingFFIPort(BrowserFFIPort):
    def __init__(self) -> None:
        super().__init__()
        self._proxies: list[Any] = []

    def create_proxy(self, obj: Any) -> Any:
        proxy = super().create_proxy(obj)
        self._proxies.append(proxy)
        return proxy

    def destroy_all(self) -> None:
        for proxy in self._proxies:
            with suppress(Exception):
                self.destroy_proxy(proxy)
        self._proxies.clear()


_console_start_index = 0


def bootstrap() -> None:
    """Expose ``run_one`` / ``evaluate`` on ``window`` and mark the harness page ready."""
    global _console_start_index
    _ensure_pytest_shim()
    ffi = importlib.import_module("pyscript").ffi
    js = importlib.import_module("js")
    js.window.__webcompy_test__ = ffi.create_proxy({"run_one": run_one, "evaluate": evaluate})
    js.document.documentElement.setAttribute("data-webcompy-test-ready", "1")
    _console_start_index = js.window.__webcompy_test_console__.length


def skip(reason: str = "skipped") -> None:
    """Raise a skip signal that maps to a skipped pytest outcome."""
    raise _Skipped(reason)


def parse_test_id(test_id: str) -> tuple[str, str, int | None]:
    """Split a dispatched test id into module name, qualname, and param index."""
    match = _PARAM_SUFFIX_RE.search(test_id)
    param_index = int(match.group(1)) if match else None
    node_id = test_id[: match.start()] if match else test_id
    module_path, sep, qualname = node_id.partition("::")
    if not sep or not qualname:
        raise ValueError(f"malformed test id: {test_id!r}")
    display_group = _DISPLAY_ID_SUFFIX_RE.search(qualname)
    if display_group is not None:
        qualname = qualname[: display_group.start()]
    module_name = module_path.removesuffix(".py").replace("/", ".")
    return module_name, qualname, param_index


def normalize_traceback(text: str) -> str:
    """Rewrite Emscripten FS source paths back to repo-relative paths."""
    for mounted, repo_relative in _TB_REWRITES:
        text = text.replace(mounted, repo_relative)
    return text


def resolve_parametrize_payload(func: Any, param_index: int | None) -> dict[str, Any]:
    """Resolve ``@pytest.mark.parametrize`` values for the given index."""
    marks = [mark for mark in getattr(func, "pytestmark", []) if getattr(mark, "name", "") == "parametrize"]
    if not marks:
        if param_index is not None:
            raise ValueError(
                f"test id carries parametrize index [{param_index}] but the function has no parametrize mark"
            )
        return {}
    if len(marks) > 1:
        raise ValueError(
            "stacked @pytest.mark.parametrize marks are not supported in the browser test tier; use a single mark"
        )
    raw_names, values = marks[0].args
    if isinstance(raw_names, str):
        names = [name.strip() for name in raw_names.split(",")]
    else:
        names = [str(name) for name in raw_names]
    if param_index is None:
        raise ValueError("parametrized browser test dispatched without a [p<index>] suffix")
    payload = values[param_index]
    if len(names) == 1:
        return {names[0]: payload}
    return dict(zip(names, payload, strict=True))


async def _fetch_manifest_modules() -> list[str]:
    try:
        pyfetch = importlib.import_module("pyodide.http").pyfetch
        response = await pyfetch(_MANIFEST_URL)
        data = await response.json()
        return list(data.get("modules", []))
    except Exception:
        return []


async def _load_function(module_name: str, qualname: str) -> Any:
    sys.modules.pop(module_name, None)
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError:
        manifest = await _fetch_manifest_modules()
        if module_name in manifest:
            sys.modules.pop(module_name, None)
            module = importlib.import_module(module_name)
        else:
            raise
    return resolve_qualname_target(module, qualname)


def resolve_qualname_target(container: Any, qualname: str) -> Any:
    """Resolve a ``::``-separated qualname to a callable, binding methods.

    When the qualname path addresses a method through a class (for example
    ``TestDIScope::test_class_type_key``), the class is instantiated with no
    arguments and the attribute is fetched from the instance so the returned
    callable is a bound method. This mirrors pytest's auto-instantiation of
    test classes and keeps ``self`` out of the fixture-argument resolution.

    Args:
        container: The module (or any object) in which to resolve.
        qualname: The ``::``-separated attribute path.

    Returns:
        The resolved callable.

    Raises:
        TypeError: If the resolved target is not callable.

    """
    parts = qualname.split("::")
    target: Any = container
    for part in parts[:-1]:
        target = getattr(target, part)
    last = parts[-1]
    raw = getattr(target, last)
    if isinstance(target, type) and inspect.isfunction(raw):
        first_params = list(inspect.signature(raw).parameters)
        if first_params and first_params[0] == "self":
            owner = target()
            bound = getattr(owner, last)
            if callable(bound):
                return bound
    if not callable(raw):
        raise TypeError(f"'{qualname}' resolved to a non-callable object")
    return raw


_SWEEP_CHROME_NODE_NAMES = frozenset({"SCRIPT"})


def _sweep_dom_roots() -> None:
    js = importlib.import_module("js")
    children = [child for child in js.document.body.childNodes]
    for child in children:
        if child.nodeName == "DIV" and child.getAttribute("id") == "webcompy-app":
            continue
        if child.nodeName in _SWEEP_CHROME_NODE_NAMES:
            continue
        child.remove()


def _make_dom_root() -> Any:
    js = importlib.import_module("js")
    dom_root = js.document.createElement("div")
    dom_root.setAttribute("data-webcompy-test-root", "")
    js.document.body.appendChild(dom_root)
    return dom_root


def _make_test_context(module: ModuleType) -> tuple[WebComPyApp, Any, _TrackingFFIPort]:
    factory = getattr(module, "get_app", None)
    app: WebComPyApp = cast("WebComPyApp", factory()) if callable(factory) else _make_default_app()
    ctx: Any = app.create_render_context()
    tracking_port = _TrackingFFIPort()
    ctx.di_scope.provide(FFI_PORT_KEY, tracking_port)
    return app, ctx, tracking_port


def _fixture_kwargs(func: Any, app: WebComPyApp, dom_root: Any, exclude: set[str]) -> dict[str, Any]:
    registry: dict[str, Any] = {"app": app, "dom_root": dom_root}
    kwargs: dict[str, Any] = {}
    for name in inspect.signature(func).parameters:
        if name in exclude:
            continue
        if name not in registry:
            raise UnknownFixtureError(name)
        kwargs[name] = registry[name]
    return kwargs


def _console_error_texts(buffer: Any, start: int) -> list[str]:
    entries = buffer.slice(start)
    return [str(entries[index].text) for index in range(entries.length)]


def _dump_result(
    status: str,
    started: float,
    exc_type: str | None,
    tb: str,
    stdout: str,
    stderr: str,
    console_errors: list[str],
) -> str:
    return json.dumps(
        {
            "status": status,
            "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            "exc_type": exc_type,
            "traceback": tb,
            "stdout": stdout,
            "stderr": stderr,
            "console_error_delta": console_errors,
        }
    )


async def run_one(test_id: str) -> str:
    """Execute one browser test function and return its result as a JSON string."""
    global _console_start_index
    js = importlib.import_module("js")
    console_buffer = js.window.__webcompy_test_console__
    console_start = _console_start_index
    started = time.perf_counter()
    stdout_io = io.StringIO()
    stderr_io = io.StringIO()
    module_name = ""
    ctx: Any = None
    tracking_port: _TrackingFFIPort | None = None
    dom_root: Any = None
    try:
        module_name, qualname, param_index = parse_test_id(test_id)
        func = await _load_function(module_name, qualname)
        _sweep_dom_roots()
        app, ctx, tracking_port = _make_test_context(sys.modules[module_name])
        dom_root = _make_dom_root()
        kwargs = resolve_parametrize_payload(func, param_index)
        kwargs.update(_fixture_kwargs(func, app, dom_root, exclude=set(kwargs)))
        with redirect_stdout(stdout_io), redirect_stderr(stderr_io):
            outcome = func(**kwargs)
            if inspect.iscoroutine(outcome):
                await outcome
        return _dump_result(
            "passed",
            started,
            None,
            "",
            stdout_io.getvalue(),
            stderr_io.getvalue(),
            _console_error_texts(console_buffer, console_start),
        )
    except _Skipped as e:
        return _dump_result(
            "skipped",
            started,
            "Skipped",
            str(e),
            stdout_io.getvalue(),
            stderr_io.getvalue(),
            _console_error_texts(console_buffer, console_start),
        )
    except Exception as e:
        formatted = "".join(traceback.format_exception(type(e), e, e.__traceback__))
        return _dump_result(
            "failed",
            started,
            type(e).__name__,
            normalize_traceback(formatted),
            stdout_io.getvalue(),
            stderr_io.getvalue(),
            _console_error_texts(console_buffer, console_start),
        )
    finally:
        try:
            if ctx is not None:
                try:
                    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
                    await scheduler.await_pending()
                except Exception:
                    pass
                ctx.dispose()
        finally:
            if dom_root is not None:
                with suppress(Exception):
                    dom_root.remove()
            _sweep_dom_roots()
            if tracking_port is not None:
                tracking_port.destroy_all()
            if module_name:
                sys.modules.pop(module_name, None)
        _console_start_index = console_buffer.length


_EVAL_GLOBALS: dict[str, Any] | None = None


def _eval_globals() -> dict[str, Any]:
    """Return the persistent globals dict shared by ``evaluate`` calls.

    Keeping one dict across invocations preserves interpreter state between
    REPL turns; single-shot evaluations simply start from an empty namespace.

    """
    global _EVAL_GLOBALS
    if _EVAL_GLOBALS is None:
        _EVAL_GLOBALS = {"__name__": "__main__"}
    return _EVAL_GLOBALS


async def evaluate(code: str) -> str:
    """Evaluate Python code inside the harness interpreter.

    The last expression's value is returned as its ``repr`` (``None`` for
    statement-only code), mirroring a REPL. State persists across calls via
    the shared globals dict. Unlike :func:`run_one`, the console error delta
    is emitted as structured ``{"type", "text"}`` objects.

    Args:
        code: Python source to evaluate; may span multiple lines and use
            top-level ``await``.

    Returns:
        JSON string of shape ``{"stdout", "stderr", "result_repr",
        "console_error_delta", "exc_type", "traceback"}``. Evaluation
        failures are reported in the payload instead of raising.

    """
    global _console_start_index
    js = importlib.import_module("js")
    console_buffer = js.window.__webcompy_test_console__
    console_start = _console_start_index
    stdout_io = io.StringIO()
    stderr_io = io.StringIO()
    result_repr: str | None = None
    exc_type: str | None = None
    tb = ""
    try:
        from pyodide.code import eval_code_async

        with redirect_stdout(stdout_io), redirect_stderr(stderr_io):
            result = await eval_code_async(code, globals=_eval_globals())
        if result is not None:
            try:
                result_repr = repr(result)
            except Exception:
                result_repr = f"<unrepresentable {type(result).__name__}>"
    except Exception as e:
        exc_type = type(e).__name__
        tb = normalize_traceback("".join(traceback.format_exception(type(e), e, e.__traceback__)))
    payload = json.dumps(
        {
            "stdout": stdout_io.getvalue(),
            "stderr": stderr_io.getvalue(),
            "result_repr": result_repr,
            "console_error_delta": [
                {"type": str(console_buffer[i].type), "text": str(console_buffer[i].text)}
                for i in range(console_start, console_buffer.length)
            ],
            "exc_type": exc_type,
            "traceback": tb,
        }
    )
    _console_start_index = console_buffer.length
    return payload


_ACTIVE_HARNESS_WORKERS: list[dict[str, Any]] = []


def _resolve_worker_xworker() -> Any:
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


def _worker_default_to_js(value: Any, **_kwargs: Any) -> Any:
    return value


def _worker_default_create_proxy(fn: Any) -> Any:
    return fn


async def _worker_run_one(
    test_id: str,
    transport: RemoteTransport,
    *,
    snapshot: Mapping[str, Any] | None = None,
    head_snapshot: tuple[Mapping[str, Any], ...] | list[Mapping[str, Any]] = (),
) -> str:
    """Execute one browser test function inside a worker ``WorkerAppRenderContext``."""
    from webcompy.app._worker_context import WorkerAppRenderContext

    started = time.perf_counter()
    stdout_io = io.StringIO()
    stderr_io = io.StringIO()
    module_name = ""
    ctx: WorkerAppRenderContext | None = None
    dom_root: Any = None
    try:
        module_name, qualname, param_index = parse_test_id(test_id)
        func = await _load_function(module_name, qualname)
        module = sys.modules[module_name]
        factory = getattr(module, "get_app", None)
        app: WebComPyApp = cast("WebComPyApp", factory()) if callable(factory) else _make_default_app()
        ctx = WorkerAppRenderContext(
            app,
            transport,
            boot_payload={
                "snapshot": snapshot,
                "head_snapshot": list(head_snapshot),
                "location": {"pathname": "/testharness", "search": "", "hash": "", "state": None},
            },
        )
        with ctx._activate():
            dom_root = ctx.dom_port.create_element("div")
            dom_root.setAttribute("data-webcompy-test-root", "")
            body = ctx.dom_port.query_selector("body")
            if body is not None:
                body.appendChild(dom_root)
            kwargs = resolve_parametrize_payload(func, param_index)
            kwargs.update(_fixture_kwargs(func, app, dom_root, exclude=set(kwargs)))
            with redirect_stdout(stdout_io), redirect_stderr(stderr_io):
                outcome = func(**kwargs)
                if inspect.iscoroutine(outcome):
                    await outcome
        return _dump_result(
            "passed",
            started,
            None,
            "",
            stdout_io.getvalue(),
            stderr_io.getvalue(),
            [],
        )
    except _Skipped as e:
        return _dump_result(
            "skipped",
            started,
            "Skipped",
            str(e),
            stdout_io.getvalue(),
            stderr_io.getvalue(),
            [],
        )
    except Exception as e:
        formatted = "".join(traceback.format_exception(type(e), e, e.__traceback__))
        return _dump_result(
            "failed",
            started,
            type(e).__name__,
            normalize_traceback(formatted),
            stdout_io.getvalue(),
            stderr_io.getvalue(),
            [],
        )
    finally:
        try:
            if ctx is not None:
                with suppress(Exception), ctx._activate():
                    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
                    await scheduler.await_pending()
                if dom_root is not None:
                    with suppress(Exception):
                        dom_root.remove()
                with suppress(Exception):
                    ctx.dom_port.flush()
                ctx.dispose()
        finally:
            if module_name:
                sys.modules.pop(module_name, None)


async def _worker_evaluate(code: str, *, eval_fn: Any = None) -> str:
    """Evaluate Python source inside the worker harness interpreter."""
    stdout_io = io.StringIO()
    stderr_io = io.StringIO()
    result_repr: str | None = None
    exc_type: str | None = None
    tb = ""
    try:
        evaluator = eval_fn
        if evaluator is None:
            evaluator = importlib.import_module("pyodide.code").eval_code_async
        with redirect_stdout(stdout_io), redirect_stderr(stderr_io):
            result = await evaluator(code, globals=_eval_globals())
        if result is not None:
            try:
                result_repr = repr(result)
            except Exception:
                result_repr = f"<unrepresentable {type(result).__name__}>"
    except Exception as e:
        exc_type = type(e).__name__
        tb = normalize_traceback("".join(traceback.format_exception(type(e), e, e.__traceback__)))
    return json.dumps(
        {
            "stdout": stdout_io.getvalue(),
            "stderr": stderr_io.getvalue(),
            "result_repr": result_repr,
            "console_error_delta": [],
            "exc_type": exc_type,
            "traceback": tb,
        }
    )


def bootstrap_worker(
    *,
    worker_global: Any = None,
    js_mod: Any = None,
    to_js: Any = None,
    create_proxy: Any = None,
    eval_fn: Any = None,
) -> None:
    """Register the Pyodide harness App Worker control loop over ``MessagePort``.

    Listens once for ``wc_init`` carrying the main-thread ``MessagePort``, wraps
    it in :class:`~webcompy.ports._remote._transport.MessagePortRemoteTransport`,
    installs the browser ``pytest`` shim, subscribes ``harness_run_one`` and
    ``harness_evaluate`` request handlers, and signals
    ``{"type": "__webcompy_ready__"}``.

    Args:
        worker_global: Optional worker global target overriding ``xworker`` /
            ``js.self`` (intended for CPython unit tests).
        js_mod: Optional ``js`` namespace override for testing.
        to_js: Optional ``pyodide.ffi.to_js`` override for testing.
        create_proxy: Optional ``pyodide.ffi.create_proxy`` override for testing.
        eval_fn: Optional async evaluator callable overriding
            ``pyodide.code.eval_code_async`` for testing.

    Raises:
        RuntimeError: If called outside a PyScript Web Worker runtime without
            an explicit ``worker_global`` override.

    """
    from collections.abc import Mapping

    from webcompy.ports._remote._transport import MessagePortRemoteTransport, _convert_js_value

    if worker_global is None and not (IS_EMSCRIPTEN and IS_WORKER):
        raise RuntimeError("bootstrap_worker() requires a PyScript Web Worker runtime or worker_global override")

    _ensure_pytest_shim()

    if js_mod is None:
        js_mod = importlib.import_module("js")

    if worker_global is None:
        if to_js is None or create_proxy is None:
            ffi_mod = importlib.import_module("pyodide.ffi")
            if to_js is None:
                to_js = ffi_mod.to_js
            if create_proxy is None:
                create_proxy = ffi_mod.create_proxy
    else:
        if to_js is None:
            to_js = _worker_default_to_js
        if create_proxy is None:
            create_proxy = _worker_default_create_proxy

    state: dict[str, Any] = {
        "init_proxy": None,
        "detach_init": None,
        "transport": None,
        "tasks": [],
        "disposed": False,
    }
    _ACTIVE_HARNESS_WORKERS.append(state)

    def _on_init(event: Any) -> None:
        if state["disposed"] or state["transport"] is not None:
            return
        raw_data = getattr(event, "data", None)
        payload = _convert_js_value(raw_data)
        msg_type = payload.get("type") if isinstance(payload, Mapping) else getattr(raw_data, "type", None)
        if msg_type != "wc_init":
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
            with suppress(Exception):
                detach()
            state["detach_init"] = None

        transport = MessagePortRemoteTransport(
            port,
            js_mod=js_mod,
            to_js=to_js,
            create_proxy=create_proxy,
        )
        state["transport"] = transport

        async def _handle_run_one(req: Mapping[str, Any]) -> None:
            req_id = req.get("req_id")
            test_id = str(req.get("test_id", ""))
            raw_snap = req.get("snapshot")
            snapshot = raw_snap if isinstance(raw_snap, Mapping) else None
            raw_head = req.get("head_snapshot")
            head_snap = list(raw_head) if isinstance(raw_head, (list, tuple)) else []
            result_json = await _worker_run_one(
                test_id,
                transport,
                snapshot=snapshot,
                head_snapshot=head_snap,
            )
            transport.send_control({"type": "harness_result", "req_id": req_id, "payload": result_json})

        async def _handle_evaluate(req: Mapping[str, Any]) -> None:
            req_id = req.get("req_id")
            code = str(req.get("code", ""))
            result_json = await _worker_evaluate(code, eval_fn=eval_fn)
            transport.send_control({"type": "harness_eval_result", "req_id": req_id, "payload": result_json})

        def _on_control(msg: dict[str, Any], _transferred: Any) -> None:
            if state["disposed"]:
                return
            msg_type_inner = msg.get("type")
            if msg_type_inner == "harness_run_one":
                state["tasks"] = [t for t in state["tasks"] if not t.done()]
                state["tasks"].append(asyncio.create_task(_handle_run_one(msg)))
            elif msg_type_inner == "harness_evaluate":
                state["tasks"] = [t for t in state["tasks"] if not t.done()]
                state["tasks"].append(asyncio.create_task(_handle_evaluate(msg)))

        transport.on_control(_on_control)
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
        xw = _resolve_worker_xworker()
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
                with suppress(Exception):
                    target.removeEventListener("message", proxy)
                if hasattr(proxy, "destroy"):
                    proxy.destroy()
                state["init_proxy"] = None

        state["detach_init"] = _detach_listener
