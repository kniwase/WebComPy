"""Docs search close button rendering.

Relocated from the invariants tier: exercising the standalone DocsSearch
component requires framework-private DI wiring (the internal router key and
the test renderer's private scope) that has no public equivalent.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

pytestmark = pytest.mark.spec("INV-DOCREF-001")


def test_search_close_button_uses_svg_icon(monkeypatch) -> None:
    import webcompy.elements.types._teleport as _tp
    from docs_app.components.docs_search import DocsSearch
    from webcompy.di import DIScope
    from webcompy.di._keys import _ROUTER_KEY
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, HISTORY_PORT_KEY
    from webcompy.router import Router, RouterKey
    from webcompy_server.ports._dom import ServerDOMPort
    from webcompy_server.ports._virtual_dom import VirtualDOMEvent
    from webcompy_testing import FakeHistoryPort, TestRenderer, run_sync

    monkeypatch.setattr(_tp, "is_live_client", lambda: True)
    history = FakeHistoryPort()
    scope = DIScope()
    router = Router(history=history)
    scope.provide(HISTORY_PORT_KEY, history)
    scope.provide(RouterKey, router)
    scope.provide(_ROUTER_KEY, router)

    with TestRenderer.render(DocsSearch, parent_scope=scope) as res:
        trigger = res.query_selector("button")
        assert trigger is not None
        trigger.dispatchEvent(VirtualDOMEvent("click"))
        run_sync(res._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())
        assert res.body_node is not None
        body_html = ServerDOMPort().render_html(res.body_node)
        assert 'class="docs-search-close"' in body_html
        assert 'aria-label="Close search"' in body_html
        assert "<svg" in body_html
        assert ">Esc<" not in body_html


def test_search_results_preserve_keyed_li_nodes_across_updates(monkeypatch) -> None:
    import webcompy.elements.types._teleport as _tp
    from docs_app.components.docs_search import DocsSearch
    from webcompy.di import DIScope
    from webcompy.di._keys import _ROUTER_KEY
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, HISTORY_PORT_KEY
    from webcompy.router import Router, RouterKey
    from webcompy_server.ports._dom import ServerDOMPort
    from webcompy_server.ports._virtual_dom import VirtualDOMEvent
    from webcompy_testing import FakeHistoryPort, TestRenderer, run_sync

    def _iter_elements(root):
        stack = [root]
        while stack:
            node = stack.pop()
            if getattr(node, "nodeType", None) == 1:
                yield node
            children = getattr(node, "childNodes", None)
            if children is not None:
                for idx in range(len(children) - 1, -1, -1):
                    stack.append(children[idx])

    def _find_by_id(root, element_id: str):
        for el in _iter_elements(root):
            if el.getAttribute("id") == element_id:
                return el
        return None

    def _find_by_class(root, class_token: str) -> list:
        matches = []
        for el in _iter_elements(root):
            cls = el.getAttribute("class") or ""
            if class_token in cls.split():
                matches.append(el)
        return matches

    def _result_map(root) -> dict[str, object]:
        mapping: dict[str, object] = {}
        for li_node in _find_by_class(root, "docs-search-result"):
            links = _find_by_class(li_node, "docs-search-result-link")
            assert len(links) == 1
            href = links[0].getAttribute("href")
            assert isinstance(href, str)
            mapping[href] = li_node
        return mapping

    monkeypatch.setattr(_tp, "is_live_client", lambda: True)
    history = FakeHistoryPort()
    scope = DIScope()
    router = Router(history=history)
    scope.provide(HISTORY_PORT_KEY, history)
    scope.provide(RouterKey, router)
    scope.provide(_ROUTER_KEY, router)

    with TestRenderer.render(DocsSearch, parent_scope=scope) as res:
        scheduler = res._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
        trigger = res.query_selector("button")
        assert trigger is not None
        trigger.dispatchEvent(VirtualDOMEvent("click"))
        run_sync(scheduler.drain())
        assert res.body_node is not None

        search_input = _find_by_id(res.body_node, "docs-search-input")
        assert search_input is not None

        search_input.value = "router"
        search_input.dispatchEvent(VirtualDOMEvent("input"))
        run_sync(scheduler.drain())

        initial_items = _result_map(res.body_node)
        initial_order = list(initial_items.keys())
        assert len(initial_order) >= 2
        assert "active" in (_find_by_class(res.body_node, "docs-search-result")[0].getAttribute("class") or "").split()
        assert (
            "active" not in (_find_by_class(res.body_node, "docs-search-result")[1].getAttribute("class") or "").split()
        )

        arrow_down = VirtualDOMEvent("keydown")
        cast("Any", arrow_down).key = "ArrowDown"
        search_input.dispatchEvent(arrow_down)
        run_sync(scheduler.drain())

        after_arrow = _result_map(res.body_node)
        assert list(after_arrow.keys()) == initial_order
        for href in initial_order:
            assert after_arrow[href] is initial_items[href]
        assert (
            "active" not in (_find_by_class(res.body_node, "docs-search-result")[0].getAttribute("class") or "").split()
        )
        assert "active" in (_find_by_class(res.body_node, "docs-search-result")[1].getAttribute("class") or "").split()

        search_input.value = "routing"
        search_input.dispatchEvent(VirtualDOMEvent("input"))
        run_sync(scheduler.drain())

        narrowed_items = _result_map(res.body_node)
        overlapping = [href for href in narrowed_items if href in initial_items]
        assert len(overlapping) >= 1
        for href in overlapping:
            assert narrowed_items[href] is initial_items[href]

        search_input.value = "zzzz_nonexistent_query_xyz"
        search_input.dispatchEvent(VirtualDOMEvent("input"))
        run_sync(scheduler.drain())
        empty_html = ServerDOMPort().render_html(res.body_node)
        assert "docs-search-empty" in empty_html
        assert "No matching documentation pages found." in empty_html

        search_input.value = "router"
        search_input.dispatchEvent(VirtualDOMEvent("input"))
        run_sync(scheduler.drain())
        restored_items = _result_map(res.body_node)
        assert list(restored_items.keys()) == initial_order
