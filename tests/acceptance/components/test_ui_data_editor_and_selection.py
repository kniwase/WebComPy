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


def _click_add_row(body: Any) -> None:
    _click(_button_by_label(body, "add"))


def _click_delete_row(body: Any, row_index: int) -> None:
    row = _body_rows(body)[row_index]
    for node in _by_tag(row, "button"):
        text = (node.textContent or "").strip().lower()
        aria_label = (_attr(node, "aria-label") or "").lower()
        if "delete" in text or "delete" in aria_label:
            _click(node)
            return
    raise AssertionError("expected a delete button in the row")


def _has_button(body: Any, label: str) -> bool:
    for node in _by_tag(body, "button"):
        text = (node.textContent or "").strip().lower()
        aria_label = (_attr(node, "aria-label") or "").lower()
        if label.lower() in text or label.lower() in aria_label:
            return True
    return False


def _empty_diff_count(diffs: list[Any]) -> int:
    return sum(1 for diff in diffs if diff == {"added": [], "edited": {}, "deleted": []})


def _make_draft_controller(rows: list[dict[str, Any]]) -> tuple[Any, Any, list[Any], Any, Any]:
    committed_sig: Signal[Any] = Signal([dict(row) for row in rows])
    committed_field = use_field(committed_sig)
    applied: list[Any] = []
    controller = ui_headless.ParameterFormController({"rows": committed_field}, on_apply=applied.append)
    draft = cast("Any", controller.drafts["rows"])
    return committed_sig, committed_field, applied, controller, draft


@pytest.mark.spec("TEST-UIEDIT-002")
def test_data_editor_fixed_omits_controls_and_dynamic_add_visibility_and_defaults() -> None:
    fixed_sig: Signal[Any] = Signal([{"name": "Alice"}])
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": fixed_sig})) as result:
        body = result.body_node
        assert body is not None
        assert not _has_button(body, "add")
        assert not _has_button(body, "delete")

    for columns in (None, []):
        empty_sig: Signal[Any] = Signal([])
        empty_changes: list[Any] = []
        empty_props: dict[str, Any] = {"value": empty_sig, "num_rows": "dynamic", "on_change": empty_changes.append}
        if columns is not None:
            empty_props["columns"] = columns
        with TestRenderer.render(_page_for(ui_headless.DataEditor, empty_props)) as result:
            body = result.body_node
            assert body is not None
            assert _root_state(body) == "empty"
            assert _has_button(body, "add")
            _click_add_row(body)
            assert empty_changes[-1] == [{}]
            assert empty_sig.value == [{}]

    configured_sig: Signal[Any] = Signal([])
    configured_changes: list[Any] = []
    configured_columns: list[dict[str, Any]] = [
        {"key": "name", "editor_type": "text"},
        {"key": "score", "editor_type": "number"},
        {"key": "active", "editor_type": "bool"},
        {
            "key": "color",
            "editor_type": "select",
            "options": [{"value": "red", "label": "Red"}, {"value": "blue", "label": "Blue"}],
        },
        {"key": "note", "editor_type": "text", "default_value": None},
        {"key": "custom", "editor_type": "text", "default_value": "hi"},
        {"key": "maybe_score", "editor_type": "number", "default_value": None},
    ]
    configured_props: dict[str, Any] = {
        "value": configured_sig,
        "columns": configured_columns,
        "num_rows": "dynamic",
        "on_change": configured_changes.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, configured_props)) as result:
        body = result.body_node
        assert body is not None
        assert _has_button(body, "add")
        _click_add_row(body)
        expected_row = {
            "name": "",
            "score": 0,
            "active": False,
            "color": "red",
            "note": None,
            "custom": "hi",
            "maybe_score": None,
        }
        assert configured_changes[-1] == [expected_row]
        assert configured_sig.value == [expected_row]
        assert configured_changes[-1] is not configured_sig.value

    loading_qr, _loading_calls = _make_fake_query_result(data=[], loading=True)
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": loading_qr, "num_rows": "dynamic"})) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "loading"
        assert not _has_button(body, "add")

    error_qr, _error_calls = _make_fake_query_result(data=[], error=RuntimeError("boom"))
    with TestRenderer.render(_page_for(ui_headless.DataEditor, {"value": error_qr, "num_rows": "dynamic"})) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "error"
        assert not _has_button(body, "add")


@pytest.mark.spec("TEST-UIEDIT-002")
def test_data_editor_two_row_invalid_delete_clears_row_state_then_form_error() -> None:
    rows_sig: Signal[Any] = Signal([{"score": 1}, {"score": 2}])
    field = use_field(rows_sig)
    props: dict[str, Any] = {
        "field": field,
        "columns": [{"key": "score", "editor_type": "number"}],
        "num_rows": "dynamic",
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "abc")
        _edit_text_cell(body, 1, 0, "xyz")
        assert field.invalid.value is True
        assert field.errors.value
        assert _cell(body, 0, 0).getAttribute("data-state") == "invalid"
        assert _cell(body, 1, 0).getAttribute("data-state") == "invalid"

        _click_delete_row(body, 0)
        assert len(_body_rows(body)) == 1
        assert _cell(body, 0, 0).getAttribute("data-state") == "invalid"
        assert field.invalid.value is True
        assert field.errors.value

        _click_delete_row(body, 0)
        assert field.invalid.value is False
        assert field.errors.value == []
        assert _root_state(body) == "empty"
        assert _has_button(body, "add")


@pytest.mark.spec("TEST-UIEDIT-016")
def test_data_editor_fresh_on_change_and_on_diff_copies_leave_sources_unmutated() -> None:
    rows_sig: Signal[Any] = Signal([{"name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {"value": rows_sig, "on_change": changes.append, "on_diff": diffs.append}
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        changes[-1][0]["name"] = "Hacked"
        changes[-1].append({"name": "Injected"})
        diffs[-1]["edited"][0]["name"] = "Hacked"
        diffs[-1]["edited"][999] = {"name": "Injected"}
        diffs[-1]["added"].append({"name": "Injected"})
        diffs[-1]["deleted"].append(999)
        assert rows_sig.value == [{"name": "Alicia"}]
        assert _cell_text(body, 0, 0) == "Alicia"
        _edit_text_cell(body, 0, 0, "Alicia2")
        assert changes[-1] == [{"name": "Alicia2"}]
        assert diffs[-1] == {"added": [], "edited": {0: {"name": "Alicia2"}}, "deleted": []}

    field_sig: Signal[Any] = Signal([{"name": "Alice"}])
    field = use_field(field_sig)
    field_changes: list[Any] = []
    field_diffs: list[Any] = []
    field_props: dict[str, Any] = {"field": field, "on_change": field_changes.append, "on_diff": field_diffs.append}
    with TestRenderer.render(_page_for(ui_headless.DataEditor, field_props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        field_changes[-1][0]["name"] = "Hacked"
        field_changes[-1].append({"name": "Injected"})
        field_diffs[-1]["edited"][0]["name"] = "Hacked"
        field_diffs[-1]["added"].append({"name": "Injected"})
        assert field.value.value == [{"name": "Alicia"}]
        assert _cell_text(body, 0, 0) == "Alicia"
        _edit_text_cell(body, 0, 0, "Alicia2")
        assert field_changes[-1] == [{"name": "Alicia2"}]
        assert field_diffs[-1] == {"added": [], "edited": {0: {"name": "Alicia2"}}, "deleted": []}

    backing: Signal[Any] = Signal([{"name": "Alice"}])
    computed = Computed(lambda: backing.value)
    readonly_changes: list[Any] = []
    readonly_diffs: list[Any] = []
    readonly_props: dict[str, Any] = {
        "value": computed,
        "on_change": readonly_changes.append,
        "on_diff": readonly_diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, readonly_props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        readonly_changes[-1][0]["name"] = "Hacked"
        readonly_diffs[-1]["edited"][0]["name"] = "Hacked"
        readonly_diffs[-1]["deleted"].append(999)
        assert computed.value == [{"name": "Alice"}]
        assert backing.value == [{"name": "Alice"}]
        assert _cell_text(body, 0, 0) == "Alicia"

    original_rows: list[dict[str, Any]] = [{"name": "Alice"}]
    query_result, _qr_calls = _make_fake_query_result(data=original_rows)
    qr_changes: list[Any] = []
    qr_diffs: list[Any] = []
    qr_props: dict[str, Any] = {
        "value": query_result,
        "on_change": qr_changes.append,
        "on_diff": qr_diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, qr_props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        qr_changes[-1][0]["name"] = "Hacked"
        qr_changes[-1].append({"name": "Injected"})
        qr_diffs[-1]["edited"][0]["name"] = "Hacked"
        qr_diffs[-1]["added"].append({"name": "Injected"})
        assert query_result.data.value == [{"name": "Alice"}]
        assert query_result.data.value is original_rows
        assert _cell_text(body, 0, 0) == "Alicia"
        _edit_text_cell(body, 0, 0, "Alicia2")
        assert qr_changes[-1] == [{"name": "Alicia2"}]
        assert query_result.data.value == [{"name": "Alice"}]

    qr_original_rows: list[dict[str, Any]] = [{"name": "Alice"}]
    qr_dynamic, _qr_dynamic_calls = _make_fake_query_result(data=qr_original_rows)
    qr_dynamic_changes: list[Any] = []
    qr_dynamic_diffs: list[Any] = []
    qr_dynamic_props: dict[str, Any] = {
        "value": qr_dynamic,
        "columns": [{"key": "name"}],
        "num_rows": "dynamic",
        "on_change": qr_dynamic_changes.append,
        "on_diff": qr_dynamic_diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, qr_dynamic_props)) as result:
        body = result.body_node
        assert body is not None
        _click_add_row(body)
        assert qr_dynamic_changes[-1] == [{"name": "Alice"}, {"name": ""}]
        qr_dynamic_changes[-1][1]["name"] = "Hacked"
        qr_dynamic_changes[-1].append({"name": "Injected"})
        qr_dynamic_diffs[-1]["added"][0]["name"] = "Hacked"
        assert qr_dynamic.data.value == [{"name": "Alice"}]
        assert qr_dynamic.data.value is qr_original_rows
        _click_delete_row(body, 1)
        assert qr_dynamic_changes[-1] == [{"name": "Alice"}]
        qr_dynamic_changes[-1][0]["name"] = "Hacked"
        assert qr_dynamic_diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert qr_dynamic.data.value == [{"name": "Alice"}]
        assert qr_dynamic.data.value is qr_original_rows


@pytest.mark.spec("TEST-UIEDIT-016")
def test_data_editor_on_diff_pinned_new_keys_added_edited_deleted_and_revert() -> None:
    rows_sig: Signal[Any] = Signal([{"id": "new-0", "name": "Zero"}, {"id": "a", "name": "Alice"}])
    pinned_reset_token: Signal[Any] = Signal(0)
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": rows_sig,
        "columns": [{"key": "id"}, {"key": "name"}],
        "row_key": "id",
        "num_rows": "dynamic",
        "reset_token": pinned_reset_token,
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 1, 1, "Alicia")
        assert diffs[-1] == {"added": [], "edited": {"a": {"name": "Alicia"}}, "deleted": []}

        _edit_text_cell(body, 1, 0, "a-edited")
        assert diffs[-1] == {"added": [], "edited": {"a": {"id": "a-edited", "name": "Alicia"}}, "deleted": []}

        _edit_text_cell(body, 1, 0, "a")
        assert diffs[-1] == {"added": [], "edited": {"a": {"name": "Alicia"}}, "deleted": []}

        _edit_text_cell(body, 1, 1, "Alice")
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}

        _click_add_row(body)
        assert diffs[-1] == {"added": [{"id": "", "name": ""}], "edited": {}, "deleted": []}
        _edit_text_cell(body, 2, 1, "NewName")
        assert diffs[-1] == {"added": [{"id": "", "name": "NewName"}], "edited": {}, "deleted": []}
        _edit_text_cell(body, 2, 0, "added-id")
        assert diffs[-1] == {"added": [{"id": "added-id", "name": "NewName"}], "edited": {}, "deleted": []}
        assert rows_sig.value[0] == {"id": "new-0", "name": "Zero"}
        assert rows_sig.value[1] == {"id": "a", "name": "Alice"}

        _click_delete_row(body, 2)
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert rows_sig.value == [{"id": "new-0", "name": "Zero"}, {"id": "a", "name": "Alice"}]

        _click_add_row(body)
        _edit_text_cell(body, 2, 1, "Second")
        assert diffs[-1] == {"added": [{"id": "", "name": "Second"}], "edited": {}, "deleted": []}, (
            "disjoint new-1/new-2 added keys skip existing new-0 and never reset"
        )

        _edit_text_cell(body, 1, 1, "Alicia")
        assert diffs[-1] == {
            "added": [{"id": "", "name": "Second"}],
            "edited": {"a": {"name": "Alicia"}},
            "deleted": [],
        }
        _click_delete_row(body, 1)
        assert diffs[-1] == {"added": [{"id": "", "name": "Second"}], "edited": {}, "deleted": ["a"]}
        assert rows_sig.value == [{"id": "new-0", "name": "Zero"}, {"id": "", "name": "Second"}]

        change_count = len(changes)
        rows_sig.value = [{"id": "new-0", "name": "Zero"}, {"id": "a", "name": "Alice"}]
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert len(changes) == change_count

        diff_count = len(diffs)
        pinned_reset_token.value = 1
        assert len(diffs) == diff_count
        assert len(changes) == change_count

        _click_add_row(body)
        _edit_text_cell(body, 2, 1, "Third")
        assert diffs[-1] == {"added": [{"id": "", "name": "Third"}], "edited": {}, "deleted": []}


@pytest.mark.spec("TEST-UIEDIT-014")
def test_data_editor_initial_row_key_value_errors() -> None:
    def raising_key_error(row: dict[str, Any]) -> Any:
        return row["missing"]

    def raising_attribute_error(row: dict[str, Any]) -> Any:
        raise AttributeError("missing attribute")

    def raising_type_error(row: dict[str, Any]) -> Any:
        return row["id"] + {}

    cases: list[tuple[list[dict[str, Any]], Any]] = [
        ([{"id": "a"}, {"id": "a"}], "id"),
        ([{"id": "a"}, {"name": "Alice"}], "id"),
        ([{"id": None}], "id"),
        ([{"id": [1]}], "id"),
        ([{"id": {"a": 1}}], "id"),
        ([{"name": "Alice"}], raising_key_error),
        ([{"name": "Alice"}], raising_attribute_error),
        ([{"id": "a"}], raising_type_error),
        ([{"id": "a"}], lambda _row: None),
        ([{"id": "a"}], lambda _row: [1]),
    ]
    for rows, row_key in cases:
        _assert_render_raises(ui_headless.DataEditor, {"value": rows, "row_key": row_key}, ValueError)


@pytest.mark.spec("TEST-UIEDIT-014")
def test_data_editor_validator_blocks_apply_on_duplicate_and_empty_added_row_key() -> None:
    original_rows: list[dict[str, Any]] = [{"id": "a", "name": "Alice"}]
    committed_sig: Signal[Any] = Signal(original_rows)

    def validate_rows(rows: Any) -> str | None:
        if not isinstance(rows, list):
            return "duplicate or empty row_key"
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
    controller = ui_headless.ParameterFormController({"rows": committed_field}, on_apply=applied.append)
    draft = cast("Any", controller.drafts["rows"])
    props: dict[str, Any] = {
        "field": draft,
        "columns": [{"key": "id"}, {"key": "name"}],
        "row_key": "id",
        "num_rows": "dynamic",
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _click_add_row(body)
        assert draft.invalid.value is True
        assert draft.errors.value == ["duplicate or empty row_key"]
        controller.apply()
        assert committed_sig.value == original_rows
        assert committed_sig.value is original_rows
        assert applied == []

        _edit_text_cell(body, 1, 0, "a")
        assert draft.invalid.value is True
        controller.apply()
        assert committed_sig.value == original_rows
        assert applied == []

        _edit_text_cell(body, 1, 0, "b")
        assert draft.invalid.value is False
        assert draft.errors.value == []
        controller.apply()
        assert committed_sig.value == [{"id": "a", "name": "Alice"}, {"id": "b", "name": ""}]
        assert len(applied) == 1


@pytest.mark.spec("TEST-UIEDIT-014")
def test_data_editor_live_rebaseline_post_apply_and_reset_token_failures_clear_to_empty() -> None:
    committed_sig, _committed_field, applied, controller, draft = _make_draft_controller(
        [{"id": "a", "name": "Alice"}, {"id": "b", "name": "Bob"}]
    )
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {"field": draft, "row_key": "id", "on_change": changes.append, "on_diff": diffs.append}
    with _captured_render(_page_for(ui_headless.DataEditor, props)) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _headers(body) == ["id", "name"]
        _edit_text_cell(body, 0, 0, "b")
        assert diffs[-1] == {"added": [], "edited": {"a": {"id": "b"}}, "deleted": []}
        change_count = len(changes)
        diff_count = len(diffs)
        errors.clear()
        controller.apply()
        assert committed_sig.value == [{"id": "b", "name": "Alice"}, {"id": "b", "name": "Bob"}]
        assert len(applied) == 1
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert draft.invalid.value is False
        assert draft.errors.value == []
        assert _root_state(body) == "empty"
        assert _headers(body) == []
        assert _body_rows(body) == []
        assert len(changes) == change_count
        assert len(diffs) == diff_count + 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        draft.value.value = [{"id": "x", "name": "Carol"}]
        _flush({}, result)
        assert _headers(body) == ["id", "name"]
        assert _cell_text(body, 0, 1) == "Carol"

    query_result, _qr_calls = _make_fake_query_result(data=[{"id": "a", "name": "Alice"}])
    reset_token: Signal[Any] = Signal(0)
    qr_changes: list[Any] = []
    qr_diffs: list[Any] = []
    qr_props: dict[str, Any] = {
        "value": query_result,
        "row_key": "id",
        "reset_token": reset_token,
        "on_change": qr_changes.append,
        "on_diff": qr_diffs.append,
    }
    with _captured_render(_page_for(ui_headless.DataEditor, qr_props)) as (result, errors):
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 1, "Alicia")
        errors.clear()
        query_result.data.value = [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]
        assert [e for e in errors if isinstance(e, ValueError)] == []
        assert _cell_text(body, 0, 1) == "Alicia"
        change_count = len(qr_changes)
        diff_count = len(qr_diffs)
        reset_token.value = 1
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert _root_state(body) == "empty"
        assert _headers(body) == []
        assert _body_rows(body) == []
        assert len(qr_changes) == change_count
        assert len(qr_diffs) == diff_count + 1
        assert qr_diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert query_result.data.value == [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]


@pytest.mark.spec("TEST-UIEDIT-014")
def test_data_editor_live_rebaseline_clean_qr_error_clearing_and_external_failures_clear_to_empty() -> None:
    query_result, _qr_calls = _make_fake_query_result(data=[{"id": "a", "name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": query_result,
        "row_key": "id",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with _captured_render(_page_for(ui_headless.DataEditor, props)) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _headers(body) == ["id", "name"]
        query_result.data.value = [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert _root_state(body) == "empty"
        assert _headers(body) == []
        assert changes == []
        assert diffs == []
        query_result.data.value = [{"id": "z", "other": "Carol"}]
        _flush({}, result)
        assert _headers(body) == ["id", "other"]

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
    with _captured_render(_page_for(ui_headless.DataEditor, error_props)) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "error"
        error_qr.data.value = [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]
        assert [e for e in errors if isinstance(e, ValueError)] == []
        error_qr.error.value = None
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert _root_state(body) == "empty"
        assert _headers(body) == []
        assert error_changes == []
        assert error_diffs == []

    rows_sig: Signal[Any] = Signal([{"id": "a", "name": "Alice"}])
    signal_changes: list[Any] = []
    signal_diffs: list[Any] = []
    signal_props: dict[str, Any] = {
        "value": rows_sig,
        "row_key": "id",
        "on_change": signal_changes.append,
        "on_diff": signal_diffs.append,
    }
    with _captured_render(_page_for(ui_headless.DataEditor, signal_props)) as (result, errors):
        body = result.body_node
        assert body is not None
        rows_sig.value = [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert _root_state(body) == "empty"
        assert _headers(body) == []
        assert signal_changes == []
        assert signal_diffs == []

        errors.clear()
        rows_sig.value = [{"id": "x", "name": "Carol"}]
        _flush({}, result)
        assert _headers(body) == ["id", "name"]
        _edit_text_cell(body, 0, 1, "Carolina")
        change_count = len(signal_changes)
        diff_count = len(signal_diffs)
        rows_sig.value = [{"id": "x", "name": "X"}, {"id": "x", "name": "Y"}]
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert _root_state(body) == "empty"
        assert _headers(body) == []
        assert len(signal_changes) == change_count
        assert len(signal_diffs) == diff_count + 1
        assert signal_diffs[-1] == {"added": [], "edited": {}, "deleted": []}

    field_sig: Signal[Any] = Signal([{"id": "a", "name": "Alice"}])
    inferred_field = use_field(field_sig)
    inferred_changes: list[Any] = []
    inferred_diffs: list[Any] = []
    inferred_props: dict[str, Any] = {
        "field": inferred_field,
        "row_key": "id",
        "on_change": inferred_changes.append,
        "on_diff": inferred_diffs.append,
    }
    with _captured_render(_page_for(ui_headless.DataEditor, inferred_props)) as (result, errors):
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 1, "Alicia")
        change_count = len(inferred_changes)
        diff_count = len(inferred_diffs)
        errors.clear()
        field_sig.value = [{"id": "a", "name": "X"}, {"id": "a", "name": "Y"}]
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert inferred_field.invalid.value is False
        assert inferred_field.errors.value == []
        assert _root_state(body) == "empty"
        assert _headers(body) == []
        assert len(inferred_changes) == change_count
        assert len(inferred_diffs) == diff_count + 1
        assert inferred_diffs[-1] == {"added": [], "edited": {}, "deleted": []}

    explicit_sig: Signal[Any] = Signal([{"id": "a", "score": 1}, {"id": "b", "score": 2}])
    explicit_field = use_field(explicit_sig)
    explicit_changes: list[Any] = []
    explicit_diffs: list[Any] = []
    explicit_props: dict[str, Any] = {
        "field": explicit_field,
        "columns": [{"key": "id"}, {"key": "score", "editor_type": "number"}],
        "row_key": "id",
        "on_change": explicit_changes.append,
        "on_diff": explicit_diffs.append,
    }
    with _captured_render(_page_for(ui_headless.DataEditor, explicit_props)) as (result, errors):
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 1, "abc")
        assert explicit_field.invalid.value is True
        assert explicit_field.errors.value
        change_count = len(explicit_changes)
        diff_count = len(explicit_diffs)
        errors.clear()
        explicit_sig.value = [{"id": "a", "score": 1}, {"id": "a", "score": 2}]
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert explicit_field.invalid.value is False
        assert explicit_field.errors.value == []
        assert _root_state(body) == "empty"
        assert len(explicit_changes) == change_count
        assert len(explicit_diffs) == diff_count + 1
        assert explicit_diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        explicit_sig.value = [{"id": "z", "score": 9, "extra": "X"}]
        _flush({}, result)
        assert _headers(body) == ["id", "score"]


@pytest.mark.spec("TEST-UIEDIT-012")
def test_data_editor_field_dirty_set_on_all_edits_and_row_add_delete() -> None:
    _committed_sig, _committed_field, _applied, controller, draft = _make_draft_controller(
        [{"id": "a", "name": "Alice", "score": 1, "active": True, "color": "red"}]
    )
    columns: list[dict[str, Any]] = [
        {"key": "id"},
        {"key": "name"},
        {"key": "score", "editor_type": "number"},
        {"key": "active", "editor_type": "bool"},
        {
            "key": "color",
            "editor_type": "select",
            "options": [{"value": "red", "label": "Red"}, {"value": "blue", "label": "Blue"}],
        },
    ]
    props: dict[str, Any] = {"field": draft, "columns": columns, "row_key": "id", "num_rows": "dynamic"}
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        assert draft.dirty.value is False

        _edit_text_cell(body, 0, 1, "Alicia")
        assert draft.dirty.value is True
        controller.reset()
        assert draft.dirty.value is False

        _edit_text_cell(body, 0, 2, "abc")
        assert draft.dirty.value is True
        assert draft.invalid.value is True
        controller.reset()
        assert draft.dirty.value is False

        _set_bool_cell(body, 0, 3, False)
        assert draft.dirty.value is True
        controller.reset()
        assert draft.dirty.value is False

        _set_select_cell(body, 0, 4, "blue")
        assert draft.dirty.value is True
        controller.reset()
        assert draft.dirty.value is False

        _click_add_row(body)
        assert draft.dirty.value is True
        controller.reset()
        assert draft.dirty.value is False

        _click_delete_row(body, 0)
        assert draft.dirty.value is True
        controller.reset()
        assert draft.dirty.value is False


@pytest.mark.spec("TEST-UIEDIT-012")
def test_data_editor_valid_only_edit_apply_rebaselines_and_emits_one_empty_diff() -> None:
    committed_sig, _committed_field, applied, controller, draft = _make_draft_controller([{"name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {"field": draft, "on_change": changes.append, "on_diff": diffs.append}
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        assert draft.dirty.value is True
        assert controller.dirty.value is True
        change_count = len(changes)
        diff_count = len(diffs)

        controller.apply()

        assert committed_sig.value == [{"name": "Alicia"}]
        assert applied == [{"rows": [{"name": "Alicia"}]}]
        assert len(changes) == change_count
        assert len(diffs) == diff_count + 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert draft.dirty.value is False
        assert controller.dirty.value is False
        assert _cell_text(body, 0, 0) == "Alicia"

        _edit_text_cell(body, 0, 0, "Alice")
        assert diffs[-1] == {"added": [], "edited": {0: {"name": "Alice"}}, "deleted": []}


@pytest.mark.spec("TEST-UIEDIT-012")
def test_data_editor_sibling_dirty_apply_rebaselines_and_emits_one_empty_diff() -> None:
    committed_sig: Signal[Any] = Signal([{"id": "a", "name": "Alice"}])
    committed_field = use_field(committed_sig)
    sibling_sig: Signal[Any] = Signal("initial")
    sibling_field = use_field(sibling_sig)
    applied: list[Any] = []
    controller = ui_headless.ParameterFormController(
        {"rows": committed_field, "label": sibling_field},
        on_apply=applied.append,
    )
    draft = cast("Any", controller.drafts["rows"])
    sibling_draft = cast("Any", controller.drafts["label"])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": draft,
        "columns": [{"key": "id"}, {"key": "name"}],
        "row_key": "id",
        "num_rows": "dynamic",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _click_delete_row(body, 0)
        _click_add_row(body)
        _edit_text_cell(body, 0, 0, "a")
        _edit_text_cell(body, 0, 1, "Alice")
        sibling_draft.value.value = "changed"

        assert draft.value.value == committed_sig.value
        assert draft.dirty.value is True
        assert controller.dirty.value is True
        assert diffs[-1] == {"added": [{"id": "a", "name": "Alice"}], "edited": {}, "deleted": ["a"]}
        change_count = len(changes)
        diff_count = len(diffs)

        controller.apply()

        assert committed_sig.value == [{"id": "a", "name": "Alice"}]
        assert sibling_sig.value == "changed"
        assert len(applied) == 1
        assert applied[0]["label"] == "changed"
        assert len(changes) == change_count
        assert len(diffs) == diff_count + 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert draft.dirty.value is False
        assert controller.dirty.value is False

        _click_delete_row(body, 0)
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": ["a"]}


@pytest.mark.spec("TEST-UIEDIT-012")
def test_data_editor_delete_and_readd_identical_reset_emits_one_empty_diff() -> None:
    committed_sig, _committed_field, applied, controller, draft = _make_draft_controller([{"id": "a", "name": "Alice"}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": draft,
        "columns": [{"key": "id"}, {"key": "name"}],
        "row_key": "id",
        "num_rows": "dynamic",
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _click_delete_row(body, 0)
        _click_add_row(body)
        _edit_text_cell(body, 0, 0, "a")
        _edit_text_cell(body, 0, 1, "Alice")
        assert draft.value.value == committed_sig.value
        assert diffs[-1] == {"added": [{"id": "a", "name": "Alice"}], "edited": {}, "deleted": ["a"]}
        change_count = len(changes)
        diff_count = len(diffs)

        controller.reset()

        assert applied == []
        assert len(changes) == change_count
        assert len(diffs) == diff_count + 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert draft.dirty.value is False
        assert draft.value.value == committed_sig.value

        _click_delete_row(body, 0)
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": ["a"]}


@pytest.mark.spec("TEST-UIEDIT-012")
def test_data_editor_invalid_only_manual_revert_emits_zero_diffs_and_changes() -> None:
    _committed_sig, _committed_field, _applied, controller, draft = _make_draft_controller([{"score": 1}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": draft,
        "columns": [{"key": "score", "editor_type": "number"}],
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "abc")
        assert draft.dirty.value is True
        assert draft.invalid.value is True
        assert changes == []
        assert diffs == []

        _edit_text_cell(body, 0, 0, "1")
        assert draft.invalid.value is False
        assert draft.errors.value == []
        assert changes == []
        assert diffs == []

        controller.reset()
        assert changes == []
        assert diffs == []


@pytest.mark.spec("TEST-UIEDIT-012")
def test_data_editor_invalid_only_edit_then_reset_emits_one_empty_diff() -> None:
    _committed_sig, _committed_field, applied, controller, draft = _make_draft_controller([{"score": 1}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": draft,
        "columns": [{"key": "score", "editor_type": "number"}],
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "abc")
        assert draft.invalid.value is True
        assert changes == []
        assert diffs == []

        controller.reset()

        assert applied == []
        assert changes == []
        assert _empty_diff_count(diffs) == 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert draft.invalid.value is False
        assert draft.errors.value == []
        assert draft.dirty.value is False
        assert _cell_text(body, 0, 0) == "1"


@pytest.mark.spec("TEST-UIEDIT-012")
def test_data_editor_two_invalid_edits_block_apply_until_both_fixed_then_commit_once() -> None:
    committed_sig, _committed_field, applied, controller, draft = _make_draft_controller([{"score": 1}, {"score": 2}])
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": draft,
        "columns": [{"key": "score", "editor_type": "number"}],
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "abc")
        _edit_text_cell(body, 1, 0, "xyz")
        assert draft.invalid.value is True

        _edit_text_cell(body, 0, 0, "10")
        assert draft.invalid.value is True
        assert diffs[-1] == {"added": [], "edited": {0: {"score": 10}}, "deleted": []}
        change_count = len(changes)
        diff_count = len(diffs)

        controller.apply()
        assert committed_sig.value == [{"score": 1}, {"score": 2}]
        assert applied == []
        assert len(changes) == change_count
        assert len(diffs) == diff_count
        assert draft.invalid.value is True

        _edit_text_cell(body, 1, 0, "2")
        assert draft.invalid.value is False
        assert draft.errors.value == []
        assert len(changes) == change_count
        assert len(diffs) == diff_count
        assert draft.dirty.value is True
        assert controller.dirty.value is True

        controller.apply()
        assert committed_sig.value == [{"score": 10}, {"score": 2}]
        assert applied == [{"rows": [{"score": 10}, {"score": 2}]}]
        assert len(changes) == change_count
        assert len(diffs) == diff_count + 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert draft.dirty.value is False
        assert controller.dirty.value is False


@pytest.mark.spec("TEST-UIEDIT-012")
def test_data_editor_clean_reset_zero_and_dirty_edit_reset_one_empty_diff() -> None:
    committed_sig, _committed_field, applied, controller, draft = _make_draft_controller(
        [{"name": "Alice", "score": 1}]
    )
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": draft,
        "columns": [{"key": "name"}, {"key": "score", "editor_type": "number"}],
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        controller.reset()
        assert changes == []
        assert diffs == []
        assert applied == []

        _edit_text_cell(body, 0, 0, "Alicia")
        _edit_text_cell(body, 0, 1, "abc")
        assert draft.dirty.value is True
        assert draft.invalid.value is True
        change_count = len(changes)
        diff_count = len(diffs)

        controller.reset()

        assert applied == []
        assert committed_sig.value == [{"name": "Alice", "score": 1}]
        assert len(changes) == change_count
        assert len(diffs) == diff_count + 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert draft.invalid.value is False
        assert draft.errors.value == []
        assert draft.dirty.value is False
        assert _cell_text(body, 0, 0) == "Alice"
        assert _cell_text(body, 0, 1) == "1"


@pytest.mark.spec("TEST-UIEDIT-012")
def test_data_editor_reset_token_field_mode_leaves_dirty_and_emits_one_empty_diff() -> None:
    committed_sig, _committed_field, applied, controller, draft = _make_draft_controller([{"score": 1}])
    reset_token: Signal[Any] = Signal(0)
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": draft,
        "columns": [{"key": "score", "editor_type": "number"}],
        "reset_token": reset_token,
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "abc")
        assert draft.dirty.value is True
        assert draft.invalid.value is True
        assert changes == []
        assert diffs == []

        reset_token.value = 1

        assert changes == []
        assert _empty_diff_count(diffs) == 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert draft.dirty.value is True
        assert draft.invalid.value is False
        assert draft.errors.value == []
        assert _cell_text(body, 0, 0) == "1"
        assert committed_sig.value == [{"score": 1}]
        assert controller.dirty.value is False

        controller.apply()
        assert applied == []
        assert draft.dirty.value is True

        controller.reset()
        assert draft.dirty.value is False


@pytest.mark.spec("TEST-UIEDIT-012")
def test_data_editor_external_replacement_emits_one_empty_diff_without_on_change() -> None:
    rows_sig: Signal[Any] = Signal([{"name": "Alice", "score": 1}])
    field = use_field(rows_sig)
    changes: list[Any] = []
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "field": field,
        "columns": [{"key": "name"}, {"key": "score", "editor_type": "number"}],
        "on_change": changes.append,
        "on_diff": diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        change_count = len(changes)
        diff_count = len(diffs)

        rows_sig.value = [{"name": "Carol", "score": 99}]

        assert len(changes) == change_count
        assert len(diffs) == diff_count + 1
        assert diffs[-1] == {"added": [], "edited": {}, "deleted": []}
        assert _cell_text(body, 0, 0) == "Carol"
        assert _cell_text(body, 0, 1) == "99"

        _edit_text_cell(body, 0, 0, "Alice")
        assert diffs[-1] == {"added": [], "edited": {0: {"name": "Alice"}}, "deleted": []}
