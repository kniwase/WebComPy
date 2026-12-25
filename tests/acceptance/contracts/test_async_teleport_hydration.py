from __future__ import annotations

import asyncio
import html
from html.parser import HTMLParser
from typing import ClassVar

import pytest

from webcompy.app import RenderContext, WebComPyApp
from webcompy.components import define_component
from webcompy.elements import Teleport, switch
from webcompy.html import div, span
from webcompy.ports import (
    ASYNC_SCHEDULER_PORT_KEY,
    CUSTOM_ELEMENT_PORT_KEY,
    DOM_PORT_KEY,
    FFI_PORT_KEY,
    HISTORY_PORT_KEY,
    HOST_PORT_KEY,
    MEDIA_QUERY_PORT_KEY,
    STORAGE_PORT_KEY,
    TRANSITION_PORT_KEY,
    DOMNode,
)
from webcompy.signal import Signal
from webcompy_testing import (
    FakeAsyncSchedulerPort,
    FakeBrowserDOMPort,
    FakeBrowserFFIPort,
    FakeBrowserHostPort,
    FakeCustomElementPort,
    FakeDOMNode,
    FakeHistoryPort,
    FakeMediaQueryPort,
    FakeStoragePort,
    FakeTransitionPort,
    create_test_app,
    render_app_html,
    run_sync,
)

_VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
)


class _LiveHydrationContext(RenderContext):
    _is_live_client: ClassVar[bool] = True

    def _register_ports(self) -> None:
        self.dom_port = FakeBrowserDOMPort()
        self.scheduler = FakeAsyncSchedulerPort()
        self.di_scope.provide(DOM_PORT_KEY, self.dom_port)
        self.di_scope.provide(ASYNC_SCHEDULER_PORT_KEY, self.scheduler)
        self.di_scope.provide(HOST_PORT_KEY, FakeBrowserHostPort(self.dom_port))
        self.di_scope.provide(FFI_PORT_KEY, FakeBrowserFFIPort())
        self.di_scope.provide(CUSTOM_ELEMENT_PORT_KEY, FakeCustomElementPort())
        self.di_scope.provide(HISTORY_PORT_KEY, FakeHistoryPort())
        self.di_scope.provide(MEDIA_QUERY_PORT_KEY, FakeMediaQueryPort())
        self.di_scope.provide(STORAGE_PORT_KEY, FakeStoragePort())
        self.di_scope.provide(TRANSITION_PORT_KEY, FakeTransitionPort())

    async def hydrate(self) -> None:
        assert self._root is not None
        await self._root.render()
        await self.scheduler.await_pending()


def _serialize_start_tag(tag: str, attrs: list[tuple[str, str | None]]) -> str:
    parts = [tag]
    for name, value in attrs:
        if value is None:
            parts.append(name)
        else:
            parts.append(f'{name}="{html.escape(value, quote=True)}"')
    return f"<{' '.join(parts)}>"


class _SSRBodyParser(HTMLParser):
    def __init__(self, body: FakeDOMNode) -> None:
        super().__init__(convert_charrefs=True)
        self.in_body = False
        self.skip_depth = 0
        self.stack: list[tuple[FakeDOMNode, list[str]]] = [(body, [])]

    def _append_fragment(self, fragment: str) -> None:
        if self.in_body and self.skip_depth == 0:
            self.stack[-1][1].append(fragment)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if lower == "body":
            self.in_body = True
            return
        if not self.in_body:
            return
        attr_map = dict(attrs)
        if self.skip_depth > 0 or lower in {"script", "style"} or attr_map.get("id") == "webcompy-loading":
            if lower not in _VOID_TAGS:
                self.skip_depth += 1
            return
        node = FakeDOMNode(lower)
        for name, value in attrs:
            node.setAttribute(name, "" if value is None else value)
        self.stack[-1][0].appendChild(node)
        raw = _serialize_start_tag(lower, attrs)
        if lower in _VOID_TAGS:
            self._append_fragment(raw)
        else:
            self.stack.append((node, []))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if not self.in_body or self.skip_depth > 0 or lower in {"script", "style"}:
            return
        attr_map = dict(attrs)
        if attr_map.get("id") == "webcompy-loading":
            return
        node = FakeDOMNode(lower)
        for name, value in attrs:
            node.setAttribute(name, "" if value is None else value)
        self.stack[-1][0].appendChild(node)
        if lower in _VOID_TAGS:
            self._append_fragment(_serialize_start_tag(lower, attrs))
        else:
            self._append_fragment(f"{_serialize_start_tag(lower, attrs)}</{lower}>")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower == "body":
            self.in_body = False
            return
        if not self.in_body:
            return
        if self.skip_depth > 0:
            self.skip_depth -= 1
            return
        if lower in _VOID_TAGS or len(self.stack) <= 1:
            return
        node, fragments = self.stack.pop()
        inner = "".join(fragments)
        node.innerHTML = inner
        attrs = [(name, node.getAttribute(name)) for name in node.getAttributeNames()]
        self._append_fragment(f"{_serialize_start_tag(lower, attrs)}{inner}</{lower}>")

    def handle_data(self, data: str) -> None:
        if not self.in_body or self.skip_depth > 0 or not data:
            return
        self.stack[-1][0].appendChild(FakeDOMNode("#text", text_content=data))
        self._append_fragment(html.escape(data, quote=False))

    def handle_comment(self, data: str) -> None:
        if not self.in_body or self.skip_depth > 0:
            return
        self.stack[-1][0].appendChild(FakeDOMNode("#comment", text_content=data))
        self._append_fragment(f"<!--{data}-->")


def _populate_body_from_ssr_html(dom_port: FakeBrowserDOMPort, html_str: str) -> None:
    parser = _SSRBodyParser(dom_port.body)
    parser.feed(html_str)
    parser.close()


async def _yield_loop_turn() -> None:
    loop = asyncio.get_running_loop()
    future: asyncio.Future[None] = loop.create_future()
    loop.call_soon(future.set_result, None)
    await future


def _find_all_by_class(root: DOMNode, class_name: str) -> list[DOMNode]:
    matches: list[DOMNode] = []
    if root.nodeType == 1:
        cls_attr = root.getAttribute("class") or ""
        if class_name in cls_attr.split():
            matches.append(root)
    children = root.childNodes
    for i in range(children.length):
        matches.extend(_find_all_by_class(children[i], class_name))
    return matches


def _collect_comments(root: DOMNode, needle: str) -> list[DOMNode]:
    matches: list[DOMNode] = []
    if root.nodeType == 8 and needle in (root.textContent or ""):
        matches.append(root)
    children = root.childNodes
    for i in range(children.length):
        matches.extend(_collect_comments(children[i], needle))
    return matches


@pytest.mark.spec("TEST-TELEPORT-012")
def test_async_component_teleports_adopt_ssr_anchors_and_claim_blocks():
    def _build_root(modal_open: Signal[bool]):
        @define_component()
        async def AsyncOverlays(context):
            await _yield_loop_turn()
            return div(cls="async-overlays")[
                div(cls="modal-host")[
                    Teleport(
                        {"to": "body"},
                        switch({"case": modal_open, "generator": lambda: div(cls="modal-content")["Modal open"]}),
                    )
                ],
                div(cls="toast-wrapper")[
                    Teleport(
                        {"to": "body"},
                        div(cls="toast-host")["ready"],
                    )
                ],
            ]

        @define_component()
        def RootWithSyncAndAsyncTeleports(context):
            return div(id="root")[
                div(cls="sync-host")[Teleport({"to": "body"}, div(cls="sync-overlay")["sync"])],
                AsyncOverlays(),
            ]

        return RootWithSyncAndAsyncTeleports

    ssr_app = create_test_app(root_component=_build_root(Signal(False)))
    html_str = render_app_html(
        ssr_app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0-py3-none-any.whl",
    )

    modal_open = Signal(False)
    client_app = WebComPyApp(
        root_component=_build_root(modal_open),
        _render_context_class=_LiveHydrationContext,
    )
    ctx = client_app.create_render_context()
    assert isinstance(ctx, _LiveHydrationContext)
    try:
        _populate_body_from_ssr_html(ctx.dom_port, html_str)
        modal_hosts = _find_all_by_class(ctx.dom_port.body, "modal-host")
        toast_wrappers = _find_all_by_class(ctx.dom_port.body, "toast-wrapper")
        assert len(modal_hosts) == 1 and len(toast_wrappers) == 1
        ssr_modal_anchor = modal_hosts[0].childNodes[0]
        ssr_toast_anchor = toast_wrappers[0].childNodes[0]
        assert ssr_modal_anchor.nodeType == 8
        assert ssr_toast_anchor.nodeType == 8

        run_sync(ctx.hydrate())

        assert ctx.hydration_report == ()
        assert modal_hosts[0].childNodes.length == 1
        assert modal_hosts[0].childNodes[0] is ssr_modal_anchor
        assert getattr(ssr_modal_anchor, "__webcompy_prerendered_node__", False) is True
        assert getattr(ssr_modal_anchor, "__webcompy_node__", False) is True

        assert toast_wrappers[0].childNodes.length == 1
        assert toast_wrappers[0].childNodes[0] is ssr_toast_anchor
        assert getattr(ssr_toast_anchor, "__webcompy_prerendered_node__", False) is True
        assert getattr(ssr_toast_anchor, "__webcompy_node__", False) is True

        assert _collect_comments(ctx.dom_port.body, "wc-teleport-block") == []
        toast_hosts = _find_all_by_class(ctx.dom_port.body, "toast-host")
        assert len(toast_hosts) == 1
        assert toast_hosts[0].textContent == "ready"
        assert len(_find_all_by_class(ctx.dom_port.body, "sync-overlay")) == 1

        modal_open.value = True
        run_sync(ctx.scheduler.await_pending())
        modals = _find_all_by_class(ctx.dom_port.body, "modal-content")
        assert len(modals) == 1
        assert modals[0].textContent == "Modal open"
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-TELEPORT-012")
def test_async_component_teleport_ssr_false_adopts_anchor_without_duplication():
    @define_component()
    async def AsyncClientOnlyOverlay(context):
        await _yield_loop_turn()
        return div(cls="ssr-false-host")[Teleport({"to": "body", "ssr": False}, div(cls="client-overlay")["hi"])]

    @define_component()
    def RootSsrFalse(context):
        return div(id="root")[AsyncClientOnlyOverlay()]

    ssr_app = create_test_app(root_component=RootSsrFalse)
    html_str = render_app_html(
        ssr_app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0-py3-none-any.whl",
    )

    client_app = WebComPyApp(root_component=RootSsrFalse, _render_context_class=_LiveHydrationContext)
    ctx = client_app.create_render_context()
    assert isinstance(ctx, _LiveHydrationContext)
    try:
        _populate_body_from_ssr_html(ctx.dom_port, html_str)
        host = _find_all_by_class(ctx.dom_port.body, "ssr-false-host")[0]
        ssr_anchor = host.childNodes[0]
        assert ssr_anchor.nodeType == 8

        run_sync(ctx.hydrate())

        assert ctx.hydration_report == ()
        assert host.childNodes.length == 1
        assert host.childNodes[0] is ssr_anchor
        assert getattr(ssr_anchor, "__webcompy_prerendered_node__", False) is True
        assert getattr(ssr_anchor, "__webcompy_node__", False) is True
        overlays = _find_all_by_class(ctx.dom_port.body, "client-overlay")
        assert len(overlays) == 1
        assert overlays[0].textContent == "hi"
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-TELEPORT-012")
def test_async_component_teleport_missing_target_falls_back_inline():
    @define_component()
    async def AsyncMissingTarget(context):
        await _yield_loop_turn()
        return div(cls="inline-host")[Teleport({"to": "#nonexistent-target"}, div(cls="inline-content")["fallback"])]

    @define_component()
    def RootMissingTarget(context):
        return div(id="root")[AsyncMissingTarget()]

    ssr_app = create_test_app(root_component=RootMissingTarget)
    html_str = render_app_html(
        ssr_app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0-py3-none-any.whl",
    )

    client_app = WebComPyApp(root_component=RootMissingTarget, _render_context_class=_LiveHydrationContext)
    ctx = client_app.create_render_context()
    assert isinstance(ctx, _LiveHydrationContext)
    try:
        _populate_body_from_ssr_html(ctx.dom_port, html_str)
        host = _find_all_by_class(ctx.dom_port.body, "inline-host")[0]

        run_sync(ctx.hydrate())

        assert _collect_comments(host, "webcompy-teleport-anchor") == []
        inlines = _find_all_by_class(host, "inline-content")
        assert len(inlines) == 1
        assert inlines[0].textContent == "fallback"
        assert host.childNodes.length == 1
        assert host.childNodes[0] is inlines[0]
        assert ctx.hydration_report == ()
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-TELEPORT-012")
def test_post_hydration_async_teleport_navigation_creates_fresh_anchor_and_preserves_siblings():
    def _build_root(show_nav: Signal[bool]):
        @define_component()
        async def NavAsyncPage(context):
            await _yield_loop_turn()
            return div(cls="nav-host")[Teleport({"to": "body"}, div(cls="nav-modal")["nav"])]

        @define_component()
        def NavRoot(context):
            return div(cls="nav-container")[
                switch({"case": show_nav, "generator": NavAsyncPage}),
                span(cls="tail-sibling")["tail"],
            ]

        return NavRoot

    ssr_app = create_test_app(root_component=_build_root(Signal(False)))
    html_str = render_app_html(
        ssr_app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0-py3-none-any.whl",
    )

    show_nav = Signal(False)
    client_app = WebComPyApp(root_component=_build_root(show_nav), _render_context_class=_LiveHydrationContext)
    ctx = client_app.create_render_context()
    assert isinstance(ctx, _LiveHydrationContext)
    try:
        _populate_body_from_ssr_html(ctx.dom_port, html_str)
        foreign_node = ctx.dom_port.create_element("div")
        foreign_node.setAttribute("class", "foreign-body-node")
        foreign_node.textContent = "keep-me"
        ctx.dom_port.body.appendChild(foreign_node)

        run_sync(ctx.hydrate())

        tail = _find_all_by_class(ctx.dom_port.body, "tail-sibling")[0]
        show_nav.value = True
        run_sync(ctx.scheduler.await_pending())

        nav_hosts = _find_all_by_class(ctx.dom_port.body, "nav-host")
        assert len(nav_hosts) == 1
        anchors = _collect_comments(nav_hosts[0], "webcompy-teleport-anchor")
        assert len(anchors) == 1
        assert getattr(anchors[0], "__webcompy_node__", False) is True
        assert getattr(anchors[0], "__webcompy_prerendered_node__", False) is False

        nav_modals = _find_all_by_class(ctx.dom_port.body, "nav-modal")
        assert len(nav_modals) == 1
        assert nav_modals[0].textContent == "nav"

        container = _find_all_by_class(ctx.dom_port.body, "nav-container")[0]
        assert container.childNodes.length == 2
        assert container.childNodes[1] is tail
        assert tail.textContent == "tail"

        foreigns = _find_all_by_class(ctx.dom_port.body, "foreign-body-node")
        assert len(foreigns) == 1
        assert foreigns[0] is foreign_node
        assert foreign_node.textContent == "keep-me"
        assert ctx.hydration_report == ()
    finally:
        ctx.dispose()
