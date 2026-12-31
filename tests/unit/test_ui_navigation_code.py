"""Unit tests for TreeView, Breadcrumb, Stepper, and CodeInput (browserless via TestRenderer)."""

from __future__ import annotations

import contextlib
import re
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import Signal
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import TestRenderer, run_sync

_page_counter = 0

_TREE_ITEMS: list[dict[str, Any]] = [
    {
        "id": "docs",
        "label": "Docs",
        "children": [
            {
                "id": "guides",
                "label": "Guides",
                "children": [
                    {"id": "intro", "label": "Introduction"},
                    {"id": "advanced", "label": "Advanced"},
                ],
            },
            {"id": "readme", "label": "Readme"},
        ],
    },
    {
        "id": "src",
        "label": "Source",
        "children": [
            {"id": "main", "label": "Main"},
        ],
    },
]


def _flatten_labels(items: list[dict[str, Any]]) -> list[str]:
    labels: list[str] = []
    for item in items:
        labels.append(str(item["label"]))
        labels.extend(_flatten_labels(list(item.get("children") or [])))
    return labels


_TREE_LABELS = _flatten_labels(_TREE_ITEMS)


def _next_page_name(prefix: str) -> str:
    global _page_counter
    _page_counter += 1
    return f"{prefix}-{_page_counter}"


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    if node is None:
        return found
    stack: list[Any] = [node]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                stack.append(children[i])
    return found


def _all_nodes(result: Any) -> list[Any]:
    seen: set[int] = set()
    nodes: list[Any] = []
    roots: list[Any] = []
    body = result.body_node
    if body is not None:
        roots.append(body)
    roots.append(result._root_node)
    for root in roots:
        for node in _find_all(root, lambda _n: True):
            if id(node) not in seen:
                seen.add(id(node))
                nodes.append(node)
    return nodes


def _find_all_result(result: Any, predicate: Any) -> list[Any]:
    return [node for node in _all_nodes(result) if predicate(node)]


def _by_role(result: Any, role: str) -> list[Any]:
    return _find_all_result(result, lambda n: n.getAttribute("role") == role)


def _node_name(node: Any) -> str:
    return (getattr(node, "nodeName", "") or "").upper()


def _is_descendant(node: Any, ancestor: Any) -> bool:
    current = getattr(node, "parentNode", None)
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        if current is ancestor:
            return True
        seen.add(id(current))
        current = getattr(current, "parentNode", None)
    return False


def _dispatch(node: Any, event_type: str, key: str | None = None) -> Any:
    event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
    if key is not None:
        cast("Any", event).key = key
    node.dispatchEvent(event)
    return event


def _press(node: Any, key: str) -> Any:
    return _dispatch(node, "keydown", key=key)


def _click(node: Any) -> Any:
    return _dispatch(node, "click")


def _drain(result: Any) -> None:
    scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    if scheduler is not None:
        run_sync(scheduler.drain())
    transition_port = result.transition_port
    if transition_port is not None:
        with contextlib.suppress(Exception):
            transition_port.flush_frame()
    if scheduler is not None:
        run_sync(scheduler.drain())


def _page(factory: Any) -> Any:
    @define_component(custom_element_name=_next_page_name("test-uiadv-page"))
    def Page(ctx: ComponentContext[Any], _factory: Any = factory) -> Any:
        return _factory()

    return Page


def _render(factory: Any) -> Any:
    return TestRenderer.render(_page(factory))


def _element(component: Any, props: dict[str, Any]) -> Any:
    return lambda: component(cast("Any", dict(props)))


def _render_raises(factory: Any, exc_type: Any, match: str) -> None:
    with pytest.raises(exc_type, match=match), _render(factory):
        pass


def _classes(node: Any) -> list[str]:
    raw = (node.getAttribute("class") or "") if node is not None else ""
    return str(raw).split()


def _assert_user_after_framework(node: Any, user: str, framework: str | None = None) -> None:
    classes = _classes(node)
    assert user in classes, f"expected user class {user!r} in {classes!r}"
    user_index = classes.index(user)
    assert user_index > 0, f"user class {user!r} must follow default classes in {classes!r}"
    if framework is not None:
        assert framework in classes, f"expected framework class {framework!r} in {classes!r}"
        assert classes.index(framework) < user_index
    else:
        assert any(token.startswith("webcompy-") for token in classes[:user_index])


def _by_user_class(result: Any, user: str) -> Any:
    found = _find_all_result(result, lambda n: user in _classes(n))
    assert found, f"expected an element carrying user class {user!r}"
    return found[0]


def _by_user_class_all(result: Any, user: str) -> list[Any]:
    return _find_all_result(result, lambda n: user in _classes(n))


def _is_disabled(node: Any) -> bool:
    return (
        node.getAttribute("disabled") is not None
        or bool(getattr(node, "disabled", False))
        or node.getAttribute("aria-disabled") == "true"
    )


def _carries(node: Any, attr: str, value: str) -> bool:
    if node is None:
        return False
    if node.getAttribute(attr) == value:
        return True
    return any(
        descendant.getAttribute(attr) == value
        for descendant in _find_all(node, lambda _n: True)
        if descendant is not node
    )


def _active_element(result: Any) -> Any:
    host_port = result._scope.inject(HOST_PORT_KEY, default=None)
    if host_port is None:
        return None
    getter = host_port.create_js_global_getter(
        "document",
        wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
    )
    return getter()


def _treeitems(result: Any) -> list[Any]:
    return _by_role(result, "treeitem")


def _treeitem_label(node: Any) -> str:
    text = node.textContent or ""
    present = [label for label in _TREE_LABELS if label in text]
    if not present:
        return text.strip()
    return min(present, key=lambda label: text.index(label))


def _treeitem_by_label(result: Any, label: str) -> Any:
    candidates = [node for node in _treeitems(result) if label in (node.textContent or "")]
    assert candidates, f"expected a treeitem containing {label!r}"
    return min(candidates, key=lambda node: len(node.textContent or ""))


def _focused_treeitem_label(result: Any) -> str | None:
    active = _active_element(result)
    items = _treeitems(result)
    if active is not None:
        for node in items:
            if active is node or _is_descendant(active, node):
                return _treeitem_label(node)
    for node in items:
        if node.getAttribute("tabindex") == "0":
            return _treeitem_label(node)
    return None


def _press_on_treeitem(result: Any, label: str, key: str) -> Any:
    event = _press(_treeitem_by_label(result, label), key)
    _drain(result)
    return event


@pytest.mark.spec("TEST-UIADV-003")
class TestTreeView:
    """TreeView roles, expanded/selected state, and keyboard navigation."""

    def test_roles_expanded_selected_and_aria_label(self) -> None:
        from webcompy.ui.headless import TreeView

        selected_sig: Signal[Any] = Signal("guides")
        props: dict[str, Any] = {
            "items": _TREE_ITEMS,
            "selected": selected_sig,
            "default_expanded": ["docs"],
            "aria_label": "Files",
        }
        with _render(_element(TreeView, props)) as result:
            _drain(result)
            trees = _by_role(result, "tree")
            assert trees, "expected an element with role='tree'"
            assert trees[0].getAttribute("aria-label") == "Files"
            assert _treeitems(result), "expected treeitem nodes"
            docs = _treeitem_by_label(result, "Docs")
            guides = _treeitem_by_label(result, "Guides")
            readme = _treeitem_by_label(result, "Readme")
            source = _treeitem_by_label(result, "Source")
            assert docs.getAttribute("aria-expanded") == "true"
            assert guides.getAttribute("aria-expanded") == "false"
            assert source.getAttribute("aria-expanded") == "false"
            assert readme.getAttribute("aria-expanded") is None
            assert guides.getAttribute("aria-selected") == "true"
            assert docs.getAttribute("aria-selected") != "true"
            assert readme.getAttribute("aria-selected") != "true"

    def test_empty_tree_renders_zero_treeitems(self) -> None:
        from webcompy.ui.headless import TreeView

        with _render(_element(TreeView, {"items": []})) as result:
            _drain(result)
            assert _by_role(result, "tree"), "expected an empty role='tree'"
            assert _treeitems(result) == []

    def test_arrow_right_expands_then_moves_to_first_child(self) -> None:
        from webcompy.ui.headless import TreeView

        props: dict[str, Any] = {"items": _TREE_ITEMS, "default_expanded": []}
        with _render(_element(TreeView, props)) as result:
            _drain(result)
            assert _treeitem_by_label(result, "Docs").getAttribute("aria-expanded") == "false"
            _press_on_treeitem(result, "Docs", "ArrowRight")
            assert _treeitem_by_label(result, "Docs").getAttribute("aria-expanded") == "true"
            assert _focused_treeitem_label(result) == "Docs"
            _press_on_treeitem(result, "Docs", "ArrowRight")
            assert _focused_treeitem_label(result) == "Guides"
            assert _treeitem_by_label(result, "Docs").getAttribute("aria-expanded") == "true"

    def test_arrow_right_on_leaf_is_noop(self) -> None:
        from webcompy.ui.headless import TreeView

        props: dict[str, Any] = {"items": _TREE_ITEMS, "default_expanded": ["docs"]}
        with _render(_element(TreeView, props)) as result:
            _drain(result)
            _press_on_treeitem(result, "Readme", "ArrowRight")
            assert _focused_treeitem_label(result) == "Readme"
            assert _treeitem_by_label(result, "Readme").getAttribute("aria-expanded") is None

    def test_arrow_left_collapses_expanded_branch(self) -> None:
        from webcompy.ui.headless import TreeView

        props: dict[str, Any] = {"items": _TREE_ITEMS, "default_expanded": ["docs", "guides"]}
        with _render(_element(TreeView, props)) as result:
            _drain(result)
            _press_on_treeitem(result, "Guides", "ArrowLeft")
            assert _treeitem_by_label(result, "Guides").getAttribute("aria-expanded") == "false"
            assert _focused_treeitem_label(result) == "Guides"

    def test_arrow_left_on_leaf_moves_to_parent(self) -> None:
        from webcompy.ui.headless import TreeView

        props: dict[str, Any] = {"items": _TREE_ITEMS, "default_expanded": ["docs", "guides"]}
        with _render(_element(TreeView, props)) as result:
            _drain(result)
            _press_on_treeitem(result, "Introduction", "ArrowLeft")
            assert _focused_treeitem_label(result) == "Guides"
            assert _treeitem_by_label(result, "Guides").getAttribute("aria-expanded") == "true"

    def test_arrow_left_at_collapsed_root_is_noop(self) -> None:
        from webcompy.ui.headless import TreeView

        props: dict[str, Any] = {"items": _TREE_ITEMS, "default_expanded": []}
        with _render(_element(TreeView, props)) as result:
            _drain(result)
            _press_on_treeitem(result, "Docs", "ArrowLeft")
            assert _focused_treeitem_label(result) == "Docs"
            assert _treeitem_by_label(result, "Docs").getAttribute("aria-expanded") == "false"

    def test_arrow_down_up_home_end_move_focus(self) -> None:
        from webcompy.ui.headless import TreeView

        props: dict[str, Any] = {"items": _TREE_ITEMS, "default_expanded": ["docs", "guides"]}
        with _render(_element(TreeView, props)) as result:
            _drain(result)
            _press_on_treeitem(result, "Docs", "ArrowDown")
            assert _focused_treeitem_label(result) == "Guides"
            _press_on_treeitem(result, "Guides", "ArrowDown")
            assert _focused_treeitem_label(result) == "Introduction"
            _press_on_treeitem(result, "Introduction", "ArrowUp")
            assert _focused_treeitem_label(result) == "Guides"
            _press_on_treeitem(result, "Guides", "End")
            assert _focused_treeitem_label(result) == "Source"
            _press_on_treeitem(result, "Source", "Home")
            assert _focused_treeitem_label(result) == "Docs"

    def test_enter_and_space_select(self) -> None:
        from webcompy.ui.headless import TreeView

        selected_calls: list[Any] = []
        props: dict[str, Any] = {
            "items": _TREE_ITEMS,
            "default_expanded": ["docs"],
            "on_select": selected_calls.append,
        }
        with _render(_element(TreeView, props)) as result:
            _drain(result)
            _press_on_treeitem(result, "Guides", "Enter")
            assert selected_calls == ["guides"]
            assert _treeitem_by_label(result, "Guides").getAttribute("aria-selected") == "true"
            _press_on_treeitem(result, "Readme", " ")
            assert selected_calls == ["guides", "readme"]
            assert _treeitem_by_label(result, "Readme").getAttribute("aria-selected") == "true"
            assert _treeitem_by_label(result, "Guides").getAttribute("aria-selected") != "true"

    def test_arrow_keys_do_not_toggle_disabled_branch(self) -> None:
        from webcompy.ui.headless import TreeView

        items: list[dict[str, Any]] = [
            {
                "id": "docs",
                "label": "Docs",
                "disabled": True,
                "children": [
                    {
                        "id": "guides",
                        "label": "Guides",
                        "children": [
                            {"id": "intro", "label": "Introduction"},
                            {"id": "advanced", "label": "Advanced"},
                        ],
                    },
                    {"id": "readme", "label": "Readme"},
                ],
            },
            {
                "id": "src",
                "label": "Source",
                "children": [
                    {"id": "main", "label": "Main"},
                ],
            },
        ]
        with _render(_element(TreeView, {"items": items, "default_expanded": []})) as result:
            _drain(result)
            assert _treeitem_by_label(result, "Docs").getAttribute("aria-expanded") == "false"
            _press_on_treeitem(result, "Docs", "ArrowRight")
            assert _treeitem_by_label(result, "Docs").getAttribute("aria-expanded") == "false"
            _press_on_treeitem(result, "Docs", "ArrowDown")
            assert _focused_treeitem_label(result) == "Source"
        with _render(_element(TreeView, {"items": items, "default_expanded": ["docs"]})) as result:
            _drain(result)
            assert _treeitem_by_label(result, "Docs").getAttribute("aria-expanded") == "true"
            _press_on_treeitem(result, "Docs", "ArrowLeft")
            assert _treeitem_by_label(result, "Docs").getAttribute("aria-expanded") == "true"

    def test_clicking_nodes_selects_enabled_ignores_disabled_and_toggle(self) -> None:
        from webcompy.ui.headless import TreeView

        selected_sig: Signal[Any] = Signal("")
        selected_calls: list[Any] = []
        items: list[dict[str, Any]] = [
            {
                "id": "docs",
                "label": "Docs",
                "children": [
                    {"id": "readme", "label": "Readme"},
                    {"id": "locked", "label": "Locked", "disabled": True},
                ],
            },
        ]
        props: dict[str, Any] = {
            "items": items,
            "selected": selected_sig,
            "default_expanded": ["docs"],
            "on_select": selected_calls.append,
        }
        with _render(_element(TreeView, props)) as result:
            _drain(result)
            _click(_treeitem_by_label(result, "Readme"))
            _drain(result)
            assert selected_sig.value == "readme"
            assert selected_calls == ["readme"]
            assert _treeitem_by_label(result, "Readme").getAttribute("aria-selected") == "true"

            _click(_treeitem_by_label(result, "Docs"))
            _drain(result)
            assert selected_sig.value == "docs"
            assert selected_calls == ["readme", "docs"]
            assert _treeitem_by_label(result, "Docs").getAttribute("aria-selected") == "true"

            _click(_treeitem_by_label(result, "Locked"))
            _drain(result)
            assert selected_sig.value == "docs"
            assert selected_calls == ["readme", "docs"]
            assert _treeitem_by_label(result, "Locked").getAttribute("aria-selected") != "true"

            docs = _treeitem_by_label(result, "Docs")
            toggles = _find_all(docs, lambda n: _node_name(n) == "BUTTON")
            assert toggles, "expected branch toggle button"
            _click(toggles[0])
            _drain(result)
            assert _treeitem_by_label(result, "Docs").getAttribute("aria-expanded") == "false"
            assert selected_sig.value == "docs"
            assert selected_calls == ["readme", "docs"]


def _breadcrumb_nav(result: Any) -> Any:
    navs = _find_all_result(result, lambda n: _node_name(n) == "NAV")
    assert navs, "expected a <nav> breadcrumb landmark"
    return navs[0]


def _breadcrumb_items(result: Any) -> list[Any]:
    nav = _breadcrumb_nav(result)
    return [node for node in _find_all(nav, lambda _n: True) if _node_name(node) == "LI"]


def _breadcrumb_separators(result: Any) -> list[Any]:
    nav = _breadcrumb_nav(result)
    return [node for node in _find_all(nav, lambda _n: True) if node.getAttribute("aria-hidden") == "true"]


@pytest.mark.spec("TEST-UIADV-004")
class TestBreadcrumb:
    """Breadcrumb semantic trail, aria-current, separators, and safe hrefs."""

    def test_three_item_trail_marks_final_and_separators(self) -> None:
        from webcompy.ui.headless import Breadcrumb

        props: dict[str, Any] = {
            "items": [
                {"label": "Home", "href": "/home"},
                {"label": "Datasets", "href": "/datasets"},
                {"label": "Q4"},
            ]
        }
        with _render(_element(Breadcrumb, props)) as result:
            _drain(result)
            nav = _breadcrumb_nav(result)
            assert nav.getAttribute("aria-label") == "Breadcrumb"
            assert _find_all(nav, lambda n: _node_name(n) == "OL"), "expected an <ol> trail"
            items = _breadcrumb_items(result)
            assert len(items) == 3
            assert "Home" in (items[0].textContent or "")
            assert "Datasets" in (items[1].textContent or "")
            assert "Q4" in (items[2].textContent or "")
            assert not _carries(items[0], "aria-current", "page")
            assert not _carries(items[1], "aria-current", "page")
            assert _carries(items[2], "aria-current", "page")
            separators = _breadcrumb_separators(result)
            assert len(separators) == 2
            for separator in separators:
                assert separator.getAttribute("aria-hidden") == "true"
            hrefs = [
                node.getAttribute("href")
                for node in _find_all(nav, lambda _n: True)
                if node.getAttribute("href") is not None
            ]
            assert "/home" in hrefs
            assert "/datasets" in hrefs

    def test_single_item_trail_marks_sole_item_without_separators(self) -> None:
        from webcompy.ui.headless import Breadcrumb

        props: dict[str, Any] = {"items": [{"label": "Home", "href": "/home"}]}
        with _render(_element(Breadcrumb, props)) as result:
            _drain(result)
            items = _breadcrumb_items(result)
            assert len(items) == 1
            assert _carries(items[0], "aria-current", "page")
            assert _breadcrumb_separators(result) == []

    def test_empty_trail_renders_zero_items_and_separators(self) -> None:
        from webcompy.ui.headless import Breadcrumb

        with _render(_element(Breadcrumb, {"items": []})) as result:
            _drain(result)
            assert _breadcrumb_nav(result).getAttribute("aria-label") == "Breadcrumb"
            assert _breadcrumb_items(result) == []
            assert _breadcrumb_separators(result) == []

    @pytest.mark.parametrize(
        "href",
        [
            "javascript:alert(1)",
            "data:text/html;base64,PHNjcmlwdD4=",
            "vbscript:msgbox(1)",
            "JaVaScRiPt:alert(1)",
        ],
    )
    def test_unsafe_href_is_omitted(self, href: str) -> None:
        from webcompy.ui.headless import Breadcrumb

        props: dict[str, Any] = {
            "items": [
                {"label": "Home", "href": href},
                {"label": "Current"},
            ]
        }
        with _render(_element(Breadcrumb, props)) as result:
            _drain(result)
            nav = _breadcrumb_nav(result)
            rendered_hrefs = [
                str(node.getAttribute("href"))
                for node in _find_all(nav, lambda _n: True)
                if node.getAttribute("href") is not None
            ]
            scheme = href.split(":", 1)[0].lower()
            for rendered in rendered_hrefs:
                normalized = re.sub(r"[\x00-\x20\x7f\\]+", "", rendered).lower()
                assert not normalized.startswith((f"{scheme}:", "javascript:", "data:", "vbscript:"))
                assert normalized != re.sub(r"[\x00-\x20\x7f\\]+", "", href).lower()

    def test_on_navigate_prevents_default_without_modifiers(self) -> None:
        from webcompy.ui.headless import Breadcrumb

        navigated: list[str] = []
        props: dict[str, Any] = {
            "items": [
                {"label": "Home", "href": "#home"},
                {"label": "Docs", "href": "#docs"},
                {"label": "Current"},
            ],
            "on_navigate": navigated.append,
        }
        with _render(_element(Breadcrumb, props)) as result:
            _drain(result)
            links = _find_all(_breadcrumb_nav(result), lambda n: _node_name(n) == "A")
            assert len(links) == 2
            ev = _click(links[1])
            _drain(result)
            assert ev.defaultPrevented is True
            assert navigated == ["#docs"]

    @pytest.mark.parametrize("modifier", ["metaKey", "ctrlKey", "shiftKey", "altKey"])
    def test_on_navigate_preserves_default_with_modifier_key(self, modifier: str) -> None:
        from webcompy.ui.headless import Breadcrumb

        navigated: list[str] = []
        props: dict[str, Any] = {
            "items": [
                {"label": "Home", "href": "#home"},
                {"label": "Current"},
            ],
            "on_navigate": navigated.append,
        }
        with _render(_element(Breadcrumb, props)) as result:
            _drain(result)
            link = _find_all(_breadcrumb_nav(result), lambda n: _node_name(n) == "A")[0]
            ev = VirtualDOMEvent("click", bubbles=True, cancelable=True)
            setattr(cast("Any", ev), modifier, True)
            link.dispatchEvent(ev)
            _drain(result)
            assert ev.defaultPrevented is False
            assert navigated == []

    def test_without_on_navigate_preserves_default_link_navigation(self) -> None:
        from webcompy.ui.headless import Breadcrumb

        props: dict[str, Any] = {
            "items": [
                {"label": "Home", "href": "#home"},
                {"label": "Current"},
            ],
        }
        with _render(_element(Breadcrumb, props)) as result:
            _drain(result)
            link = _find_all(_breadcrumb_nav(result), lambda n: _node_name(n) == "A")[0]
            ev = _click(link)
            _drain(result)
            assert ev.defaultPrevented is False


def _step_by_state(result: Any, state: str) -> Any:
    found = _find_all_result(result, lambda n: n.getAttribute("data-state") == state)
    assert found, f"expected a step with data-state={state!r}"
    return found[0]


@pytest.mark.spec("TEST-UIADV-005")
class TestStepper:
    """Stepper step states and disabled click blocking."""

    def _steps(self) -> list[dict[str, Any]]:
        return [
            {"label": "Account", "state": "completed"},
            {"label": "Profile", "description": "Your details", "state": "active"},
            {"label": "Review", "state": "error"},
            {"label": "Done", "state": "upcoming", "disabled": True},
        ]

    def test_step_states_and_disabled_upcoming(self) -> None:
        from webcompy.ui.headless import Stepper

        props: dict[str, Any] = {"steps": self._steps(), "aria_label": "Progress"}
        with _render(_element(Stepper, props)) as result:
            _drain(result)
            completed = _step_by_state(result, "completed")
            active = _step_by_state(result, "active")
            error = _step_by_state(result, "error")
            upcoming = _step_by_state(result, "upcoming")
            assert completed.getAttribute("data-state") == "completed"
            assert active.getAttribute("data-state") == "active"
            assert active.getAttribute("aria-current") == "step" or _carries(active, "aria-current", "step")
            assert error.getAttribute("data-state") == "error"
            assert upcoming.getAttribute("data-state") == "upcoming"
            assert _is_disabled(upcoming)
            assert "Account" in (completed.textContent or "")
            assert "Profile" in (active.textContent or "")
            assert "Review" in (error.textContent or "")
            assert "Done" in (upcoming.textContent or "")

    def test_disabled_step_click_never_invokes_handler(self) -> None:
        from webcompy.ui.headless import Stepper

        clicks: list[Any] = []
        props: dict[str, Any] = {"steps": self._steps(), "on_step_click": clicks.append}
        with _render(_element(Stepper, props)) as result:
            _drain(result)
            _click(_step_by_state(result, "upcoming"))
            _drain(result)
            assert clicks == []

    def test_enabled_step_click_invokes_handler_once(self) -> None:
        from webcompy.ui.headless import Stepper

        clicks: list[Any] = []
        props: dict[str, Any] = {"steps": self._steps(), "on_step_click": clicks.append}
        with _render(_element(Stepper, props)) as result:
            _drain(result)
            _click(_step_by_state(result, "completed"))
            _drain(result)
            assert len(clicks) == 1

    def test_aria_labelled_stepper_exposes_group_role(self) -> None:
        from webcompy.ui.headless import Stepper

        props: dict[str, Any] = {"steps": self._steps(), "aria_label": "Progress"}
        with _render(_element(Stepper, props)) as result:
            _drain(result)
            labelled = [node for node in _all_nodes(result) if node.getAttribute("aria-label") == "Progress"]
            assert labelled, "expected a labelled stepper container"
            assert any(node.getAttribute("role") == "group" for node in labelled)


def _code_textarea(result: Any) -> Any:
    textareas = _find_all_result(result, lambda n: _node_name(n) == "TEXTAREA")
    assert textareas, "expected a <textarea>"
    return textareas[0]


@pytest.mark.spec("TEST-UIADV-006")
class TestCodeInput:
    """CodeInput monospace textarea, gutter, Tab indent, and Escape exit."""

    def test_textarea_spellcheck_monospace_and_language(self) -> None:
        from webcompy.ui.headless import CodeInput

        props: dict[str, Any] = {
            "value": Signal(""),
            "language": "python",
            "aria_label": "Code",
        }
        with _render(_element(CodeInput, props)) as result:
            _drain(result)
            textarea = _code_textarea(result)
            assert textarea.getAttribute("spellcheck") == "false"
            style = (textarea.getAttribute("style") or "").lower()
            class_tokens = " ".join(_classes(textarea)).lower()
            assert "monospace" in style or "mono" in class_tokens
            language_nodes = [node for node in _all_nodes(result) if node.getAttribute("data-language") == "python"]
            assert language_nodes, "expected a node carrying data-language='python'"
            assert "python" in (result._root_node.textContent or "") or language_nodes

    @pytest.mark.parametrize(("value", "expected_count"), [("", 1), ("a\n", 2)])
    def test_line_number_gutter_counts(self, value: str, expected_count: int) -> None:
        from webcompy.ui.headless import CodeInput

        props: dict[str, Any] = {
            "value": Signal(value),
            "line_numbers": True,
            "cls_line_number": "user-line-number",
        }
        with _render(_element(CodeInput, props)) as result:
            _drain(result)
            gutter_lines = _by_user_class_all(result, "user-line-number")
            assert len(gutter_lines) == expected_count
            texts = [(node.textContent or "").strip() for node in gutter_lines]
            assert texts == [str(index + 1) for index in range(expected_count)]

    def test_tab_inserts_configured_indent_at_cursor(self) -> None:
        from webcompy.ui.headless import CodeInput

        value_sig: Signal[Any] = Signal("ab")
        changes: list[Any] = []

        def _on_change(value: Any) -> None:
            changes.append(value)
            value_sig.value = value

        props: dict[str, Any] = {
            "value": value_sig,
            "on_change": _on_change,
            "indent": "  ",
            "line_numbers": True,
        }
        with _render(_element(CodeInput, props)) as result:
            _drain(result)
            textarea = _code_textarea(result)
            textarea.selectionStart = 1
            textarea.selectionEnd = 1
            event = _press(textarea, "Tab")
            _drain(result)
            assert event.defaultPrevented is True
            assert changes == ["a  b"]
            assert value_sig.value == "a  b"

    def test_escape_followed_by_tab_does_not_prevent_default(self) -> None:
        from webcompy.ui.headless import CodeInput

        value_sig: Signal[Any] = Signal("ab")
        changes: list[Any] = []

        def _on_change(value: Any) -> None:
            changes.append(value)
            value_sig.value = value

        props: dict[str, Any] = {
            "value": value_sig,
            "on_change": _on_change,
            "indent": "  ",
            "line_numbers": True,
        }
        with _render(_element(CodeInput, props)) as result:
            _drain(result)
            textarea = _code_textarea(result)
            textarea.selectionStart = 1
            textarea.selectionEnd = 1
            _press(textarea, "Escape")
            _drain(result)
            tab_event = _press(textarea, "Tab")
            _drain(result)
            assert tab_event.defaultPrevented is False
            assert changes == []
            assert value_sig.value == "ab"


def _legacy_base_props(component_name: str) -> dict[str, Any]:
    if component_name == "TreeView":
        return {"items": []}
    if component_name == "Breadcrumb":
        return {"items": []}
    if component_name == "Stepper":
        return {"steps": []}
    if component_name == "CodeInput":
        return {"value": Signal("")}
    raise AssertionError(component_name)


def _cls_props(component_name: str) -> dict[str, Any]:
    if component_name == "TreeView":
        return {
            "items": _TREE_ITEMS,
            "default_expanded": ["docs"],
            "cls": "user-tree-root",
            "cls_item": "user-tree-item",
            "cls_row": "user-tree-row",
            "cls_toggle": "user-tree-toggle",
            "cls_label": "user-tree-label",
            "cls_group": "user-tree-group",
        }
    if component_name == "Breadcrumb":
        return {
            "items": [
                {"label": "Home", "href": "/home"},
                {"label": "Datasets", "href": "/datasets"},
                {"label": "Q4"},
            ],
            "cls": "user-crumb-root",
            "cls_list": "user-crumb-list",
            "cls_item": "user-crumb-item",
            "cls_link": "user-crumb-link",
            "cls_current": "user-crumb-current",
            "cls_separator": "user-crumb-separator",
        }
    if component_name == "Stepper":
        return {
            "steps": [
                {"label": "Account", "description": "First", "state": "completed"},
                {"label": "Profile", "description": "Second", "state": "active"},
            ],
            "cls": "user-stepper-root",
            "cls_list": "user-stepper-list",
            "cls_step": "user-stepper-step",
            "cls_indicator": "user-stepper-indicator",
            "cls_label": "user-stepper-label",
            "cls_description": "user-stepper-description",
            "cls_connector": "user-stepper-connector",
        }
    if component_name == "CodeInput":
        return {
            "value": Signal("a\nb"),
            "language": "python",
            "line_numbers": True,
            "cls": "user-code-root",
            "cls_gutter": "user-code-gutter",
            "cls_line_number": "user-code-line-number",
            "cls_textarea": "user-code-textarea",
            "cls_language": "user-code-language",
        }
    raise AssertionError(component_name)


_CLS_USER_TOKENS: dict[str, list[str]] = {
    "TreeView": [
        "user-tree-root",
        "user-tree-item",
        "user-tree-row",
        "user-tree-toggle",
        "user-tree-label",
        "user-tree-group",
    ],
    "Breadcrumb": [
        "user-crumb-root",
        "user-crumb-list",
        "user-crumb-item",
        "user-crumb-link",
        "user-crumb-current",
        "user-crumb-separator",
    ],
    "Stepper": [
        "user-stepper-root",
        "user-stepper-list",
        "user-stepper-step",
        "user-stepper-indicator",
        "user-stepper-label",
        "user-stepper-description",
        "user-stepper-connector",
    ],
    "CodeInput": [
        "user-code-root",
        "user-code-gutter",
        "user-code-line-number",
        "user-code-textarea",
        "user-code-language",
    ],
}

_CLS_FRAMEWORK_ROOTS: dict[str, tuple[str, str]] = {
    "TreeView": ("webcompy-headless-tree-view", "webcompy-tree-view"),
    "Breadcrumb": ("webcompy-headless-breadcrumb", "webcompy-breadcrumb"),
    "Stepper": ("webcompy-headless-stepper", "webcompy-stepper"),
    "CodeInput": ("webcompy-headless-code-input", "webcompy-code-input"),
}


@pytest.mark.spec("TEST-UIADV-007")
class TestAdvancedControlsValidationAndParity:
    """RangeSlider validation, cls hooks, legacy rejection, namespace parity."""

    @pytest.mark.parametrize(("minimum", "maximum"), [(10, 5), (10, 10)])
    def test_range_slider_min_not_below_max_raises_value_error(self, minimum: int, maximum: int) -> None:
        from webcompy.ui import RangeSlider

        factory = _element(
            RangeSlider,
            {"value": Signal((0, 0)), "min": minimum, "max": maximum, "step": 1},
        )
        _render_raises(factory, ValueError, r"min.*max|max.*min")

    @pytest.mark.parametrize("layer", ["headless", "themed"])
    @pytest.mark.parametrize("component_name", ["TreeView", "Breadcrumb", "Stepper", "CodeInput"])
    def test_cls_hooks_append_after_defaults(self, layer: str, component_name: str) -> None:
        namespace: Any
        if layer == "headless":
            import webcompy.ui.headless as namespace_module

            namespace = namespace_module
            framework_root = _CLS_FRAMEWORK_ROOTS[component_name][0]
        else:
            import webcompy.ui.components as namespace_module

            namespace = namespace_module
            framework_root = _CLS_FRAMEWORK_ROOTS[component_name][1]
        component = getattr(namespace, component_name)
        root_token = _CLS_USER_TOKENS[component_name][0]
        with _render(_element(component, _cls_props(component_name))) as result:
            _drain(result)
            _assert_user_after_framework(_by_user_class(result, root_token), root_token, framework_root)
            for token in _CLS_USER_TOKENS[component_name][1:]:
                _assert_user_after_framework(_by_user_class(result, token), token)

    @pytest.mark.parametrize(
        ("component_name", "key"),
        [
            ("TreeView", "class_name"),
            ("TreeView", "class_row"),
            ("Breadcrumb", "class_name"),
            ("Breadcrumb", "class_link"),
            ("Stepper", "class_name"),
            ("Stepper", "class_step"),
            ("CodeInput", "class_name"),
            ("CodeInput", "class_textarea"),
        ],
    )
    def test_legacy_class_props_raise_type_error(self, component_name: str, key: str) -> None:
        import webcompy.ui.headless as headless_ns

        component = getattr(headless_ns, component_name)
        base_props = _legacy_base_props(component_name)
        base_props[key] = "legacy"
        factory = _element(component, base_props)
        _render_raises(factory, TypeError, re.escape(key))

    def test_three_namespace_identity_and_custom_element_names(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns
        from webcompy.ui.components._breadcrumb import ThemedBreadcrumbProps
        from webcompy.ui.components._code_input import ThemedCodeInputProps
        from webcompy.ui.components._combobox import ThemedComboboxProps
        from webcompy.ui.components._range_slider import ThemedRangeSliderProps
        from webcompy.ui.components._stepper import ThemedStepperProps
        from webcompy.ui.components._tree_view import ThemedTreeViewProps

        expectations = {
            "Combobox": ("headless-combobox", "webcompy-combobox", "ComboboxProps", "ComboboxOption"),
            "RangeSlider": ("headless-range-slider", "webcompy-range-slider", "RangeSliderProps", None),
            "TreeView": ("headless-tree-view", "webcompy-tree-view", "TreeViewProps", "TreeNode"),
            "Breadcrumb": ("headless-breadcrumb", "webcompy-breadcrumb", "BreadcrumbProps", "BreadcrumbItem"),
            "Stepper": ("headless-stepper", "webcompy-stepper", "StepperProps", "StepperStep"),
            "CodeInput": ("headless-code-input", "webcompy-code-input", "CodeInputProps", None),
        }
        themed_props = {
            "ComboboxProps": ThemedComboboxProps,
            "RangeSliderProps": ThemedRangeSliderProps,
            "TreeViewProps": ThemedTreeViewProps,
            "BreadcrumbProps": ThemedBreadcrumbProps,
            "StepperProps": ThemedStepperProps,
            "CodeInputProps": ThemedCodeInputProps,
        }
        for name, (headless_tag, themed_tag, props_name, aux_name) in expectations.items():
            assert getattr(ui_ns, name) is getattr(components_ns, name), name
            assert getattr(ui_ns, name) is not getattr(headless_ns, name), name
            assert getattr(headless_ns, name).custom_element_name == headless_tag, name
            assert getattr(components_ns, name).custom_element_name == themed_tag, name
            assert getattr(ui_ns, name).custom_element_name == themed_tag, name
            assert getattr(ui_ns, props_name) is getattr(components_ns, props_name), props_name
            assert getattr(ui_ns, props_name) is themed_props[props_name], props_name
            assert getattr(components_ns, props_name) is themed_props[props_name], props_name
            for namespace in (ui_ns, components_ns, headless_ns):
                assert name in namespace.__all__, name
                assert props_name in namespace.__all__, props_name
                if aux_name is not None:
                    assert aux_name in namespace.__all__, aux_name
            if aux_name is not None:
                assert getattr(ui_ns, aux_name) is getattr(components_ns, aux_name), aux_name
