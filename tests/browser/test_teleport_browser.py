"""Real-browser Teleport DOM anchoring tests inside the PyScript/Pyodide runtime.

Top-level imports must stay CPython-importable: browser-only modules are
imported inside function bodies (CPython-importability invariant).
"""

from __future__ import annotations


async def test_teleport_shared_target_proxy_identity_and_order(app, dom_root):
    import asyncio

    import js

    from webcompy.di import inject
    from webcompy.di._keys import _TELEPORT_REGISTRY_KEY
    from webcompy.elements import Teleport, Transition, html
    from webcompy.elements.types._element import Element
    from webcompy.elements.types._teleport import block_end_data, block_start_data
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY
    from webcompy.signal import Signal

    body = js.document.body
    created_nodes: list[object] = []
    teleports: list[object] = []
    try:
        loading = js.document.createElement("div")
        loading.setAttribute("id", "wc-test-loading")
        loading.__webcompy_prerendered_node__ = True

        page_host = js.document.createElement("div")
        page_host.setAttribute("id", "wc-test-page-host")
        anchor_0 = js.document.createComment("webcompy-teleport-anchor")
        anchor_1 = js.document.createComment("webcompy-teleport-anchor")
        anchor_0.__webcompy_prerendered_node__ = True
        anchor_1.__webcompy_prerendered_node__ = True
        page_host.__webcompy_prerendered_node__ = True
        page_host.appendChild(anchor_0)
        page_host.appendChild(anchor_1)

        start0 = js.document.createComment(block_start_data(0, "body"))
        dd = js.document.createElement("ul")
        dd.setAttribute("id", "wc-browser-dd")
        end0 = js.document.createComment(block_end_data(0))
        start1 = js.document.createComment(block_start_data(1, "body"))
        end1 = js.document.createComment(block_end_data(1))
        data_el = js.document.createElement("script")
        data_el.setAttribute("id", "__wc_test_data__")
        trailing_text = js.document.createTextNode("\n")
        py_script = js.document.createElement("script")
        py_script.setAttribute("type", "py")
        py_script.setAttribute("data-wc-sentinel", "1")
        py_script.setAttribute("config", "/_webcompy/test-pyscript.json")

        for node in (loading, page_host, start0, dd, end0, start1, end1, data_el, trailing_text, py_script):
            node.__webcompy_prerendered_node__ = True
            body.appendChild(node)
            created_nodes.append(node)

        root = Element("div", {}, {}, None, None)
        root._node_cache = page_host
        root._mounted = True

        modal_open = Signal(False)
        tp_nav = Teleport({"to": "body"}, html.UL({"id": "wc-browser-dd"}, html.LI({}, "Docs")))
        tp_modal = Teleport(
            {"to": "body"},
            Transition(
                {"name": "wc-modal", "duration": 0},
                lambda: html.DIV({"id": "wc-browser-modal"}, "Search") if modal_open.value else None,
            ),
        )
        teleports.extend([tp_nav, tp_modal])
        tp_nav._parent = root
        tp_nav._node_idx = 0
        tp_modal._parent = root
        tp_modal._node_idx = 1

        tp_nav._hydrate_node()
        tp_modal._hydrate_node()
        data_el.remove()
        await tp_nav._render()
        await tp_modal._render()

        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
        await scheduler.await_pending()

        registry = inject(_TELEPORT_REGISTRY_KEY)
        dom_port = inject(DOM_PORT_KEY)
        shared = registry.shared_target_teleports(dom_port.query_selector("body"))
        assert shared == [tp_nav, tp_modal]

        loading.remove()
        modal_open.value = True
        await scheduler.await_pending()

        assert bool(py_script.parentNode)
        assert py_script.parentNode == body
        assert str(py_script.getAttribute("config")) == "/_webcompy/test-pyscript.json"

        live_modal = dom_port.get_element_by_id("wc-browser-modal")
        live_dd = dom_port.get_element_by_id("wc-browser-dd")
        assert live_modal is not None and live_dd is not None
        children = [body.childNodes[i] for i in range(body.childNodes.length)]
        idx_dd = next(i for i, n in enumerate(children) if n == live_dd)
        idx_modal = next(i for i, n in enumerate(children) if n == live_modal)
        idx_text = next(i for i, n in enumerate(children) if n == trailing_text)
        idx_script = next(i for i, n in enumerate(children) if n == py_script)
        assert idx_dd < idx_modal < idx_text < idx_script

        modal_open.value = False
        await scheduler.await_pending()
        for _ in range(100):
            if dom_port.get_element_by_id("wc-browser-modal") is None:
                break
            await asyncio.sleep(0.01)
        assert dom_port.get_element_by_id("wc-browser-modal") is None
        assert py_script.parentNode == body

        modal_open.value = True
        await scheduler.await_pending()
        for _ in range(100):
            if dom_port.get_element_by_id("wc-browser-modal") is not None:
                break
            await asyncio.sleep(0.01)
        assert dom_port.get_element_by_id("wc-browser-modal") is not None
        assert py_script.parentNode == body
    finally:
        for tp in teleports:
            tp._remove_element(True, True)  # type: ignore[attr-defined]
        for node in created_nodes:
            if getattr(node, "parentNode", None):
                node.remove()  # type: ignore[attr-defined]


async def test_teleport_remote_target_preserves_host_nodes_across_elements(app, dom_root):
    import js

    from webcompy.di import inject
    from webcompy.elements import Teleport, html
    from webcompy.elements.types._element import Element
    from webcompy.elements.types._fragment import FragmentElement
    from webcompy.elements.types._text import NewLine, RawHTMLElement, TextElement
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY

    target_el = js.document.createElement("div")
    target_el.setAttribute("id", "wc-browser-foreign-target")
    host_text = js.document.createTextNode("keep-text")
    host_script = js.document.createElement("script")
    host_script.setAttribute("id", "wc-host-script")
    host_span = js.document.createElement("span")
    host_span.setAttribute("id", "wc-host-span")
    target_el.appendChild(host_text)
    target_el.appendChild(host_script)
    target_el.appendChild(host_span)
    js.document.body.appendChild(target_el)

    tp = None
    try:
        root = Element("div", {}, {}, None, None)
        root._node_cache = dom_root
        root._mounted = True

        frag = FragmentElement(
            [
                html.DIV({"id": "wc-tp-div"}, "tp"),
                TextElement("tp-txt"),
                NewLine(),
                RawHTMLElement("<em>tp-raw</em>"),
            ]
        )
        tp = Teleport({"to": "#wc-browser-foreign-target"}, frag)
        tp._parent = root
        tp._node_idx = 0
        await tp._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        assert host_text.parentNode == target_el
        assert host_script.parentNode == target_el
        assert host_span.parentNode == target_el
        assert str(host_text.textContent) == "keep-text"
        assert inject(DOM_PORT_KEY).get_element_by_id("wc-tp-div") is not None
    finally:
        if tp is not None:
            tp._remove_element(True, True)
        if target_el.parentNode:
            target_el.remove()
