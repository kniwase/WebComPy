from __future__ import annotations

from typing import Any

import pytest

from tests.conftest import FakeBrowserModule, MockHistoryPort
from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope
from webcompy.di._keys import _ROUTER_KEY
from webcompy.elements import html
from webcompy.ports._browser import _raw
from webcompy.ports._browser._history import BrowserHistoryPort
from webcompy.ports._history import HistoryPort
from webcompy.ports._host import HostPort
from webcompy.router import Router, RouterContext, RouterView
from webcompy.router._scroll import BrowserScrollManager
from webcompy_testing import TestRenderer


class RecordingScrollManager:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    def on_push(self, from_path: str, to_path: str) -> None:
        self.calls.append(("push", from_path, to_path))

    def on_pop(self, from_path: str, to_path: str) -> None:
        self.calls.append(("pop", from_path, to_path))


class TestHistoryPortPushHook:
    def test_push_classification(self):
        hist = MockHistoryPort(mode="history")
        manager = RecordingScrollManager()
        hist.set_scroll_manager(manager)
        hist.navigate("/b", None)
        assert manager.calls == [("push", "/", "/b")]

    def test_hash_mode_strips_hash_prefix(self):
        hist = MockHistoryPort(mode="hash")
        manager = RecordingScrollManager()
        hist.set_scroll_manager(manager)
        hist.navigate("#/b", None)
        assert manager.calls == [("push", "/", "/b")]

    def test_same_value_navigation_does_not_notify(self):
        hist = MockHistoryPort(mode="history")
        manager = RecordingScrollManager()
        hist.set_scroll_manager(manager)
        hist.navigate("/", None)
        assert manager.calls == []

    def test_no_manager_registered(self):
        hist = MockHistoryPort(mode="history")
        hist.navigate("/b", None)
        assert hist.value == "/b"


class TestBrowserHistoryPortPopHook:
    def _make_port(
        self,
        monkeypatch,
        *,
        mode: str = "history",
        initial: str = "/",
        pathname: str = "/a",
        hash_val: str = "",
        state: object | None = None,
    ) -> tuple[FakeBrowserModule, BrowserHistoryPort]:
        fake = FakeBrowserModule()
        monkeypatch.setattr("webcompy.ports._browser._history.ENVIRONMENT", "pyscript")
        monkeypatch.setattr(_raw, "browser", fake)
        fake.window.location.pathname = pathname
        fake.window.location.hash = hash_val
        fake.window.history._state = state
        hist = BrowserHistoryPort.__new__(BrowserHistoryPort)
        hist._browser = fake
        HistoryPort.__init__(hist, initial, mode=mode)
        return fake, hist

    def test_pop_default_path(self, monkeypatch):
        _, hist = self._make_port(monkeypatch)
        manager = RecordingScrollManager()
        hist.set_scroll_manager(manager)
        hist._on_popstate(None)
        assert manager.calls == [("pop", "/", "/a/")]

    def test_pop_hash_mode(self, monkeypatch):
        _, hist = self._make_port(monkeypatch, mode="hash", pathname="/", hash_val="/a")
        manager = RecordingScrollManager()
        hist.set_scroll_manager(manager)
        hist._on_popstate(None)
        assert manager.calls == [("pop", "/", "/a/")]

    def test_pop_via_callback_does_not_fire_push(self, monkeypatch):
        _, hist = self._make_port(monkeypatch)
        hist.set_navigation_callback(lambda p, s: hist.navigate(p, s))
        manager = RecordingScrollManager()
        hist.set_scroll_manager(manager)
        hist._on_popstate(None)
        assert manager.calls == [("pop", "/", "/a/")]

    def test_pop_without_manager(self, monkeypatch):
        _, hist = self._make_port(monkeypatch)
        hist._on_popstate(None)
        assert hist.value == "/a/"


class FakeDocumentElement:
    def __init__(self, scroll_height: int) -> None:
        self.scrollHeight = scroll_height


class FakeDocument:
    def __init__(self, scroll_height: int) -> None:
        self.documentElement = FakeDocumentElement(scroll_height)


class FakeHistory:
    def __init__(self) -> None:
        self.scrollRestoration = "auto"


class FakeScrollWindow:
    def __init__(self, *, scroll_height: int = 10000, inner_height: int = 1000) -> None:
        self.scrollX = 0
        self.scrollY = 0
        self.innerHeight = inner_height
        self.document = FakeDocument(scroll_height)
        self.history = FakeHistory()
        self.scroll_calls: list[tuple[int, int]] = []

    def scrollTo(self, x: int, y: int) -> None:
        self.scroll_calls.append((x, y))


class QueueHostPort(HostPort):
    def __init__(self) -> None:
        self.queue: list = []

    def schedule_macro_task(self, callback) -> None:
        self.queue.append(callback)

    def run_next(self) -> None:
        self.queue.pop(0)()

    def run_all(self) -> None:
        while self.queue:
            self.run_next()

    def create_js_global_getter(self, *args: Any, **kwargs: Any) -> Any:
        return lambda: None

    def add_window_event_listener(self, event_type: str, handler: Any) -> Any:
        return lambda: None


class TestBrowserScrollManager:
    def test_init_sets_manual(self):
        window = FakeScrollWindow()
        BrowserScrollManager(QueueHostPort(), window)
        assert window.history.scrollRestoration == "manual"

    def test_save_on_push(self):
        window = FakeScrollWindow()
        window.scrollY = 500
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window)
        manager.on_push("/a", "/b")
        assert manager._positions == {"/a": (0, 500)}
        host.run_all()
        assert window.scroll_calls == [(0, 0)]

    def test_save_on_pop(self):
        window = FakeScrollWindow()
        window.scrollY = 300
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window)
        manager.on_pop("/b", "/a")
        assert manager._positions == {"/b": (0, 300)}

    def test_restore_on_pop(self):
        window = FakeScrollWindow()
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window)
        manager._positions["/a"] = (0, 1200)
        manager.on_pop("/b", "/a")
        host.run_all()
        assert window.scroll_calls == [(0, 1200)]

    def test_top_on_first_visit(self):
        window = FakeScrollWindow()
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window)
        manager.on_pop("/b", "/new")
        host.run_all()
        assert window.scroll_calls == [(0, 0)]

    def test_retry_until_tall_enough(self):
        window = FakeScrollWindow(scroll_height=800, inner_height=1000)
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window)
        manager._positions["/a"] = (0, 2000)
        manager.on_pop("/b", "/a")
        host.run_next()
        assert window.scroll_calls == []
        window.document.documentElement.scrollHeight = 5000
        host.run_next()
        host.run_next()
        assert window.scroll_calls == [(0, 2000)]

    def test_give_up_clamps(self):
        window = FakeScrollWindow(scroll_height=800, inner_height=1000)
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window)
        manager._positions["/a"] = (0, 2000)
        manager.on_pop("/b", "/a")
        host.run_all()
        assert window.scroll_calls == [(0, 0)]
        assert host.queue == []

    def test_short_page_no_retry(self):
        window = FakeScrollWindow(scroll_height=300, inner_height=1000)
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window)
        manager.on_pop("/b", "/a")
        host.run_all()
        assert window.scroll_calls == [(0, 0)]
        assert host.queue == []


class TestScrollWithAsyncRouterView:
    def test_push_defers_scroll_to_top_until_async_view_commits(self):
        hist = MockHistoryPort(mode="history")
        router = Router(history=hist, preload=False)
        window = FakeScrollWindow(scroll_height=5000, inner_height=1000)
        window.scrollY = 900
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window, router=router)

        finish = router._begin_view_swap()
        manager.on_push("/a", "/b")
        assert manager._positions == {"/a": (0, 900)}
        host.run_all()
        assert window.scroll_calls == []

        finish()
        host.run_all()
        assert window.scroll_calls == [(0, 0)]

    def test_pop_waits_for_async_swap_before_clamping_height(self):
        hist = MockHistoryPort(mode="history")
        router = Router(history=hist, preload=False)
        window = FakeScrollWindow(scroll_height=400, inner_height=1000)
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window, router=router)
        manager._positions["/a"] = (0, 1200)

        finish = router._begin_view_swap()
        manager.on_pop("/b", "/a")
        host.run_all()
        assert window.scroll_calls == []

        window.document.documentElement.scrollHeight = 2500
        finish()
        host.run_all()
        assert window.scroll_calls == [(0, 1200)]

    def test_superseded_navigation_drops_stale_deferred_scroll(self):
        hist = MockHistoryPort(mode="history")
        router = Router(history=hist, preload=False)
        window = FakeScrollWindow(scroll_height=5000, inner_height=1000)
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window, router=router)
        manager._positions["/c"] = (0, 750)

        finish1 = router._begin_view_swap()
        manager.on_push("/a", "/b")

        finish2 = router._begin_view_swap()
        manager.on_pop("/b", "/c")

        finish1()
        host.run_all()
        assert window.scroll_calls == []

        finish2()
        host.run_all()
        assert window.scroll_calls == [(0, 750)]

    @pytest.mark.asyncio
    async def test_router_view_async_swap_delays_scroll_until_commit(self):
        import asyncio

        gate = asyncio.Event()

        @define_component()
        def RootShell(context: ComponentContext[None]):
            return html.DIV({"data-testid": "shell"}, RouterView())

        @define_component()
        def PageA(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "page-a"}, "a")

        @define_component()
        async def SlowPageB(context: ComponentContext[RouterContext]):
            await gate.wait()
            return html.DIV({"data-testid": "page-b"}, "b")

        pages = [
            {"path": "/a", "component": PageA},
            {"path": "/b", "component": SlowPageB},
        ]
        hist = MockHistoryPort(mode="hash")
        router = Router(*pages, history=hist, preload=False)
        hist.navigate("/a", None)
        window = FakeScrollWindow(scroll_height=5000, inner_height=1000)
        window.scrollY = 450
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window, router=router)

        scope = DIScope()
        scope.provide(_ROUTER_KEY, router)
        with TestRenderer.render(RootShell, parent_scope=scope) as result:
            view = result._instance._children[0]._children[0]

            scratch = Router(*pages, history=MockHistoryPort(mode="hash"), preload=False)
            scratch._history.navigate("/b", None)
            match_b = scratch.current_match.value

            swap_task = asyncio.create_task(view._on_match_changed(match_b))
            await asyncio.sleep(0)
            manager.on_push("/a", "/b")
            host.run_all()

            assert manager._positions["/a"] == (0, 450)
            assert result.find_by_attribute("data-testid", "page-a") is not None
            assert window.scroll_calls == []

            gate.set()
            await swap_task
            host.run_all()

            assert result.find_by_attribute("data-testid", "page-b") is not None
            assert window.scroll_calls == [(0, 0)]

    @pytest.mark.asyncio
    async def test_view_teardown_mid_swap_clears_pending_swap_counter(self):
        import asyncio

        gate = asyncio.Event()

        @define_component()
        def RootShell(context: ComponentContext[None]):
            return html.DIV({"data-testid": "shell"}, RouterView())

        @define_component()
        def PageA(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "page-a"}, "a")

        @define_component()
        async def SlowPageB(context: ComponentContext[RouterContext]):
            await gate.wait()
            return html.DIV({"data-testid": "page-b"}, "b")

        pages = [
            {"path": "/a", "component": PageA},
            {"path": "/b", "component": SlowPageB},
        ]
        hist = MockHistoryPort(mode="hash")
        router = Router(*pages, history=hist, preload=False)
        hist.navigate("/a", None)
        window = FakeScrollWindow(scroll_height=5000, inner_height=1000)
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window, router=router)

        scope = DIScope()
        scope.provide(_ROUTER_KEY, router)
        with TestRenderer.render(RootShell, parent_scope=scope) as result:
            view = result._instance._children[0]._children[0]

            scratch = Router(*pages, history=MockHistoryPort(mode="hash"), preload=False)
            scratch._history.navigate("/b", None)
            match_b = scratch.current_match.value

            swap_task = asyncio.create_task(view._on_match_changed(match_b))
            await asyncio.sleep(0)
            manager.on_push("/a", "/b")
            assert router._has_pending_view_swaps() is True

            view._remove_element()
            assert router._has_pending_view_swaps() is False
            host.run_all()
            assert window.scroll_calls == [(0, 0)]

            await swap_task
            assert router._pending_view_swaps == 0

    @pytest.mark.asyncio
    async def test_router_view_async_swap_on_pop_defers_scroll_until_commit(self):
        import asyncio

        gate = asyncio.Event()

        @define_component()
        def RootShell(context: ComponentContext[None]):
            return html.DIV({"data-testid": "shell"}, RouterView())

        @define_component()
        async def AsyncTallPageA(context: ComponentContext[RouterContext]):
            await gate.wait()
            return html.DIV({"data-testid": "page-a"}, "a")

        @define_component()
        def ShortPageB(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "page-b"}, "b")

        pages = [
            {"path": "/a", "component": AsyncTallPageA},
            {"path": "/b", "component": ShortPageB},
        ]
        hist = MockHistoryPort(mode="hash")
        router = Router(*pages, history=hist, preload=False)
        hist.navigate("/b", None)
        window = FakeScrollWindow(scroll_height=400, inner_height=1000)
        host = QueueHostPort()
        manager = BrowserScrollManager(host, window, router=router)
        manager._positions["/a"] = (0, 1200)

        scope = DIScope()
        scope.provide(_ROUTER_KEY, router)
        with TestRenderer.render(RootShell, parent_scope=scope) as result:
            view = result._instance._children[0]._children[0]

            scratch = Router(*pages, history=MockHistoryPort(mode="hash"), preload=False)
            scratch._history.navigate("/a", None)
            match_a = scratch.current_match.value

            swap_task = asyncio.create_task(view._on_match_changed(match_a))
            await asyncio.sleep(0)
            manager.on_pop("/b", "/a")
            host.run_all()

            assert result.find_by_attribute("data-testid", "page-b") is not None
            assert window.scroll_calls == []

            window.document.documentElement.scrollHeight = 2500
            gate.set()
            await swap_task
            host.run_all()

            assert result.find_by_attribute("data-testid", "page-a") is not None
            assert window.scroll_calls == [(0, 1200)]


class TestRemoteScrollAndHistory:
    def test_remote_scroll_push_resets_to_top_and_popstate_restores_across_trailing_slash(self):
        import json

        from webcompy.ports._remote._dom import RemoteDOMPort
        from webcompy.ports._remote._history import RemoteHistoryPort
        from webcompy.router._scroll import RemoteScrollManager

        sent: list[dict[str, object]] = []

        class _FakeTransport:
            def send_control(self, msg: dict[str, object]) -> None:
                sent.append(msg)

        dom = RemoteDOMPort(_FakeTransport())
        history = RemoteHistoryPort(
            dom,
            mode="history",
            base_url="",
            location={"pathname": "/documents/advanced/i18n/", "search": "", "hash": ""},
        )
        manager = RemoteScrollManager(dom, initial_scroll=(0, 3200))
        history.set_scroll_manager(manager)

        history.navigate("/documents/server/cli-reference", None)
        dom.flush()
        scroll_ops = [
            json.loads(line)
            for m in sent
            if m.get("type") == "patch"
            for line in str(m.get("jsonl", "")).splitlines()
            if '"scroll_to"' in line
        ]
        assert any(op[0] == "scroll_to" and op[1] == 0 and op[2] == 0 for op in scroll_ops)

        sent.clear()
        manager.update_scroll(0, 0)
        history.apply_popstate(pathname="/documents/advanced/i18n/", search="", hash_str="", state=None)
        dom.flush()
        pop_ops = [
            json.loads(line)
            for m in sent
            if m.get("type") == "patch"
            for line in str(m.get("jsonl", "")).splitlines()
            if '"scroll_to"' in line
        ]
        assert any(op[0] == "scroll_to" and op[1] == 0 and op[2] == 3200 for op in pop_ops)

    def test_remote_history_same_path_hash_popstate_does_not_overwrite_scroll(self):
        import json

        from webcompy.ports._remote._dom import RemoteDOMPort
        from webcompy.ports._remote._history import RemoteHistoryPort
        from webcompy.router._scroll import RemoteScrollManager

        sent: list[dict[str, object]] = []

        class _FakeTransport:
            def send_control(self, msg: dict[str, object]) -> None:
                sent.append(msg)

        dom = RemoteDOMPort(_FakeTransport())
        history = RemoteHistoryPort(
            dom,
            mode="history",
            base_url="",
            location={"pathname": "/documents/advanced/i18n/", "search": "", "hash": ""},
        )
        manager = RemoteScrollManager(dom, initial_scroll=(0, 0))
        history.set_scroll_manager(manager)
        dom.flush()
        sent.clear()

        manager.update_scroll(0, 631)
        history.apply_popstate(pathname="/documents/advanced/i18n/", search="", hash_str="#setup", state=None)
        dom.flush()
        scroll_ops = [
            json.loads(line)
            for m in sent
            if m.get("type") == "patch"
            for line in str(m.get("jsonl", "")).splitlines()
            if '"scroll_to"' in line
        ]
        assert scroll_ops == []

    def test_remote_scroll_push_coalesces_scroll_to_into_dom_swap_batch(self):
        import json

        from webcompy.ports._remote._dom import RemoteDOMPort
        from webcompy.router._scroll import RemoteScrollManager

        sent: list[dict[str, object]] = []

        class _FakeTransport:
            def send_control(self, msg: dict[str, object]) -> None:
                sent.append(msg)

        dom = RemoteDOMPort(_FakeTransport())
        manager = RemoteScrollManager(dom, initial_scroll=(0, 7976))
        dom.flush()
        sent.clear()

        dom.emit(["tx", "s1", "CLI Reference"])
        manager.on_push("/documents/advanced/i18n/", "/documents/server/cli-reference/")
        patch_msgs = [m for m in sent if m.get("type") == "patch"]
        assert len(patch_msgs) == 1
        ops = [json.loads(line) for line in str(patch_msgs[0].get("jsonl", "")).splitlines()]
        assert ops == [["tx", "s1", "CLI Reference"], ["scroll_to", 0, 0, 10, 1]]
