from __future__ import annotations

import asyncio
from html.parser import HTMLParser
from typing import Any, cast

import pytest

from tests.unit.conftest import FakeDOMNode
from webcompy.components import define_component
from webcompy.elements import Teleport, repeat, switch
from webcompy.elements import raw as html
from webcompy.elements.types._element import Element
from webcompy.elements.types._teleport import TeleportElement
from webcompy.elements.types._text import TextElement
from webcompy.signal import ReactiveList, Signal
from webcompy_testing import TestRenderer, create_test_app, render_app_html


@pytest.fixture
def teleport_env(monkeypatch):
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)


def _body_children_by_tag(body, tag: str) -> list:
    return [body.childNodes[i] for i in range(body.childNodes.length) if body.childNodes[i].nodeName == tag]


def _find_by_attr(body, tag: str, attr: str, value: str):
    for i in range(body.childNodes.length):
        child = body.childNodes[i]
        if child.nodeName == tag and child.getAttribute(attr) == value:
            return child
    return None


class TestTeleportMount:
    def test_children_mount_under_body_and_anchor_at_logical_position(self, teleport_env):
        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                Teleport({"to": "body"}, html.DIV({"id": "modal"}, "modal-content")),
            )

        with TestRenderer.render(TeleportPage) as result:
            body = result.body_node
            assert body is not None
            modal = _find_by_attr(body, "DIV", "id", "modal")
            assert modal is not None
            assert modal.parentNode is body
            root_children = result._root_node.childNodes[0].childNodes
            assert root_children.length == 1
            assert root_children[0].nodeName == "#comment"
            assert (root_children[0].textContent or "") == "webcompy-teleport-anchor"

    def test_invisible_anchor_not_matched_by_find_by_text(self, teleport_env):
        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.P({}, "before"),
                Teleport({"to": "body"}, html.DIV({"id": "modal"}, "modal-content")),
                html.P({}, "after"),
            )

        with TestRenderer.render(TeleportPage) as result:
            assert result.find_by_text("webcompy-teleport-anchor") is None
            assert result.find_by_text("before") is not None


class TestTeleportSiblingStability:
    def test_sibling_positions_stable_while_teleported_content_changes(self, teleport_env):
        items = ReactiveList(["x", "y"])

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.P({}, "before"),
                Teleport({"to": "body"}, repeat(items, lambda item: html.DIV({"data-t": "teleported"}, item))),
                html.P({}, "after"),
            )

        def _logical_texts(result):
            return [(c.textContent or "") for c in result._root_node.childNodes[0].childNodes]

        def _teleported_texts(body):
            return [
                (body.childNodes[i].textContent or "")
                for i in range(body.childNodes.length)
                if body.childNodes[i].getAttribute("data-t") == "teleported"
            ]

        with TestRenderer.render(TeleportPage) as result:
            body = result.body_node
            assert body is not None
            assert _teleported_texts(body) == ["x", "y"]
            assert _logical_texts(result) == ["before", "webcompy-teleport-anchor", "after"]
            items.pop(0)
            assert _teleported_texts(body) == ["y"]
            assert _logical_texts(result) == ["before", "webcompy-teleport-anchor", "after"]
            items.append("z")
            assert _teleported_texts(body) == ["y", "z"]
            assert _logical_texts(result) == ["before", "webcompy-teleport-anchor", "after"]


class TestTeleportMissingTarget:
    def test_missing_target_falls_back_inline_with_warning(self, teleport_env, monkeypatch):
        warnings: list[tuple] = []
        monkeypatch.setattr("webcompy.logging.warning", lambda *values: warnings.append(values))

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.P({}, "before"),
                Teleport({"to": "#nonexistent-root"}, html.SPAN({}, "inline-content")),
                html.P({}, "after"),
            )

        with TestRenderer.render(TeleportPage) as result:
            names = [(c.nodeName, c.textContent or "") for c in result._root_node.childNodes[0].childNodes]
            assert names == [("P", "before"), ("SPAN", "inline-content"), ("P", "after")]
        assert any("Teleport target" in str(values) for values in warnings)


class TestTeleportInlineFallbackStability:
    def test_inline_repeat_growth_keeps_trailing_siblings_stable(self, teleport_env):
        items = ReactiveList(["x", "y"])
        trailing = ReactiveList(["a"])

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.P({"data-testid": "before"}, "before"),
                Teleport(
                    {"to": "#nonexistent-root"},
                    repeat(items, lambda item: html.SPAN({"data-t": "inline"}, item)),
                ),
                repeat(trailing, lambda item: html.SPAN({"data-t": "trailing"}, item)),
                html.P({"data-testid": "after"}, "after"),
            )

        def _node_names(result):
            return [(c.nodeName, c.textContent or "") for c in result._root_node.childNodes[0].childNodes]

        with TestRenderer.render(TeleportPage) as result:
            assert _node_names(result) == [
                ("P", "before"),
                ("SPAN", "x"),
                ("SPAN", "y"),
                ("SPAN", "a"),
                ("P", "after"),
            ]
            items.pop(0)
            assert _node_names(result) == [("P", "before"), ("SPAN", "y"), ("SPAN", "a"), ("P", "after")]
            trailing.append("b")
            assert _node_names(result) == [
                ("P", "before"),
                ("SPAN", "y"),
                ("SPAN", "a"),
                ("SPAN", "b"),
                ("P", "after"),
            ]

    def test_inline_repeat_uses_updated_index_after_preceding_sibling_grows(self, teleport_env):
        leading = ReactiveList(["a"])
        inner = ReactiveList(["x", "y"])

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                repeat(leading, lambda item: html.SPAN({"data-t": "leading"}, item)),
                Teleport(
                    {"to": "#nonexistent-root"},
                    repeat(inner, lambda item: html.SPAN({"data-t": "inline"}, item)),
                ),
                html.P({"data-testid": "after"}, "after"),
            )

        def _node_names(result):
            return [(c.nodeName, c.textContent or "") for c in result._root_node.childNodes[0].childNodes]

        with TestRenderer.render(TeleportPage) as result:
            assert _node_names(result) == [
                ("SPAN", "a"),
                ("SPAN", "x"),
                ("SPAN", "y"),
                ("P", "after"),
            ]
            leading.append("b")
            assert _node_names(result) == [
                ("SPAN", "a"),
                ("SPAN", "b"),
                ("SPAN", "x"),
                ("SPAN", "y"),
                ("P", "after"),
            ]
            inner.append("z")
            assert _node_names(result) == [
                ("SPAN", "a"),
                ("SPAN", "b"),
                ("SPAN", "x"),
                ("SPAN", "y"),
                ("SPAN", "z"),
                ("P", "after"),
            ]
            inner.pop(0)
            assert _node_names(result) == [
                ("SPAN", "a"),
                ("SPAN", "b"),
                ("SPAN", "y"),
                ("SPAN", "z"),
                ("P", "after"),
            ]


class TestTeleportMultipleTargets:
    def test_multiple_teleports_append_in_mount_order(self, teleport_env):
        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                Teleport({"to": "body"}, html.DIV({"data-t": "teleported"}, "content-A")),
                Teleport({"to": "body"}, html.DIV({"data-t": "teleported"}, "content-B")),
            )

        with TestRenderer.render(TeleportPage) as result:
            body = result.body_node
            assert body is not None
            texts = [
                (body.childNodes[i].textContent or "")
                for i in range(body.childNodes.length)
                if body.childNodes[i].getAttribute("data-t") == "teleported"
            ]
            assert texts == ["content-A", "content-B"]


class TestTeleportSharedTargetReindex:
    def test_sibling_teleports_stay_ordered_when_shared_target_subtrees_change(self, teleport_env):
        a_items = ReactiveList(["a1"])
        b_items = ReactiveList(["b1"])

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                Teleport({"to": "body"}, repeat(a_items, lambda x: html.DIV({"data-t": "a"}, x))),
                Teleport({"to": "body"}, repeat(b_items, lambda x: html.DIV({"data-t": "b"}, x))),
            )

        def _teleported_tags(body):
            return [
                (body.childNodes[i].getAttribute("data-t") or "") + (body.childNodes[i].textContent or "")
                for i in range(body.childNodes.length)
                if body.childNodes[i].getAttribute("data-t") in ("a", "b")
            ]

        with TestRenderer.render(TeleportPage) as result:
            body = result.body_node
            assert body is not None
            assert _teleported_tags(body) == ["aa1", "bb1"]
            a_items.append("a2")
            assert _teleported_tags(body) == ["aa1", "aa2", "bb1"]
            b_items.append("b2")
            assert _teleported_tags(body) == ["aa1", "aa2", "bb1", "bb2"]
            a_items.pop(0)
            assert _teleported_tags(body) == ["aa2", "bb1", "bb2"]
            b_items.pop(0)
            assert _teleported_tags(body) == ["aa2", "bb2"]

    @pytest.mark.asyncio
    async def test_shared_target_stays_ordered_while_sibling_subtree_is_pending(self, teleport_env, fake_browser_full):
        import asyncio

        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di import inject
        from webcompy.di._keys import _COMPONENT_STORE_KEY, _HEAD_PROPS_KEY
        from webcompy.di._scope import _active_di_scope
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, CUSTOM_ELEMENT_PORT_KEY, HOST_PORT_KEY
        from webcompy_testing import FakeBrowserHostPort, FakeCustomElementPort

        dom_port, _, _ = fake_browser_full
        scope = _active_di_scope.get()
        assert scope is not None
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        scope.provide(_HEAD_PROPS_KEY, HeadPropsStore())
        scope.provide(CUSTOM_ELEMENT_PORT_KEY, FakeCustomElementPort())
        scope.provide(HOST_PORT_KEY, FakeBrowserHostPort())
        release = asyncio.Event()

        @define_component()
        async def PendingCmp(context):
            await release.wait()
            return html.DIV({"data-t": "a"}, "resolved")

        b_items = ReactiveList(["b1"])
        teleport_a = Teleport({"to": "body"}, PendingCmp(None))
        teleport_b = Teleport({"to": "body"}, repeat(b_items, lambda item: html.DIV({"data-t": "b"}, item)))
        parent = Element("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True

        class _Root:
            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

        parent._parent = cast("Any", _Root())
        for idx, teleport in enumerate((teleport_a, teleport_b)):
            teleport._parent = parent
            teleport._node_idx = idx

        def _tags(body):
            tags: list[str] = []
            for i in range(body.childNodes.length):
                node = body.childNodes[i]
                if node.getAttribute("data-t") in ("a", "b"):
                    tags.append((node.getAttribute("data-t") or "") + (node.textContent or ""))
                else:
                    for j in range(node.childNodes.length):
                        inner = node.childNodes[j]
                        if inner.getAttribute("data-t") in ("a", "b"):
                            tags.append((inner.getAttribute("data-t") or "") + (inner.textContent or ""))
            return tags

        task_a = asyncio.create_task(teleport_a._render())
        await asyncio.sleep(0)
        await teleport_b._render()
        assert _tags(dom_port.body) == ["bb1"]
        b_items.append("b2")
        assert _tags(dom_port.body) == ["bb1", "bb2"]
        release.set()
        await task_a
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()
        assert _tags(dom_port.body) == ["aresolved", "bb1", "bb2"]
        b_items.pop(0)
        assert _tags(dom_port.body) == ["aresolved", "bb2"]

    @pytest.mark.asyncio
    async def test_shared_target_count_treats_nested_teleport_with_other_target_as_anchor(
        self, teleport_env, fake_browser_full
    ):
        import asyncio

        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY, _HEAD_PROPS_KEY
        from webcompy.di._scope import _active_di_scope

        dom_port, _, _ = fake_browser_full
        scope = _active_di_scope.get()
        assert scope is not None
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        scope.provide(_HEAD_PROPS_KEY, HeadPropsStore())

        target_a = FakeDOMNode("div")
        target_a.setAttribute("id", "a")
        target_b = FakeDOMNode("div")
        target_b.setAttribute("id", "b")
        dom_port.body.appendChild(target_a)
        dom_port.body.appendChild(target_b)

        inner_items = ReactiveList(["i1", "i2"])
        c_items = ReactiveList(["c1"])

        inner = Teleport({"to": "#b"}, repeat(inner_items, lambda item: html.DIV({"data-t": "inner"}, item)))
        teleport_a = Teleport({"to": "#a"}, inner)
        teleport_c = Teleport({"to": "#a"}, repeat(c_items, lambda item: html.DIV({"data-t": "c"}, item)))

        parent = Element("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True

        class _Root:
            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

        parent._parent = cast("Any", _Root())
        for idx, teleport in enumerate((teleport_a, teleport_c)):
            teleport._parent = parent
            teleport._node_idx = idx

        def _a_nodes():
            return [
                (target_a.childNodes[i].nodeName, target_a.childNodes[i].textContent or "")
                for i in range(target_a.childNodes.length)
            ]

        def _b_texts():
            return [target_b.childNodes[i].textContent or "" for i in range(target_b.childNodes.length)]

        await teleport_a._render()
        await teleport_c._render()
        await asyncio.sleep(0)

        assert _a_nodes() == [("#comment", "webcompy-teleport-anchor"), ("DIV", "c1")]
        assert _b_texts() == ["i1", "i2"]

        assert inner._node_idx == 0
        assert teleport_c._children[0]._node_idx == 1

        inner_items.append("i3")
        c_items.append("c2")
        assert _a_nodes() == [("#comment", "webcompy-teleport-anchor"), ("DIV", "c1"), ("DIV", "c2")]
        assert _b_texts() == ["i1", "i2", "i3"]


class TestTeleportRemoval:
    def test_conditional_removal_cleans_target_and_anchor(self, teleport_env):
        open_state = Signal(True)

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.P({}, "before"),
                switch(
                    {
                        "case": open_state,
                        "generator": lambda: Teleport({"to": "body"}, html.DIV({"id": "modal"}, "modal-content")),
                    },
                    default=None,
                ),
                html.P({}, "after"),
            )

        def _has_modal(body):
            return _find_by_attr(body, "DIV", "id", "modal") is not None

        with TestRenderer.render(TeleportPage) as result:
            body = result.body_node
            assert body is not None
            assert _has_modal(body)
            assert result._root_node.childNodes[0].childNodes.length == 3
            open_state.value = False
            assert not _has_modal(body)
            assert result._root_node.childNodes[0].childNodes.length == 2
            open_state.value = True
            assert _has_modal(body)
            assert result._root_node.childNodes[0].childNodes.length == 3


class TestTeleportReactivity:
    def test_reactive_update_applies_at_target(self, teleport_env):
        message = Signal("initial")

        @define_component()
        def TeleportPage(context):
            return html.DIV({}, Teleport({"to": "body"}, html.SPAN({}, message)))

        with TestRenderer.render(TeleportPage) as result:
            body = result.body_node
            assert body is not None
            spans = _body_children_by_tag(body, "SPAN")
            assert len(spans) == 1
            assert spans[0].textContent == "initial"
            message.value = "updated"
            assert spans[0].textContent == "updated"
            assert result._root_node.childNodes[0].childNodes.length == 1

    def test_scoped_attrs_and_event_handlers_survive_relocation(self, teleport_env):
        from webcompy.css import css

        clicked: list[int] = []
        rule = css(color="red")

        @define_component()
        def TeleportModal(context):
            return html.BUTTON({"class": f"modal-btn {rule}", "@click": lambda ev: clicked.append(1)}, "click me")

        @define_component()
        def TeleportPage(context):
            return html.DIV({}, Teleport({"to": "body"}, TeleportModal(None)))

        with TestRenderer.render(TeleportPage) as result:
            body = result.body_node
            assert body is not None
            wrappers = _body_children_by_tag(body, "TELEPORT-MODAL")
            assert len(wrappers) == 1
            buttons = [
                wrappers[0].childNodes[i]
                for i in range(wrappers[0].childNodes.length)
                if wrappers[0].childNodes[i].nodeName == "BUTTON"
            ]
            assert len(buttons) == 1
            btn = buttons[0]
            assert (btn.getAttribute("class") or "").split() == ["modal-btn", str(rule)]
            assert all(not name.startswith("webcompy-cid-") for name in btn.getAttributeNames())
            assert any(et == "click" for et, _ in btn._event_listeners)
            from webcompy_server.ports import VirtualDOMEvent

            btn.dispatchEvent(VirtualDOMEvent("click"))
            assert clicked == [1]


class TestTeleportHydration:
    @pytest.mark.asyncio
    async def test_hydration_adopts_anchor_and_mounts_children_client_side(self, teleport_env, fake_browser_full):
        from tests.unit.conftest import FakeDOMNode
        from tests.unit.test_dynamic_child_node_index import _FakeRootElement
        from webcompy.di import inject
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full
        parent = _FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        prerendered_anchor = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        prerendered_anchor.__webcompy_prerendered_node__ = True
        parent._node_cache.appendChild(prerendered_anchor)

        teleport = Teleport({"to": "body"}, Element("span", {}, {}, None, [TextElement("teleported")]))
        teleport._parent = parent
        teleport._node_idx = 0
        teleport._hydrate_node()
        assert teleport._node_cache is prerendered_anchor
        assert teleport._mounted is True
        assert (prerendered_anchor.textContent or "") == "webcompy-teleport-anchor"

        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()
        body = dom_port.body
        spans = [body.childNodes[i] for i in range(body.childNodes.length) if body.childNodes[i].nodeName == "SPAN"]
        assert len(spans) == 1
        assert spans[0].textContent == "teleported"


class TestTeleportMarkerEncoding:
    def test_encode_selector_escapes_dashes(self):
        from webcompy.elements.types._teleport import _encode_selector

        assert _encode_selector("#a--b") == "%23a%2D%2Db"
        assert _encode_selector("#x-") == "%23x%2D"
        assert _encode_selector("body") == "body"

    def test_marker_start_data_uses_safe_encoding(self):
        from webcompy.elements.types._teleport import block_start_data

        assert block_start_data(3, "#a--b") == "wc-teleport-block:3:%23a%2D%2Db"

    def test_emission_serializes_dash_selector_without_valueerror(self, server_di_scope):
        from webcompy.di import inject
        from webcompy.di._keys import _TELEPORT_REGISTRY_KEY
        from webcompy.elements.types._teleport import _TeleportTargetRegistry
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server._teleport_emission import emit_teleport_blocks

        server_di_scope.provide(_TELEPORT_REGISTRY_KEY, _TeleportTargetRegistry())
        dom_port = inject(DOM_PORT_KEY)
        doc = dom_port.create_element("html")
        body = dom_port.create_element("body")
        target = dom_port.create_element("div")
        target.setAttribute("id", "dialog--root")
        body.appendChild(target)
        doc.appendChild(body)
        dom_port._attach_document_root(doc)

        teleport = Teleport(
            {"to": "#dialog--root"},
            Element("div", {"id": "modal"}, {}, None, [TextElement("modal")]),
        )
        parent = Element("div")
        parent._node_cache = body
        parent._mounted = True
        teleport._parent = parent
        teleport._node_idx = 0
        asyncio.run(teleport._render())

        asyncio.run(emit_teleport_blocks(None))
        html_out = dom_port.render_html(doc)
        assert "<!--wc-teleport-block:0:%23dialog%2D%2Droot-->" in html_out
        assert "wc-teleport-block:0:#dialog--root" not in html_out
        assert "<!--wc-teleport-block-end:0-->" in html_out
        assert 'id="modal"' in html_out

    def test_double_render_enqueues_single_emission_entry(self, server_di_scope):
        from webcompy.di import inject
        from webcompy.di._keys import _TELEPORT_REGISTRY_KEY
        from webcompy.elements.types._teleport import _TeleportTargetRegistry
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server._teleport_emission import emit_teleport_blocks

        registry = _TeleportTargetRegistry()
        server_di_scope.provide(_TELEPORT_REGISTRY_KEY, registry)
        dom_port = inject(DOM_PORT_KEY)
        doc = dom_port.create_element("html")
        body = dom_port.create_element("body")
        doc.appendChild(body)
        dom_port._attach_document_root(doc)

        teleport = Teleport(
            {"to": "body"},
            Element("div", {"id": "modal"}, {}, None, [TextElement("modal")]),
        )
        parent = Element("div")
        parent._node_cache = body
        parent._mounted = True
        teleport._parent = parent
        teleport._node_idx = 0
        asyncio.run(teleport._render())
        asyncio.run(teleport._render())

        asyncio.run(emit_teleport_blocks(None))
        html_out = dom_port.render_html(doc)
        assert html_out.count("wc-teleport-block:0:") == 1
        assert "wc-teleport-block:1:" not in html_out
        assert html_out.count("wc-teleport-block-end:") == 1
        assert html_out.count('id="modal"') == 1


class TestTeleportSSR:
    def test_ssr_emits_content_under_body_by_default(self):
        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.P({}, "before-marker"),
                Teleport({"to": "body"}, html.DIV({"id": "ssr-modal"}, "MODAL-SECRET")),
                html.P({}, "after-marker"),
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "<!--wc-teleport-block:0:body-->" in html_str
        assert '<div id="ssr-modal"' in html_str
        assert "MODAL-SECRET" in html_str
        assert html_str.index("<!--wc-teleport-block:0:body-->") > html_str.index('id="webcompy-app"')
        block_end_index = html_str.index("<!--wc-teleport-block-end:0-->")
        assert block_end_index < html_str.index("</body>")
        assert "<!--webcompy-teleport-anchor-->" in html_str
        assert "\u200b" not in html_str

    def test_non_prerender_emits_no_markers(self):
        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                Teleport({"to": "body"}, html.DIV({"id": "ssr-modal"}, "MODAL-SECRET")),
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "wc-teleport-block:" not in html_str
        assert "MODAL-SECRET" not in html_str
        assert 'id="webcompy-app"' in html_str
        assert 'hidden=""' in html_str

    def test_ssr_opt_out_emits_anchor_only(self):
        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.P({}, "before-marker"),
                Teleport({"to": "body", "ssr": False}, html.DIV({"id": "ssr-modal"}, "MODAL-SECRET")),
                html.P({}, "after-marker"),
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "MODAL-SECRET" not in html_str
        assert 'id="ssr-modal"' not in html_str
        assert "<!--wc-teleport-block:" not in html_str
        assert "<!--webcompy-teleport-anchor-->" in html_str
        assert "before-marker" in html_str
        assert "after-marker" in html_str

    def test_ssr_unresolvable_target_falls_back_to_anchor_only(self, caplog):
        import logging as _logging

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                Teleport({"to": "#nowhere-container"}, html.DIV({}, "orphan-content")),
            )

        app = create_test_app(root_component=TeleportPage)
        with caplog.at_level(_logging.WARNING, logger="webcompy_server._teleport_emission"):
            html_str = render_app_html(
                app,
                app_package_name="test_pkg",
                dev_mode=False,
                prerender=True,
                wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            )
        assert any("nowhere-container" in record.getMessage() for record in caplog.records)
        assert "orphan-content" not in html_str
        assert "<!--wc-teleport-block:" not in html_str
        assert "<!--webcompy-teleport-anchor-->" in html_str

    def test_ssr_app_subtree_target_is_rejected(self, caplog):
        import logging as _logging

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.DIV({"id": "inner-root"}),
                Teleport({"to": "#inner-root"}, html.DIV({}, "inner-content")),
            )

        app = create_test_app(root_component=TeleportPage)
        with caplog.at_level(_logging.WARNING, logger="webcompy_server._teleport_emission"):
            html_str = render_app_html(
                app,
                app_package_name="test_pkg",
                dev_mode=False,
                prerender=True,
                wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            )
        assert any("inner-root" in record.getMessage() for record in caplog.records)
        assert "inner-content" not in html_str
        assert "<!--wc-teleport-block:" not in html_str
        assert "<!--webcompy-teleport-anchor-->" in html_str

    def test_ssr_rejects_selector_with_unsupported_syntax(self, caplog):
        import logging as _logging

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                Teleport({"to": "div[attr=x]"}, html.DIV({}, "attr-content")),
            )

        app = create_test_app(root_component=TeleportPage)
        with caplog.at_level(_logging.WARNING, logger="webcompy_server._teleport_emission"):
            html_str = render_app_html(
                app,
                app_package_name="test_pkg",
                dev_mode=False,
                prerender=True,
                wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            )
        assert any("unsupported selector syntax" in record.getMessage() for record in caplog.records)
        assert "attr-content" not in html_str

    def test_ssr_repeated_children_emit_n_items(self):
        from webcompy.signal import ReactiveList

        items = ReactiveList(["a", "b", "c"])

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                Teleport({"to": "body"}, repeat(items, lambda item: html.LI({}, item))),
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        block_start = html_str.index("<!--wc-teleport-block:0:")
        block_end = html_str.index("<!--wc-teleport-block-end:0-->")
        block = html_str[block_start:block_end]
        assert block.count("<li") == 3

    def test_ssr_async_child_settles_before_serialization(self):
        @define_component()
        async def AsyncInner(context):
            await asyncio.sleep(0)
            return html.DIV({"id": "async-child"}, "async-resolved")

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                Teleport({"to": "body"}, AsyncInner(None)),
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "<!--wc-teleport-block:0:body-->" in html_str
        assert "async-resolved" in html_str

    def test_ssr_empty_teleport_still_emits_marker_pair(self):
        from webcompy.elements.types._fragment import FragmentElement

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.P({}, "before-marker"),
                Teleport({"to": "body"}, FragmentElement()),
                html.P({}, "after-marker"),
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "<!--wc-teleport-block:0:body--><!--wc-teleport-block-end:0-->" in html_str
        assert "before-marker" in html_str
        assert "after-marker" in html_str

    def test_ssr_deferred_content_lands_inside_emitted_block(self):
        from webcompy.di import inject
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        items = ReactiveList([])

        @define_component()
        def LateItems(context):
            async def seed_items():
                await asyncio.sleep(0)
                items.append("deferred-item")

            inject(ASYNC_SCHEDULER_PORT_KEY).schedule(seed_items())
            return repeat(items, lambda item: html.LI({}, item))

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                Teleport({"to": "body"}, LateItems(None)),
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        block_start = html_str.index("<!--wc-teleport-block:0:")
        block_end = html_str.index("<!--wc-teleport-block-end:0-->")
        block = html_str[block_start:block_end]
        assert "<li" in block
        assert "deferred-item" in block

    def test_ssr_teleported_component_signal_is_transferred(self):
        from webcompy.signal import use_state

        @define_component()
        def InnerComponent(context):
            label = use_state(lambda: "transfer-secret")
            return html.SPAN({}, label)

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                Teleport({"to": "body"}, InnerComponent(None)),
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        data_start = html_str.index("__webcompy_data__")
        data_section = html_str[data_start : html_str.index("</script>", data_start)]
        assert "transfer-secret" in data_section

    def test_ssr_nested_teleport_gets_next_ordinal_and_anchor(self):
        @define_component()
        def InnerComp(context):
            return html.DIV({}, Teleport({"to": "body"}, html.SPAN({}, "nested")))

        @define_component()
        def TeleportPage(context):
            return html.DIV({}, Teleport({"to": "body"}, InnerComp(None)))

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "<!--wc-teleport-block:0:body-->" in html_str
        assert "<!--wc-teleport-block:1:body-->" in html_str
        outer_anchor_in_subtree = html_str.index("<!--webcompy-teleport-anchor-->") < html_str.index(
            "<!--wc-teleport-block:0:"
        )
        del outer_anchor_in_subtree
        nested_start = html_str.index("<!--wc-teleport-block:1:body-->")
        outer_end = html_str.index("<!--wc-teleport-block-end:0-->")
        assert nested_start > outer_end
        assert "nested" in html_str

    @pytest.mark.asyncio
    async def test_ssr_render_mounts_anchor_only(self, server_di_scope):
        from tests.unit.conftest import FakeDOMNode

        el = TeleportElement({"to": "body"}, Element("span", {}, {}, None, [TextElement("secret")]))
        parent = Element("div")
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        el._parent = parent
        el._node_idx = 0
        await el._render()
        parent_node = parent._get_node()
        assert parent_node.childNodes.length == 1
        assert parent_node.childNodes[0].nodeName == "#comment"
        assert (parent_node.childNodes[0].textContent or "") == "webcompy-teleport-anchor"
        assert el._children[0]._node_cache is None

    def test_ssr_anchor_emits_comment_without_zero_width_space(self):
        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.LI(
                    {"class": "navbar-item-dropdown"},
                    html.A({}, "Documents"),
                    Teleport({"to": "body"}, html.UL({}, html.LI({}, "item"))),
                ),
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "<!--webcompy-teleport-anchor-->" in html_str
        assert "\u200b" not in html_str


class _FakeDOMParser(HTMLParser):
    _VOID_TAGS = frozenset(
        {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.root: FakeDOMNode | None = None
        self._stack: list[FakeDOMNode] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = FakeDOMNode(tag)
        for name, value in attrs:
            node.setAttribute(name, value if value is not None else "")
        if self._stack:
            self._stack[-1].appendChild(node)
        else:
            self.root = node
        if tag not in self._VOID_TAGS:
            self._stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if self._stack:
            self._stack.pop()

    def handle_comment(self, data: str) -> None:
        if self._stack:
            self._stack[-1].appendChild(FakeDOMNode("#comment", text_content=data))

    def handle_data(self, data: str) -> None:
        if self._stack:
            self._stack[-1].appendChild(FakeDOMNode("#text", text_content=data))


def _find_by_id(node: Any, element_id: str) -> FakeDOMNode | None:
    if node.getAttribute("id") == element_id:
        return node
    for i in range(node.childNodes.length):
        result = _find_by_id(node.childNodes[i], element_id)
        if result is not None:
            return result
    return None


def _mark_prerendered(node: Any) -> None:
    node.__webcompy_prerendered_node__ = True
    for i in range(node.childNodes.length):
        _mark_prerendered(node.childNodes[i])


class TestTeleportSSRHydrationRoundTrip:
    @pytest.mark.asyncio
    async def test_hydration_after_ssr_keeps_siblings_single_and_adopts_anchor(self, monkeypatch, fake_browser_full):
        from webcompy.di import inject
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                html.P({"data-testid": "before"}, "before-marker"),
                Teleport({"to": "body"}, html.DIV({"id": "modal"}, "MODAL-SECRET")),
                html.P({"data-testid": "after"}, "after-marker"),
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "<!--webcompy-teleport-anchor-->" in html_str
        parser = _FakeDOMParser()
        parser.feed(html_str)
        parser.close()
        assert parser.root is not None
        app_div = _find_by_id(parser.root, "webcompy-app")
        assert app_div is not None
        page_div = app_div.childNodes[0].childNodes[0]
        assert page_div.childNodes.length == 3
        _mark_prerendered(page_div)
        dom_port._body.appendChild(page_div)

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        p_before = Element("p", {"data-testid": "before"}, {}, None, [TextElement("before-marker")])
        teleport = Teleport({"to": "body"}, Element("div", {"id": "modal"}, {}, None, [TextElement("MODAL-SECRET")]))
        p_after = Element("p", {"data-testid": "after"}, {}, None, [TextElement("after-marker")])
        div = Element("div", {}, {}, None, None)
        div._children = [p_before, teleport, p_after]
        div._node_cache = page_div
        div._mounted = True
        for idx, child in enumerate(div._children):
            child._parent = div
            child._node_idx = idx

        class _PageRoot:
            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

        div._parent = cast("Any", _PageRoot())

        for child in div._children:
            child._hydrate_node()
        for child in div._children:
            await child._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        children = [page_div.childNodes[i] for i in range(page_div.childNodes.length)]
        assert [child.nodeName for child in children] == ["P", "#comment", "P"]
        assert children[1] is teleport._node_cache
        assert getattr(children[1], "__webcompy_prerendered_node__", False) is True
        after_markers = [child for child in children if child.getAttribute("data-testid") == "after"]
        assert len(after_markers) == 1
        assert children[2] is after_markers[0]
        assert getattr(children[2], "__webcompy_prerendered_node__", False) is True
        body_children = [dom_port._body.childNodes[i] for i in range(dom_port._body.childNodes.length)]
        modals = [child for child in body_children if child.getAttribute("id") == "modal"]
        assert len(modals) == 1
        assert modals[0].textContent == "MODAL-SECRET"

    @pytest.mark.asyncio
    async def test_hydration_with_bare_text_siblings_adopts_comment_anchor_in_order(
        self, monkeypatch, fake_browser_full
    ):
        from webcompy.di import inject
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                "before-marker",
                Teleport({"to": "body"}, html.DIV({"id": "modal"}, "MODAL-SECRET")),
                "after-marker",
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "<!--webcompy-teleport-anchor-->" in html_str
        parser = _FakeDOMParser()
        parser.feed(html_str)
        parser.close()
        assert parser.root is not None
        app_div = _find_by_id(parser.root, "webcompy-app")
        assert app_div is not None
        page_div = app_div.childNodes[0].childNodes[0]
        assert page_div.childNodes.length == 3
        parsed = [page_div.childNodes[i] for i in range(page_div.childNodes.length)]
        assert [child.nodeName for child in parsed] == ["#text", "#comment", "#text"]
        assert parsed[0].textContent == "before-marker"
        assert parsed[1].textContent == "webcompy-teleport-anchor"
        assert parsed[2].textContent == "after-marker"
        _mark_prerendered(page_div)
        dom_port._body.appendChild(page_div)

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        text_before = TextElement("before-marker")
        teleport = Teleport({"to": "body"}, Element("div", {"id": "modal"}, {}, None, [TextElement("MODAL-SECRET")]))
        text_after = TextElement("after-marker")
        div = Element("div", {}, {}, None, None)
        div._children = [text_before, teleport, text_after]
        div._node_cache = page_div
        div._mounted = True
        for idx, child in enumerate(div._children):
            child._parent = div
            child._node_idx = idx

        class _PageRoot:
            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

        div._parent = cast("Any", _PageRoot())

        for child in div._children:
            child._hydrate_node()
        for child in div._children:
            await child._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        children = [page_div.childNodes[i] for i in range(page_div.childNodes.length)]
        assert [child.nodeName for child in children] == ["#text", "#comment", "#text"]
        assert children[0].textContent == "before-marker"
        assert children[1] is teleport._node_cache
        assert getattr(children[1], "__webcompy_prerendered_node__", False) is True
        assert (children[1].textContent or "") == "webcompy-teleport-anchor"
        assert children[2].textContent == "after-marker"
        before_markers = [child for child in children if (child.textContent or "") == "before-marker"]
        after_markers = [child for child in children if (child.textContent or "") == "after-marker"]
        assert len(before_markers) == 1
        assert len(after_markers) == 1
        body_children = [dom_port._body.childNodes[i] for i in range(dom_port._body.childNodes.length)]
        modals = [child for child in body_children if child.getAttribute("id") == "modal"]
        assert len(modals) == 1
        assert modals[0].textContent == "MODAL-SECRET"

    @pytest.mark.asyncio
    async def test_fresh_anchor_teleport_schedules_own_render_during_hydration(self, monkeypatch, fake_browser_full):
        from webcompy.di import inject
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                "before-marker",
                Teleport({"to": "body"}, html.DIV({"id": "modal"}, "MODAL-SECRET")),
                "after-marker",
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        parser = _FakeDOMParser()
        parser.feed(html_str)
        parser.close()
        assert parser.root is not None
        app_div = _find_by_id(parser.root, "webcompy-app")
        assert app_div is not None
        page_div = app_div.childNodes[0].childNodes[0]
        assert page_div.childNodes.length == 3
        parsed = [page_div.childNodes[i] for i in range(page_div.childNodes.length)]
        assert [child.nodeName for child in parsed] == ["#text", "#comment", "#text"]
        comment_anchor = parsed[1]
        comment_anchor.remove()
        assert page_div.childNodes.length == 2
        _mark_prerendered(page_div)
        dom_port._body.appendChild(page_div)

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        text_before = TextElement("before-marker")
        teleport = Teleport({"to": "body"}, Element("div", {"id": "modal"}, {}, None, [TextElement("MODAL-SECRET")]))
        text_after = TextElement("after-marker")
        div = Element("div", {}, {}, None, None)
        div._children = [text_before, teleport, text_after]
        div._node_cache = page_div
        div._mounted = True
        for idx, child in enumerate(div._children):
            child._parent = div
            child._node_idx = idx

        class _PageRoot:
            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

        div._parent = cast("Any", _PageRoot())

        for child in div._children:
            child._hydrate_node()
        for child in div._children:
            await child._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        assert teleport._mounted is True
        assert teleport._children_rendered is True
        children = [page_div.childNodes[i] for i in range(page_div.childNodes.length)]
        assert [child.nodeName for child in children] == ["#text", "#comment", "#text"]
        assert children[0].textContent == "before-marker"
        assert children[1] is teleport._node_cache
        assert (children[1].textContent or "") == "webcompy-teleport-anchor"
        assert children[2].textContent == "after-marker"
        before_markers = [child for child in children if (child.textContent or "") == "before-marker"]
        after_markers = [child for child in children if (child.textContent or "") == "after-marker"]
        assert len(before_markers) == 1
        assert len(after_markers) == 1
        body_children = [dom_port._body.childNodes[i] for i in range(dom_port._body.childNodes.length)]
        modals = [child for child in body_children if child.getAttribute("id") == "modal"]
        assert len(modals) == 1
        assert modals[0].textContent == "MODAL-SECRET"

    @pytest.mark.asyncio
    async def test_hydration_with_stripped_comment_merges_text_and_recovers(self, monkeypatch, fake_browser_full):
        from webcompy.di import inject
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full

        @define_component()
        def TeleportPage(context):
            return html.DIV(
                {},
                "before-marker",
                Teleport({"to": "body"}, html.DIV({"id": "modal"}, "MODAL-SECRET")),
                "after-marker",
            )

        app = create_test_app(root_component=TeleportPage)
        html_str = render_app_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "<!--webcompy-teleport-anchor-->" in html_str
        html_str = html_str.replace("<!--webcompy-teleport-anchor-->", "")
        parser = _FakeDOMParser()
        parser.feed(html_str)
        parser.close()
        assert parser.root is not None
        app_div = _find_by_id(parser.root, "webcompy-app")
        assert app_div is not None
        page_div = app_div.childNodes[0].childNodes[0]
        assert page_div.childNodes.length == 1
        assert page_div.childNodes[0].nodeName == "#text"
        assert page_div.childNodes[0].textContent == "before-markerafter-marker"
        _mark_prerendered(page_div)
        dom_port._body.appendChild(page_div)

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        text_before = TextElement("before-marker")
        teleport = Teleport({"to": "body"}, Element("div", {"id": "modal"}, {}, None, [TextElement("MODAL-SECRET")]))
        text_after = TextElement("after-marker")
        div = Element("div", {}, {}, None, None)
        div._children = [text_before, teleport, text_after]
        div._node_cache = page_div
        div._mounted = True
        for idx, child in enumerate(div._children):
            child._parent = div
            child._node_idx = idx

        class _PageRoot:
            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

        div._parent = cast("Any", _PageRoot())

        for child in div._children:
            child._hydrate_node()
        for child in div._children:
            await child._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        children = [page_div.childNodes[i] for i in range(page_div.childNodes.length)]
        assert [child.nodeName for child in children] == ["#text", "#comment", "#text"]
        assert children[0].textContent == "before-marker"
        assert children[1] is teleport._node_cache
        assert (children[1].textContent or "") == "webcompy-teleport-anchor"
        assert children[2].textContent == "after-marker"
        before_markers = [child for child in children if (child.textContent or "") == "before-marker"]
        after_markers = [child for child in children if (child.textContent or "") == "after-marker"]
        assert len(before_markers) == 1
        assert len(after_markers) == 1
        body_children = [dom_port._body.childNodes[i] for i in range(dom_port._body.childNodes.length)]
        modals = [child for child in body_children if child.getAttribute("id") == "modal"]
        assert len(modals) == 1
        assert modals[0].textContent == "MODAL-SECRET"

    def _install_manual_block(self, dom_port, ordinal: int, selector: str, child_id: str, text: str):
        from webcompy.elements.types._teleport import block_end_data, block_start_data

        start = dom_port.create_comment(block_start_data(ordinal, selector))
        content = dom_port.create_element("div")
        content.setAttribute("id", child_id)
        content.appendChild(dom_port.create_text_node(text))
        end = dom_port.create_comment(block_end_data(ordinal))
        for node in (start, content, end):
            node.__webcompy_prerendered_node__ = True
            dom_port._body.appendChild(node)
        return content

    def _body_marker_datas(self, dom_port) -> list[str]:
        return [
            (dom_port._body.childNodes[i].textContent or "")
            for i in range(dom_port._body.childNodes.length)
            if dom_port._body.childNodes[i].nodeName == "#comment"
            and str(dom_port._body.childNodes[i].textContent or "").startswith("wc-teleport-block")
        ]

    def _make_prerendered_page(self, dom_port):
        page_div = FakeDOMNode("div")
        page_div.setAttribute("id", "webcompy-page-root")
        anchor_comment = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        page_div.appendChild(anchor_comment)
        _mark_prerendered(page_div)
        dom_port._body.appendChild(page_div)
        return page_div

    def _build_hydration_pair(self, monkeypatch, dom_port, page_div, props: dict, child_id: str, text: str):
        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
        teleport = Teleport(cast("Any", props), Element("div", {"id": child_id}, {}, None, [TextElement(text)]))
        wrapper = Element("div", {}, {}, None, None)
        wrapper._node_cache = page_div
        wrapper._mounted = True
        teleport._parent = wrapper
        teleport._node_idx = 0
        return teleport

    @pytest.mark.asyncio
    async def test_hydration_claims_emitted_block_exactly_once(self, monkeypatch, fake_browser_full):
        from webcompy.di import inject
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full
        self._install_manual_block(dom_port, 0, "body", "modal", "MODAL-SECRET")
        page_div = self._make_prerendered_page(dom_port)

        teleport = self._build_hydration_pair(monkeypatch, dom_port, page_div, {"to": "body"}, "modal", "MODAL-SECRET")
        teleport._hydrate_node()
        await teleport._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        assert self._body_marker_datas(dom_port) == []
        modals = [
            dom_port._body.childNodes[i]
            for i in range(dom_port._body.childNodes.length)
            if dom_port._body.childNodes[i].getAttribute("id") == "modal"
        ]
        assert len(modals) == 1
        assert modals[0].textContent == "MODAL-SECRET"
        assert getattr(teleport._node_cache, "__webcompy_prerendered_node__", False) is True

    @pytest.mark.asyncio
    async def test_shared_target_blocks_claimed_by_matching_ordinals(self, monkeypatch, fake_browser_full):
        from webcompy.di import inject
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full
        self._install_manual_block(dom_port, 0, "body", "modal-a", "CONTENT-A")
        self._install_manual_block(dom_port, 1, "body", "modal-b", "CONTENT-B")
        page_div = self._make_prerendered_page(dom_port)

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        page_root = Element("div", {}, {}, None, None)
        page_root._node_cache = page_div
        page_root._mounted = True

        class _PageRoot:
            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

        page_root._parent = cast("Any", _PageRoot())

        teleport_a = Teleport({"to": "body"}, Element("div", {"id": "modal-a"}, {}, None, [TextElement("CONTENT-A")]))
        teleport_a._parent = page_root
        teleport_a._node_idx = 0
        teleport_b = Teleport({"to": "body"}, Element("div", {"id": "modal-b"}, {}, None, [TextElement("CONTENT-B")]))
        teleport_b._parent = page_root
        teleport_b._node_idx = 1

        teleport_a._hydrate_node()
        teleport_b._hydrate_node()
        await teleport_a._render()
        await teleport_b._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        assert self._body_marker_datas(dom_port) == []
        modal_ids = [dom_port._body.childNodes[i].getAttribute("id") for i in range(dom_port._body.childNodes.length)]
        modal_ids = [k for k in modal_ids if k in ("modal-a", "modal-b")]
        assert sorted(modal_ids) == ["modal-a", "modal-b"]
        from webcompy.di._keys import _TELEPORT_REGISTRY_KEY

        registry = inject(_TELEPORT_REGISTRY_KEY)
        assert registry._next_ordinal == 2

    @pytest.mark.asyncio
    async def test_shared_target_hydration_preserves_mount_order_before_payload(self, monkeypatch, fake_browser_full):
        from webcompy.di import inject
        from webcompy.di._keys import _TELEPORT_REGISTRY_KEY
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full
        self._install_manual_block(dom_port, 0, "body", "modal-a", "CONTENT-A")
        self._install_manual_block(dom_port, 1, "body", "modal-b", "CONTENT-B")
        payload = dom_port.create_element("script")
        payload.setAttribute("id", "__webcompy_data__")
        dom_port._body.appendChild(payload)
        page_div = self._make_prerendered_page(dom_port)

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        page_root = Element("div", {}, {}, None, None)
        page_root._node_cache = page_div
        page_root._mounted = True

        class _PageRoot:
            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

        page_root._parent = cast("Any", _PageRoot())

        teleport_a = Teleport({"to": "body"}, Element("div", {"id": "modal-a"}, {}, None, [TextElement("CONTENT-A")]))
        teleport_a._parent = page_root
        teleport_a._node_idx = 0
        teleport_b = Teleport({"to": "body"}, Element("div", {"id": "modal-b"}, {}, None, [TextElement("CONTENT-B")]))
        teleport_b._parent = page_root
        teleport_b._node_idx = 1

        teleport_a._hydrate_node()
        teleport_b._hydrate_node()
        await teleport_a._render()
        await teleport_b._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        assert self._body_marker_datas(dom_port) == []
        body = dom_port._body
        ids = [body.childNodes[i].getAttribute("id") for i in range(body.childNodes.length)]
        content_ids = [k for k in ids if k in ("modal-a", "modal-b", "__webcompy_data__")]
        assert content_ids == ["modal-a", "modal-b", "__webcompy_data__"]
        registry = inject(_TELEPORT_REGISTRY_KEY)
        assert registry._next_ordinal == 2

    @pytest.mark.asyncio
    async def test_stale_html_falls_back_with_warning_and_single_copy(self, monkeypatch, fake_browser_full, caplog):
        import logging as _logging

        from webcompy.di import inject
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full
        page_div = self._make_prerendered_page(dom_port)

        teleport = self._build_hydration_pair(monkeypatch, dom_port, page_div, {"to": "body"}, "modal", "MODAL-SECRET")
        with caplog.at_level(_logging.WARNING, logger="webcompy"):
            teleport._hydrate_node()
            await teleport._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        assert any(
            "not found" in record.getMessage() and "mounting via client render" in record.getMessage()
            for record in caplog.records
        )
        assert self._body_marker_datas(dom_port) == []
        modals = [
            dom_port._body.childNodes[i]
            for i in range(dom_port._body.childNodes.length)
            if dom_port._body.childNodes[i].getAttribute("id") == "modal"
        ]
        assert len(modals) == 1

    @pytest.mark.asyncio
    async def test_destroyed_before_claim_sweeps_unconsumed_block(self, monkeypatch, fake_browser_full):
        dom_port, _, _ = fake_browser_full
        self._install_manual_block(dom_port, 0, "body", "modal", "MODAL-SECRET")
        page_div = self._make_prerendered_page(dom_port)

        teleport = self._build_hydration_pair(monkeypatch, dom_port, page_div, {"to": "body"}, "modal", "MODAL-SECRET")
        teleport._hydrate_node()
        teleport._remove_element(True, True)

        assert self._body_marker_datas(dom_port) == []
        modals = [
            dom_port._body.childNodes[i]
            for i in range(dom_port._body.childNodes.length)
            if dom_port._body.childNodes[i].getAttribute("id") == "modal"
        ]
        assert modals == []

    @pytest.mark.asyncio
    async def test_sweep_ambiguous_same_selector_blocks_left_inert(self, monkeypatch, fake_browser_full):
        dom_port, _, _ = fake_browser_full
        self._install_manual_block(dom_port, 0, "body", "modal-a", "CONTENT-A")
        self._install_manual_block(dom_port, 1, "body", "modal-b", "CONTENT-B")
        page_div = self._make_prerendered_page(dom_port)
        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        teleport_a = self._build_hydration_pair(monkeypatch, dom_port, page_div, {"to": "body"}, "x", "x")
        teleport_b = self._build_hydration_pair(monkeypatch, dom_port, page_div, {"to": "body"}, "y", "y")
        # No _hydrate_node: teleports stay unreserved, exercising the suffix sweep path.
        teleport_a._remove_element(True, True)
        assert len(self._body_marker_datas(dom_port)) == 4
        teleport_b._remove_element(True, True)
        assert len(self._body_marker_datas(dom_port)) == 4
        modals = [dom_port._body.childNodes[i].getAttribute("id") for i in range(dom_port._body.childNodes.length)]
        assert sorted(k for k in modals if k in ("modal-a", "modal-b")) == ["modal-a", "modal-b"]

    @pytest.mark.asyncio
    async def test_sweep_unreserved_removes_unique_matching_block(self, monkeypatch, fake_browser_full):
        dom_port, _, _ = fake_browser_full
        self._install_manual_block(dom_port, 0, "body", "modal", "MODAL-SECRET")
        page_div = self._make_prerendered_page(dom_port)
        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        teleport = self._build_hydration_pair(monkeypatch, dom_port, page_div, {"to": "body"}, "x", "x")
        teleport._remove_element(True, True)
        assert self._body_marker_datas(dom_port) == []
        modals = [
            dom_port._body.childNodes[i]
            for i in range(dom_port._body.childNodes.length)
            if dom_port._body.childNodes[i].getAttribute("id") == "modal"
        ]
        assert modals == []

    @pytest.mark.asyncio
    async def test_sweep_suffix_does_not_touch_other_selectors(self, monkeypatch, fake_browser_full):
        dom_port, _, _ = fake_browser_full
        self._install_manual_block(dom_port, 0, "body", "modal-body", "CONTENT-BODY")
        self._install_manual_block(dom_port, 1, "#footer-root", "modal-footer", "CONTENT-FOOTER")
        page_div = self._make_prerendered_page(dom_port)
        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        teleport = self._build_hydration_pair(monkeypatch, dom_port, page_div, {"to": "body"}, "x", "x")
        teleport._remove_element(True, True)
        remaining = [
            (dom_port._body.childNodes[i].textContent or "")
            for i in range(dom_port._body.childNodes.length)
            if dom_port._body.childNodes[i].nodeName == "#comment"
            and str(dom_port._body.childNodes[i].textContent or "").startswith("wc-teleport-block")
        ]
        assert remaining == ["wc-teleport-block:1:%23footer%2Droot", "wc-teleport-block-end:1"]


class _ProxyChildNodes:
    def __init__(self, child_nodes) -> None:
        self._child_nodes = child_nodes

    @property
    def length(self) -> int:
        return self._child_nodes.length

    def __getitem__(self, idx: int):
        return _DistinctProxyDOMNode(self._child_nodes[idx])

    def __iter__(self):
        for i in range(self._child_nodes.length):
            yield _DistinctProxyDOMNode(self._child_nodes[i])


class _DistinctProxyDOMNode:
    def __init__(self, raw: FakeDOMNode) -> None:
        object.__setattr__(self, "_raw", raw)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, _DistinctProxyDOMNode):
            return object.__getattribute__(self, "_raw") is object.__getattribute__(other, "_raw")
        return object.__getattribute__(self, "_raw") is other

    def __hash__(self) -> int:
        raise TypeError("unhashable proxy")

    @property
    def parentNode(self):
        raw = object.__getattribute__(self, "_raw")
        parent = raw.parentNode
        return _DistinctProxyDOMNode(parent) if parent is not None else None

    @property
    def childNodes(self):
        raw = object.__getattribute__(self, "_raw")
        return _ProxyChildNodes(raw.childNodes)

    def __getattr__(self, name: str):
        raw = object.__getattribute__(self, "_raw")
        if name == "_raw":
            return raw
        return getattr(raw, name)

    def __setattr__(self, name: str, value) -> None:
        setattr(object.__getattribute__(self, "_raw"), name, value)

    def appendChild(self, child):
        return _DistinctProxyDOMNode(object.__getattribute__(self, "_raw").appendChild(_unwrap_dom_node(child)))

    def insertBefore(self, new_child, ref_child):
        return _DistinctProxyDOMNode(
            object.__getattribute__(self, "_raw").insertBefore(_unwrap_dom_node(new_child), _unwrap_dom_node(ref_child))
        )

    def removeChild(self, child):
        return _DistinctProxyDOMNode(object.__getattribute__(self, "_raw").removeChild(_unwrap_dom_node(child)))

    def replaceChild(self, new_child, old_child):
        return _DistinctProxyDOMNode(
            object.__getattribute__(self, "_raw").replaceChild(_unwrap_dom_node(new_child), _unwrap_dom_node(old_child))
        )


def _unwrap_dom_node(node):
    if isinstance(node, _DistinctProxyDOMNode):
        return object.__getattribute__(node, "_raw")
    return node


class _ProxyWrappedDOMPort:
    def __init__(self, inner) -> None:
        self._inner = inner

    @property
    def body(self):
        return _DistinctProxyDOMNode(self._inner._body)

    def create_element(self, tag: str):
        return _DistinctProxyDOMNode(self._inner.create_element(tag))

    def create_text_node(self, text: str):
        return _DistinctProxyDOMNode(self._inner.create_text_node(text))

    def create_comment(self, data: str):
        return _DistinctProxyDOMNode(self._inner.create_comment(data))

    def query_selector(self, selector: str):
        found = self._inner.query_selector(selector)
        return _DistinctProxyDOMNode(found) if found is not None else None

    def query_selector_all(self, selector: str, *, root=None):
        return [
            _DistinctProxyDOMNode(n)
            for n in self._inner.query_selector_all(selector, root=_unwrap_dom_node(root) if root is not None else None)
        ]

    def __getattr__(self, name: str):
        return getattr(self._inner, name)


class TestTeleportLiveDOMAnchoring:
    @pytest.mark.asyncio
    async def test_distinct_proxy_wrappers_share_target_and_keep_order(self, monkeypatch, fake_browser_full):
        from webcompy.di import inject
        from webcompy.di._keys import _TELEPORT_REGISTRY_KEY
        from webcompy.di._scope import _active_di_scope
        from webcompy.elements.types._teleport import _mounted_direct_count, block_end_data, block_start_data
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY

        dom_port, _, _ = fake_browser_full

        for ordinal, child_id, text in ((0, "proxy-a", "A1"), (1, "proxy-b", "B1")):
            start = dom_port.create_comment(block_start_data(ordinal, "body"))
            content = dom_port.create_element("div")
            content.setAttribute("id", child_id)
            content.appendChild(dom_port.create_text_node(text))
            end = dom_port.create_comment(block_end_data(ordinal))
            for n in (start, content, end):
                n.__webcompy_prerendered_node__ = True
                dom_port._body.appendChild(n)

        tail = dom_port.create_element("script")
        tail.setAttribute("type", "py")
        dom_port._body.appendChild(tail)

        page_div = FakeDOMNode("div")
        a0 = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        a1 = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        for n in (page_div, a0, a1):
            n.__webcompy_prerendered_node__ = True
        page_div.appendChild(a0)
        page_div.appendChild(a1)
        dom_port._body.appendChild(page_div)

        proxy_port = _ProxyWrappedDOMPort(dom_port)
        cast("Any", _active_di_scope.get()).provide(DOM_PORT_KEY, proxy_port)
        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        root = Element("div", {}, {}, None, None)
        root._node_cache = cast("Any", _DistinctProxyDOMNode(page_div))
        root._mounted = True

        a_items = ReactiveList(["A1"])
        b_items = ReactiveList(["B1"])
        tp_a = Teleport({"to": "body"}, repeat(a_items, lambda x: html.DIV({"data-p": "a"}, x)))
        tp_b = Teleport({"to": "body"}, repeat(b_items, lambda x: html.DIV({"data-p": "b"}, x)))
        tp_a._parent = cast("Any", root)
        tp_a._node_idx = 0
        tp_b._parent = cast("Any", root)
        tp_b._node_idx = 1

        tp_a._hydrate_node()
        tp_b._hydrate_node()
        await tp_a._render()
        await tp_b._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        registry = inject(_TELEPORT_REGISTRY_KEY)
        shared = registry.shared_target_teleports(_DistinctProxyDOMNode(dom_port._body))
        assert shared == [tp_a, tp_b]
        assert _mounted_direct_count(cast("Any", _DistinctProxyDOMNode(dom_port._body)), tp_a) == 1
        assert _mounted_direct_count(cast("Any", _DistinctProxyDOMNode(dom_port._body)), tp_b) == 1

        a_items.append("A2")
        b_items.append("B2")
        tags = [
            dom_port._body.childNodes[i].textContent or dom_port._body.childNodes[i].getAttribute("type") or ""
            for i in range(dom_port._body.childNodes.length)
            if dom_port._body.childNodes[i] is not page_div
        ]
        assert tags == ["A1", "A2", "B1", "B2", "py"]

    @pytest.mark.asyncio
    async def test_preceding_external_insert_and_removal_reanchor_shared_teleports(
        self, monkeypatch, fake_browser_full
    ):
        from webcompy.di import inject
        from webcompy.elements.types._teleport import block_end_data, block_start_data
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full
        loading = dom_port.create_element("div")
        loading.setAttribute("id", "webcompy-loading")
        dom_port._body.appendChild(loading)

        page_div = FakeDOMNode("div")
        page_div.__webcompy_prerendered_node__ = True
        dom_port._body.appendChild(page_div)

        for ordinal, child_id, text in ((0, "m-a", "A1"), (1, "m-b", "B1")):
            start = dom_port.create_comment(block_start_data(ordinal, "body"))
            content = dom_port.create_element("div")
            content.setAttribute("id", child_id)
            content.appendChild(dom_port.create_text_node(text))
            end = dom_port.create_comment(block_end_data(ordinal))
            for n in (start, content, end):
                n.__webcompy_prerendered_node__ = True
                dom_port._body.appendChild(n)

        py_script = dom_port.create_element("script")
        py_script.setAttribute("type", "py")
        dom_port._body.appendChild(py_script)

        a0 = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        a1 = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        for n in (a0, a1):
            n.__webcompy_prerendered_node__ = True
            page_div.appendChild(n)

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
        root = Element("div", {}, {}, None, None)
        root._node_cache = page_div
        root._mounted = True

        a_items = ReactiveList(["A1"])
        b_items = ReactiveList(["B1"])
        tp_a = Teleport({"to": "body"}, repeat(a_items, lambda x: html.DIV({"data-tag": "a"}, x)))
        tp_b = Teleport({"to": "body"}, repeat(b_items, lambda x: html.DIV({"data-tag": "b"}, x)))
        tp_a._parent = cast("Any", root)
        tp_a._node_idx = 0
        tp_b._parent = cast("Any", root)
        tp_b._node_idx = 1

        tp_a._hydrate_node()
        tp_b._hydrate_node()
        await tp_a._render()
        await tp_b._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        loading.remove()
        tp_a._re_index_shared_target()
        assert tp_a._children[0]._node_idx == 1
        assert tp_b._children[0]._node_idx == 2

        ext_top = dom_port.create_element("div")
        ext_top.setAttribute("id", "ext-top")
        dom_port._body.insertBefore(ext_top, dom_port._body.childNodes[0])
        ext_top_2 = dom_port.create_element("div")
        ext_top_2.setAttribute("id", "ext-top-2")
        dom_port._body.insertBefore(ext_top_2, dom_port._body.childNodes[0])
        tp_a._re_index_shared_target()
        assert tp_a._children[0]._node_idx == 3
        assert tp_b._children[0]._node_idx == 4

        ext_tail = dom_port.create_element("div")
        ext_tail.setAttribute("id", "ext-tail")
        dom_port._body.appendChild(ext_tail)

        a_items.append("A2")
        b_items.append("B2")
        summary = [
            dom_port._body.childNodes[i].getAttribute("id")
            or dom_port._body.childNodes[i].getAttribute("type")
            or (dom_port._body.childNodes[i].textContent or "")
            for i in range(dom_port._body.childNodes.length)
            if dom_port._body.childNodes[i] is not page_div
        ]
        assert summary == ["ext-top-2", "ext-top", "A1", "A2", "B1", "B2", "py", "ext-tail"]

    @pytest.mark.asyncio
    async def test_ssr_empty_modal_open_after_loading_removal_preserves_py_script(self, monkeypatch, fake_browser_full):
        from webcompy.di import inject
        from webcompy.elements import Transition
        from webcompy.elements.types._teleport import block_end_data, block_start_data
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full
        body = dom_port._body

        style = dom_port.create_element("style")
        style.setAttribute("id", "boot-style")
        loading = dom_port.create_element("div")
        loading.setAttribute("id", "webcompy-loading")
        boot_script = dom_port.create_element("script")
        boot_script.setAttribute("id", "boot-js")
        page_div = FakeDOMNode("div")
        page_div.setAttribute("id", "webcompy-app")

        for n in (style, loading, boot_script, page_div):
            n.__webcompy_prerendered_node__ = True
            body.appendChild(n)

        start0 = dom_port.create_comment(block_start_data(0, "body"))
        dd = dom_port.create_element("ul")
        dd.setAttribute("id", "nav-dropdown")
        end0 = dom_port.create_comment(block_end_data(0))
        start1 = dom_port.create_comment(block_start_data(1, "body"))
        end1 = dom_port.create_comment(block_end_data(1))
        data_script = dom_port.create_element("script")
        data_script.setAttribute("id", "__webcompy_data__")
        trailing_ws = dom_port.create_text_node("\n")
        py_script = dom_port.create_element("script")
        py_script.setAttribute("type", "py")
        py_script.setAttribute("config", "/_webcompy/browser.json")
        py_exec = dom_port.create_element("script-py")
        py_exec.setAttribute("id", "py-0")

        for n in (start0, dd, end0, start1, end1, data_script, trailing_ws, py_script, py_exec):
            n.__webcompy_prerendered_node__ = True
            body.appendChild(n)

        a0 = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        a1 = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        for n in (a0, a1):
            n.__webcompy_prerendered_node__ = True
            page_div.appendChild(n)

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
        root = Element("div", {}, {}, None, None)
        root._node_cache = page_div
        root._mounted = True

        modal_open = Signal(False)
        tp_nav = Teleport({"to": "body"}, html.UL({"id": "nav-dropdown"}, html.LI({}, "Docs")))
        tp_modal = Teleport(
            {"to": "body"},
            Transition(
                {"name": "modal", "duration": 0},
                lambda: html.DIV({"id": "search-modal"}, "Search") if modal_open.value else None,
            ),
        )
        tp_nav._parent = cast("Any", root)
        tp_nav._node_idx = 0
        tp_modal._parent = cast("Any", root)
        tp_modal._node_idx = 1

        tp_nav._hydrate_node()
        tp_modal._hydrate_node()
        data_script.remove()
        await tp_nav._render()
        await tp_modal._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()
        loading.remove()

        modal_open.value = True
        assert body.childNodes.length == 8
        ids_and_tags = [
            body.childNodes[i].getAttribute("id")
            or (
                f"script:{body.childNodes[i].getAttribute('config')}" if body.childNodes[i].nodeName == "SCRIPT" else ""
            )
            or body.childNodes[i].nodeName
            for i in range(body.childNodes.length)
        ]
        assert ids_and_tags == [
            "boot-style",
            "boot-js",
            "webcompy-app",
            "nav-dropdown",
            "search-modal",
            "#text",
            "script:/_webcompy/browser.json",
            "py-0",
        ]

        modal_open.value = False
        modal_open.value = True
        scripts = [
            body.childNodes[i]
            for i in range(body.childNodes.length)
            if body.childNodes[i].nodeName == "SCRIPT" and body.childNodes[i].getAttribute("type") == "py"
        ]
        assert len(scripts) == 1
        assert scripts[0].getAttribute("config") == "/_webcompy/browser.json"

    @pytest.mark.asyncio
    async def test_remote_teleport_preserves_foreign_nodes_for_all_leaf_and_element_types(
        self, monkeypatch, fake_browser_full
    ):
        from webcompy.components._component import _active_app_context
        from webcompy.di import inject
        from webcompy.elements.types._dynamic import DynamicElement
        from webcompy.elements.types._fragment import FragmentElement
        from webcompy.elements.types._text import NewLine, RawHTMLElement
        from webcompy.hydration._report import HydrationReporter
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        class _FakeHydrationCtx:
            def __init__(self) -> None:
                self._hydration_in_progress = True
                self._hydration_reporter = HydrationReporter()

        dom_port, _, _ = fake_browser_full
        body = dom_port._body
        foreign_text = dom_port.create_text_node("host-text")
        foreign_script = dom_port.create_element("script")
        foreign_script.setAttribute("id", "host-script")
        foreign_div = dom_port.create_element("div")
        foreign_div.setAttribute("id", "host-div")
        foreign_br = dom_port.create_element("p")
        foreign_br.setAttribute("id", "host-p")
        for n in (foreign_text, foreign_script, foreign_div, foreign_br):
            body.appendChild(n)

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
        root = Element("div", {}, {}, None, None)
        root._node_cache = FakeDOMNode("div")
        root._mounted = True

        frag = FragmentElement(
            [
                Element("div", {"id": "tp-el"}, {}, None, []),
                TextElement("tp-text"),
                NewLine(),
                RawHTMLElement("<b>tp-raw</b>"),
            ]
        )
        tp = Teleport({"to": "body"}, frag)
        tp._parent = cast("Any", root)
        tp._node_idx = 0

        await tp._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        assert tp._is_remote_teleport_target is True
        assert frag._is_remote_teleport_target is True
        assert foreign_text.parentNode is body
        assert foreign_script.parentNode is body
        assert foreign_div.parentNode is body
        assert foreign_br.parentNode is body

        ctx = _FakeHydrationCtx()
        token = _active_app_context.set(cast("Any", ctx))
        try:
            assert isinstance(frag, DynamicElement)
            frag._node_idx = 0
            frag._hydrate_node()
            await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()
        finally:
            _active_app_context.reset(token)

        assert foreign_text.textContent == "host-text"
        assert foreign_text.parentNode is body
        assert len(ctx._hydration_reporter.records) == 0

        inline_child = FragmentElement([TextElement("inline")])
        inline_tp = Teleport({"to": "#does-not-exist"}, inline_child)
        inline_tp._parent = cast("Any", root)
        inline_tp._node_idx = 0
        await inline_tp._render()
        assert inline_tp._inline is True
        assert inline_tp._is_remote_teleport_target is False
        assert inline_child._is_remote_teleport_target is False

    def test_same_dom_node_treats_falsy_jsnull_like_objects_as_not_equal(self) -> None:
        from webcompy.elements.types._teleport import _same_dom_node

        class _FakeJsNull:
            def __bool__(self) -> bool:
                return False

            def __eq__(self, other: object) -> bool:
                return isinstance(other, _FakeJsNull)

        n1 = _FakeJsNull()
        n2 = _FakeJsNull()
        real_node = FakeDOMNode("div")
        assert n1 == n2
        assert _same_dom_node(cast("Any", n1), cast("Any", n2)) is False
        assert _same_dom_node(cast("Any", n1), real_node) is False
        assert _same_dom_node(None, None) is False
        assert _same_dom_node(real_node, real_node) is True

    @pytest.mark.asyncio
    async def test_ssr_empty_middle_teleport_preserves_anchor_after_interleaved_external_node(
        self, monkeypatch, fake_browser_full
    ):
        from webcompy.di import inject
        from webcompy.elements import Transition
        from webcompy.elements.types._teleport import block_end_data, block_start_data
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        dom_port, _, _ = fake_browser_full
        body = dom_port._body

        page_div = FakeDOMNode("div")
        page_div.setAttribute("id", "webcompy-app")
        page_div.__webcompy_prerendered_node__ = True
        a0 = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        a1 = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        a2 = FakeDOMNode("#comment", text_content="webcompy-teleport-anchor")
        for n in (a0, a1, a2):
            n.__webcompy_prerendered_node__ = True
            page_div.appendChild(n)
        body.appendChild(page_div)

        start0 = dom_port.create_comment(block_start_data(0, "body"))
        tp0_node = dom_port.create_element("div")
        tp0_node.setAttribute("id", "tp0-el")
        end0 = dom_port.create_comment(block_end_data(0))
        ext_mid = dom_port.create_element("div")
        ext_mid.setAttribute("id", "ext-mid")
        start1 = dom_port.create_comment(block_start_data(1, "body"))
        end1 = dom_port.create_comment(block_end_data(1))
        ext_after = dom_port.create_element("div")
        ext_after.setAttribute("id", "ext-after")
        start2 = dom_port.create_comment(block_start_data(2, "body"))
        tp2_node = dom_port.create_element("div")
        tp2_node.setAttribute("id", "tp2-el")
        end2 = dom_port.create_comment(block_end_data(2))

        for n in (start0, tp0_node, end0, ext_mid, start1, end1, ext_after, start2, tp2_node, end2):
            n.__webcompy_prerendered_node__ = True
            body.appendChild(n)

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
        root = Element("div", {}, {}, None, None)
        root._node_cache = page_div
        root._mounted = True

        open1 = Signal(False)
        tp0 = Teleport({"to": "body"}, html.DIV({"id": "tp0-el"}, "first"))
        tp1 = Teleport(
            {"to": "body"},
            Transition(
                {"name": "mid", "duration": 0},
                lambda: html.DIV({"id": "tp1-el"}, "middle") if open1.value else None,
            ),
        )
        tp2 = Teleport({"to": "body"}, html.DIV({"id": "tp2-el"}, "third"))
        for idx, tp in enumerate((tp0, tp1, tp2)):
            tp._parent = cast("Any", root)
            tp._node_idx = idx
            tp._hydrate_node()

        await tp0._render()
        await tp1._render()
        await tp2._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        open1.value = True
        ids = [body.childNodes[i].getAttribute("id") for i in range(body.childNodes.length)]
        assert ids == ["webcompy-app", "tp0-el", "ext-mid", "tp1-el", "ext-after", "tp2-el"]

    @pytest.mark.asyncio
    async def test_same_dom_node_and_reindexing_handle_falsy_live_dom_nodes(
        self, monkeypatch, fake_browser_full
    ) -> None:
        from webcompy.di import inject
        from webcompy.elements.types._abstract import _is_null_dom_node
        from webcompy.elements.types._teleport import _same_dom_node
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        class _FalsyLiveDOMNode(FakeDOMNode):
            def __bool__(self) -> bool:
                return False

        class _FakeJsNull:
            def __bool__(self) -> bool:
                return False

        dom_port, _, _ = fake_browser_full
        body = dom_port._body
        falsy_live = _FalsyLiveDOMNode("form")
        falsy_live.setAttribute("id", "falsy-form")

        assert _is_null_dom_node(None) is True
        assert _is_null_dom_node(cast("Any", _FakeJsNull())) is True
        assert _is_null_dom_node(falsy_live) is False
        assert _same_dom_node(falsy_live, falsy_live) is True

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
        root = Element("div", {}, {}, None, None)
        root._node_cache = FakeDOMNode("div")
        root._mounted = True

        form_el = Element("form", {"id": "falsy-form"}, {}, None, [])
        form_el._node_cache = falsy_live
        tp0 = Teleport({"to": "body"}, form_el)
        tp1 = Teleport({"to": "body"}, html.DIV({"id": "after-form"}, "after"))
        tp0._parent = cast("Any", root)
        tp0._node_idx = 0
        tp1._parent = cast("Any", root)
        tp1._node_idx = 1

        await tp0._render()
        await tp1._render()
        await inject(ASYNC_SCHEDULER_PORT_KEY).await_pending()

        assert [body.childNodes[i].getAttribute("id") for i in range(body.childNodes.length)] == [
            "falsy-form",
            "after-form",
        ]

        tp0._remove_element(True, True)
        assert [body.childNodes[i].getAttribute("id") for i in range(body.childNodes.length)] == ["after-form"]
        tp1._remove_element(True, True)


class TestTeleportAsyncAnchorAdoption:
    def _make_parent(self):
        parent = Element("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True

        class _Root:
            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

        parent._parent = cast("Any", _Root())
        return parent

    def test_init_node_returns_fresh_anchor_when_not_live(self, monkeypatch, fake_browser_full):
        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: False)
        parent = self._make_parent()
        anchor = FakeDOMNode("#comment", text_content=TeleportElement._ANCHOR_DATA)
        anchor.__webcompy_prerendered_node__ = True
        parent._node_cache.appendChild(anchor)

        tp = TeleportElement({"to": "body"})
        tp._parent = parent
        tp._node_idx = 0

        node = tp._init_node()
        assert node is not anchor
        assert anchor.__webcompy_node__ is False

    def test_init_node_adopts_unclaimed_anchor_in_live_client(self, monkeypatch, fake_browser_full):
        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
        parent = self._make_parent()
        anchor = FakeDOMNode("#comment", text_content=TeleportElement._ANCHOR_DATA)
        anchor.__webcompy_prerendered_node__ = True
        parent._node_cache.appendChild(anchor)

        tp = TeleportElement({"to": "body"})
        tp._parent = parent
        tp._node_idx = 0

        node = tp._init_node()
        assert node is anchor
        assert tp._node_cache is anchor
        assert tp._mounted is True
        assert anchor.__webcompy_prerendered_node__ is True
        assert anchor.__webcompy_node__ is True

    def test_init_node_skips_already_claimed_anchor(self, monkeypatch, fake_browser_full):
        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
        parent = self._make_parent()
        anchor = FakeDOMNode("#comment", text_content=TeleportElement._ANCHOR_DATA)
        anchor.__webcompy_prerendered_node__ = True
        anchor.__webcompy_node__ = True
        parent._node_cache.appendChild(anchor)

        tp = TeleportElement({"to": "body"})
        tp._parent = parent
        tp._node_idx = 0

        node = tp._init_node()
        assert node is not anchor
        assert anchor.parentNode is parent._node_cache
        assert anchor.__webcompy_prerendered_node__ is True
        assert anchor.__webcompy_node__ is True
