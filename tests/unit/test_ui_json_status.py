"""Unit tests for JsonViewer, StatusBox, and science rich-view parity."""

from __future__ import annotations

import importlib
import json
import re
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, CLIPBOARD_PORT_KEY
from webcompy.signal import Signal
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import FakeClipboardPort, TestRenderer, run_sync

_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR-fake-png"

_page_counter = 0


def _next_page_name(prefix: str) -> str:
    global _page_counter
    _page_counter += 1
    return f"{prefix}-{_page_counter}"


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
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


def _attr(node: Any, name: str) -> Any:
    getter = getattr(node, "getAttribute", None)
    if not callable(getter):
        return None
    return getter(name)


def _classes(node: Any) -> list[str]:
    return cast("list[str]", (_attr(node, "class") or "").split())


def _search_root(result: Any) -> Any:
    body = result.body_node
    if body is not None:
        return body
    return result._root_node


def _find_first(root: Any, predicate: Any) -> Any:
    matches = _find_all(root, predicate)
    return matches[0] if matches else None


def _find_by_class_fragment(root: Any, fragment: str) -> Any:
    matches = _find_all(root, lambda n: fragment in (_attr(n, "class") or ""))
    assert matches, f"no element carries class fragment {fragment!r}"
    return matches[0]


def _is_hidden(node: Any) -> bool:
    if _attr(node, "hidden") is not None:
        return True
    if _attr(node, "aria-hidden") == "true":
        return True
    style = str(_attr(node, "style") or "").replace(" ", "").lower()
    return "display:none" in style


def _visible_text(node: Any) -> str:
    if node is None:
        return ""
    if _is_hidden(node):
        return ""

    def _walk(current: Any) -> str:
        if current is None or _is_hidden(current):
            return ""
        if getattr(current, "nodeType", None) == 3:
            return current.textContent or ""
        children = getattr(current, "childNodes", None)
        if not children:
            return current.textContent or "" if getattr(current, "nodeType", None) == 3 else ""
        parts: list[str] = []
        for index in range(children.length):
            parts.append(_walk(children[index]))
        return "".join(parts)

    return _walk(node)


def _result_text(result: Any) -> str:
    return _visible_text(_search_root(result))


def _has_token(text: str, token: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9_]){re.escape(token)}(?![A-Za-z0-9_])", text) is not None


def _consumer_count(signal: Any) -> int:
    count = 0
    edge = signal.consumers
    while edge is not None:
        if edge.active:
            count += 1
        edge = edge.next_consumer
    return count


def _drain(result: Any) -> None:
    scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    if scheduler is not None:
        run_sync(scheduler.drain())


def _click(node: Any) -> None:
    node.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))


def _render(
    component: Any,
    props: dict[str, Any],
    parent_scope: Any = None,
    slots: dict[str, Any] | None = None,
) -> Any:
    @define_component(custom_element_name=_next_page_name("test-ui-json-status-page"))
    def Page(
        ctx: ComponentContext[Any],
        _component: Any = component,
        _props: Any = props,
        _slots: Any = slots,
    ) -> Any:
        if _slots is not None:
            return _component(dict(_props), slots=dict(_slots))
        return _component(dict(_props))

    if parent_scope is None:
        return TestRenderer.render(Page)
    return TestRenderer.render(Page, parent_scope=parent_scope)


def _json_components() -> list[tuple[str, Any]]:
    import webcompy.ui as ui_ns
    import webcompy.ui.headless as headless_ns

    return [("headless", headless_ns.JsonViewer), ("themed", ui_ns.JsonViewer)]


def _status_components() -> list[tuple[str, Any]]:
    import webcompy.ui as ui_ns
    import webcompy.ui.headless as headless_ns

    return [("headless", headless_ns.StatusBox), ("themed", ui_ns.StatusBox)]


def _variants(name: str) -> list[tuple[str, Any]]:
    import webcompy.ui as ui_ns
    import webcompy.ui.headless as headless_ns

    return [("headless", getattr(headless_ns, name)), ("themed", getattr(ui_ns, name))]


def _buttons(root: Any) -> list[Any]:
    return _find_all(root, lambda n: getattr(n, "nodeName", "").upper() == "BUTTON")


def _toggle_for_key(result: Any, key: str) -> Any:
    root = _search_root(result)
    buttons = _buttons(root)
    pattern = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(key)}(?![A-Za-z0-9_])")
    for button in buttons:
        label = " ".join(str(_attr(button, attr) or "") for attr in ("aria-label", "title"))
        if pattern.search(label):
            return button
    flat = _find_all(root, lambda n: True)
    key_index: int | None = None
    for index, node in enumerate(flat):
        if getattr(node, "nodeType", None) == 3:
            text = node.textContent or ""
            if _has_token(text, key) and len(text.strip()) <= len(key) + 4:
                key_index = index
                break
    if key_index is not None:
        preceding = [node for node in flat[:key_index] if getattr(node, "nodeName", "").upper() == "BUTTON"]
        if preceding:
            return preceding[-1]
    expanded = [button for button in buttons if _attr(button, "aria-expanded") is not None]
    if expanded:
        return expanded[0]
    assert buttons, f"expected a toggle button for key {key!r}"
    return buttons[0]


def _copy_button(result: Any) -> Any:
    root = _search_root(result)

    def _is_copy_button(node: Any) -> bool:
        if getattr(node, "nodeName", "").upper() != "BUTTON":
            return False
        haystack = " ".join(str(_attr(node, attr) or "") for attr in ("aria-label", "title"))
        haystack += " " + (getattr(node, "textContent", "") or "")
        return "copy" in haystack.lower()

    button = _find_first(root, _is_copy_button)
    assert button is not None, "expected a copy button"
    return button


def _status_trigger(result: Any) -> Any:
    trigger = _find_first(_search_root(result), lambda n: _attr(n, "aria-expanded") is not None)
    assert trigger is not None, "expected an element carrying aria-expanded"
    return trigger


def _status_expanded(result: Any) -> bool:
    return _status_trigger(result).getAttribute("aria-expanded") == "true"


def _indicator_matches(result: Any, state: str) -> bool:
    for node in _find_all(_search_root(result), lambda n: getattr(n, "nodeType", None) == 1):
        if _attr(node, "data-state") == state:
            return True
        if state in _classes(node):
            return True
        if any(token.endswith(f"-{state}") for token in _classes(node)):
            return True
        if (node.textContent or "").strip().lower() == state:
            return True
    return _has_token(_result_text(result).lower(), state)


def _clipboard_scope(fake: FakeClipboardPort) -> DIScope:
    scope = DIScope()
    scope.provide(CLIPBOARD_PORT_KEY, fake)
    return scope


def _assert_user_class_after_defaults(result: Any, user_class: str) -> None:
    node = _find_by_class_fragment(_search_root(result), user_class)
    classes = _classes(node)
    assert classes[-1] == user_class, user_class
    assert classes[0].startswith("webcompy-"), user_class
    assert classes.index(classes[0]) < classes.index(user_class), user_class


class _Widget:
    """Plain custom object without a JSON representation."""

    def __init__(self) -> None:
        self.size = 3


class _BrokenRepr:
    """Custom object whose repr raises instead of returning text."""

    def __repr__(self) -> str:
        raise RuntimeError("repr exploded")


@pytest.mark.spec("TEST-UISCI-005")
class TestJsonViewerTree:
    """JsonViewer collapsible tree, depth control, escaping, and fallbacks."""

    def test_expand_depth_one_toggle_reveals_and_collapses_nested_key(self) -> None:
        for _name, component in _json_components():
            with _render(
                component,
                {"data": {"a": {"b": 1}}, "expand_depth": 1, "copyable": False},
            ) as result:
                _drain(result)
                text = _result_text(result)
                assert _has_token(text, "a")
                assert not _has_token(text, "b")

                _click(_toggle_for_key(result, "a"))
                _drain(result)
                text = _result_text(result)
                assert _has_token(text, "a")
                assert _has_token(text, "b")
                assert "1" in text

                _click(_toggle_for_key(result, "a"))
                _drain(result)
                text = _result_text(result)
                assert _has_token(text, "a")
                assert not _has_token(text, "b")

    def test_expand_depth_zero_collapses_root_and_manual_toggle_reveals_first_level(self) -> None:
        for _name, component in _json_components():
            with _render(
                component,
                {"data": {"a": {"b": 1}}, "expand_depth": 0, "copyable": False},
            ) as result:
                _drain(result)
                assert not _has_token(_result_text(result), "a")
                buttons = _buttons(_search_root(result))
                assert buttons, "expected a root toggle button"
                _click(buttons[0])
                _drain(result)
                text = _result_text(result)
                assert _has_token(text, "a")
                assert not _has_token(text, "b")

    def test_expand_depth_two_expands_nested_levels(self) -> None:
        for _name, component in _json_components():
            with _render(
                component,
                {"data": {"a": {"b": {"c": 1}}}, "expand_depth": 2, "copyable": False},
            ) as result:
                _drain(result)
                text = _result_text(result)
                assert _has_token(text, "a")
                assert _has_token(text, "b")
                assert not _has_token(text, "c")

    def test_root_name_renders(self) -> None:
        for _name, component in _json_components():
            with _render(
                component,
                {"data": {"a": 1}, "expand_depth": 1, "copyable": False, "root_name": "payload-root"},
            ) as result:
                _drain(result)
                assert "payload-root" in _result_text(result)

    def test_lists_tuples_and_scalars_render(self) -> None:
        for _name, component in _json_components():
            data: dict[str, Any] = {
                "tags": ["alpha", "beta"],
                "pair": ("gamma", "delta"),
                "nested": [{"deep": "leaf-value"}],
                "text": "hello-scalar",
                "count": 42,
                "ratio": 1.5,
                "flag": True,
                "empty": None,
            }
            with _render(component, {"data": data, "expand_depth": 3, "copyable": False}) as result:
                _drain(result)
                text = _result_text(result)
                for expected in ("alpha", "beta", "gamma", "delta", "leaf-value", "hello-scalar", "42", "1.5"):
                    assert expected in text, expected
                assert "true" in text.lower()
                assert "null" in text.lower() or "none" in text.lower()

    def test_scalar_roots_render(self) -> None:
        cases: tuple[tuple[Any, str], ...] = (
            ("hello-root", "hello-root"),
            (42, "42"),
            (1.5, "1.5"),
        )
        for _name, component in _json_components():
            for value, expected in cases:
                with _render(component, {"data": value, "expand_depth": 1, "copyable": False}) as result:
                    _drain(result)
                    assert expected in _result_text(result), repr(value)
            with _render(component, {"data": True, "expand_depth": 1, "copyable": False}) as result:
                _drain(result)
                assert "true" in _result_text(result).lower()
            with _render(component, {"data": None, "expand_depth": 1, "copyable": False}) as result:
                _drain(result)
                lowered = _result_text(result).lower()
                assert "null" in lowered or "none" in lowered

    def test_html_keys_and_values_escaped_as_text_nodes(self) -> None:
        for _name, component in _json_components():
            data = {"<script>k</script>": "<img onerror=alert(1)>"}
            with _render(component, {"data": data, "expand_depth": 1, "copyable": False}) as result:
                _drain(result)
                html_text = result.to_html()
                assert result.query_selector("script") is None
                assert result.query_selector("img") is None
                assert "<script" not in html_text.lower()
                assert "<img" not in html_text.lower()
                assert "&lt;script&gt;" in html_text
                text = _result_text(result)
                assert "<script>k</script>" in text
                assert "<img onerror=alert(1)>" in text

    def test_circular_dict_and_list_render_circular_fallback(self) -> None:
        for _name, component in _json_components():
            dict_cycle: dict[str, Any] = {"name": "dict-cycle"}
            dict_cycle["self"] = dict_cycle
            with _render(
                component,
                {"data": dict_cycle, "expand_depth": 5, "copyable": False},
            ) as result:
                _drain(result)
                assert "[Circular]" in _result_text(result)

            list_cycle: list[Any] = ["list-cycle"]
            list_cycle.append(list_cycle)
            with _render(
                component,
                {"data": {"items": list_cycle}, "expand_depth": 5, "copyable": False},
            ) as result:
                _drain(result)
                assert "[Circular]" in _result_text(result)

    def test_non_json_objects_render_fallback_without_raising(self) -> None:
        markers = (
            "[Non-JSON]",
            "Non-JSON",
            "non-JSON",
            "[object",
            "<object",
            "Widget",
            "BrokenRepr",
            "[Circular]",
        )
        for _name, component in _json_components():
            data = {"widget": _Widget(), "broken": _BrokenRepr()}
            with _render(component, {"data": data, "expand_depth": 2, "copyable": False}) as result:
                _drain(result)
                first_text = _result_text(result)
                assert any(marker in first_text for marker in markers), first_text
            with _render(component, {"data": data, "expand_depth": 2, "copyable": False}) as result:
                _drain(result)
                assert _result_text(result) == first_text

    def test_reactive_signal_data_updates_tree(self) -> None:
        for _name, component in _json_components():
            data_sig: Signal[dict[str, Any]] = Signal({"alpha": 1})
            with _render(component, {"data": data_sig, "expand_depth": 1, "copyable": False}) as result:
                _drain(result)
                assert _has_token(_result_text(result), "alpha")
                data_sig.value = {"omega": 2}
                _drain(result)
                text = _result_text(result)
                assert _has_token(text, "omega")
                assert not _has_token(text, "alpha")


@pytest.mark.spec("TEST-UISCI-005")
class TestJsonViewerCopy:
    """JsonViewer copy actions schedule through the clipboard port safely."""

    def test_copy_success_records_valid_json(self) -> None:
        for _name, component in _json_components():
            fake = FakeClipboardPort()
            data = {"a": 1, "b": [2, 3]}
            with _render(
                component,
                {"data": data, "expand_depth": 2, "copyable": True},
                parent_scope=_clipboard_scope(fake),
            ) as result:
                _drain(result)
                _click(_copy_button(result))
                _drain(result)
                assert len(fake.written) == 1
                assert json.loads(fake.written[0]) == data

    def test_copy_failure_raises_zero_unhandled_exceptions(self) -> None:
        for _name, component in _json_components():
            fake = FakeClipboardPort(fail_with=RuntimeError("denied"))
            with _render(
                component,
                {"data": {"a": 1}, "expand_depth": 1, "copyable": True},
                parent_scope=_clipboard_scope(fake),
            ) as result:
                _drain(result)
                errors: list[Exception] = []
                try:
                    _click(_copy_button(result))
                    _drain(result)
                except Exception as exc:
                    errors.append(exc)
                assert errors == []
                assert fake.written == []

    def test_copying_circular_and_non_json_data_does_not_raise(self) -> None:
        for _name, component in _json_components():
            circular: dict[str, Any] = {"name": "cycle"}
            circular["self"] = circular
            fake = FakeClipboardPort()
            with _render(
                component,
                {"data": circular, "expand_depth": 3, "copyable": True},
                parent_scope=_clipboard_scope(fake),
            ) as result:
                _drain(result)
                _click(_copy_button(result))
                _drain(result)

            fake_non_json = FakeClipboardPort()
            with _render(
                component,
                {"data": {"widget": _Widget(), "broken": _BrokenRepr()}, "expand_depth": 2, "copyable": True},
                parent_scope=_clipboard_scope(fake_non_json),
            ) as result:
                _drain(result)
                _click(_copy_button(result))
                _drain(result)

    def test_copy_button_absent_when_not_copyable(self) -> None:
        for _name, component in _json_components():
            with _render(
                component,
                {"data": {"a": 1}, "expand_depth": 1, "copyable": False},
            ) as result:
                _drain(result)
                for button in _buttons(_search_root(result)):
                    haystack = " ".join(str(_attr(button, attr) or "") for attr in ("aria-label", "title"))
                    haystack += " " + (button.textContent or "")
                    assert "copy" not in haystack.lower()


@pytest.mark.spec("TEST-UISCI-006")
class TestStatusBoxStateTransitions:
    """StatusBox expanded state follows running, complete, and error."""

    def test_running_starts_expanded_with_steps_and_slot_content(self) -> None:
        for _name, component in _status_components():
            with _render(
                component,
                {
                    "label": "Job",
                    "state": "running",
                    "steps": ["alpha step", "beta step", {"label": "dict step"}],
                },
                slots={"default": lambda: "slot body text"},
            ) as result:
                _drain(result)
                assert _status_expanded(result) is True
                assert _indicator_matches(result, "running")
                text = _result_text(result)
                assert "Job" in text
                assert "alpha step" in text
                assert "beta step" in text
                assert "dict step" in text
                assert "slot body text" in text

    def test_running_to_complete_auto_collapses(self) -> None:
        for _name, component in _status_components():
            state_sig: Signal[str] = Signal("running")
            with _render(
                component,
                {"label": "Job", "state": state_sig, "steps": ["alpha step"]},
                slots={"default": lambda: "slot body text"},
            ) as result:
                _drain(result)
                assert _status_expanded(result) is True
                state_sig.value = "complete"
                _drain(result)
                assert _status_expanded(result) is False
                assert _indicator_matches(result, "complete")
                text = _result_text(result)
                assert "alpha step" not in text
                assert "slot body text" not in text

    def test_manual_toggle_while_running_overrides_auto_collapse_on_complete(self) -> None:
        for _name, component in _status_components():
            state_sig: Signal[str] = Signal("running")
            with _render(
                component,
                {"label": "Job", "state": state_sig, "steps": ["alpha step"]},
            ) as result:
                _drain(result)
                assert _status_expanded(result) is True
                _click(_status_trigger(result))
                _drain(result)
                assert _status_expanded(result) is False
                _click(_status_trigger(result))
                _drain(result)
                assert _status_expanded(result) is True
                state_sig.value = "complete"
                _drain(result)
                assert _status_expanded(result) is True
                assert "alpha step" in _result_text(result)

    def test_manual_collapse_while_running_stays_collapsed_on_complete(self) -> None:
        for _name, component in _status_components():
            state_sig: Signal[str] = Signal("running")
            with _render(
                component,
                {"label": "Job", "state": state_sig, "steps": ["alpha step"]},
            ) as result:
                _drain(result)
                _click(_status_trigger(result))
                _drain(result)
                assert _status_expanded(result) is False
                state_sig.value = "complete"
                _drain(result)
                assert _status_expanded(result) is False

    def test_running_to_error_stays_expanded(self) -> None:
        for _name, component in _status_components():
            state_sig: Signal[str] = Signal("running")
            with _render(
                component,
                {"label": "Job", "state": state_sig, "steps": ["alpha step"]},
                slots={"default": lambda: "slot body text"},
            ) as result:
                _drain(result)
                state_sig.value = "error"
                _drain(result)
                assert _status_expanded(result) is True
                assert _indicator_matches(result, "error")
                text = _result_text(result)
                assert "alpha step" in text
                assert "slot body text" in text

    def test_complete_to_running_reexpands(self) -> None:
        for _name, component in _status_components():
            state_sig: Signal[str] = Signal("complete")
            with _render(
                component,
                {"label": "Job", "state": state_sig, "steps": ["alpha step"]},
            ) as result:
                _drain(result)
                assert _status_expanded(result) is False
                assert "alpha step" not in _result_text(result)
                state_sig.value = "running"
                _drain(result)
                assert _status_expanded(result) is True
                assert _indicator_matches(result, "running")
                assert "alpha step" in _result_text(result)

    def test_invalid_state_raises_value_error(self) -> None:
        for _name, component in _status_components():
            with (
                pytest.raises(ValueError),
                _render(
                    component,
                    {"label": "Job", "state": "paused", "steps": ["alpha step"]},
                ),
            ):
                pass

    def test_on_toggle_receives_new_expanded_boolean(self) -> None:
        for _name, component in _status_components():
            toggles: list[bool] = []
            with _render(
                component,
                {
                    "label": "Job",
                    "state": "running",
                    "steps": ["alpha step"],
                    "on_toggle": lambda value, _toggles=toggles: _toggles.append(value),
                },
            ) as result:
                _drain(result)
                _click(_status_trigger(result))
                _drain(result)
                assert toggles == [False]
                _click(_status_trigger(result))
                _drain(result)
                assert toggles == [False, True]

    def test_label_and_steps_signals_update(self) -> None:
        for _name, component in _status_components():
            label_sig: Signal[str] = Signal("First label")
            steps_sig: Signal[list[str]] = Signal(["one step"])
            with _render(
                component,
                {"label": label_sig, "state": "running", "steps": steps_sig},
            ) as result:
                _drain(result)
                text = _result_text(result)
                assert "First label" in text
                assert "one step" in text
                label_sig.value = "Second label"
                steps_sig.value = ["two step"]
                _drain(result)
                text = _result_text(result)
                assert "Second label" in text
                assert "two step" in text
                assert "First label" not in text
                assert "one step" not in text

    def test_unmount_cleans_up_signal_consumers(self) -> None:
        for _name, component in _status_components():
            state_sig: Signal[str] = Signal("running")
            baseline = _consumer_count(state_sig)
            with _render(
                component,
                {"label": "Job", "state": state_sig, "steps": ["alpha step"]},
            ) as result:
                _drain(result)
                assert _consumer_count(state_sig) > baseline
                result._instance._remove_element()
                assert _consumer_count(state_sig) == baseline


@pytest.mark.spec("TEST-UISCI-007")
class TestScienceRichViewParityAndCls:
    """All five components satisfy cls hooks and three-namespace parity."""

    _NAMES: tuple[tuple[str, str, str], ...] = (
        ("Figure", "figure", "_figure"),
        ("Math", "math", "_math"),
        ("Markdown", "markdown", "_markdown"),
        ("JsonViewer", "json-viewer", "_json_viewer"),
        ("StatusBox", "status-box", "_status_box"),
    )

    def test_three_namespace_identity_and_custom_element_names(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        for name, kebab, module_suffix in self._NAMES:
            ui_component = getattr(ui_ns, name)
            components_component = getattr(components_ns, name)
            headless_component = getattr(headless_ns, name)
            assert ui_component is components_component, name
            assert ui_component is not headless_component, name
            assert headless_component.custom_element_name == f"headless-{kebab}", name
            assert components_component.custom_element_name == f"webcompy-{kebab}", name
            assert ui_component.custom_element_name == f"webcompy-{kebab}", name

            ui_props = getattr(ui_ns, f"{name}Props")
            components_props = getattr(components_ns, f"{name}Props")
            headless_props = getattr(headless_ns, f"{name}Props")
            assert ui_props is components_props, name
            assert ui_props is not headless_props, name

            for namespace in (ui_ns, components_ns, headless_ns):
                assert name in namespace.__all__, name
                assert f"{name}Props" in namespace.__all__, name

            themed_module = importlib.import_module(f"webcompy.ui.components.{module_suffix}")
            themed_props = getattr(themed_module, f"Themed{name}Props")
            assert ui_props is themed_props, name
            assert components_props is themed_props, name

    def test_cls_hooks_append_after_framework_defaults_for_all_five(self) -> None:
        for _name, component in _variants("Figure"):
            with _render(
                component,
                {
                    "src": _PNG_BYTES,
                    "alt": "Plot",
                    "caption": "Figure 1: Results",
                    "loading": True,
                    "zoomable": False,
                    "downloadable": False,
                    "cls": "user-figure-cls",
                    "cls_img": "user-figure-img",
                    "cls_caption": "user-figure-caption",
                    "cls_overlay": "user-figure-overlay",
                },
            ) as result:
                _drain(result)
                for user_class in (
                    "user-figure-cls",
                    "user-figure-img",
                    "user-figure-caption",
                    "user-figure-overlay",
                ):
                    _assert_user_class_after_defaults(result, user_class)

        for _name, component in _variants("Math"):
            with _render(
                component,
                {"latex": "x + y", "display": False, "cls": "user-math-cls"},
            ) as result:
                _drain(result)
                _assert_user_class_after_defaults(result, "user-math-cls")
            with _render(
                component,
                {"latex": r"\frac{x}", "display": False, "cls_fallback": "user-math-fallback-cls"},
            ) as result:
                _drain(result)
                _assert_user_class_after_defaults(result, "user-math-fallback-cls")

        for _name, component in _variants("Markdown"):
            with _render(component, {"content": "## Two", "cls": "user-markdown-cls"}) as result:
                _drain(result)
                _assert_user_class_after_defaults(result, "user-markdown-cls")

        for _name, component in _json_components():
            fake = FakeClipboardPort()
            with _render(
                component,
                {
                    "data": {"a": {"b": 1}, "name": "leaf-text"},
                    "expand_depth": 2,
                    "copyable": True,
                    "cls": "user-json-cls",
                    "cls_node": "user-json-node",
                    "cls_key": "user-json-key",
                    "cls_value": "user-json-value",
                    "cls_toggle": "user-json-toggle",
                    "cls_copy": "user-json-copy",
                },
                parent_scope=_clipboard_scope(fake),
            ) as result:
                _drain(result)
                for user_class in (
                    "user-json-cls",
                    "user-json-node",
                    "user-json-key",
                    "user-json-value",
                    "user-json-toggle",
                    "user-json-copy",
                ):
                    _assert_user_class_after_defaults(result, user_class)

        for _name, component in _status_components():
            with _render(
                component,
                {
                    "label": "Job",
                    "state": "running",
                    "steps": ["step one"],
                    "cls": "user-status-cls",
                    "cls_header": "user-status-header",
                    "cls_indicator": "user-status-indicator",
                    "cls_label": "user-status-label",
                    "cls_content": "user-status-content",
                    "cls_step": "user-status-step",
                },
            ) as result:
                _drain(result)
                for user_class in (
                    "user-status-cls",
                    "user-status-header",
                    "user-status-indicator",
                    "user-status-label",
                    "user-status-content",
                    "user-status-step",
                ):
                    _assert_user_class_after_defaults(result, user_class)

    def test_legacy_class_props_raise_type_error_for_all_five(self) -> None:
        cases: tuple[tuple[str, dict[str, Any], tuple[str, ...]], ...] = (
            ("Figure", {"src": _PNG_BYTES, "alt": "Plot"}, ("class_name", "class_img")),
            ("Math", {"latex": "x + y", "display": False}, ("class_name", "class_fallback")),
            ("Markdown", {"content": "# Hi"}, ("class_name", "class_root")),
            ("JsonViewer", {"data": {"a": 1}}, ("class_name", "class_node")),
            ("StatusBox", {"label": "Job", "state": "running"}, ("class_name", "class_header")),
        )
        for name, base_props, legacy_keys in cases:
            for _variant, component in _variants(name):
                for legacy_key in legacy_keys:
                    props = {**base_props, legacy_key: "legacy"}
                    with pytest.raises(TypeError, match=re.escape(legacy_key)), _render(component, props):
                        pass

    def test_json_viewer_distinct_key_types_and_nan_safe_copy(self) -> None:
        from webcompy.ui import JsonViewer

        fake = FakeClipboardPort()
        parent = DIScope()
        parent.provide(CLIPBOARD_PORT_KEY, fake)
        data = {1: {"nested_int": True}, "1": {"nested_str": True}, "nan_val": float("nan")}
        with _render(JsonViewer, {"data": data, "expand_depth": 1}, parent_scope=parent) as result:
            _drain(result)
            toggles = _find_all(
                result.body_node,
                lambda n: n.nodeName.lower() == "button" and n.getAttribute("aria-expanded") == "false",
            )
            assert len(toggles) == 2
            _click(toggles[0])
            _drain(result)
            text_after = result.body_node.textContent or ""
            assert "nested_int" in text_after
            assert "nested_str" not in text_after
            copy_btn = _find_all(
                result.body_node,
                lambda n: n.nodeName.lower() == "button" and (n.getAttribute("data-copy-state") is not None),
            )[0]
            _click(copy_btn)
            _drain(result)
            assert len(fake.written) == 1
            parsed = json.loads(fake.written[0])
            assert parsed["nan_val"] is None
        parent.dispose()

    def test_json_viewer_non_finite_float_keys_copy_as_valid_json(self) -> None:
        from webcompy.ui import JsonViewer

        fake = FakeClipboardPort()
        parent = DIScope()
        parent.provide(CLIPBOARD_PORT_KEY, fake)
        data: dict[Any, Any] = {float("nan"): "nan_k", float("inf"): "inf_k", float("-inf"): "ninf_k"}
        with _render(JsonViewer, {"data": data, "expand_depth": 1}, parent_scope=parent) as result:
            _drain(result)
            copy_btn = _find_all(
                result.body_node,
                lambda n: n.nodeName.lower() == "button" and (n.getAttribute("data-copy-state") is not None),
            )[0]
            _click(copy_btn)
            _drain(result)
            assert len(fake.written) == 1
            parsed = json.loads(fake.written[0])
            assert set(parsed.values()) == {"nan_k", "inf_k", "ninf_k"}
        parent.dispose()

    def test_status_box_reactive_slot_remains_live_after_collapse_and_reexpand(self) -> None:
        from webcompy.elements.raw import create_element
        from webcompy.ui import StatusBox

        state_sig: Signal[str] = Signal("running")
        slot_sig: Signal[str] = Signal("initial-slot")

        @define_component(custom_element_name=_next_page_name("test-status-slot-page"))
        def Page(ctx: ComponentContext[Any]) -> Any:
            return StatusBox(
                {"label": "Job", "state": state_sig},
                slots={"default": lambda: create_element("p", {}, slot_sig)},
            )

        with TestRenderer.render(Page) as result:
            _drain(result)
            body = result.body_node
            assert body is not None
            assert "initial-slot" in (body.textContent or "")
            slot_sig.value = "while-open"
            _drain(result)
            assert "while-open" in (body.textContent or "")
            state_sig.value = "complete"
            _drain(result)
            assert "while-open" not in (body.textContent or "")
            state_sig.value = "running"
            _drain(result)
            slot_sig.value = "after-reexpand"
            _drain(result)
            assert "after-reexpand" in (body.textContent or "")

    def test_json_viewer_hostile_list_subclass_renders_fallback(self) -> None:
        from webcompy.ui import JsonViewer

        class _HostileList(list[Any]):
            def __iter__(self) -> Any:
                raise RuntimeError("iter boom")

        with _render(JsonViewer, {"data": {"bad": _HostileList([1, 2])}, "expand_depth": 2}) as result:
            _drain(result)
            assert "bad" in (result.body_node.textContent or "")

    def test_json_viewer_unwraps_nested_reactive_dict_and_list(self) -> None:
        from webcompy.signal import ReactiveDict, ReactiveList
        from webcompy.ui import JsonViewer

        payload = {"d": ReactiveDict({"k": "v"}), "l": ReactiveList([10, 20])}
        with _render(JsonViewer, {"data": payload, "expand_depth": 3}) as result:
            _drain(result)
            body = result.body_node
            assert body is not None
            text = body.textContent or ""
            assert "ReactiveDict" not in text
            assert "ReactiveList" not in text
            assert "k" in text
            assert "v" in text
            assert "10" in text
