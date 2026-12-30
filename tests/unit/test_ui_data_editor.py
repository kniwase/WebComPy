"""Unit tests for DataEditor stubs, validation, and snapshot identity guard."""

from __future__ import annotations

import contextlib
from types import SimpleNamespace
from typing import Any, cast

import pytest

from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.components._component import _active_app_context
from webcompy.data import QueryResult
from webcompy.forms import use_field
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Computed, ReactiveList, Signal, readonly
from webcompy_testing import TestRenderer, VirtualDOMEvent, run_sync

_page_counter = [0]


class _FakeAppCtx:
    """Minimal app context capturing unhandled errors via ``on_error``."""

    def __init__(self) -> None:
        from webcompy.components._libs import generate_id

        self._generate_id = generate_id
        self._counters: dict[str, int] = {}
        self._defer_depth = 0
        self._deferred_callbacks: list[Any] = []
        self._hydration_payload_closed = False
        self.errors: list[Exception] = []
        self._config = SimpleNamespace(on_error=self.errors.append)

    def _next_transfer_id(self, name: str) -> str:
        ordinal = self._counters.get(name, 0)
        self._counters[name] = ordinal + 1
        return f"{self._generate_id(name)}#{ordinal}"


def _next_name(prefix: str) -> str:
    _page_counter[0] += 1
    return f"{prefix}-{_page_counter[0]}"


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


def _by_tag(root: Any, tag: str) -> list[Any]:
    lowered = tag.lower()
    return _find_all(root, lambda n: getattr(n, "nodeName", "").lower() == lowered)


def _element(component: Any, props: dict[str, Any]) -> Any:
    return lambda: component(cast("Any", dict(props)))


def _page(factory: Any) -> Any:
    @define_component(custom_element_name=_next_name("test-data-editor-page"))
    def Page(_ctx: ComponentContext[Any], _factory: Any = factory) -> Any:
        return _factory()

    return Page


def _render(factory: Any) -> Any:
    return TestRenderer.render(_page(factory))


def _dispatch(node: Any, event_type: str) -> None:
    node.dispatchEvent(VirtualDOMEvent(event_type, bubbles=True, cancelable=True))


def _click(node: Any) -> None:
    _dispatch(node, "click")


def _flush(result: Any) -> None:
    run_sync(result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())


def _root(body: Any) -> Any:
    for node in _find_all(body, lambda n: True):
        state = node.getAttribute("data-state") if hasattr(node, "getAttribute") else None
        classes = node.getAttribute("class") or "" if hasattr(node, "getAttribute") else ""
        if state in {"loading", "error", "empty", "ready"} and "data-editor" in classes:
            return node
    raise AssertionError("expected a DataEditor root element")


def _root_state(body: Any) -> str:
    return _root(body).getAttribute("data-state")


def _headers(body: Any) -> list[str]:
    return [(th.textContent or "").strip() for th in _by_tag(body, "th")]


def _body_rows(body: Any) -> list[Any]:
    tbodies = _by_tag(body, "tbody")
    if tbodies:
        rows: list[Any] = []
        for tbody in tbodies:
            rows.extend(_by_tag(tbody, "tr"))
        return rows
    return [tr for tr in _by_tag(body, "tr") if not _by_tag(tr, "th")]


def _cells(row: Any) -> list[Any]:
    return _by_tag(row, "td")


def _cell(body: Any, row_index: int, col_index: int) -> Any:
    return _cells(_body_rows(body)[row_index])[col_index]


def _cell_control(td: Any) -> Any:
    for tag in ("select", "input", "textarea"):
        controls = _by_tag(td, tag)
        if controls:
            return controls[0]
    buttons = _by_tag(td, "button")
    return buttons[0] if buttons else None


def _edit_text_cell(body: Any, row_index: int, col_index: int, text: str) -> Any:
    td = _cell(body, row_index, col_index)
    control = _cell_control(td)
    assert control is not None, "expected an editable control in the cell"
    control.value = text
    with contextlib.suppress(Exception):
        control.setAttribute("value", text)
    _dispatch(control, "input")
    _dispatch(control, "change")
    return td


def _set_select_cell(body: Any, row_index: int, col_index: int, value: str) -> Any:
    td = _cell(body, row_index, col_index)
    control = _cell_control(td)
    assert control is not None, "expected a select control in the cell"
    control.value = value
    _dispatch(control, "change")
    return td


def _set_bool_cell(body: Any, row_index: int, col_index: int, desired: bool) -> Any:
    td = _cell(body, row_index, col_index)
    inputs = _by_tag(td, "input")
    checkbox = next(
        (node for node in inputs if (node.getAttribute("type") or "").lower() == "checkbox"),
        None,
    )
    if checkbox is not None:
        checkbox.checked = desired
        _dispatch(checkbox, "change")
        return td
    control = _cell_control(td)
    assert control is not None, "expected a bool editor control in the cell"
    if (control.getAttribute("type") or "").lower() == "checkbox":
        control.checked = desired
        _dispatch(control, "change")
    elif getattr(control, "nodeName", "").upper() == "SELECT":
        control.value = "true" if desired else "false"
        _dispatch(control, "change")
    elif getattr(control, "nodeName", "").upper() == "BUTTON":
        _click(control)
    else:
        control.value = "true" if desired else "false"
        _dispatch(control, "input")
        _dispatch(control, "change")
    return td


def _make_query_result(
    *,
    data: Any = None,
    error: Any = None,
    state: Any = None,
    is_fetching: bool = False,
    is_stale: bool = False,
) -> tuple[Any, list[str]]:
    calls: list[str] = []

    async def refetch() -> Any:
        calls.append("refetch")
        return data

    query_result = cast("Any", QueryResult)(
        data=Signal(data),
        error=Signal(error),
        state=Signal(state if state is not None else AsyncState.SUCCESS),
        is_fetching=Signal(is_fetching),
        is_stale=Signal(is_stale),
        from_cache=Signal(False),
        refetch_fn=refetch,
    )
    return query_result, calls


def _make_fake_query_result(
    *,
    data: Any = None,
    error: Any = None,
    loading: bool = False,
    fetching: bool = False,
    stale: bool = False,
) -> tuple[Any, list[str]]:
    calls: list[str] = []

    async def refetch() -> Any:
        calls.append("refetch")
        return data

    query_result: Any = SimpleNamespace(
        data=Signal(data),
        error=Signal(error),
        state=Signal(AsyncState.SUCCESS),
        is_loading=Signal(loading),
        is_fetching=Signal(fetching),
        is_stale=Signal(stale),
        refetch=refetch,
    )
    return query_result, calls


def _editor_components() -> list[Any]:
    from webcompy.ui import DataEditor as ThemedDataEditor
    from webcompy.ui.headless import DataEditor as HeadlessDataEditor

    return [HeadlessDataEditor, ThemedDataEditor]


def test_editor_column_config_total_false_fields_and_identity() -> None:
    import webcompy.ui as ui_ns
    import webcompy.ui.components as components_ns
    import webcompy.ui.headless as headless_ns

    assert ui_ns.EditorColumnConfig is components_ns.EditorColumnConfig
    assert ui_ns.EditorColumnConfig is headless_ns.EditorColumnConfig
    assert headless_ns.EditorColumnConfig.__total__ is False
    annotations = getattr(headless_ns.EditorColumnConfig, "__annotations__", {})
    assert set(annotations) == {
        "key",
        "label",
        "sortable",
        "filterable",
        "formatter",
        "align",
        "editable",
        "editor_type",
        "options",
        "default_value",
    }
    assert "DataEditor" in ui_ns.__all__
    assert "DataEditorProps" in ui_ns.__all__
    assert "EditorColumnConfig" in ui_ns.__all__
    assert "DataEditor" in components_ns.__all__
    assert "DataEditor" in headless_ns.__all__
    assert ui_ns.DataEditor is components_ns.DataEditor
    assert ui_ns.DataEditor is not headless_ns.DataEditor
    assert ui_ns.DataEditorProps is components_ns.DataEditorProps
    assert headless_ns.DataEditor.custom_element_name == "headless-data-editor"
    assert components_ns.DataEditor.custom_element_name == "webcompy-data-editor"
    assert ui_ns.DataEditor.custom_element_name == "webcompy-data-editor"


def test_dual_binding_field_and_value_none_raises_webcompy_exception() -> None:
    from webcompy.exception import WebComPyException

    field = use_field(cast("Any", Signal([{"name": "Alice"}])))
    for component in _editor_components():
        with pytest.raises(WebComPyException), _render(_element(component, {"field": field, "value": None})):
            pass
        with (
            pytest.raises(WebComPyException),
            _render(_element(component, {"field": field, "value": [{"name": "Bob"}]})),
        ):
            pass


def test_bare_on_change_raises_webcompy_exception() -> None:
    from webcompy.exception import WebComPyException

    for component in _editor_components():
        with pytest.raises(WebComPyException), _render(_element(component, {"on_change": lambda _rows: None})):
            pass


def test_value_none_with_on_change_renders_empty() -> None:
    changes: list[Any] = []
    with _render(_element(_editor_components()[0], {"value": None, "on_change": changes.append})) as result:
        assert result.body_node is not None
        assert _root_state(result.body_node) == "empty"
        assert changes == []


def test_bad_columns_raise_type_error() -> None:
    for bad_columns in (123, "abc", b"abc", [123], [{"key": "name"}, 123]):
        with (
            pytest.raises(TypeError),
            _render(_element(_editor_components()[0], {"value": [{"name": "Alice"}], "columns": bad_columns})),
        ):
            pass


def test_columnconfig_dataclass_instances_are_editable_text_columns() -> None:
    from webcompy.ui.headless import ColumnConfig, DataEditor

    rows_sig: Signal[Any] = Signal([{"name": "Alice"}])
    changes: list[Any] = []
    props: dict[str, Any] = {
        "value": rows_sig,
        "columns": [ColumnConfig(key="name")],
        "on_change": changes.append,
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        assert _headers(body) == ["name"]
        _edit_text_cell(body, 0, 0, "Alicia")
        assert changes[-1] == [{"name": "Alicia"}]
        assert rows_sig.value == [{"name": "Alicia"}]


def test_select_options_missing_empty_or_non_sequence_raise_value_error() -> None:
    bad_columns: list[Any] = [
        [{"key": "color", "editor_type": "select"}],
        [{"key": "color", "editor_type": "select", "options": []}],
        [{"key": "color", "editor_type": "select", "options": 123}],
        [{"key": "color", "editor_type": "select", "options": "abc"}],
        [{"key": "color", "editor_type": "select", "options": b"abc"}],
        [{"key": "color", "editor_type": "select", "options": bytearray(b"abc")}],
        [{"key": "color", "editor_type": "select", "options": memoryview(b"abc")}],
    ]
    for columns in bad_columns:
        with (
            pytest.raises(ValueError),
            _render(_element(_editor_components()[0], {"value": [{"color": "red"}], "columns": columns})),
        ):
            pass


def test_select_options_non_mapping_non_str_entry_raises_type_error() -> None:
    for options in ([123], [{"value": "red", "label": "Red"}, 123]):
        columns: dict[str, Any] = {
            "value": [{"color": "red"}],
            "columns": [{"key": "color", "editor_type": "select", "options": options}],
        }
        with pytest.raises(TypeError), _render(_element(_editor_components()[0], columns)):
            pass


def test_bad_row_key_raises_type_error() -> None:
    with (
        pytest.raises(TypeError),
        _render(_element(_editor_components()[0], {"value": [{"name": "Alice"}], "row_key": 123})),
    ):
        pass


def test_bad_editor_type_and_num_rows_raise_value_error() -> None:
    with (
        pytest.raises(ValueError),
        _render(
            _element(
                _editor_components()[0],
                {"value": [{"name": "Alice"}], "columns": [{"key": "name", "editor_type": "x"}]},
            )
        ),
    ):
        pass
    with (
        pytest.raises(ValueError),
        _render(_element(_editor_components()[0], {"value": [{"name": "Alice"}], "num_rows": "x"})),
    ):
        pass


def test_sync_invalid_values_raise_type_error() -> None:
    bad_values: list[Any] = [
        "abc",
        b"x",
        bytearray(b"x"),
        memoryview(b"x"),
        {"a": 1},
        [1, 2, 3],
        123,
        Signal("abc"),
        Signal([1, 2, 3]),
    ]
    for bad in bad_values:
        with pytest.raises(TypeError), _render(_element(_editor_components()[0], {"value": bad})):
            pass
    bad_field = use_field(cast("Any", Signal("abc")))
    with pytest.raises(TypeError), _render(_element(_editor_components()[0], {"field": bad_field})):
        pass


def test_non_writable_signalbase_read_only_staging() -> None:
    from webcompy.ui.headless import DataEditor

    backing: Signal[Any] = Signal([{"name": "Alice"}])
    computed = Computed(lambda: backing.value)
    reactive_list = ReactiveList([{"name": "Carol"}])
    readonly_sig = readonly(Signal([{"name": "Dave"}]))
    cases: list[tuple[Any, list[dict[str, Any]], str]] = [
        (computed, [{"name": "Alice"}], "Alicia"),
        (reactive_list, [{"name": "Carol"}], "Carolina"),
        (readonly_sig, [{"name": "Dave"}], "Davina"),
    ]
    for source, original, edited in cases:
        changes: list[Any] = []
        props: dict[str, Any] = {"value": source, "on_change": changes.append}
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _headers(body) == ["name"]
            _edit_text_cell(body, 0, 0, edited)
            assert changes[-1] == [{"name": edited}]
            assert source.value == original
            assert changes[-1] is not source.value


def test_invalid_number_sets_parse_error_and_fix_clears_it() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"score": 1}])
    field = use_field(rows_sig)
    changes: list[Any] = []
    props: dict[str, Any] = {
        "field": field,
        "columns": [{"key": "score", "editor_type": "number"}],
        "on_change": changes.append,
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "abc")
        assert field._parse_error.value is not None
        assert field.errors.value
        assert field.invalid.value is True
        assert rows_sig.value == [{"score": 1}]
        assert changes == []
        assert _cell(body, 0, 0).getAttribute("data-state") == "invalid"

        _edit_text_cell(body, 0, 0, "2")
        assert field._parse_error.value is None
        assert field.errors.value == []
        assert field.invalid.value is False
        assert rows_sig.value == [{"score": 2}]
        assert isinstance(rows_sig.value[0]["score"], int)
        assert _cell(body, 0, 0).getAttribute("data-state") is None


def test_last_emitted_snapshot_identity_guard_sibling_mutation_and_replacement() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    replaced = [False]

    def sibling(_value: Any = None) -> None:
        if replaced[0]:
            return
        if rows_sig.value != [{"name": "Alicia"}]:
            return
        replaced[0] = True
        rows_sig.value = [{"name": "Carol"}]

    props: dict[str, Any] = {
        "value": rows_sig,
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        rows_sig.on_after_updating(sibling)
        _edit_text_cell(body, 0, 0, "Alicia")
        _flush(result)
        assert replaced[0] is True
        assert rows_sig.value == [{"name": "Carol"}]
        empty_diffs = [d for d in diffs if d == {"added": [], "edited": {}, "deleted": []}]
        assert len(empty_diffs) == 1

    mut_sig: Signal[Any] = Signal([{"name": "Alice"}])
    mut_changes: list[Any] = []
    mut_diffs: list[Any] = []
    mutated = [False]

    def mutating_sibling(_value: Any = None) -> None:
        if mutated[0]:
            return
        mutated[0] = True
        mut_sig.value[0]["name"] = "Tampered"

    mut_props: dict[str, Any] = {
        "value": mut_sig,
        "on_change": mut_changes.append,
        "on_diff": mut_diffs.append,
    }
    with _render(_element(DataEditor, mut_props)) as result:
        body = result.body_node
        assert body is not None
        mut_sig.on_after_updating(mutating_sibling)
        _edit_text_cell(body, 0, 0, "Alicia")
        _flush(result)
        assert mutated[0] is True
        assert mut_changes[-1] == [{"name": "Alicia"}]
        assert [d for d in mut_diffs if d == {"added": [], "edited": {}, "deleted": []}] == []


def test_restore_prior_emitted_snapshot_is_external_replacement() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": rows_sig,
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        emitted_snapshot = rows_sig.value
        assert emitted_snapshot == [{"name": "Alicia"}]

        rows_sig.value = [{"name": "Carol"}]
        _flush(result)
        assert (body.textContent or "").find("Carol") >= 0

        _edit_text_cell(body, 0, 0, "Dave")
        assert rows_sig.value == [{"name": "Dave"}]
        change_count = len(changes)
        diff_count = len(diffs)

        rows_sig.value = emitted_snapshot
        _flush(result)
        assert rows_sig.value == [{"name": "Alicia"}]
        assert "Alicia" in (body.textContent or "")
        assert len(changes) == change_count
        assert len(diffs) > diff_count
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}


def test_live_invalid_external_value_clears_parse_error_and_reports_once() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"score": 1}])
    field = use_field(rows_sig)
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": field,
        "columns": [{"key": "score", "editor_type": "number"}],
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            _edit_text_cell(body, 0, 0, "2")
            _edit_text_cell(body, 0, 0, "abc")
            assert field._parse_error.value is not None
            change_count = len(changes)
            app_ctx.errors.clear()

            rows_sig.value = cast("Any", "bad")
            _flush(result)

            type_errors = [e for e in app_ctx.errors if isinstance(e, TypeError)]
            assert len(type_errors) == 1
            assert field._parse_error.value is None
            assert _root_state(body) == "empty"
            assert len(changes) == change_count
            assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
    finally:
        _active_app_context.reset(token)
