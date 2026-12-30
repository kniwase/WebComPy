"""Acceptance tests for DataEditor data sources, editing, and validation."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Coroutine
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, cast

import pytest

import webcompy.ui as ui
import webcompy.ui.components as ui_components
import webcompy.ui.headless as ui_headless
from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.data import QueryResult
from webcompy.di import inject, provide
from webcompy.elements import div, switch
from webcompy.exception import WebComPyException
from webcompy.forms import use_field
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Computed, ReactiveList, Signal, readonly
from webcompy_testing import (
    FakeAsyncSchedulerPort,
    TestRenderer,
    VirtualDOMEvent,
    create_test_app,
    run_sync,
)

_page_counter = [0]


def _next_name(prefix: str) -> str:
    _page_counter[0] += 1
    return f"{prefix}-{_page_counter[0]}"


class _SpyScheduler(FakeAsyncSchedulerPort):
    """Scheduler port recording the render flag of every scheduled coroutine."""

    def __init__(self) -> None:
        super().__init__()
        self.scheduled_render: list[bool] = []

    def schedule(
        self,
        coro: Coroutine[Any, Any, Any],
        *,
        render: bool = False,
    ) -> asyncio.Task[Any]:
        self.scheduled_render.append(render)
        return super().schedule(coro, render=render)


def _attr(node: Any, name: str) -> str | None:
    getter = getattr(node, "getAttribute", None)
    if callable(getter):
        value = getter(name)
        return None if value is None else str(value)
    return None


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


def _dispatch(node: Any, event_type: str) -> None:
    node.dispatchEvent(VirtualDOMEvent(event_type, bubbles=True, cancelable=True))


def _click(node: Any) -> None:
    _dispatch(node, "click")


def _page_for(
    component: Any,
    props: dict[str, Any],
    slots: dict[str, Any] | None = None,
    holder: dict[str, Any] | None = None,
    scheduler_spy: Any = None,
) -> Any:
    @define_component(custom_element_name=_next_name("acc-uiedit"))
    def Page(
        _context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
        _slots: Any = slots,
        _holder: Any = holder,
        _spy: Any = scheduler_spy,
    ) -> Any:
        if _spy is not None:
            provide(ASYNC_SCHEDULER_PORT_KEY, _spy)
        if _holder is not None:
            _holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        if _slots is not None:
            return _component(_props, slots=_slots)
        return _component(_props)

    return Page


@contextlib.contextmanager
def _captured_render(page: Any) -> Any:
    errors: list[Exception] = []

    @define_component(custom_element_name=_next_name("acc-uiedit-empty-root"))
    def EmptyRoot(_context: ComponentContext[None]) -> Any:
        return div()

    app = create_test_app(root_component=EmptyRoot, on_error=errors.append)
    ctx = app.create_render_context("/")
    try:
        with TestRenderer.render(page, parent_scope=ctx.di_scope) as result:
            yield result, errors
    finally:
        ctx.dispose()


def _flush(holder: Any, result: Any) -> None:
    scheduler = holder.get("scheduler") if isinstance(holder, dict) else None
    if scheduler is not None:
        run_sync(scheduler.drain())
    transition_port = result.transition_port
    if transition_port is not None:
        transition_port.flush_frame()


def _root(body: Any) -> Any:
    for node in _find_all(body, lambda n: True):
        state = _attr(node, "data-state")
        classes = _attr(node, "class") or ""
        if state in {"loading", "error", "empty", "ready"} and "data-editor" in classes:
            return node
    raise AssertionError("expected a DataEditor root element")


def _root_state(body: Any) -> str:
    state = _attr(_root(body), "data-state")
    assert state is not None
    return state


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
    controls = _find_all(
        td,
        lambda n: getattr(n, "nodeName", "").upper() in {"INPUT", "SELECT", "TEXTAREA"},
    )
    if controls:
        return controls[0]
    buttons = _by_tag(td, "button")
    return buttons[0] if buttons else None


def _td_text(td: Any) -> str:
    control = _cell_control(td)
    if control is None:
        return (td.textContent or "").strip()
    node_name = getattr(control, "nodeName", "").upper()
    if node_name == "SELECT":
        value = getattr(control, "value", None)
        for option in _by_tag(control, "option"):
            if (_attr(option, "value") or "") == ("" if value is None else str(value)):
                return (option.textContent or "").strip()
        return "" if value is None else str(value)
    if node_name == "INPUT" and (_attr(control, "type") or "").lower() == "checkbox":
        return "true" if bool(getattr(control, "checked", False)) else "false"
    value = getattr(control, "value", None)
    if value is not None:
        return str(value)
    return (td.textContent or "").strip()


def _cell_text(body: Any, row_index: int, col_index: int) -> str:
    return _td_text(_cell(body, row_index, col_index))


def _cell_texts(body: Any) -> list[list[str]]:
    return [[_td_text(td) for td in _cells(row)] for row in _body_rows(body)]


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
        (node for node in inputs if (_attr(node, "type") or "").lower() == "checkbox"),
        None,
    )
    if checkbox is not None:
        checkbox.checked = desired
        _dispatch(checkbox, "change")
        return td
    control = _cell_control(td)
    assert control is not None, "expected a bool editor control in the cell"
    if getattr(control, "nodeName", "").upper() == "SELECT":
        control.value = "true" if desired else "false"
        _dispatch(control, "change")
    elif getattr(control, "nodeName", "").upper() == "BUTTON":
        _click(control)
    else:
        control.value = "true" if desired else "false"
        _dispatch(control, "input")
        _dispatch(control, "change")
    return td


def _attempt_readonly_edit(body: Any, row_index: int, col_index: int, text: str) -> bool:
    td = _cell(body, row_index, col_index)
    control = _cell_control(td)
    if control is None:
        return False
    assert (
        _attr(control, "disabled") is not None
        or _attr(control, "aria-disabled") == "true"
        or bool(getattr(control, "disabled", False))
    ), "read-only cell controls must be absent or disabled"
    control.value = text
    _dispatch(control, "input")
    _dispatch(control, "change")
    return True


def _button_by_label(body: Any, label: str) -> Any:
    for node in _by_tag(body, "button"):
        text = (node.textContent or "").strip().lower()
        aria_label = (_attr(node, "aria-label") or "").lower()
        if label.lower() in text or label.lower() in aria_label:
            return node
    raise AssertionError(f"expected a button labelled {label!r}")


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


def _make_real_query_result(
    *,
    data: Any = None,
    error: Any = None,
    state: Any = None,
    fetching: bool = False,
    stale: bool = False,
) -> tuple[Any, list[str]]:
    calls: list[str] = []

    async def refetch() -> Any:
        calls.append("refetch")
        return data

    query_result = cast("Any", QueryResult)(
        data=Signal(data),
        error=Signal(error),
        state=Signal(state if state is not None else AsyncState.SUCCESS),
        is_fetching=Signal(fetching),
        is_stale=Signal(stale),
        from_cache=Signal(False),
        refetch_fn=refetch,
    )
    return query_result, calls


def _assert_render_raises(component: Any, props: dict[str, Any], exc_type: Any) -> None:
    with pytest.raises(exc_type), TestRenderer.render(_page_for(component, props)):
        pass


@pytest.mark.spec("TEST-UIEDIT-001")
def test_data_editor_text_number_bool_select_edits_and_readonly_cells() -> None:
    rows_sig: Signal[Any] = Signal([{"id": 1, "name": "Alice", "score": 10, "active": True, "color": "red"}])
    changes: list[Any] = []
    columns: list[dict[str, Any]] = [
        {"key": "id", "editable": False},
        {"key": "name"},
        {"key": "score", "editor_type": "number"},
        {"key": "active", "editor_type": "bool"},
        {
            "key": "color",
            "editor_type": "select",
            "options": [
                {"value": "red", "label": "Red"},
                {"value": "blue", "label": "Blue"},
            ],
        },
    ]
    props: dict[str, Any] = {"value": rows_sig, "columns": columns, "on_change": changes.append}
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        assert _headers(body) == ["id", "name", "score", "active", "color"]
        assert _cell_texts(body)[0][1] == "Alice"

        _edit_text_cell(body, 0, 1, "Alicia")
        assert changes[-1][0]["name"] == "Alicia"
        assert rows_sig.value[0]["name"] == "Alicia"

        change_count = len(changes)
        _attempt_readonly_edit(body, 0, 0, "999")
        assert len(changes) == change_count
        assert rows_sig.value[0]["id"] == 1
        assert _cell_text(body, 0, 0) == "1"

        _edit_text_cell(body, 0, 2, "20")
        assert changes[-1][0]["score"] == 20
        assert type(changes[-1][0]["score"]) is int

        _set_bool_cell(body, 0, 3, False)
        assert changes[-1][0]["active"] is False

        _set_select_cell(body, 0, 4, "blue")
        assert changes[-1][0]["color"] == "blue"
        assert rows_sig.value[0]["color"] == "blue"

    themed_changes: list[Any] = []
    themed_rows: Signal[Any] = Signal([{"name": "Bob"}])
    themed_props: dict[str, Any] = {"value": themed_rows, "on_change": themed_changes.append}
    with TestRenderer.render(_page_for(ui.DataEditor, themed_props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Bobby")
        assert themed_changes[-1] == [{"name": "Bobby"}]
        assert themed_rows.value == [{"name": "Bobby"}]


@pytest.mark.spec("TEST-UIEDIT-001")
def test_data_editor_invalid_number_cells_mark_invalid_without_committing() -> None:
    for bad_text in ("NaN", "Inf", "-Inf", "abc", ""):
        rows_sig: Signal[Any] = Signal([{"score": 10}])
        changes: list[Any] = []
        props: dict[str, Any] = {
            "value": rows_sig,
            "columns": [{"key": "score", "editor_type": "number"}],
            "on_change": changes.append,
        }
        with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _cell(body, 0, 0).getAttribute("data-state") is None
            _edit_text_cell(body, 0, 0, bad_text)
            assert _cell(body, 0, 0).getAttribute("data-state") == "invalid"
            assert changes == []
            assert rows_sig.value == [{"score": 10}]

            _edit_text_cell(body, 0, 0, "7")
            assert _cell(body, 0, 0).getAttribute("data-state") is None
            assert rows_sig.value == [{"score": 7}]
            assert changes[-1][0]["score"] == 7


@pytest.mark.spec("TEST-UIEDIT-001")
def test_data_editor_empty_number_commits_none_only_with_explicit_default_none() -> None:
    rows_sig: Signal[Any] = Signal([{"score": 10}])
    changes: list[Any] = []
    props: dict[str, Any] = {
        "value": rows_sig,
        "columns": [{"key": "score", "editor_type": "number", "default_value": None}],
        "on_change": changes.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "")
        assert changes[-1][0]["score"] is None
        assert rows_sig.value == [{"score": None}]
        assert _cell(body, 0, 0).getAttribute("data-state") is None


@pytest.mark.spec("TEST-UIEDIT-001")
def test_data_editor_on_change_snapshot_copy_isolation() -> None:
    rows_sig: Signal[Any] = Signal([{"name": "Alice"}])
    changes: list[Any] = []
    props: dict[str, Any] = {"value": rows_sig, "on_change": changes.append}
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        emitted_snapshot = rows_sig.value
        assert emitted_snapshot == [{"name": "Alicia"}]
        changes[-1][0]["name"] = "Hacked"
        changes[-1].append({"name": "Injected"})
        assert rows_sig.value == [{"name": "Alicia"}]

        rows_sig.value = [{"name": "Carol"}]
        _edit_text_cell(body, 0, 0, "Dave")
        assert rows_sig.value == [{"name": "Dave"}]
        change_count = len(changes)

        rows_sig.value = emitted_snapshot
        assert _cell_texts(body) == [["Alicia"]]
        assert len(changes) == change_count


@pytest.mark.spec("TEST-UIEDIT-015")
def test_data_editor_number_parsing_precedence() -> None:
    cases: list[tuple[list[dict[str, Any]], list[dict[str, Any]], int, str, Any, Any]] = [
        (
            [{"score": 1}],
            [{"key": "score", "editor_type": "number"}],
            0,
            "7",
            7,
            int,
        ),
        (
            [{"score": 1.5}],
            [{"key": "score", "editor_type": "number", "default_value": 0}],
            0,
            "7",
            7.0,
            float,
        ),
        (
            [{"score": None}],
            [{"key": "score", "editor_type": "number", "default_value": 0}],
            0,
            "7",
            7,
            int,
        ),
        (
            [{"name": "Alice"}],
            [
                {"key": "name", "editor_type": "text"},
                {"key": "score", "editor_type": "number", "default_value": 0},
            ],
            1,
            "7",
            7,
            int,
        ),
        (
            [{"score": 1.5}],
            [{"key": "score", "editor_type": "number"}],
            0,
            "7",
            7.0,
            float,
        ),
        (
            [{"score": 1}],
            [{"key": "score", "editor_type": "number"}],
            0,
            "7.0",
            7.0,
            float,
        ),
        (
            [{"score": 1}],
            [{"key": "score", "editor_type": "number"}],
            0,
            "1e2",
            100.0,
            float,
        ),
    ]
    for rows, columns, col_index, typed, expected, expected_type in cases:
        rows_sig: Signal[Any] = Signal([dict(row) for row in rows])
        changes: list[Any] = []
        props: dict[str, Any] = {"value": rows_sig, "columns": columns, "on_change": changes.append}
        with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            _edit_text_cell(body, 0, col_index, typed)
            assert changes[-1][0]["score"] == expected
            assert type(changes[-1][0]["score"]) is expected_type
            assert type(rows_sig.value[0]["score"]) is expected_type


@pytest.mark.spec("TEST-UIEDIT-015")
def test_data_editor_added_row_number_parses_as_int_from_zero() -> None:
    rows_sig: Signal[Any] = Signal([{"score": 5}])
    changes: list[Any] = []
    props: dict[str, Any] = {
        "value": rows_sig,
        "columns": [{"key": "score", "editor_type": "number"}],
        "num_rows": "dynamic",
        "on_change": changes.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _click(_button_by_label(body, "add"))
        assert len(_body_rows(body)) == 2
        assert _cell_text(body, 1, 0) == "0"
        _edit_text_cell(body, 1, 0, "7")
        assert changes[-1][1]["score"] == 7
        assert type(changes[-1][1]["score"]) is int


@pytest.mark.spec("TEST-UIEDIT-015")
def test_data_editor_select_option_missing_value_defaults_to_empty() -> None:
    rows_sig: Signal[Any] = Signal([{"color": "blue"}])
    changes: list[Any] = []
    props: dict[str, Any] = {
        "value": rows_sig,
        "columns": [
            {
                "key": "color",
                "editor_type": "select",
                "options": [
                    {"label": "Red"},
                    {"value": "blue"},
                    {},
                    "green",
                ],
            }
        ],
        "on_change": changes.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        select = _cell_control(_cell(body, 0, 0))
        assert select is not None
        options = [
            ((_attr(option, "value") or ""), (option.textContent or "").strip()) for option in _by_tag(select, "option")
        ]
        assert options == [("", "Red"), ("blue", "blue"), ("", ""), ("green", "green")]

        _set_select_cell(body, 0, 0, "")
        assert changes[-1][0]["color"] == ""
        _set_select_cell(body, 0, 0, "green")
        assert changes[-1][0]["color"] == "green"


@pytest.mark.spec("TEST-UIEDIT-011")
def test_data_editor_none_variants_render_empty() -> None:
    variants: list[dict[str, Any]] = [
        {"value": None},
        {"value": Signal(None)},
        {"field": use_field(cast("Any", Signal(None)))},
        {},
    ]
    for props in variants:
        with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _root_state(body) == "empty"
            assert _headers(body) == []
            assert _body_rows(body) == []


@pytest.mark.spec("TEST-UIEDIT-011")
def test_data_editor_columns_inference_and_external_reinference() -> None:
    rows_sig: Signal[Any] = Signal(
        [
            {"id": 1, "name": "Alice"},
            {"id": 2, "city": "Paris", "name": "Bob"},
        ]
    )
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": rows_sig})) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "ready"
        assert _headers(body) == ["id", "name", "city"]
        assert _cell_texts(body) == [["1", "Alice", ""], ["2", "Bob", "Paris"]]

        rows_sig.value = [{"id": 3, "extra": "X"}]
        assert _headers(body) == ["id", "extra"]
        assert _cell_texts(body) == [["3", "X"]]

    with TestRenderer.render(
        _page_for(ui_headless.DataEditor, {"value": [{"id": 1, "name": "Alice"}], "columns": []})
    ) as result:
        body = result.body_node
        assert body is not None
        assert _headers(body) == []
        for row in _body_rows(body):
            assert _cells(row) == []

    @dataclass
    class PersonRow:
        id: int
        name: str

    class DictRow:
        def __init__(self, row_id: int, name: str) -> None:
            self.row_id = row_id
            self.row_name = name

        def to_dict(self) -> dict[str, Any]:
            return {"id": self.row_id, "name": self.row_name}

    dataclass_props: dict[str, Any] = {"value": [PersonRow(id=1, name="Alice"), PersonRow(id=2, name="Bob")]}
    with TestRenderer.render(_page_for(ui_headless.DataEditor, dataclass_props)) as result:
        body = result.body_node
        assert body is not None
        assert _headers(body) == ["id", "name"]
        assert _cell_texts(body) == [["1", "Alice"], ["2", "Bob"]]

    dict_props: dict[str, Any] = {"value": [DictRow(1, "Alice"), DictRow(2, "Bob")]}
    with TestRenderer.render(_page_for(ui.DataEditor, dict_props)) as result:
        body = result.body_node
        assert body is not None
        assert _cell_texts(body) == [["1", "Alice"], ["2", "Bob"]]


@pytest.mark.spec("TEST-UIEDIT-011")
def test_data_editor_queryresult_states_and_fetching_stale_attrs() -> None:
    loading_qr, _loading_calls = _make_fake_query_result(data="bad", loading=True, fetching=True, stale=True)
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": loading_qr})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert _root_state(body) == "loading"
        assert root.getAttribute("data-fetching") is None
        assert root.getAttribute("data-stale") is None

    error_qr, _error_calls = _make_fake_query_result(
        data="bad", error=RuntimeError("boom"), loading=True, fetching=True, stale=True
    )
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": error_qr})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert _root_state(body) == "error"
        assert root.getAttribute("data-fetching") is None
        assert root.getAttribute("data-stale") is None
        assert _button_by_label(body, "retry") is not None

    ready_qr, _ready_calls = _make_fake_query_result(data=[{"name": "Alice"}], fetching=True, stale=True)
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": ready_qr})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert _root_state(body) == "ready"
        assert root.getAttribute("data-fetching") == "true"
        assert root.getAttribute("data-stale") == "true"
        assert _cell_texts(body) == [["Alice"]]

    idle_qr, _idle_calls = _make_fake_query_result(data=[{"name": "Alice"}])
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": idle_qr})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert _root_state(body) == "ready"
        assert root.getAttribute("data-fetching") is None
        assert root.getAttribute("data-stale") is None

    empty_qr, _empty_calls = _make_fake_query_result(data=[], fetching=True, stale=True)
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": empty_qr})) as result:
        body = result.body_node
        assert body is not None
        root = _root(body)
        assert _root_state(body) == "empty"
        assert root.getAttribute("data-fetching") is None
        assert root.getAttribute("data-stale") is None

    real_qr, _real_calls = _make_real_query_result(data=None, state=AsyncState.LOADING)
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": real_qr})) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "loading"
        real_qr.data.value = [{"name": "Alice"}]
        real_qr.state.value = AsyncState.SUCCESS
        assert _root_state(body) == "ready"
        assert _cell_texts(body) == [["Alice"]]


@pytest.mark.spec("TEST-UIEDIT-011")
def test_data_editor_queryresult_retry_schedules_refetch_via_spy_scheduler() -> None:
    query_result, calls = _make_fake_query_result(data=None, error=RuntimeError("boom"))
    spy = _SpyScheduler()
    holder: dict[str, Any] = {}
    page = _page_for(
        ui_headless.DataEditor,
        {"value": query_result},
        holder=holder,
        scheduler_spy=spy,
    )
    with TestRenderer.render(page) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "error"
        assert holder.get("scheduler") is spy
        _click(_button_by_label(body, "retry"))
        assert spy.scheduled_render == [False]
        assert calls == []
        run_sync(spy.drain())
        assert calls == ["refetch"]


@pytest.mark.spec("TEST-UIEDIT-011")
def test_data_editor_queryresult_dirty_refetch_preserves_drafts() -> None:
    query_result, _calls = _make_fake_query_result(data=[{"id": 1, "name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": query_result,
        "columns": [{"key": "id"}, {"key": "name"}],
        "row_key": "id",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    page = _page_for(ui_headless.DataEditor, props)
    with _captured_render(page) as (result, errors):
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 1, "Alicia")
        assert changes[-1][0]["name"] == "Alicia"
        assert query_result.data.value == [{"id": 1, "name": "Alice"}]

        query_result.data.value = [{"id": 1, "name": "Bob"}]
        assert _cell_text(body, 0, 1) == "Alicia"

        query_result.data.value = None
        assert _root_state(body) == "empty"

        query_result.data.value = [{"id": 1, "name": "Carol"}]
        assert _cell_text(body, 0, 1) == "Alicia"

        query_result.error.value = RuntimeError("transient")
        assert _root_state(body) == "error"
        query_result.error.value = None
        assert _cell_text(body, 0, 1) == "Alicia"

        errors.clear()
        query_result.data.value = [{"id": 1, "name": "X"}, {"id": 1, "name": "Y"}]
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        value_errors = [e for e in errors if isinstance(e, ValueError)]
        assert type_errors == []
        assert value_errors == []
        assert _cell_text(body, 0, 1) == "Alicia"
        assert query_result.data.value == [{"id": 1, "name": "X"}, {"id": 1, "name": "Y"}]


@pytest.mark.spec("TEST-UIEDIT-011")
def test_data_editor_reset_token_queryresult_loading_and_ready() -> None:
    ready_qr, _ready_calls = _make_fake_query_result(data=[{"name": "Alice"}])
    ready_reset: Signal[Any] = Signal(0)
    ready_changes: list[Any] = []
    ready_diffs: list[Any] = []
    ready_props: dict[str, Any] = {
        "value": ready_qr,
        "reset_token": ready_reset,
        "on_change": ready_changes.append,
        "on_diff": ready_diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, ready_props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        ready_qr.data.value = [{"name": "Bob"}]
        assert _cell_text(body, 0, 0) == "Alicia"
        change_count = len(ready_changes)
        ready_reset.value = 1
        assert _cell_text(body, 0, 0) == "Bob"
        assert len(ready_changes) == change_count
        assert ready_diffs[-1] == {"added": [], "edited": {}, "deleted": []}

    loading_qr, _loading_calls = _make_fake_query_result(data="bad", loading=True)
    loading_reset: Signal[Any] = Signal(0)
    loading_page = _page_for(
        ui_headless.DataEditor,
        {"value": loading_qr, "reset_token": loading_reset},
    )
    with _captured_render(loading_page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "loading"
        loading_reset.value = 1
        assert _root_state(body) == "loading"
        assert [e for e in errors if isinstance(e, TypeError)] == []
        loading_qr.is_loading.value = False
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert _root_state(body) == "empty"


@pytest.mark.spec("TEST-UIEDIT-011")
def test_data_editor_reset_token_static_signal_and_field() -> None:
    static_rows: list[dict[str, Any]] = [{"name": "Alice"}]
    static_reset: Signal[Any] = Signal(0)
    static_changes: list[Any] = []
    static_props: dict[str, Any] = {
        "value": static_rows,
        "reset_token": static_reset,
        "on_change": static_changes.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, static_props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        static_rows[0]["name"] = "ExternalMutated"
        change_count = len(static_changes)
        static_reset.value = 1
        assert _cell_text(body, 0, 0) == "Alice"
        assert len(static_changes) == change_count

    rows_sig: Signal[Any] = Signal([{"name": "Alice"}])
    signal_reset: Signal[Any] = Signal(0)
    signal_changes: list[Any] = []
    signal_diffs: list[Any] = []
    signal_props: dict[str, Any] = {
        "value": rows_sig,
        "reset_token": signal_reset,
        "on_change": signal_changes.append,
        "on_diff": signal_diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, signal_props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        change_count = len(signal_changes)
        signal_reset.value = 1
        assert _cell_text(body, 0, 0) == "Alicia"
        assert rows_sig.value == [{"name": "Alicia"}]
        assert len(signal_changes) == change_count
        assert signal_diffs[-1] == {"added": [], "edited": {}, "deleted": []}

    field_rows: Signal[Any] = Signal([{"score": 1}])
    field = use_field(field_rows)
    field_reset: Signal[Any] = Signal(0)
    field_props: dict[str, Any] = {
        "field": field,
        "columns": [{"key": "score", "editor_type": "number"}],
        "reset_token": field_reset,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, field_props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "abc")
        assert field.dirty.value is True
        assert field.invalid.value is True
        field_reset.value = 1
        assert field.invalid.value is False
        assert field.errors.value == []
        assert field.dirty.value is True
        assert _cell_text(body, 0, 0) == "1"


@pytest.mark.spec("TEST-UIEDIT-011")
def test_data_editor_queryresult_live_deferral_then_error_reports_once() -> None:
    query_result, _calls = _make_fake_query_result(data=None, loading=True)
    page = _page_for(ui_headless.DataEditor, {"value": query_result})
    with _captured_render(page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "loading"
        query_result.data.value = "bad"
        assert _root_state(body) == "loading"
        assert [e for e in errors if isinstance(e, TypeError)] == []
        query_result.is_loading.value = False
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert _root_state(body) == "empty"

    error_qr, _error_calls = _make_fake_query_result(data="bad", error=RuntimeError("boom"), loading=True)
    error_page = _page_for(ui_headless.DataEditor, {"value": error_qr})
    with _captured_render(error_page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "error"
        error_qr.is_loading.value = False
        assert _root_state(body) == "error"
        assert [e for e in errors if isinstance(e, TypeError)] == []
        error_qr.error.value = None
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert _root_state(body) == "empty"


@pytest.mark.spec("TEST-UIEDIT-011")
def test_data_editor_unmount_via_switch_detaches_observers() -> None:
    query_result, _calls = _make_fake_query_result(data=[{"name": "Alice"}])
    show_signal: Signal[bool] = Signal(True)
    holder: dict[str, Any] = {}
    diffs: list[Any] = []

    @define_component(custom_element_name=_next_name("acc-uiedit-switch"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return switch(
            {
                "case": show_signal,
                "generator": lambda: ui_headless.DataEditor({"value": query_result, "on_diff": diffs.append}),
            },
            default=lambda: div(),
        )

    with _captured_render(Page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "ready"
        show_signal.value = False
        _flush(holder, result)
        remaining = [node for node in _find_all(body, lambda n: True) if "data-editor" in (_attr(node, "class") or "")]
        assert remaining == []
        diffs.clear()
        errors.clear()
        query_result.data.value = "bad"
        query_result.error.value = RuntimeError("after unmount")
        _flush(holder, result)
        assert [e for e in errors if isinstance(e, TypeError)] == []
        assert diffs == []


@pytest.mark.spec("TEST-UIEDIT-009")
def test_data_editor_invalid_arguments_raise_sync_errors() -> None:
    component = ui_headless.DataEditor
    bad_values: list[Any] = [
        "abc",
        b"x",
        bytearray(b"x"),
        memoryview(b"x"),
        {"a": 1},
        [1, 2, 3],
        123,
        Signal("abc"),
    ]
    for bad in bad_values:
        _assert_render_raises(component, {"value": bad}, TypeError)

    bad_field = use_field(cast("Any", Signal("abc")))
    _assert_render_raises(component, {"field": bad_field}, TypeError)

    for bad_columns in (123, "abc", [123]):
        props: dict[str, Any] = {"value": [{"name": "Alice"}], "columns": bad_columns}
        _assert_render_raises(component, props, TypeError)

    row_key_props: dict[str, Any] = {"value": [{"name": "Alice"}], "row_key": 123}
    _assert_render_raises(component, row_key_props, TypeError)

    num_rows_props: dict[str, Any] = {"value": [{"name": "Alice"}], "num_rows": "x"}
    _assert_render_raises(component, num_rows_props, ValueError)

    editor_type_props: dict[str, Any] = {
        "value": [{"name": "Alice"}],
        "columns": [{"key": "name", "editor_type": "x"}],
    }
    _assert_render_raises(component, editor_type_props, ValueError)

    bad_option_columns: list[Any] = [
        [{"key": "color", "editor_type": "select"}],
        [{"key": "color", "editor_type": "select", "options": []}],
        [{"key": "color", "editor_type": "select", "options": 123}],
        [{"key": "color", "editor_type": "select", "options": "abc"}],
        [{"key": "color", "editor_type": "select", "options": b"abc"}],
        [{"key": "color", "editor_type": "select", "options": bytearray(b"abc")}],
        [{"key": "color", "editor_type": "select", "options": memoryview(b"abc")}],
    ]
    for columns in bad_option_columns:
        props = {"value": [{"color": "red"}], "columns": columns}
        _assert_render_raises(component, props, ValueError)

    entry_props: dict[str, Any] = {
        "value": [{"color": "red"}],
        "columns": [{"key": "color", "editor_type": "select", "options": [123]}],
    }
    _assert_render_raises(component, entry_props, TypeError)

    field = use_field(cast("Any", Signal([{"name": "Alice"}])))
    for editor in (ui_headless.DataEditor, ui.DataEditor, ui_components.DataEditor):
        _assert_render_raises(editor, {"field": field, "value": None}, WebComPyException)
        _assert_render_raises(editor, {"on_change": lambda _rows: None}, WebComPyException)


@pytest.mark.spec("TEST-UIEDIT-009")
def test_data_editor_queryresult_invalid_sync_and_deferred() -> None:
    ready_qr, _ready_calls = _make_fake_query_result(data="bad")
    _assert_render_raises(ui_headless.DataEditor, {"value": ready_qr}, TypeError)

    deferred_qr, _deferred_calls = _make_fake_query_result(data="bad", error=RuntimeError("boom"), loading=True)
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": deferred_qr})) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "error"


@pytest.mark.spec("TEST-UIEDIT-009")
def test_data_editor_live_invalid_clears_state_before_reporting() -> None:
    query_result, _calls = _make_fake_query_result(data=[{"name": "Alice", "score": 1}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": query_result,
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with _captured_render(_page_for(ui_headless.DataEditor, props)) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _headers(body) == ["name", "score"]
        _edit_text_cell(body, 0, 0, "Alicia")
        change_count = len(changes)
        errors.clear()

        query_result.data.value = "bad"
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert _root_state(body) == "empty"
        assert _headers(body) == []
        assert len(changes) == change_count
        empty_diffs = [d for d in diffs if d == {"added": [], "edited": {}, "deleted": []}]
        assert len(empty_diffs) == 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}

        query_result.data.value = [{"name": "Bob", "extra": "X"}]
        assert _headers(body) == ["name", "extra"]
        assert _cell_texts(body) == [["Bob", "X"]]

    num_qr, _num_calls = _make_fake_query_result(data=[{"name": "Alice", "score": 1}])
    num_changes: list[Any] = []
    num_diffs: list[Any] = []
    num_props: dict[str, Any] = {
        "value": num_qr,
        "columns": [{"key": "name"}, {"key": "score", "editor_type": "number"}],
        "on_change": num_changes.append,
        "on_diff": num_diffs.append,
    }
    with _captured_render(_page_for(ui_headless.DataEditor, num_props)) as (result, errors):
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        _edit_text_cell(body, 0, 1, "abc")
        assert _cell(body, 0, 1).getAttribute("data-state") == "invalid"
        change_count = len(num_changes)
        errors.clear()

        num_qr.data.value = "bad"
        assert len([e for e in errors if isinstance(e, TypeError)]) == 1
        assert _root_state(body) == "empty"
        assert len(num_changes) == change_count
        assert num_diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        num_qr.data.value = [{"name": "Bob", "score": 2}]
        assert _headers(body) == ["name", "score"]
        assert _cell(body, 0, 1).getAttribute("data-state") is None

    explicit_qr, _explicit_calls = _make_fake_query_result(data=[{"name": "Alice"}])
    explicit_props: dict[str, Any] = {
        "value": explicit_qr,
        "columns": [{"key": "name"}],
    }
    with _captured_render(_page_for(ui_headless.DataEditor, explicit_props)) as (result, errors):
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        errors.clear()
        explicit_qr.data.value = "bad"
        assert len([e for e in errors if isinstance(e, TypeError)]) == 1
        assert _root_state(body) == "empty"
        explicit_qr.data.value = [{"name": "Bob", "extra": "X"}]
        assert _headers(body) == ["name"]
        assert _cell_texts(body) == [["Bob"]]

    field_rows: Signal[Any] = Signal([{"score": 1}])
    field = use_field(field_rows)
    field_props: dict[str, Any] = {
        "field": field,
        "columns": [{"key": "score", "editor_type": "number"}],
    }
    with _captured_render(_page_for(ui_headless.DataEditor, field_props)) as (result, errors):
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "abc")
        assert field.invalid.value is True
        assert field.errors.value
        errors.clear()
        field_rows.value = cast("Any", "bad")
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert field.invalid.value is False
        assert field.errors.value == []
        assert _root_state(body) == "empty"


@pytest.mark.spec("TEST-UIEDIT-009")
def test_data_editor_readonly_signalbase_stages_without_mutating_source() -> None:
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
        with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
            body = result.body_node
            assert body is not None
            _edit_text_cell(body, 0, 0, edited)
            assert changes[-1] == [{"name": edited}]
            assert source.value == original
