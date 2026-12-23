"""Docs search close button rendering.

Relocated from the invariants tier: exercising the standalone DocsSearch
component requires framework-private DI wiring (the internal router key and
the test renderer's private scope) that has no public equivalent.
"""

from __future__ import annotations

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
