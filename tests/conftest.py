from __future__ import annotations

import re
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from webcompy_testing import (
    FakeBrowserDOMPort,
    FakeBrowserFFIPort,
    FakeBrowserHostPort,
    FakeDOMNode,
    FakeHistoryPort,
)

_BROWSER_TARGET_RE = re.compile(r"(^|/)tests/browser(/|$)")
_TESTS_DIR = Path(__file__).resolve().parent


def _invocation_targets_browser_tier(args: list[str]) -> bool:
    return any(_BROWSER_TARGET_RE.search(arg.replace("\\", "/").rstrip("/")) for arg in args)


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    """Exclude the browser tier unless the invocation explicitly targets it.

    Default discovery (``uv run pytest``, no path arguments) never collects
    ``tests/browser/**`` — even when ``WEBCOMPY_RUN_BROWSER=1`` is set — so a
    gated bare run stays on the unit tier. Explicitly selecting the directory,
    one of its files, or a node id inside it bypasses the exclusion.
    """
    try:
        relative = collection_path.relative_to(_TESTS_DIR)
    except ValueError:
        return None
    if relative.parts[:1] == ("browser",) and not _invocation_targets_browser_tier(list(config.args)):
        return True
    return None


class FakePyScriptFfi:
    def create_proxy(self, func):
        proxy = MagicMock(side_effect=func)
        proxy.destroy = MagicMock()
        return proxy

    def is_none(self, value):
        return value is None

    def to_js(self, value, **kw):
        return value

    def assign(self, source, *args):
        for arg in args:
            source.update(arg)
        return source


class FakePyScript:
    def __init__(self):
        self.ffi = FakePyScriptFfi()


class FakeConsole:
    def __init__(self):
        self.log = MagicMock()
        self.debug = MagicMock()
        self.info = MagicMock()
        self.warn = MagicMock()
        self.error = MagicMock()


class FakeLocation:
    def __init__(self):
        self.pathname = "/"
        self.search = ""
        self.hash = ""


class FakeHistory:
    def __init__(self):
        self._state = None
        self.pushState = MagicMock()
        self.replaceState = MagicMock()

    @property
    def state(self):
        return self._state


class FakeWindow:
    def __init__(self):
        self.location = FakeLocation()
        self.history = FakeHistory()
        self._listeners: dict[str, list] = {}

    def addEventListener(self, event, handler, *args):
        self._listeners.setdefault(event, []).append(handler)

    def removeEventListener(self, event, handler, *args):
        if event in self._listeners:
            self._listeners[event] = [h for h in self._listeners[event] if h is not handler]


class FakeDocument:
    def __init__(self):
        self._elements: dict[str, FakeDOMNode] = {}
        self.title = ""

    def createElement(self, tag):
        return FakeDOMNode(tag)

    def createTextNode(self, text):
        return FakeDOMNode("#text", text_content=text)

    def getElementById(self, id_str):
        return self._elements.get(id_str)


class FakeDOMEvent:
    def __init__(self, href="/"):
        self.preventDefault = MagicMock()
        self.currentTarget = MagicMock()
        self.currentTarget.getAttribute = MagicMock(return_value=href)


class FakeFetchResponse:
    def __init__(self, text="", headers=None, status=200, status_text="OK", ok=True):
        self._text = text
        self._headers = headers or {}
        self._status = status
        self._status_text = status_text
        self._ok = ok

    async def text(self):
        return self._text

    @property
    def headers(self):
        return self._headers

    @property
    def status(self):
        return self._status

    @property
    def statusText(self):
        return self._status_text

    @property
    def ok(self):
        return self._ok


class FakeFormData:
    def __init__(self):
        self._data = {}

    def set(self, key, value):
        self._data[key] = value

    @classmethod
    def new(cls):
        return cls()


class FakeBrowserModule:
    def __init__(self):
        self.document = FakeDocument()
        self.window = FakeWindow()
        self.pyscript = FakePyScript()
        self.console = FakeConsole()
        self.fetch = MagicMock()
        self.FormData = FakeFormData

    def __getattr__(self, name):
        return MagicMock()

    def __bool__(self):
        return True


class MockHistoryPort(FakeHistoryPort):
    pass


@pytest.fixture
def fake_browser(monkeypatch):
    browser = FakeBrowserModule()
    from webcompy.ports._browser import _raw

    monkeypatch.setattr(_raw, "browser", browser)
    return browser


@pytest.fixture
def fake_document(fake_browser):
    return fake_browser.document


@pytest.fixture(autouse=True)
def reset_di_scope():
    from webcompy.components._generator import _all_component_generators
    from webcompy.utils._environment import _live_client_cv, _set_live_client_fallback

    saved = _all_component_generators[:]
    _all_component_generators.clear()
    _live_client_cv.set(None)
    _set_live_client_fallback(False)
    yield
    _live_client_cv.set(None)
    _set_live_client_fallback(False)
    _all_component_generators.clear()
    _all_component_generators.extend(saved)


@pytest.fixture
def fake_browser_full(monkeypatch, reset_di_scope):
    import importlib

    from webcompy.di._keys import _TELEPORT_REGISTRY_KEY
    from webcompy.di._scope import DIScope, _active_di_scope
    from webcompy.elements.types._teleport import _TeleportTargetRegistry
    from webcompy.ports._keys import (
        ASYNC_SCHEDULER_PORT_KEY,
        DOM_PORT_KEY,
        FFI_PORT_KEY,
        HOST_PORT_KEY,
        MEDIA_QUERY_PORT_KEY,
        TRANSITION_PORT_KEY,
    )
    from webcompy_testing import (
        FakeAsyncSchedulerPort,
        FakeMediaQueryPort,
        FakeTransitionPort,
    )

    modules_with_env: list[str] = []
    for mod_name in modules_with_env:
        mod = importlib.import_module(mod_name)
        monkeypatch.setattr(mod, "ENVIRONMENT", "pyscript")

    dom_port = FakeBrowserDOMPort()
    host_port = FakeBrowserHostPort()
    ffi_port = FakeBrowserFFIPort()
    scheduler_port = FakeAsyncSchedulerPort()

    scope = DIScope()
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler_port)
    scope.provide(DOM_PORT_KEY, dom_port)
    scope.provide(HOST_PORT_KEY, host_port)
    scope.provide(FFI_PORT_KEY, ffi_port)
    scope.provide(TRANSITION_PORT_KEY, FakeTransitionPort())
    scope.provide(MEDIA_QUERY_PORT_KEY, FakeMediaQueryPort())
    scope.provide(_TELEPORT_REGISTRY_KEY, _TeleportTargetRegistry())

    prev_token = _active_di_scope.set(scope)
    yield dom_port, host_port, ffi_port
    _active_di_scope.reset(prev_token)


@pytest.fixture
def eager_scheduler(monkeypatch):
    from webcompy.di._scope import _active_di_scope
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy_testing import FakeAsyncSchedulerPort

    scheduler = FakeAsyncSchedulerPort()
    scope = _active_di_scope.get(None)
    if scope is not None:
        scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
    return scheduler


@pytest.fixture
def server_di_scope():
    from webcompy.di._scope import DIScope, _active_di_scope
    from webcompy.ports._keys import (
        ASYNC_SCHEDULER_PORT_KEY,
        DOM_PORT_KEY,
        FFI_PORT_KEY,
        HOST_PORT_KEY,
        MEDIA_QUERY_PORT_KEY,
        TRANSITION_PORT_KEY,
    )
    from webcompy_server.ports._async_scheduler import ServerAsyncSchedulerPort
    from webcompy_server.ports._dom import ServerDOMPort
    from webcompy_server.ports._ffi import ServerFFIPort
    from webcompy_server.ports._host import ServerHostPort
    from webcompy_server.ports._media_query import ServerMediaQueryPort
    from webcompy_server.ports._transition import ServerTransitionPort

    scope = DIScope()
    scope.provide(ASYNC_SCHEDULER_PORT_KEY, ServerAsyncSchedulerPort())
    scope.provide(DOM_PORT_KEY, ServerDOMPort())
    scope.provide(HOST_PORT_KEY, ServerHostPort())
    scope.provide(FFI_PORT_KEY, ServerFFIPort())
    scope.provide(TRANSITION_PORT_KEY, ServerTransitionPort())
    scope.provide(MEDIA_QUERY_PORT_KEY, ServerMediaQueryPort())
    token = _active_di_scope.set(scope)
    yield scope
    _active_di_scope.reset(token)
