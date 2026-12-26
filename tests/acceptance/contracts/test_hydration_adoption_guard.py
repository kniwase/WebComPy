from __future__ import annotations

import html
from html.parser import HTMLParser
from typing import ClassVar

import pytest

from webcompy.app import RenderContext, WebComPyApp
from webcompy.components import define_component
from webcompy.elements import Teleport, div, nav, raw_html, switch, text
from webcompy.elements.raw import break_line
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


def _find_by_class(root: DOMNode, class_name: str) -> DOMNode | None:
    if root.nodeType == 1:
        cls_attr = root.getAttribute("class") or ""
        if class_name in cls_attr.split():
            return root
    children = root.childNodes
    for i in range(children.length):
        found = _find_by_class(children[i], class_name)
        if found is not None:
            return found
    return None


@pytest.mark.spec("TEST-ELEM-047")
def test_empty_to_nonempty_sibling_switch_preserves_adopted_prerendered_sibling():
    def _build_root(show_prev: Signal[bool]):
        @define_component()
        def PagerRoot(context):
            prev_view = switch({"case": show_prev, "generator": lambda: div(cls="docs-pager-prev")["Prev"]})
            next_view = switch(default=lambda: div(cls="docs-pager-next")["Next"])
            return nav(cls="docs-pager")[prev_view, next_view]

        return PagerRoot

    ssr_app = create_test_app(root_component=_build_root(Signal(False)))
    html_str = render_app_html(
        ssr_app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0-py3-none-any.whl",
    )

    show_prev = Signal(False)
    client_app = WebComPyApp(root_component=_build_root(show_prev), _render_context_class=_LiveHydrationContext)
    ctx = client_app.create_render_context()
    assert isinstance(ctx, _LiveHydrationContext)
    try:
        _populate_body_from_ssr_html(ctx.dom_port, html_str)
        run_sync(ctx.hydrate())

        pager = _find_by_class(ctx.dom_port.body, "docs-pager")
        assert pager is not None
        assert pager.childNodes.length == 1
        adopted_next = pager.childNodes[0]
        assert adopted_next.getAttribute("class") == "docs-pager-next"
        assert adopted_next.textContent == "Next"
        assert getattr(adopted_next, "__webcompy_prerendered_node__", False) is True
        assert getattr(adopted_next, "__webcompy_node__", False) is True

        show_prev.value = True
        run_sync(ctx.scheduler.await_pending())

        assert pager.childNodes.length == 2
        prev_node = pager.childNodes[0]
        next_node = pager.childNodes[1]
        assert prev_node is not adopted_next
        assert prev_node.getAttribute("class") == "docs-pager-prev"
        assert prev_node.textContent == "Prev"
        assert next_node is adopted_next
        assert next_node.getAttribute("class") == "docs-pager-next"
        assert next_node.textContent == "Next"
        assert getattr(adopted_next, "__webcompy_prerendered_node__", False) is True
        assert getattr(adopted_next, "__webcompy_node__", False) is True
        assert ctx.hydration_report == ()
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-ELEM-047")
def test_leaf_and_teleport_switches_skip_already_adopted_prerendered_siblings():
    def _build_root(
        show_text: Signal[bool],
        show_br: Signal[bool],
        show_raw: Signal[bool],
        show_teleport: Signal[bool],
    ):
        @define_component()
        def SiblingCasesRoot(context):
            return div(id="cases")[
                div(cls="case-text")[
                    switch({"case": show_text, "generator": lambda: text("new", enable_multiline=False)}),
                    text("old", enable_multiline=False),
                ],
                div(cls="case-br")[
                    switch({"case": show_br, "generator": break_line}),
                    break_line(),
                ],
                div(cls="case-raw")[
                    switch({"case": show_raw, "generator": lambda: raw_html("<b>new</b>", wrapper="span")}),
                    raw_html("<b>old</b>", wrapper="span"),
                ],
                div(cls="case-teleport")[
                    switch(
                        {
                            "case": show_teleport,
                            "generator": lambda: Teleport({"to": "body"}, div(cls="tp-new")["new"]),
                        }
                    ),
                    Teleport({"to": "body"}, div(cls="tp-old")["old"]),
                ],
            ]

        return SiblingCasesRoot

    ssr_app = create_test_app(root_component=_build_root(Signal(False), Signal(False), Signal(False), Signal(False)))
    html_str = render_app_html(
        ssr_app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0-py3-none-any.whl",
    )

    show_text = Signal(False)
    show_br = Signal(False)
    show_raw = Signal(False)
    show_teleport = Signal(False)
    client_app = WebComPyApp(
        root_component=_build_root(show_text, show_br, show_raw, show_teleport),
        _render_context_class=_LiveHydrationContext,
    )
    ctx = client_app.create_render_context()
    assert isinstance(ctx, _LiveHydrationContext)
    try:
        _populate_body_from_ssr_html(ctx.dom_port, html_str)
        run_sync(ctx.hydrate())

        text_box = _find_by_class(ctx.dom_port.body, "case-text")
        br_box = _find_by_class(ctx.dom_port.body, "case-br")
        raw_box = _find_by_class(ctx.dom_port.body, "case-raw")
        tp_box = _find_by_class(ctx.dom_port.body, "case-teleport")
        assert text_box is not None and br_box is not None and raw_box is not None and tp_box is not None

        old_text = text_box.childNodes[0]
        old_br = br_box.childNodes[0]
        old_raw = raw_box.childNodes[0]
        old_tp = tp_box.childNodes[0]
        for node in (old_text, old_br, old_raw, old_tp):
            assert getattr(node, "__webcompy_prerendered_node__", False) is True
            assert getattr(node, "__webcompy_node__", False) is True

        show_text.value = True
        show_br.value = True
        show_raw.value = True
        show_teleport.value = True
        run_sync(ctx.scheduler.await_pending())

        assert text_box.childNodes.length == 2
        assert text_box.childNodes[0] is not old_text
        assert text_box.childNodes[0].textContent == "new"
        assert text_box.childNodes[1] is old_text
        assert old_text.textContent == "old"

        assert br_box.childNodes.length == 2
        assert br_box.childNodes[0] is not old_br
        assert br_box.childNodes[0].nodeName == "BR"
        assert br_box.childNodes[1] is old_br

        assert raw_box.childNodes.length == 2
        assert raw_box.childNodes[0] is not old_raw
        assert raw_box.childNodes[0].innerHTML == "<b>new</b>"
        assert raw_box.childNodes[1] is old_raw
        assert old_raw.innerHTML == "<b>old</b>"

        assert tp_box.childNodes.length == 2
        assert tp_box.childNodes[0] is not old_tp
        assert tp_box.childNodes[0].nodeName == "#comment"
        assert tp_box.childNodes[1] is old_tp

        for node in (old_text, old_br, old_raw, old_tp):
            assert getattr(node, "__webcompy_prerendered_node__", False) is True
            assert getattr(node, "__webcompy_node__", False) is True
        assert ctx.hydration_report == ()
    finally:
        ctx.dispose()
