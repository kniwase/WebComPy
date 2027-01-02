"""Unit tests for DataEditor stubs, validation, and snapshot identity guard."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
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
        assert _by_tag(body, "input")[0].getAttribute("value") == "Carol"

        _edit_text_cell(body, 0, 0, "Dave")
        assert rows_sig.value == [{"name": "Dave"}]
        change_count = len(changes)
        diff_count = len(diffs)

        rows_sig.value = emitted_snapshot
        _flush(result)
        assert rows_sig.value == [{"name": "Alicia"}]
        assert _by_tag(body, "input")[0].getAttribute("value") == "Alicia"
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


def _find_button(body: Any, label: str, row_index: int | None = None) -> Any:
    scope = _body_rows(body)[row_index] if row_index is not None else body
    for node in _by_tag(scope, "button"):
        text = (node.textContent or "").strip().lower()
        aria_label = (node.getAttribute("aria-label") or "").lower() if hasattr(node, "getAttribute") else ""
        if label.lower() in text or label.lower() in aria_label:
            return node
    raise AssertionError(f"expected a {label!r} button")


def test_direct_parse_error_invalid_edit_manual_revert_and_row_delete_clearing() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"score": 1}])
    field = use_field(rows_sig)
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": field,
        "columns": [{"key": "score", "editor_type": "number"}],
        "num_rows": "dynamic",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "abc")
        assert field._parse_error.value is not None
        assert field.invalid.value is True
        assert changes == []
        assert diffs == []

        _edit_text_cell(body, 0, 0, "1")
        assert field._parse_error.value is None
        assert field.invalid.value is False
        assert changes == []
        assert diffs == []

        _edit_text_cell(body, 0, 0, "xyz")
        assert field._parse_error.value is not None
        _click(_find_button(body, "delete", 0))
        assert field._parse_error.value is None
        assert field.invalid.value is False
        assert rows_sig.value == []
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": [0]}


def test_direct_parse_error_two_row_invalid_delete_keeps_error_until_zero_remain() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"score": 1}, {"score": 2}])
    field = use_field(rows_sig)
    props: dict[str, Any] = {
        "field": field,
        "columns": [{"key": "score", "editor_type": "number"}],
        "num_rows": "dynamic",
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "abc")
        _edit_text_cell(body, 1, 0, "xyz")
        assert field._parse_error.value is not None
        assert _cell(body, 0, 0).getAttribute("data-state") == "invalid"
        assert _cell(body, 1, 0).getAttribute("data-state") == "invalid"

        _click(_find_button(body, "delete", 0))
        assert field._parse_error.value is not None
        assert field.invalid.value is True
        assert len(_body_rows(body)) == 1
        assert _cell(body, 0, 0).getAttribute("data-state") == "invalid"

        _click(_find_button(body, "delete", 0))
        assert field._parse_error.value is None
        assert field.invalid.value is False
        assert rows_sig.value == []


def test_initial_row_key_value_errors() -> None:
    from webcompy.ui.headless import DataEditor

    def raising_key_error(row: dict[str, Any]) -> Any:
        return row["missing"]

    def raising_attribute_error(row: dict[str, Any]) -> Any:
        raise AttributeError("missing attribute")

    def raising_type_error(row: dict[str, Any]) -> Any:
        return row["id"] + {}

    cases: list[tuple[list[dict[str, Any]], Any]] = [
        ([{"id": 1}, {"id": 1}], "id"),
        ([{"id": 1}, {"name": "Alice"}], "id"),
        ([{"id": None}], "id"),
        ([{"id": [1]}], "id"),
        ([{"id": {"a": 1}}], "id"),
        ([{"name": "Alice"}], raising_key_error),
        ([{"name": "Alice"}], raising_attribute_error),
        ([{"id": 1}], raising_type_error),
        ([{"id": 1}], lambda _row: None),
        ([{"id": 1}], lambda _row: [1]),
    ]
    for rows, row_key in cases:
        props: dict[str, Any] = {"value": rows, "row_key": row_key}
        with pytest.raises(ValueError), _render(_element(DataEditor, props)):
            pass


def test_dynamic_row_key_validator_blocks_apply_on_duplicate_and_empty() -> None:
    from webcompy.ui.headless import DataEditor, ParameterFormController

    original_rows: list[dict[str, Any]] = [{"id": "a", "name": "Alice"}]
    committed_sig: Signal[Any] = Signal(original_rows)

    def validate_rows(rows: Any) -> str | None:
        if not isinstance(rows, list):
            return "rows must be a list"
        seen: list[Any] = []
        for row in rows:
            row_id = row.get("id") if isinstance(row, dict) else None
            if row_id is None or row_id == "":
                return "duplicate or empty row_key"
            try:
                hash(row_id)
            except TypeError:
                return "duplicate or empty row_key"
            if row_id in seen:
                return "duplicate or empty row_key"
            seen.append(row_id)
        return None

    committed_field = use_field(committed_sig, validators=[validate_rows])
    applied: list[Any] = []
    controller = ParameterFormController({"rows": committed_field}, on_apply=applied.append)
    draft = cast("Any", controller.drafts["rows"])
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": draft,
        "columns": [{"key": "id"}, {"key": "name"}],
        "row_key": "id",
        "num_rows": "dynamic",
        "on_diff": diffs.append,
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _click(_find_button(body, "add"))
        assert draft.value.value == [{"id": "a", "name": "Alice"}, {"id": "", "name": ""}]
        assert draft.errors.value
        controller.apply()
        assert committed_sig.value == original_rows
        assert committed_sig.value is original_rows
        assert applied == []

        _edit_text_cell(body, 1, 0, "a")
        assert draft.errors.value
        controller.apply()
        assert committed_sig.value == original_rows
        assert applied == []

        _edit_text_cell(body, 1, 0, "b")
        assert draft.errors.value == []
        controller.apply()
        assert committed_sig.value == [{"id": "a", "name": "Alice"}, {"id": "b", "name": ""}]
        assert len(applied) == 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}


def test_live_rebaseline_post_apply_duplicate_clears_parse_error_and_rows() -> None:
    from webcompy.ui.headless import DataEditor, ParameterFormController

    committed_sig: Signal[Any] = Signal([{"id": "a", "name": "Alice"}, {"id": "b", "name": "Bob"}])
    committed_field = use_field(committed_sig)
    applied: list[Any] = []
    controller = ParameterFormController({"rows": committed_field}, on_apply=applied.append)
    draft = cast("Any", controller.drafts["rows"])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": draft,
        "row_key": "id",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _headers(body) == ["id", "name"]
            _edit_text_cell(body, 0, 0, "b")
            assert draft._parse_error.value is None
            assert diffs[-1] == {"added": [], "edited": {"a": {"id": "b"}}, "deleted": []}
            change_count = len(changes)
            diff_count = len(diffs)
            app_ctx.errors.clear()

            controller.apply()
            _flush(result)

            assert committed_sig.value == [{"id": "b", "name": "Alice"}, {"id": "b", "name": "Bob"}]
            assert len(applied) == 1
            value_errors = [e for e in app_ctx.errors if isinstance(e, ValueError)]
            assert len(value_errors) == 1
            assert draft._parse_error.value is None
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert _body_rows(body) == []
            assert len(changes) == change_count
            assert len(diffs) == diff_count + 1
            assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}

            draft.value.value = [{"id": "x", "name": "Carol"}]
            _flush(result)
            assert _headers(body) == ["id", "name"]
            assert [node.getAttribute("value") for node in _by_tag(body, "input")] == ["x", "Carol"]
    finally:
        _active_app_context.reset(token)


def test_live_rebaseline_ready_reset_token_qr_duplicate_clears_to_empty() -> None:
    from webcompy.ui.headless import DataEditor

    query_result, _calls = _make_fake_query_result(data=[{"id": "a", "name": "Alice"}])
    reset_token: Signal[Any] = Signal(0)
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": query_result,
        "row_key": "id",
        "reset_token": reset_token,
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            _edit_text_cell(body, 0, 1, "Alicia")
            app_ctx.errors.clear()
            query_result.data.value = [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]
            _flush(result)
            assert [e for e in app_ctx.errors if isinstance(e, ValueError)] == []
            assert [
                node.value if getattr(node, "value", None) is not None else node.getAttribute("value")
                for node in _by_tag(body, "input")
            ] == ["a", "Alicia"]

            change_count = len(changes)
            diff_count = len(diffs)
            reset_token.value = 1
            _flush(result)

            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert _body_rows(body) == []
            assert len(changes) == change_count
            assert len(diffs) == diff_count + 1
            assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
            assert query_result.data.value == [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]
    finally:
        _active_app_context.reset(token)


def test_live_rebaseline_clean_qr_duplicate_and_error_clearing_clears_to_empty() -> None:
    from webcompy.ui.headless import DataEditor

    query_result, _calls = _make_fake_query_result(data=[{"id": "a", "name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": query_result,
        "row_key": "id",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _headers(body) == ["id", "name"]
            query_result.data.value = [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]
            _flush(result)
            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert changes == []
            assert diffs == []

            query_result.data.value = [{"id": "z", "other": "Carol"}]
            _flush(result)
            assert _headers(body) == ["id", "other"]
    finally:
        _active_app_context.reset(token)

    error_qr, _error_calls = _make_fake_query_result(
        data=[{"id": "a", "name": "Alice"}],
        error=RuntimeError("boom"),
    )
    error_changes: list[Any] = []
    error_diffs: list[Any] = []
    error_props: dict[str, Any] = {
        "value": error_qr,
        "row_key": "id",
        "on_change": error_changes.append,
        "on_diff": error_diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, error_props)) as result:
            body = result.body_node
            assert body is not None
            assert _root_state(body) == "error"
            error_qr.data.value = [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]
            _flush(result)
            assert [e for e in app_ctx.errors if isinstance(e, ValueError)] == []
            error_qr.error.value = None
            _flush(result)
            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert error_changes == []
            assert error_diffs == []
    finally:
        _active_app_context.reset(token)


def test_live_rebaseline_external_signal_clean_and_dirty_duplicate_clears_to_empty() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"id": "a", "name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": rows_sig,
        "row_key": "id",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _headers(body) == ["id", "name"]
            rows_sig.value = [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]
            _flush(result)
            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert changes == []
            assert diffs == []

            app_ctx.errors.clear()
            rows_sig.value = [{"id": "x", "name": "Carol"}]
            _flush(result)
            assert _headers(body) == ["id", "name"]
            _edit_text_cell(body, 0, 1, "Carolina")
            assert diffs[-1] == {"added": [], "edited": {"x": {"name": "Carolina"}}, "deleted": []}
            change_count = len(changes)
            diff_count = len(diffs)
            rows_sig.value = [{"id": "x", "name": "X"}, {"id": "x", "name": "Y"}]
            _flush(result)
            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert _body_rows(body) == []
            assert len(changes) == change_count
            assert len(diffs) == diff_count + 1
            assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
    finally:
        _active_app_context.reset(token)


def test_live_rebaseline_external_field_duplicate_clears_parse_error_clean_and_dirty() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"id": "a", "score": 1}, {"id": "b", "score": 2}])
    field = use_field(rows_sig)
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": field,
        "columns": [{"key": "id"}, {"key": "score", "editor_type": "number"}],
        "row_key": "id",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            _edit_text_cell(body, 0, 1, "10")
            _edit_text_cell(body, 0, 1, "abc")
            assert field._parse_error.value is not None
            change_count = len(changes)
            diff_count = len(diffs)
            rows_sig.value = [{"id": "a", "score": 1}, {"id": "a", "score": 2}]
            _flush(result)
            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert field._parse_error.value is None
            assert field.invalid.value is False
            assert field.errors.value == []
            assert _root_state(body) == "empty"
            assert len(changes) == change_count
            assert len(diffs) == diff_count + 1
            assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}

            app_ctx.errors.clear()
            rows_sig.value = [{"id": "z", "score": 9, "extra": "X"}]
            _flush(result)
            assert _headers(body) == ["id", "score"]

            diff_count = len(diffs)
            rows_sig.value = [{"id": "z", "score": 9}, {"id": "z", "score": 10}]
            _flush(result)
            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert field._parse_error.value is None
            assert _root_state(body) == "empty"
            assert len(diffs) == diff_count

            rows_sig.value = [{"id": "z", "score": 9, "extra": "X"}]
            _flush(result)
            assert _headers(body) == ["id", "score"]
    finally:
        _active_app_context.reset(token)


def test_data_editor_input_void_elements_have_no_text_children() -> None:
    from webcompy.ui.headless import DataEditor

    props: dict[str, Any] = {
        "value": [{"name": "Alice", "score": 30, "active": True}],
        "columns": [
            {"key": "name", "editor_type": "text"},
            {"key": "score", "editor_type": "number"},
            {"key": "active", "editor_type": "bool"},
        ],
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        inputs = _by_tag(body, "input")
        assert len(inputs) == 3
        for node in inputs:
            assert node.childNodes.length == 0


def test_data_editor_added_row_preserves_initial_int_mode_after_float_edit() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([])
    props: dict[str, Any] = {
        "value": rows_sig,
        "columns": [{"key": "count", "editor_type": "number"}],
        "num_rows": "dynamic",
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _click(_find_button(body, "add"))
        _flush(result)
        assert rows_sig.value == [{"count": 0}]
        _edit_text_cell(body, 0, 0, "1.5")
        assert rows_sig.value == [{"count": 1.5}]
        assert type(rows_sig.value[0]["count"]) is float
        _edit_text_cell(body, 0, 0, "7")
        assert rows_sig.value == [{"count": 7}]
        assert type(rows_sig.value[0]["count"]) is int


def test_data_editor_empty_queryresult_add_row_transitions_to_ready() -> None:
    from webcompy.ui.headless import DataEditor

    for initial_data in ([], None):
        qr, _calls = _make_fake_query_result(data=initial_data)
        diffs: list[Any] = []
        props: dict[str, Any] = {
            "value": qr,
            "columns": [{"key": "name"}],
            "num_rows": "dynamic",
            "on_diff": diffs.append,
        }
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _root_state(body) == "empty"
            _click(_find_button(body, "add"))
            _flush(result)
            assert _root_state(body) == "ready"
            assert len(_body_rows(body)) == 1
            assert len(_by_tag(body, "input")) == 1
            assert diffs[-1] == {"added": [{"name": ""}], "edited": {}, "deleted": []}
            _click(_find_button(body, "delete", 0))
            _flush(result)
            assert _root_state(body) == "empty"


def test_data_editor_on_diff_rebaseline_skips_stale_on_change() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"name": "Alice"}])
    changes: list[Any] = []

    def _on_diff(_diff: dict[str, Any]) -> None:
        if _diff["edited"]:
            rows_sig.value = [{"name": "External"}]

    props: dict[str, Any] = {
        "value": rows_sig,
        "on_diff": _on_diff,
        "on_change": changes.append,
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        _flush(result)
        assert rows_sig.value == [{"name": "External"}]
        assert changes == []


def test_data_editor_fail_closed_queryresult_add_row_transitions_to_ready() -> None:
    from webcompy.ui.headless import DataEditor

    qr, _calls = _make_fake_query_result(data=[{"name": "Alice"}])
    props: dict[str, Any] = {
        "value": qr,
        "columns": [{"key": "name"}],
        "num_rows": "dynamic",
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            qr.data.value = "bad"
            _flush(result)
            assert _root_state(body) == "empty"
            _click(_find_button(body, "add"))
            _flush(result)
            assert _root_state(body) == "ready"
            assert len(_body_rows(body)) == 1
            assert len(_by_tag(body, "input")) == 1
            _click(_find_button(body, "delete", 0))
            _flush(result)
            assert _root_state(body) == "empty"
    finally:
        _active_app_context.reset(token)


def _count_consumers(signal_node: Any) -> int:
    count = 0
    edge = signal_node.consumers
    while edge is not None:
        count += 1
        edge = edge.next_consumer
    return count


def test_data_editor_keyed_repeat_preserves_dom_nodes_across_inline_edits() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal(
        [
            {"id": "a", "name": "Alice", "score": 10},
            {"id": "b", "name": "Bob", "score": 20},
        ]
    )
    props: dict[str, Any] = {
        "value": rows_sig,
        "row_key": "id",
        "columns": [
            {"key": "name", "editor_type": "text"},
            {"key": "score", "editor_type": "number"},
        ],
        "num_rows": "dynamic",
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        tr0 = _body_rows(body)[0]
        tr1 = _body_rows(body)[1]
        td0_name = _cell(body, 0, 0)
        td0_score = _cell(body, 0, 1)
        input0_name = _cell_control(td0_name)
        input0_score = _cell_control(td0_score)
        input1_name = _cell_control(_cell(body, 1, 0))

        _edit_text_cell(body, 0, 0, "Alicia")
        _flush(result)
        _edit_text_cell(body, 0, 0, "Alice!")
        _flush(result)
        assert _body_rows(body)[0] is tr0
        assert _body_rows(body)[1] is tr1
        assert _cell(body, 0, 0) is td0_name
        assert _cell_control(_cell(body, 0, 0)) is input0_name
        assert _cell_control(_cell(body, 1, 0)) is input1_name
        assert input0_name.value == "Alice!"

        _edit_text_cell(body, 0, 1, "-")
        _flush(result)
        assert _body_rows(body)[0] is tr0
        assert _cell(body, 0, 1) is td0_score
        assert _cell_control(_cell(body, 0, 1)) is input0_score
        assert td0_score.getAttribute("data-state") == "invalid"
        assert input0_score.value == "-"

        _edit_text_cell(body, 0, 1, "-5")
        _flush(result)
        assert _body_rows(body)[0] is tr0
        assert _cell(body, 0, 1) is td0_score
        assert _cell_control(_cell(body, 0, 1)) is input0_score
        assert td0_score.getAttribute("data-state") is None
        assert input0_score.value == "-5"

        _click(_find_button(body, "add"))
        _flush(result)
        assert len(_body_rows(body)) == 3
        assert _body_rows(body)[0] is tr0
        assert _body_rows(body)[1] is tr1
        assert _cell_control(_cell(body, 0, 0)) is input0_name
        assert _cell_control(_cell(body, 1, 0)) is input1_name

        _click(_find_button(body, "delete", 1))
        _flush(result)
        assert len(_body_rows(body)) == 2
        assert _body_rows(body)[0] is tr0
        assert _cell_control(_cell(body, 0, 0)) is input0_name

    inferred_sig: Signal[Any] = Signal([{"id": "a", "name": "Alice"}])
    with _render(_element(DataEditor, {"value": inferred_sig, "row_key": "id"})) as result:
        body = result.body_node
        assert body is not None
        assert _headers(body) == ["id", "name"]
        old_tr0 = _body_rows(body)[0]
        inferred_sig.value = [{"id": "a", "label": "Alpha", "extra": "x"}]
        _flush(result)
        assert _headers(body) == ["id", "label", "extra"]
        new_tr0 = _body_rows(body)[0]
        assert new_tr0 is not old_tr0
        assert [
            node.value if getattr(node, "value", None) is not None else node.getAttribute("value")
            for node in _by_tag(new_tr0, "input")
        ] == ["a", "Alpha", "x"]


def test_data_editor_keyed_repeat_cleans_up_cell_computeds_on_delete_and_rebaseline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.ui.headless import DataEditor, _data_editor

    captured: dict[str, Any] = {}
    real_use_state = _data_editor.use_state

    def _spy_use_state(name: str, factory: Any) -> Any:
        sig = real_use_state(name, factory)
        if name == "data-editor-invalid":
            captured["invalid"] = sig
        return sig

    monkeypatch.setattr(_data_editor, "use_state", _spy_use_state)
    rows_sig: Signal[Any] = Signal(
        [
            {"id": "a", "name": "Alice", "score": 10},
            {"id": "b", "name": "Bob", "score": 20},
        ]
    )
    props: dict[str, Any] = {
        "value": rows_sig,
        "row_key": "id",
        "columns": [
            {"key": "name", "editor_type": "text"},
            {"key": "score", "editor_type": "number"},
        ],
        "num_rows": "dynamic",
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        invalid_sig = captured["invalid"]
        assert _count_consumers(invalid_sig) == 4

        for _ in range(5):
            _click(_find_button(body, "add"))
            _flush(result)
            assert _count_consumers(invalid_sig) == 6
            _click(_find_button(body, "delete", 2))
            _flush(result)
            assert _count_consumers(invalid_sig) == 4

        for count in (3, 1, 2, 4, 2):
            rows_sig.value = [{"id": f"r{i}", "name": f"N{i}", "score": i} for i in range(count)]
            _flush(result)
            assert _count_consumers(invalid_sig) == count * 2

        result._instance._remove_element()

    assert _count_consumers(captured["invalid"]) == 0


class _SciNdarray:
    """Fake NumPy-like ``ndarray`` exposing ``ndim``, ``shape`` and ``tolist``."""

    def __init__(self, data: Any, *, ndim: int, shape: tuple[int, ...]) -> None:
        self._data = data
        self.ndim = ndim
        self.shape = shape
        self.dtype = "float64"

    def tolist(self) -> Any:
        """Return the nested Python payload."""
        return self._data

    def __len__(self) -> int:
        """Return the length of the first axis."""
        return int(self.shape[0]) if self.shape else 0

    def __iter__(self) -> Iterator[Any]:
        """Iterate over the first axis."""
        if self.ndim == 0:
            return iter(())
        return iter(self.tolist())

    def __getitem__(self, index: Any) -> Any:
        """Index into the nested payload."""
        return self.tolist()[index]


class _SciPyArrowTable:
    """Fake PyArrow ``Table``/``RecordBatch`` with ``to_pylist`` and ``column_names``."""

    def __init__(self, rows: list[dict[str, Any]], column_names: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.column_names = list(column_names)
        self.slice_calls: list[tuple[int, int | None]] = []

    def to_pylist(self) -> list[dict[str, Any]]:
        """Return row dictionaries."""
        return [dict(row) for row in self._rows]

    def slice(self, offset: int = 0, length: int | None = None) -> _SciPyArrowTable:
        """Record the slice and return a sliced copy."""
        self.slice_calls.append((offset, length))
        end = None if length is None else offset + length
        return _SciPyArrowTable(self._rows[offset:end], self.column_names)


class _SciArrowTableBytes:
    """Fake ``ArrowTableBytes`` wrapper with ``to_pyarrow()`` and bytes ``data``."""

    def __init__(self, table: _SciPyArrowTable) -> None:
        self.data = b"fake-arrow-ipc-bytes"
        self._table = table

    def to_pyarrow(self) -> _SciPyArrowTable:
        """Return the wrapped fake PyArrow table."""
        return self._table


class _SciPolarsFrame:
    """Fake polars ``DataFrame`` with ``to_dicts()``, ``columns`` and ``head``."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.columns = list(columns)
        self.head_calls: list[int] = []

    def to_dicts(self) -> list[dict[str, Any]]:
        """Return row dictionaries."""
        return [dict(row) for row in self._rows]

    def head(self, n: int = 5) -> _SciPolarsFrame:
        """Record the call and return a truncated copy."""
        self.head_calls.append(n)
        return _SciPolarsFrame(self._rows[:n], self.columns)


class _SciPandasIloc:
    """Fake pandas ``iloc`` indexer recording slice accesses on its parent frame."""

    def __init__(self, parent: _SciPandasFrame) -> None:
        self._parent = parent

    def __getitem__(self, index: Any) -> _SciPandasFrame:
        """Record the slice and return a sliced frame copy."""
        self._parent.iloc_slices.append(index)
        return _SciPandasFrame(self._parent._rows[index], self._parent.columns)


class _SciPandasFrame:
    """Fake pandas ``DataFrame`` with ``to_dict(orient=...)``, ``columns`` and ``iterrows``/``dtypes``."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.columns = list(columns)
        self.head_calls: list[int] = []
        self.iloc_slices: list[Any] = []

    @property
    def dtypes(self) -> dict[str, str]:
        """Return a fake dtype mapping."""
        return {name: "int64" for name in self.columns}

    def iterrows(self) -> Iterator[tuple[int, dict[str, Any]]]:
        """Yield ``(index, row)`` pairs."""
        for index, row in enumerate(self._rows):
            yield index, dict(row)

    def to_dict(self, orient: str = "dict") -> Any:
        """Return records or a columnar mapping depending on ``orient``."""
        if orient == "records":
            return [dict(row) for row in self._rows]
        return {name: [row.get(name) for row in self._rows] for name in self.columns}

    def head(self, n: int = 5) -> _SciPandasFrame:
        """Record the call and return a truncated copy."""
        self.head_calls.append(n)
        return _SciPandasFrame(self._rows[:n], self.columns)

    @property
    def iloc(self) -> _SciPandasIloc:
        """Return the fake ``iloc`` indexer."""
        return _SciPandasIloc(self)


def _sci_pandas_frame(
    rows: list[dict[str, Any]] | None = None,
    columns: list[str] | None = None,
) -> _SciPandasFrame:
    return _SciPandasFrame(
        rows if rows is not None else [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}],
        columns if columns is not None else ["id", "name"],
    )


def _sci_polars_frame(
    rows: list[dict[str, Any]] | None = None,
    columns: list[str] | None = None,
) -> _SciPolarsFrame:
    return _SciPolarsFrame(
        rows if rows is not None else [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}],
        columns if columns is not None else ["id", "name"],
    )


def _sci_pyarrow_table(
    rows: list[dict[str, Any]] | None = None,
    columns: list[str] | None = None,
) -> _SciPyArrowTable:
    return _SciPyArrowTable(
        rows if rows is not None else [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}],
        columns if columns is not None else ["id", "name"],
    )


def _sci_arrow_bytes(table: _SciPyArrowTable | None = None) -> _SciArrowTableBytes:
    return _SciArrowTableBytes(table if table is not None else _sci_pyarrow_table())


def _sci_ndarray_1d(values: list[Any]) -> _SciNdarray:
    return _SciNdarray(list(values), ndim=1, shape=(len(values),))


def _sci_ndarray_2d(rows: list[list[Any]]) -> _SciNdarray:
    width = len(rows[0]) if rows else 0
    return _SciNdarray([list(row) for row in rows], ndim=2, shape=(len(rows), width))


def _sci_ndarray_0d(value: Any = 5) -> _SciNdarray:
    return _SciNdarray(value, ndim=0, shape=())


def _sci_ndarray_3d() -> _SciNdarray:
    return _SciNdarray([[[1]]], ndim=3, shape=(1, 1, 1))


def _sci_control_values(body: Any) -> list[str]:
    values: list[str] = []
    for node in _by_tag(body, "input"):
        raw = node.value if getattr(node, "value", None) is not None else node.getAttribute("value")
        values.append("" if raw is None else str(raw))
    return values


@pytest.mark.spec("REQ-UIEDIT-018")
@pytest.mark.parametrize(
    "data,expected_headers,expected_values",
    [
        pytest.param(_sci_pandas_frame(), ["id", "name"], ["1", "Alice", "2", "Bob"], id="pandas"),
        pytest.param(_sci_polars_frame(), ["id", "name"], ["1", "Alice", "2", "Bob"], id="polars"),
        pytest.param(_sci_pyarrow_table(), ["id", "name"], ["1", "Alice", "2", "Bob"], id="pyarrow"),
        pytest.param(_sci_arrow_bytes(), ["id", "name"], ["1", "Alice", "2", "Bob"], id="arrow-bytes"),
        pytest.param(
            {"id": [1, 2], "name": ["Alice", "Bob"]},
            ["id", "name"],
            ["1", "Alice", "2", "Bob"],
            id="columnar",
        ),
        pytest.param(_sci_ndarray_1d([10, 20]), ["value"], ["10", "20"], id="ndarray-1d"),
        pytest.param(
            _sci_ndarray_2d([[1, 2], [3, 4]]),
            ["col_0", "col_1"],
            ["1", "2", "3", "4"],
            id="ndarray-2d",
        ),
    ],
)
def test_scientific_inputs_render_cleanly(
    data: Any,
    expected_headers: list[str],
    expected_values: list[str],
) -> None:
    from webcompy.ui.headless import DataEditor

    with _render(_element(DataEditor, {"value": data})) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "ready"
        assert _headers(body) == expected_headers
        assert _sci_control_values(body) == expected_values


@pytest.mark.spec("REQ-UIEDIT-018")
@pytest.mark.parametrize(
    "data",
    [
        pytest.param(_sci_pandas_frame(), id="pandas"),
        pytest.param(_sci_polars_frame(), id="polars"),
        pytest.param(_sci_pyarrow_table(), id="pyarrow"),
        pytest.param(_sci_arrow_bytes(), id="arrow-bytes"),
        pytest.param({"id": [1, 2], "name": ["Alice", "Bob"]}, id="columnar"),
    ],
)
def test_scientific_inputs_on_change_emits_list_of_dicts(data: Any) -> None:
    from webcompy.ui.headless import DataEditor

    data_signal: Signal[Any] = Signal(data)
    changes: list[Any] = []
    props: dict[str, Any] = {"value": data_signal, "on_change": changes.append}
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 1, "Alicia")
        assert changes[-1] == [{"id": 1, "name": "Alicia"}, {"id": 2, "name": "Bob"}]
        assert isinstance(changes[-1], list)
        assert all(isinstance(row, dict) for row in changes[-1])


def test_scientific_1d_ndarray_on_change_emits_list_of_dicts() -> None:
    from webcompy.ui.headless import DataEditor

    data_signal: Signal[Any] = Signal(_sci_ndarray_1d([10, 20]))
    changes: list[Any] = []
    props: dict[str, Any] = {"value": data_signal, "on_change": changes.append}
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        assert _headers(body) == ["value"]
        _edit_text_cell(body, 0, 0, "99")
        assert isinstance(changes[-1], list)
        assert len(changes[-1]) == 2
        assert changes[-1][0]["value"] in (99, "99")
        assert changes[-1][1]["value"] in (20, "20")
        assert all(isinstance(row, dict) for row in changes[-1])


def test_scientific_2d_ndarray_on_change_emits_list_of_dicts() -> None:
    from webcompy.ui.headless import DataEditor

    data_signal: Signal[Any] = Signal(_sci_ndarray_2d([[1, 2], [3, 4]]))
    changes: list[Any] = []
    props: dict[str, Any] = {"value": data_signal, "on_change": changes.append}
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        assert _headers(body) == ["col_0", "col_1"]
        _edit_text_cell(body, 1, 1, "99")
        assert isinstance(changes[-1], list)
        assert len(changes[-1]) == 2
        assert changes[-1][1]["col_1"] in (99, "99")
        assert all(isinstance(row, dict) for row in changes[-1])


def test_zero_row_pandas_preserves_headers_and_empty_state() -> None:
    from webcompy.ui.headless import DataEditor

    data_signal: Signal[Any] = Signal(_sci_pandas_frame([], ["id", "name"]))
    with _render(_element(DataEditor, {"value": data_signal})) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "empty"
        assert _headers(body) == ["id", "name"]
        assert _body_rows(body) == []


def test_zero_row_pandas_dynamic_add_row_populated_with_columns() -> None:
    from webcompy.ui.headless import DataEditor

    data_signal: Signal[Any] = Signal(_sci_pandas_frame([], ["id", "name"]))
    changes: list[Any] = []
    props: dict[str, Any] = {"value": data_signal, "num_rows": "dynamic", "on_change": changes.append}
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "empty"
        assert _headers(body) == ["id", "name"]
        _click(_find_button(body, "add"))
        _flush(result)
        assert _root_state(body) == "ready"
        assert _headers(body) == ["id", "name"]
        assert len(_body_rows(body)) == 1
        assert changes[-1] is not None
        assert len(changes[-1]) == 1
        assert set(changes[-1][0]) == {"id", "name"}


def test_zero_row_pandas_static_reset_token_restores_schema_headers() -> None:
    from webcompy.ui.headless import DataEditor

    reset_token: Signal[Any] = Signal(0)
    changes: list[Any] = []
    props: dict[str, Any] = {
        "value": _sci_pandas_frame([], ["id", "name"]),
        "num_rows": "dynamic",
        "reset_token": reset_token,
        "on_change": changes.append,
    }
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "empty"
        assert _headers(body) == ["id", "name"]
        _click(_find_button(body, "add"))
        _flush(result)
        assert len(_body_rows(body)) == 1
        _edit_text_cell(body, 0, 1, "Xavier")
        _click(_find_button(body, "delete", 0))
        _flush(result)
        assert _body_rows(body) == []
        assert _headers(body) == ["id", "name"]
        _click(_find_button(body, "add"))
        _flush(result)
        assert len(_body_rows(body)) == 1
        reset_token.value = 1
        _flush(result)
        assert _root_state(body) == "empty"
        assert _headers(body) == ["id", "name"]
        assert _body_rows(body) == []


def test_empty_columnar_dict_renders_empty_state() -> None:
    from webcompy.ui.headless import DataEditor

    with _render(_element(DataEditor, {"value": {"a": []}})) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "empty"
        assert _headers(body) == ["a"]


def test_query_result_empty_columnar_renders_empty_state() -> None:
    from webcompy.ui.headless import DataEditor

    query_result, _calls = _make_fake_query_result(data={"a": []})
    with _render(_element(DataEditor, {"value": query_result})) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "empty"
        assert _headers(body) == ["a"]


def test_query_result_zero_row_arrow_bytes_renders_empty_state() -> None:
    from webcompy.ui.headless import DataEditor

    empty_table = _sci_pyarrow_table([], ["a", "b"])
    query_result, _calls = _make_fake_query_result(data=_sci_arrow_bytes(empty_table))
    with _render(_element(DataEditor, {"value": query_result})) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "empty"
        assert _headers(body) == ["a", "b"]
        assert _body_rows(body) == []


def test_scientific_max_rows_caps_rows() -> None:
    from webcompy.ui.headless import DataEditor

    rows = [{"id": i, "name": f"Row {i}"} for i in range(4)]
    with _render(_element(DataEditor, {"value": rows, "max_rows": 2})) as result:
        body = result.body_node
        assert body is not None
        assert len(_body_rows(body)) == 2

    pandas_rows = [{"id": i, "name": f"Row {i}"} for i in range(4)]
    pandas_data = _sci_pandas_frame(pandas_rows, ["id", "name"])
    with _render(_element(DataEditor, {"value": pandas_data, "max_rows": 2})) as result:
        body = result.body_node
        assert body is not None
        assert len(_body_rows(body)) == 2


def test_scientific_max_rows_true_raises_type_error() -> None:
    from webcompy.ui.headless import DataEditor

    with pytest.raises(TypeError), _render(_element(DataEditor, {"value": [{"id": 1}], "max_rows": True})):
        pass


def test_scientific_max_rows_negative_raises_value_error() -> None:
    from webcompy.ui.headless import DataEditor

    with pytest.raises(ValueError), _render(_element(DataEditor, {"value": [{"id": 1}], "max_rows": -1})):
        pass


@pytest.mark.parametrize(
    "bad_data",
    [
        pytest.param({"a": [1, 2, 3], "b": [1]}, id="mismatched-columnar"),
        pytest.param(_sci_ndarray_0d(), id="ndarray-0d"),
        pytest.param(_sci_ndarray_3d(), id="ndarray-3d"),
    ],
)
def test_scientific_static_invalid_shapes_raise_value_error(bad_data: Any) -> None:
    from webcompy.ui.headless import DataEditor

    with pytest.raises(ValueError), _render(_element(DataEditor, {"value": bad_data})):
        pass


@pytest.mark.parametrize("bad_data", [{}, {"a": 1}, [1, 2, 3]], ids=["empty-dict", "scalar-dict", "scalars"])
def test_scientific_invalid_shapes_still_raise_type_error(bad_data: Any) -> None:
    from webcompy.ui.headless import DataEditor

    with pytest.raises(TypeError), _render(_element(DataEditor, {"value": bad_data})):
        pass


def test_live_signal_mismatched_columnar_clears_to_empty_and_raises_value_error() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"id": "a", "name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": rows_sig,
        "row_key": "id",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _headers(body) == ["id", "name"]
            _edit_text_cell(body, 0, 1, "Alicia")
            change_count = len(changes)
            diff_count = len(diffs)
            app_ctx.errors.clear()

            rows_sig.value = {"id": ["a", "b"], "name": ["Alice"]}
            _flush(result)

            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert _body_rows(body) == []
            assert len(changes) == change_count
            assert len(diffs) == diff_count + 1
            assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
    finally:
        _active_app_context.reset(token)


def test_live_signal_3d_ndarray_clears_to_empty_and_raises_value_error() -> None:
    from webcompy.ui.headless import DataEditor

    rows_sig: Signal[Any] = Signal([{"id": "a", "name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": rows_sig,
        "row_key": "id",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _headers(body) == ["id", "name"]

            rows_sig.value = _sci_ndarray_3d()
            _flush(result)

            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert _body_rows(body) == []
            assert changes == []
            assert diffs == []
    finally:
        _active_app_context.reset(token)


def test_live_query_result_mismatched_columnar_clears_to_empty_and_raises_value_error() -> None:
    from webcompy.ui.headless import DataEditor

    query_result, _calls = _make_fake_query_result(data=[{"id": "a", "name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": query_result,
        "row_key": "id",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _headers(body) == ["id", "name"]
            query_result.data.value = {"id": ["a", "b"], "name": ["Alice"]}
            _flush(result)
            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert _body_rows(body) == []
            assert changes == []
            assert diffs == []
    finally:
        _active_app_context.reset(token)


def test_live_query_result_3d_ndarray_clears_to_empty_and_raises_value_error() -> None:
    from webcompy.ui.headless import DataEditor

    query_result, _calls = _make_fake_query_result(data=[{"id": "a", "name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": query_result,
        "row_key": "id",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _headers(body) == ["id", "name"]
            query_result.data.value = _sci_ndarray_3d()
            _flush(result)
            assert len([e for e in app_ctx.errors if isinstance(e, ValueError)]) == 1
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert _body_rows(body) == []
            assert changes == []
            assert diffs == []
    finally:
        _active_app_context.reset(token)


def test_max_rows_zero_dirty_query_result_keeps_empty_state() -> None:
    from webcompy.ui.headless import DataEditor

    query_result, _calls = _make_fake_query_result(data=[{"id": "a", "name": "Alice"}])
    props: dict[str, Any] = {"value": query_result, "max_rows": 0}
    with _render(_element(DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "empty"
        query_result.data.value = [{"id": "b", "name": "Bob"}]
        _flush(result)
        assert _root_state(body) == "empty"
