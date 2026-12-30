"""Acceptance tests for DataEditor data sources, editing, and validation."""

from __future__ import annotations

import asyncio
import contextlib
import datetime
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
from webcompy.elements import div, span, switch
from webcompy.exception import WebComPyException
from webcompy.forms import use_field
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import Computed, ReactiveList, Signal, readonly
from webcompy_testing import (
    FakeAsyncSchedulerPort,
    FakeBrowserHostPort,
    TestRenderer,
    VirtualDOMEvent,
    create_test_app,
    render_app_html,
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
    attr_value = _attr(control, "value")
    if attr_value is not None:
        return str(attr_value)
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


def _by_role(body: Any, role: str) -> list[Any]:
    return _find_all(body, lambda n: _attr(n, "role") == role)


def _pill_buttons(body: Any) -> list[Any]:
    return _by_tag(body, "button")


def _checked_indices(body: Any) -> list[int]:
    return [i for i, node in enumerate(_by_role(body, "radio")) if _attr(node, "aria-checked") == "true"]


def _pressed_indices(body: Any) -> list[int]:
    return [i for i, node in enumerate(_pill_buttons(body)) if _attr(node, "aria-pressed") == "true"]


def _is_disabled_node(node: Any) -> bool:
    return _attr(node, "disabled") is not None or bool(getattr(node, "disabled", False))


def _press_key(node: Any, key: str) -> Any:
    event = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
    cast("Any", event).key = key
    node.dispatchEvent(event)
    return event


def _active_element(holder: dict[str, Any]) -> Any:
    host = holder.get("host")
    if host is None:
        return None
    getter = host.create_js_global_getter(
        "document",
        wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
    )
    return getter()


def _pills_options() -> Any:
    return [
        {"value": "a", "label": "A"},
        {"value": "b", "label": "B", "disabled": True},
        {"value": "c", "label": "C"},
    ]


def _input_by_type(body: Any, input_type: str, index: int = 0) -> Any:
    inputs = [node for node in _by_tag(body, "input") if _attr(node, "type") == input_type]
    assert len(inputs) > index, f"expected an input of type {input_type}"
    return inputs[index]


def _dom_value(node: Any) -> Any:
    value = getattr(node, "value", None)
    if value not in (None, ""):
        return value
    return node.getAttribute("value")


def _type_into(node: Any, value: Any) -> None:
    node.value = value
    _dispatch(node, "input")
    _dispatch(node, "change")


def _type_empty_with_validity(node: Any, bad_input: bool) -> None:
    node.value = ""
    node.validity = SimpleNamespace(badInput=bad_input)
    _dispatch(node, "input")
    _dispatch(node, "change")


def _error_region_id(body: Any) -> Any:
    region = next(n for n in _find_all(body, lambda n: _attr(n, "role") == "alert"))
    return region.getAttribute("id")


@pytest.mark.spec("TEST-UIEDIT-003")
def test_pills_single_defaults_falsy_values_and_clearable_keyboard() -> None:
    holder: dict[str, Any] = {}
    signal: Signal[Any] = Signal("a")

    @define_component(custom_element_name=_next_name("acc-uiedit-pills-single"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["host"] = inject(HOST_PORT_KEY, default=None)
        return ui_headless.Pills({"value": signal, "options": _pills_options()})

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        assert len(_by_role(body, "radiogroup")) == 1
        radios = _by_role(body, "radio")
        assert [r.textContent.strip() for r in radios] == ["A", "B", "C"]
        assert _checked_indices(body) == [0]
        assert [r.getAttribute("tabindex") for r in radios] == ["0", "-1", "-1"]
        root = _by_role(body, "radiogroup")[0]
        assert root.getAttribute("name") is None
        assert root.getAttribute("required") is None

        _press_key(radios[0], "ArrowRight")
        assert signal.value == "c"
        assert _checked_indices(body) == [2]
        assert _active_element(holder) is _by_role(body, "radio")[2]
        assert [_attr(r, "tabindex") for r in _by_role(body, "radio")] == ["-1", "-1", "0"]

        _press_key(_by_role(body, "radio")[2], "ArrowRight")
        assert signal.value == "a"
        _press_key(_by_role(body, "radio")[0], "ArrowLeft")
        assert signal.value == "c"
        _press_key(_by_role(body, "radio")[2], "Home")
        assert signal.value == "a"
        _press_key(_by_role(body, "radio")[0], "End")
        assert signal.value == "c"

        _click(_by_role(body, "radio")[2])
        assert signal.value is None
        assert _checked_indices(body) == []

    retained: Signal[Any] = Signal("a")
    retained_props: dict[str, Any] = {"value": retained, "options": _pills_options(), "clearable": False}
    with TestRenderer.render(_page_for(ui_headless.Pills, retained_props)) as result:
        body = result.body_node
        assert body is not None
        _click(_by_role(body, "radio")[0])
        assert retained.value == "a"

    falsy_signal: Signal[Any] = Signal(0)
    falsy_options: list[dict[str, Any]] = [
        {"value": 0, "label": "Zero"},
        {"value": "", "label": "Empty"},
        {"value": "x", "label": "X"},
    ]
    with TestRenderer.render(_page_for(ui_headless.Pills, {"value": falsy_signal, "options": falsy_options})) as result:
        body = result.body_node
        assert body is not None
        assert _checked_indices(body) == [0]
        _click(_by_role(body, "radio")[1])
        assert falsy_signal.value == ""
        assert _checked_indices(body) == [1]
        _click(_by_role(body, "radio")[2])
        assert falsy_signal.value == "x"
        assert _checked_indices(body) == [2]


@pytest.mark.spec("TEST-UIEDIT-003")
def test_pills_multi_none_focus_only_arrows_and_space_enter_prevent_default() -> None:
    holder: dict[str, Any] = {}
    signal: Signal[Any] = Signal(None)
    changes: list[Any] = []

    @define_component(custom_element_name=_next_name("acc-uiedit-pills-multi"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["host"] = inject(HOST_PORT_KEY, default=None)
        return ui_headless.Pills(
            {
                "value": signal,
                "options": _pills_options(),
                "selection_mode": "multi",
                "on_change": changes.append,
            }
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        assert len(_by_role(body, "group")) == 1
        assert _by_role(body, "radio") == []
        assert _pressed_indices(body) == []

        buttons = _pill_buttons(body)
        _press_key(buttons[0], "ArrowRight")
        assert signal.value is None
        assert changes == []
        assert _active_element(holder) is _pill_buttons(body)[2]
        _press_key(_pill_buttons(body)[2], "ArrowRight")
        assert _active_element(holder) is _pill_buttons(body)[0]
        _press_key(_pill_buttons(body)[0], "End")
        assert _active_element(holder) is _pill_buttons(body)[2]
        _press_key(_pill_buttons(body)[2], "Home")
        assert _active_element(holder) is _pill_buttons(body)[0]
        assert signal.value is None
        assert changes == []

        space_event = _press_key(_pill_buttons(body)[0], " ")
        assert space_event.defaultPrevented is True
        assert signal.value == ["a"]
        assert changes[-1] == ["a"]
        assert _pressed_indices(body) == [0]

        enter_event = _press_key(_pill_buttons(body)[2], "Enter")
        assert enter_event.defaultPrevented is True
        assert signal.value == ["a", "c"]
        assert changes[-1] == ["a", "c"]
        assert _pressed_indices(body) == [0, 2]

        space_again = _press_key(_pill_buttons(body)[0], " ")
        assert space_again.defaultPrevented is True
        assert signal.value == ["c"]


@pytest.mark.spec("TEST-UIEDIT-003")
def test_pills_disabled_and_required_attrs() -> None:
    signal: Signal[Any] = Signal("a")
    props: dict[str, Any] = {"value": signal, "options": _pills_options(), "required": True}
    with TestRenderer.render(_page_for(ui_headless.Pills, props)) as result:
        body = result.body_node
        assert body is not None
        root = _by_role(body, "radiogroup")[0]
        assert root.getAttribute("aria-required") == "true"
        radios = _by_role(body, "radio")
        assert not _is_disabled_node(radios[0])
        assert radios[0].getAttribute("aria-disabled") is None
        assert _is_disabled_node(radios[1])
        assert radios[1].getAttribute("aria-disabled") == "true"
        assert not _is_disabled_node(radios[2])
        _click(radios[1])
        assert signal.value == "a"

    multi_signal: Signal[Any] = Signal(None)
    multi_props: dict[str, Any] = {
        "value": multi_signal,
        "options": _pills_options(),
        "selection_mode": "multi",
        "required": True,
    }
    with TestRenderer.render(_page_for(ui_headless.Pills, multi_props)) as result:
        body = result.body_node
        assert body is not None
        root = _by_role(body, "group")[0]
        assert root.getAttribute("aria-required") is None
        assert root.getAttribute("name") is None
        assert root.getAttribute("required") is None

    group_disabled: Signal[Any] = Signal("a")
    disabled_props: dict[str, Any] = {
        "value": group_disabled,
        "options": [{"value": "a", "label": "A"}, {"value": "b", "label": "B"}],
        "disabled": True,
    }
    with TestRenderer.render(_page_for(ui_headless.Pills, disabled_props)) as result:
        body = result.body_node
        assert body is not None
        for radio in _by_role(body, "radio"):
            assert _is_disabled_node(radio)
            assert radio.getAttribute("aria-disabled") == "true"
        _click(_by_role(body, "radio")[1])
        assert group_disabled.value == "a"
        _press_key(_by_role(body, "radio")[0], "ArrowRight")
        assert group_disabled.value == "a"

    reactive_disabled: Signal[Any] = Signal(False)
    reactive_signal: Signal[Any] = Signal("a")
    reactive_props: dict[str, Any] = {
        "value": reactive_signal,
        "options": [{"value": "a", "label": "A"}, {"value": "b", "label": "B"}],
        "disabled": reactive_disabled,
    }
    with TestRenderer.render(_page_for(ui_headless.Pills, reactive_props)) as result:
        body = result.body_node
        assert body is not None
        _click(_by_role(body, "radio")[1])
        assert reactive_signal.value == "b"
        reactive_disabled.value = True
        for radio in _by_role(body, "radio"):
            assert _is_disabled_node(radio)
            assert radio.getAttribute("aria-disabled") == "true"
        _click(_by_role(body, "radio")[0])
        assert reactive_signal.value == "b"
        reactive_disabled.value = False
        _click(_by_role(body, "radio")[0])
        assert reactive_signal.value == "a"


@pytest.mark.spec("TEST-UIEDIT-003")
def test_pills_all_disabled_noop() -> None:
    signal: Signal[Any] = Signal("a")
    options: list[dict[str, Any]] = [
        {"value": "a", "label": "A", "disabled": True},
        {"value": "b", "label": "B", "disabled": True},
    ]
    with TestRenderer.render(_page_for(ui_headless.Pills, {"value": signal, "options": options})) as result:
        body = result.body_node
        assert body is not None
        assert _checked_indices(body) == [0]
        for key in ("ArrowRight", "ArrowLeft", "Home", "End"):
            _press_key(_by_role(body, "radio")[0], key)
            assert signal.value == "a"
            assert _checked_indices(body) == [0]
        _click(_by_role(body, "radio")[1])
        assert signal.value == "a"


@pytest.mark.spec("TEST-UIEDIT-003")
def test_pills_invalid_options_and_selection_mode_raise_sync_errors() -> None:
    component = ui_headless.Pills
    for bad_options in ([], 123, "abc", b"abc", bytearray(b"abc"), memoryview(b"abc")):
        _assert_render_raises(component, {"options": bad_options, "value": "a"}, ValueError)

    _assert_render_raises(component, {"options": [123], "value": "a"}, TypeError)
    _assert_render_raises(component, {"options": [{"value": 1}], "value": 1}, ValueError)
    _assert_render_raises(component, {"options": [{"label": "A"}], "value": "a"}, ValueError)
    _assert_render_raises(component, {"options": [{"value": 1, "label": 2}], "value": 1}, ValueError)
    _assert_render_raises(
        component,
        {"options": _pills_options(), "value": "a", "selection_mode": "x"},
        ValueError,
    )


@pytest.mark.spec("TEST-UIEDIT-003")
def test_pills_dual_binding_bare_on_change_and_non_writable_raise() -> None:
    field = use_field(cast("Any", Signal("a")))
    for editor in (ui_headless.Pills, ui.Pills, ui_components.Pills):
        _assert_render_raises(editor, {"field": field, "value": None, "options": _pills_options()}, WebComPyException)
        _assert_render_raises(
            editor,
            {"field": field, "value": "a", "options": _pills_options()},
            WebComPyException,
        )
        _assert_render_raises(editor, {"on_change": lambda _v: None, "options": _pills_options()}, WebComPyException)

    backing: Signal[Any] = Signal("a")
    computed = Computed(lambda: backing.value)
    reactive_list = ReactiveList(["a"])
    readonly_sig = readonly(Signal("a"))
    for bad_value in (computed, readonly_sig):
        _assert_render_raises(
            ui_headless.Pills,
            {"value": bad_value, "options": _pills_options()},
            WebComPyException,
        )
    _assert_render_raises(
        ui_headless.Pills,
        {"value": reactive_list, "options": _pills_options(), "selection_mode": "multi"},
        WebComPyException,
    )
    _assert_render_raises(
        ui.Pills,
        {"value": computed, "options": _pills_options()},
        WebComPyException,
    )


@pytest.mark.spec("TEST-UIEDIT-003")
def test_pills_multi_bad_value_sync_and_live_type_error_without_mutating_producer() -> None:
    for bad_value in ("abc", 123, b"abc", bytearray(b"abc"), memoryview(b"abc")):
        _assert_render_raises(
            ui_headless.Pills,
            {"value": bad_value, "options": _pills_options(), "selection_mode": "multi"},
            TypeError,
        )
    _assert_render_raises(
        ui_headless.Pills,
        {"value": Signal("abc"), "options": _pills_options(), "selection_mode": "multi"},
        TypeError,
    )

    signal: Signal[Any] = Signal(["a"])
    props: dict[str, Any] = {"value": signal, "options": _pills_options(), "selection_mode": "multi"}
    with _captured_render(_page_for(ui_headless.Pills, props)) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _pressed_indices(body) == [0]
        errors.clear()
        signal.value = cast("Any", "abc")
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert signal.value == "abc"
        assert _pressed_indices(body) == []
        _click(_pill_buttons(body)[0])
        assert signal.value == ["a"]


@pytest.mark.spec("TEST-UIEDIT-003")
def test_pills_value_none_binding_headless_and_themed() -> None:
    for editor in (ui_headless.Pills, ui.Pills, ui_components.Pills):
        signal: Signal[Any] = Signal(None)
        changes: list[Any] = []
        props: dict[str, Any] = {"value": signal, "options": _pills_options(), "on_change": changes.append}
        with TestRenderer.render(_page_for(editor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _checked_indices(body) == []
            _click(_by_role(body, "radio")[0])
            assert signal.value == "a"
            assert changes == ["a"]

    static_changes: list[Any] = []
    static_props: dict[str, Any] = {
        "value": None,
        "options": _pills_options(),
        "selection_mode": "multi",
        "on_change": static_changes.append,
    }
    with TestRenderer.render(_page_for(ui_headless.Pills, static_props)) as result:
        body = result.body_node
        assert body is not None
        _click(_pill_buttons(body)[2])
        assert static_changes == [["c"]]


@pytest.mark.spec("TEST-UIEDIT-003")
def test_pills_field_formfield_gating() -> None:
    def require_value(value: Any) -> str | None:
        return "required" if value is None else None

    field = use_field(cast("Any", Signal(None)), validators=[require_value])

    @define_component(custom_element_name=_next_name("acc-uiedit-pills-field"))
    def Page(_context: ComponentContext[None]) -> Any:
        return ui.FormField(
            {"field": field, "label": "Choice"},
            slots={"default": lambda: ui.Pills({"field": field, "options": _pills_options()})},
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        root = _by_role(body, "radiogroup")[0]
        assert root.getAttribute("data-state") != "invalid"
        _dispatch(_by_role(body, "radio")[0], "blur")
        assert field.touched.value is True
        assert root.getAttribute("data-state") == "invalid"
        assert root.getAttribute("aria-invalid") == "true"
        assert root.getAttribute("aria-describedby") == _error_region_id(body)
        _click(_by_role(body, "radio")[0])
        assert field.value.value == "a"
        assert field.dirty.value is True
        assert field.invalid.value is False
        assert root.getAttribute("data-state") != "invalid"
        assert root.getAttribute("aria-invalid") is None


@pytest.mark.spec("TEST-UIEDIT-003")
def test_pills_unmount_via_switch_detaches_observers() -> None:
    signal: Signal[Any] = Signal(["a"])
    show_signal: Signal[bool] = Signal(True)
    holder: dict[str, Any] = {}

    @define_component(custom_element_name=_next_name("acc-uiedit-pills-switch"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return switch(
            {
                "case": show_signal,
                "generator": lambda: ui_headless.Pills(
                    {"value": signal, "options": _pills_options(), "selection_mode": "multi"}
                ),
            },
            default=lambda: div(),
        )

    with _captured_render(Page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _pressed_indices(body) == [0]
        show_signal.value = False
        _flush(holder, result)
        assert _pill_buttons(body) == []
        errors.clear()
        signal.value = cast("Any", "abc")
        _flush(holder, result)
        assert [e for e in errors if isinstance(e, TypeError)] == []
        assert signal.value == "abc"


@pytest.mark.spec("TEST-UIEDIT-017")
def test_pills_multi_on_change_fresh_copy_signal_and_field() -> None:
    signal: Signal[Any] = Signal(["a"])
    changes: list[Any] = []
    props: dict[str, Any] = {
        "value": signal,
        "options": _pills_options(),
        "selection_mode": "multi",
        "on_change": changes.append,
    }
    with TestRenderer.render(_page_for(ui_headless.Pills, props)) as result:
        body = result.body_node
        assert body is not None
        _click(_pill_buttons(body)[2])
        assert changes[-1] == ["a", "c"]
        assert signal.value == ["a", "c"]
        assert changes[-1] is not signal.value
        changes[-1][0] = "hacked"
        changes[-1].append("hacked")
        assert signal.value == ["a", "c"]
        _click(_pill_buttons(body)[2])
        assert signal.value == ["a"]
        assert changes[-1] == ["a"]

    backing: Signal[Any] = Signal(["a"])
    field = use_field(backing)
    field_changes: list[Any] = []
    field_props: dict[str, Any] = {
        "field": field,
        "options": _pills_options(),
        "selection_mode": "multi",
        "on_change": field_changes.append,
    }
    with TestRenderer.render(_page_for(ui_headless.Pills, field_props)) as result:
        body = result.body_node
        assert body is not None
        _click(_pill_buttons(body)[2])
        assert field_changes[-1] == ["a", "c"]
        assert field.value.value == ["a", "c"]
        assert field_changes[-1] is not field.value.value
        field_changes[-1][0] = "hacked"
        field_changes[-1].append("hacked")
        assert field.value.value == ["a", "c"]


@pytest.mark.spec("TEST-UIEDIT-004")
def test_time_input_valid_commits_precision_clear_and_option_c_retention() -> None:
    signal: Signal[Any] = Signal("09:30")
    changes: list[Any] = []
    props: dict[str, Any] = {"value": signal, "on_change": changes.append}
    with TestRenderer.render(_page_for(ui_headless.TimeInput, props)) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        assert _dom_value(node) == "09:30"

        _type_into(node, "25:00")
        assert signal.value == "09:30"
        assert changes == []
        assert _dom_value(node) == "25:00"
        assert node.getAttribute("data-state") == "invalid"

        _type_into(node, "09:30")
        assert signal.value == "09:30"
        assert changes == ["09:30"]
        assert node.getAttribute("data-state") != "invalid"

        _type_into(node, "09:30:15")
        assert signal.value == "09:30:15"
        assert changes[-1] == "09:30:15"

        _type_into(node, "")
        assert signal.value is None
        assert changes[-1] is None
        assert _dom_value(node) in (None, "")


@pytest.mark.spec("TEST-UIEDIT-004")
def test_date_time_input_valid_commits_precision_clear_and_option_c_retention() -> None:
    signal: Signal[Any] = Signal("2026-02-10T10:00")
    changes: list[Any] = []
    props: dict[str, Any] = {"value": signal, "on_change": changes.append}
    with TestRenderer.render(_page_for(ui_headless.DateTimeInput, props)) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "datetime-local")
        assert _dom_value(node) == "2026-02-10T10:00"

        _type_into(node, "2026-02-30T10:00")
        assert signal.value == "2026-02-10T10:00"
        assert changes == []
        assert _dom_value(node) == "2026-02-30T10:00"
        assert node.getAttribute("data-state") == "invalid"

        _type_into(node, "2026-02-10T10:00")
        assert signal.value == "2026-02-10T10:00"
        assert changes == ["2026-02-10T10:00"]
        assert node.getAttribute("data-state") != "invalid"

        _type_into(node, "2026-02-10T10:00:15")
        assert signal.value == "2026-02-10T10:00:15"
        assert changes[-1] == "2026-02-10T10:00:15"

        _type_into(node, "")
        assert signal.value is None
        assert changes[-1] is None


@pytest.mark.spec("TEST-UIEDIT-004")
def test_time_and_date_time_invalid_programmatic_values_raise_sync_errors() -> None:
    for bad in (datetime.time(9, 30), 123, Signal(datetime.time(9, 30))):
        _assert_render_raises(ui_headless.TimeInput, {"value": bad}, TypeError)

    time_field = use_field(cast("Any", Signal(datetime.time(9, 30))))
    _assert_render_raises(ui_headless.TimeInput, {"field": time_field}, TypeError)

    for bad_iso in (
        "",
        "25:00",
        "12:30Z",
        "09:30\n",
        "\uff10\uff19:\uff13\uff10",
        "9:30",
        "09:30:00.123",
        "09:30+09:00",
    ):
        _assert_render_raises(ui_headless.TimeInput, {"value": bad_iso}, ValueError)
        _assert_render_raises(ui_headless.TimeInput, {"value": Signal(bad_iso)}, ValueError)

    for bad in (
        datetime.datetime(2026, 1, 1, 9, 30),
        datetime.date(2026, 1, 1),
        123,
        Signal(datetime.datetime(2026, 1, 1, 9, 30)),
    ):
        _assert_render_raises(ui_headless.DateTimeInput, {"value": bad}, TypeError)

    date_time_field = use_field(cast("Any", Signal(datetime.datetime(2026, 1, 1, 9, 30))))
    _assert_render_raises(ui_headless.DateTimeInput, {"field": date_time_field}, TypeError)

    for bad_iso in (
        "",
        "2026-02-30T10:00",
        "2026-02-10 10:00",
        "2026-02-10T10:00Z",
        "2026-02-10T10:00+09:00",
        "2026-02-10T25:00",
        "2026-02-10T10:00\n",
        "\uff12\uff10\uff12\uff16-02-10T10:00",
    ):
        _assert_render_raises(ui_headless.DateTimeInput, {"value": bad_iso}, ValueError)

    out_signal: Signal[Any] = Signal("08:00")
    with TestRenderer.render(
        _page_for(ui_headless.TimeInput, {"value": out_signal, "min": "09:00", "max": "17:00"})
    ) as result:
        body = result.body_node
        assert body is not None
        assert _dom_value(_input_by_type(body, "time")) == "08:00"

    out_dt_signal: Signal[Any] = Signal("2026-01-01T08:00")
    with TestRenderer.render(
        _page_for(
            ui_headless.DateTimeInput,
            {"value": out_dt_signal, "min": "2026-01-01T09:00", "max": "2026-01-01T17:00"},
        )
    ) as result:
        body = result.body_node
        assert body is not None
        assert _dom_value(_input_by_type(body, "datetime-local")) == "2026-01-01T08:00"


@pytest.mark.spec("TEST-UIEDIT-004")
def test_time_and_date_time_user_invalid_inputs_retained_and_bad_input() -> None:
    time_signal: Signal[Any] = Signal("09:30")
    time_changes: list[Any] = []
    with TestRenderer.render(
        _page_for(ui_headless.TimeInput, {"value": time_signal, "on_change": time_changes.append})
    ) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        for bad_text in ("09:30\n", "\uff10\uff19:\uff13\uff10", "12:30Z", "2026-02-10 10:00", "09:30:00.5"):
            _type_into(node, bad_text)
            assert time_signal.value == "09:30"
            assert time_changes == []
            assert _dom_value(node) == bad_text
            assert node.getAttribute("data-state") == "invalid"
        _type_empty_with_validity(node, True)
        assert time_signal.value == "09:30"
        assert time_changes == []
        assert node.getAttribute("data-state") == "invalid"
        _type_empty_with_validity(node, False)
        assert time_signal.value is None
        assert time_changes == [None]

    dt_signal: Signal[Any] = Signal("2026-02-10T10:00")
    dt_changes: list[Any] = []
    with TestRenderer.render(
        _page_for(ui_headless.DateTimeInput, {"value": dt_signal, "on_change": dt_changes.append})
    ) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "datetime-local")
        for bad_text in ("2026-02-30T10:00", "2026-02-10 10:00", "2026-02-10T10:00Z", "2026-02-10T10:00\n"):
            _type_into(node, bad_text)
            assert dt_signal.value == "2026-02-10T10:00"
            assert dt_changes == []
            assert _dom_value(node) == bad_text
            assert node.getAttribute("data-state") == "invalid"
        _type_empty_with_validity(node, True)
        assert dt_signal.value == "2026-02-10T10:00"
        assert node.getAttribute("data-state") == "invalid"


@pytest.mark.spec("TEST-UIEDIT-004")
def test_time_and_date_time_name_disabled_required_step_and_bounds_forwarding() -> None:
    time_signal: Signal[Any] = Signal("10:00")
    time_props: dict[str, Any] = {
        "value": time_signal,
        "name": "start-time",
        "required": True,
        "step": 1,
        "min": "09:00",
        "max": "17:00",
    }
    with TestRenderer.render(_page_for(ui_headless.TimeInput, time_props)) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        assert node.getAttribute("name") == "start-time"
        assert node.getAttribute("required") is not None
        assert node.getAttribute("step") == "1"
        assert node.getAttribute("min") == "09:00"
        assert node.getAttribute("max") == "17:00"
        assert not _is_disabled_node(node)

        _type_into(node, "08:00")
        assert time_signal.value == "10:00"
        assert node.getAttribute("data-state") == "invalid"
        _type_into(node, "18:00")
        assert time_signal.value == "10:00"
        assert node.getAttribute("data-state") == "invalid"
        _type_into(node, "11:00")
        assert time_signal.value == "11:00"

    step_signal: Signal[Any] = Signal(None)
    step_value: Signal[Any] = Signal("10:00")
    with TestRenderer.render(_page_for(ui_headless.TimeInput, {"value": step_value, "step": step_signal})) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        assert node.getAttribute("step") is None
        step_signal.value = 60
        assert node.getAttribute("step") == "60"
        step_signal.value = None
        assert node.getAttribute("step") is None

    disabled_signal: Signal[bool] = Signal(True)
    disabled_time: Signal[Any] = Signal("10:00")
    with TestRenderer.render(
        _page_for(ui_headless.TimeInput, {"value": disabled_time, "disabled": disabled_signal})
    ) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        assert _is_disabled_node(node)
        _type_into(node, "11:00")
        assert disabled_time.value == "10:00"
        disabled_signal.value = False
        _type_into(node, "11:00")
        assert disabled_time.value == "11:00"

    min_signal: Signal[Any] = Signal("09:00")
    min_time: Signal[Any] = Signal("10:00")
    with TestRenderer.render(_page_for(ui_headless.TimeInput, {"value": min_time, "min": min_signal})) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        assert node.getAttribute("min") == "09:00"
        min_signal.value = "25:00"
        assert node.getAttribute("min") is None
        min_signal.value = "09:00+09:00"
        assert node.getAttribute("min") is None
        min_signal.value = cast("Any", datetime.time(9, 0))
        assert node.getAttribute("min") is None

    static_bad_signal: Signal[Any] = Signal("10:00")
    with TestRenderer.render(
        _page_for(
            ui_headless.TimeInput,
            {"value": static_bad_signal, "min": datetime.time(9, 0), "max": "25:00"},
        )
    ) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        assert node.getAttribute("min") is None
        assert node.getAttribute("max") is None
        _type_into(node, "08:00")
        assert static_bad_signal.value == "08:00"

    dt_signal: Signal[Any] = Signal("2026-01-01T10:00")
    dt_props_typed: dict[str, Any] = {
        "value": dt_signal,
        "name": "start-at",
        "required": True,
        "step": 1,
        "min": "2026-01-01T09:00",
        "max": "2026-01-01T17:00",
    }
    with TestRenderer.render(_page_for(ui_headless.DateTimeInput, dt_props_typed)) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "datetime-local")
        assert node.getAttribute("name") == "start-at"
        assert node.getAttribute("required") is not None
        assert node.getAttribute("step") == "1"
        assert node.getAttribute("min") == "2026-01-01T09:00"
        assert node.getAttribute("max") == "2026-01-01T17:00"
        _type_into(node, "2026-01-01T08:00")
        assert dt_signal.value == "2026-01-01T10:00"
        assert node.getAttribute("data-state") == "invalid"
        _type_into(node, "2026-01-01T18:00")
        assert dt_signal.value == "2026-01-01T10:00"
        _type_into(node, "2026-01-01T11:00")
        assert dt_signal.value == "2026-01-01T11:00"

    dt_min_signal: Signal[Any] = Signal("2026-01-01T09:00")
    dt_min_value: Signal[Any] = Signal("2026-01-01T10:00")
    with TestRenderer.render(
        _page_for(ui_headless.DateTimeInput, {"value": dt_min_value, "min": dt_min_signal})
    ) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "datetime-local")
        assert node.getAttribute("min") == "2026-01-01T09:00"
        dt_min_signal.value = "2026-01-01T09:00+09:00"
        assert node.getAttribute("min") is None
        dt_min_signal.value = cast("Any", datetime.datetime(2026, 1, 1, 9, 0))
        assert node.getAttribute("min") is None


@pytest.mark.spec("TEST-UIEDIT-004")
def test_time_and_date_time_live_signal_invalid_clears_draft_and_reports() -> None:
    time_signal: Signal[Any] = Signal("09:30")
    time_changes: list[Any] = []
    with _captured_render(
        _page_for(ui_headless.TimeInput, {"value": time_signal, "on_change": time_changes.append})
    ) as (result, errors):
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        _type_into(node, "99:99")
        assert _dom_value(node) == "99:99"
        errors.clear()
        bad_time = datetime.time(9, 30)
        time_signal.value = bad_time
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert time_signal.value is bad_time
        assert time_changes == []
        assert _dom_value(_input_by_type(body, "time")) in (None, "")
        time_signal.value = "10:00"
        _flush({}, result)
        assert _dom_value(_input_by_type(body, "time")) == "10:00"

    dt_signal: Signal[Any] = Signal("2026-01-01T09:30")
    with _captured_render(_page_for(ui_headless.DateTimeInput, {"value": dt_signal})) as (result, errors):
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "datetime-local")
        _type_into(node, "99:99")
        assert _dom_value(node) == "99:99"
        errors.clear()
        bad_dt = datetime.datetime(2026, 1, 1, 9, 30)
        dt_signal.value = bad_dt
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert dt_signal.value is bad_dt
        assert _dom_value(_input_by_type(body, "datetime-local")) in (None, "")
        dt_signal.value = "2026-01-01T10:00"
        _flush({}, result)
        assert _dom_value(_input_by_type(body, "datetime-local")) == "2026-01-01T10:00"


@pytest.mark.spec("TEST-UIEDIT-004")
def test_time_and_date_time_live_field_invalid_clears_parse_error_and_valid_update_clears_draft() -> None:
    time_backing: Signal[Any] = Signal("09:30")
    time_field = use_field(time_backing)
    with _captured_render(_page_for(ui_headless.TimeInput, {"field": time_field})) as (result, errors):
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        _type_into(node, "99:99")
        assert time_field.invalid.value is True
        assert time_field.errors.value
        errors.clear()
        bad_time = datetime.time(9, 30)
        time_backing.value = bad_time
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert time_backing.value is bad_time
        assert time_field.invalid.value is False
        assert time_field.errors.value == []
        assert _dom_value(_input_by_type(body, "time")) in (None, "")

        _type_into(_input_by_type(body, "time"), "99:99")
        assert time_field.invalid.value is True
        time_backing.value = "11:00"
        _flush({}, result)
        assert time_field.invalid.value is False
        assert time_field.errors.value == []
        assert _dom_value(_input_by_type(body, "time")) == "11:00"

    dt_backing: Signal[Any] = Signal("2026-01-01T09:30")
    dt_field = use_field(dt_backing)
    with _captured_render(_page_for(ui_headless.DateTimeInput, {"field": dt_field})) as (result, errors):
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "datetime-local")
        _type_into(node, "99:99")
        assert dt_field.invalid.value is True
        errors.clear()
        dt_backing.value = cast("Any", 123)
        type_errors = [e for e in errors if isinstance(e, TypeError)]
        assert len(type_errors) == 1
        assert dt_field.invalid.value is False
        assert dt_field.errors.value == []
        assert _dom_value(_input_by_type(body, "datetime-local")) in (None, "")

        _type_into(_input_by_type(body, "datetime-local"), "99:99")
        assert dt_field.invalid.value is True
        dt_backing.value = "2026-01-01T11:00"
        _flush({}, result)
        assert dt_field.invalid.value is False
        assert _dom_value(_input_by_type(body, "datetime-local")) == "2026-01-01T11:00"


@pytest.mark.spec("TEST-UIEDIT-004")
def test_time_and_date_time_field_reset_clears_invalid_draft_via_controller() -> None:
    committed_signal: Signal[Any] = Signal("09:30")
    committed_field = use_field(committed_signal)
    applied: list[Any] = []
    controller = ui_headless.ParameterFormController({"at": committed_field}, on_apply=applied.append)
    draft = cast("Any", controller.drafts["at"])
    with TestRenderer.render(_page_for(ui_headless.TimeInput, {"field": draft})) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        _type_into(node, "99:99")
        assert draft.invalid.value is True
        assert _dom_value(node) == "99:99"
        controller.reset()
        assert draft.invalid.value is False
        assert draft.errors.value == []
        assert _dom_value(_input_by_type(body, "time")) == "09:30"
        assert applied == []

    dt_committed: Signal[Any] = Signal("2026-01-01T09:30")
    dt_committed_field = use_field(dt_committed)
    dt_applied: list[Any] = []
    dt_controller = ui_headless.ParameterFormController({"at": dt_committed_field}, on_apply=dt_applied.append)
    dt_draft = cast("Any", dt_controller.drafts["at"])
    with TestRenderer.render(_page_for(ui_headless.DateTimeInput, {"field": dt_draft})) as result:
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "datetime-local")
        _type_into(node, "99:99")
        assert dt_draft.invalid.value is True
        dt_controller.reset()
        assert dt_draft.invalid.value is False
        assert dt_draft.errors.value == []
        assert _dom_value(_input_by_type(body, "datetime-local")) == "2026-01-01T09:30"
        assert dt_applied == []


@pytest.mark.spec("TEST-UIEDIT-004")
def test_time_and_date_time_raw_and_field_formfield_gating() -> None:
    cases: list[tuple[Any, str, str, str, str]] = [
        (ui_headless.TimeInput, "time", "09:30", "25:00", "09:45"),
        (ui_headless.DateTimeInput, "datetime-local", "2026-01-01T09:30", "2026-02-30T10:00", "2026-01-01T09:45"),
    ]
    for component, input_type, initial, invalid_text, valid_text in cases:
        raw_signal: Signal[Any] = Signal(initial)
        with TestRenderer.render(_page_for(component, {"value": raw_signal})) as result:
            body = result.body_node
            assert body is not None
            node = _input_by_type(body, input_type)
            assert node.getAttribute("data-state") != "invalid"
            _type_into(node, invalid_text)
            assert raw_signal.value == initial
            assert node.getAttribute("data-state") == "invalid"
            _type_into(node, valid_text)
            assert raw_signal.value == valid_text
            assert node.getAttribute("data-state") != "invalid"

        field = use_field(cast("Any", Signal(initial)))

        @define_component(custom_element_name=_next_name("acc-uiedit-temporal-field"))
        def FieldPage(_context: ComponentContext[None], _c: Any = component, _f: Any = field) -> Any:
            return ui.FormField(
                {"field": _f, "label": "Value"},
                slots={"default": lambda: _c({"field": _f})},
            )

        with TestRenderer.render(FieldPage) as result:
            body = result.body_node
            assert body is not None
            node = _input_by_type(body, input_type)
            assert node.getAttribute("data-state") != "invalid"
            assert node.getAttribute("aria-invalid") is None
            _type_into(node, invalid_text)
            assert field.value.value == initial
            assert node.getAttribute("data-state") != "invalid"
            assert node.getAttribute("aria-invalid") is None
            _dispatch(node, "blur")
            assert field.touched.value is True
            assert node.getAttribute("data-state") == "invalid"
            assert node.getAttribute("aria-invalid") == "true"
            assert node.getAttribute("aria-describedby") == _error_region_id(body)
            _type_into(node, valid_text)
            assert field.value.value == valid_text
            assert field.invalid.value is False
            assert node.getAttribute("data-state") != "invalid"
            assert node.getAttribute("aria-invalid") is None


@pytest.mark.spec("TEST-UIEDIT-004")
def test_time_and_date_time_dual_binding_bare_on_change_non_writable_and_value_none() -> None:
    time_field = use_field(cast("Any", Signal("09:30")))
    dt_field = use_field(cast("Any", Signal("2026-01-01T09:30")))
    for editor in (ui_headless.TimeInput, ui.TimeInput, ui_components.TimeInput):
        _assert_render_raises(editor, {"field": time_field, "value": None}, WebComPyException)
        _assert_render_raises(editor, {"field": time_field, "value": "09:30"}, WebComPyException)
        _assert_render_raises(editor, {"on_change": lambda _v: None}, WebComPyException)
    for editor in (ui_headless.DateTimeInput, ui.DateTimeInput, ui_components.DateTimeInput):
        _assert_render_raises(editor, {"field": dt_field, "value": None}, WebComPyException)
        _assert_render_raises(editor, {"field": dt_field, "value": "2026-01-01T09:30"}, WebComPyException)
        _assert_render_raises(editor, {"on_change": lambda _v: None}, WebComPyException)

    time_backing: Signal[Any] = Signal("09:30")
    time_computed = Computed(lambda: time_backing.value)
    dt_backing: Signal[Any] = Signal("2026-01-01T09:30")
    dt_computed = Computed(lambda: dt_backing.value)
    _assert_render_raises(ui_headless.TimeInput, {"value": time_computed}, WebComPyException)
    _assert_render_raises(ui.TimeInput, {"value": time_computed}, WebComPyException)
    _assert_render_raises(ui_headless.DateTimeInput, {"value": dt_computed}, WebComPyException)
    _assert_render_raises(ui.DateTimeInput, {"value": dt_computed}, WebComPyException)

    for editor in (ui_headless.TimeInput, ui.TimeInput):
        time_none: Signal[Any] = Signal(None)
        time_changes: list[Any] = []
        with TestRenderer.render(_page_for(editor, {"value": time_none, "on_change": time_changes.append})) as result:
            body = result.body_node
            assert body is not None
            node = _input_by_type(body, "time")
            _type_into(node, "09:30")
            assert time_none.value == "09:30"
            assert time_changes == ["09:30"]

    for editor in (ui_headless.DateTimeInput, ui.DateTimeInput):
        dt_none: Signal[Any] = Signal(None)
        dt_changes: list[Any] = []
        with TestRenderer.render(_page_for(editor, {"value": dt_none, "on_change": dt_changes.append})) as result:
            body = result.body_node
            assert body is not None
            node = _input_by_type(body, "datetime-local")
            _type_into(node, "2026-01-01T09:30")
            assert dt_none.value == "2026-01-01T09:30"
            assert dt_changes == ["2026-01-01T09:30"]

    static_changes: list[Any] = []
    with TestRenderer.render(
        _page_for(ui_headless.TimeInput, {"value": None, "on_change": static_changes.append})
    ) as result:
        body = result.body_node
        assert body is not None
        _type_into(_input_by_type(body, "time"), "10:00")
        assert static_changes == ["10:00"]


@pytest.mark.spec("TEST-UIEDIT-004")
def test_time_and_date_time_unmount_via_switch_detaches_observers() -> None:
    time_signal: Signal[Any] = Signal("09:30")
    time_show: Signal[bool] = Signal(True)
    time_holder: dict[str, Any] = {}

    @define_component(custom_element_name=_next_name("acc-uiedit-time-switch"))
    def TimePage(_context: ComponentContext[None]) -> Any:
        time_holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return switch(
            {"case": time_show, "generator": lambda: ui_headless.TimeInput({"value": time_signal})},
            default=lambda: div(),
        )

    with _captured_render(TimePage) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _input_by_type(body, "time") is not None
        time_show.value = False
        _flush(time_holder, result)
        assert _by_tag(body, "input") == []
        errors.clear()
        time_signal.value = cast("Any", 123)
        _flush(time_holder, result)
        assert [e for e in errors if isinstance(e, TypeError)] == []
        assert time_signal.value == 123

    dt_signal: Signal[Any] = Signal("2026-01-01T09:30")
    dt_show: Signal[bool] = Signal(True)
    dt_holder: dict[str, Any] = {}

    @define_component(custom_element_name=_next_name("acc-uiedit-dt-switch"))
    def DtPage(_context: ComponentContext[None]) -> Any:
        dt_holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return switch(
            {"case": dt_show, "generator": lambda: ui_headless.DateTimeInput({"value": dt_signal})},
            default=lambda: div(),
        )

    with _captured_render(DtPage) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _input_by_type(body, "datetime-local") is not None
        dt_show.value = False
        _flush(dt_holder, result)
        assert _by_tag(body, "input") == []
        errors.clear()
        dt_signal.value = cast("Any", 123)
        _flush(dt_holder, result)
        assert [e for e in errors if isinstance(e, TypeError)] == []
        assert dt_signal.value == 123

    committed_signal: Signal[Any] = Signal("09:30")
    committed_field = use_field(committed_signal)
    applied: list[Any] = []
    controller = ui_headless.ParameterFormController({"at": committed_field}, on_apply=applied.append)
    draft = cast("Any", controller.drafts["at"])
    field_show: Signal[bool] = Signal(True)
    field_holder: dict[str, Any] = {}

    @define_component(custom_element_name=_next_name("acc-uiedit-time-field-switch"))
    def FieldPage(_context: ComponentContext[None]) -> Any:
        field_holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return switch(
            {"case": field_show, "generator": lambda: ui_headless.TimeInput({"field": draft})},
            default=lambda: div(),
        )

    with _captured_render(FieldPage) as (result, errors):
        body = result.body_node
        assert body is not None
        node = _input_by_type(body, "time")
        _type_into(node, "99:99")
        assert draft.invalid.value is True
        field_show.value = False
        _flush(field_holder, result)
        assert _by_tag(body, "input") == []
        errors.clear()
        committed_signal.value = cast("Any", 123)
        controller.reset()
        _flush(field_holder, result)
        assert [e for e in errors if isinstance(e, TypeError)] == []
        assert draft.invalid.value is False


def _anchors(body: Any) -> list[Any]:
    return _by_tag(body, "a")


def _anchor(body: Any) -> Any:
    anchors = _anchors(body)
    assert len(anchors) == 1
    return anchors[0]


@pytest.mark.spec("TEST-UIEDIT-005")
def test_feedback_variants_falsy_zero_and_positive_selection() -> None:
    thumbs: Signal[Any] = Signal(0)
    with TestRenderer.render(_page_for(ui_headless.Feedback, {"value": thumbs})) as result:
        body = result.body_node
        assert body is not None
        assert len(_by_role(body, "radiogroup")) == 1
        assert len(_by_role(body, "radio")) == 2
        assert _checked_indices(body) == [0]
        _click(_by_role(body, "radio")[1])
        assert thumbs.value == 1
        assert _checked_indices(body) == [1]
        _click(_by_role(body, "radio")[0])
        assert thumbs.value == 0
        assert _checked_indices(body) == [0]

    faces: Signal[Any] = Signal(0)
    faces_props: dict[str, Any] = {"value": faces, "variant": "faces"}
    with TestRenderer.render(_page_for(ui_headless.Feedback, faces_props)) as result:
        body = result.body_node
        assert body is not None
        assert len(_by_role(body, "radio")) == 5
        assert _checked_indices(body) == [0]
        _click(_by_role(body, "radio")[4])
        assert faces.value == 4
        assert _checked_indices(body) == [4]

    stars: Signal[Any] = Signal(None)
    stars_props: dict[str, Any] = {"value": stars, "variant": "stars"}
    with TestRenderer.render(_page_for(ui_headless.Feedback, stars_props)) as result:
        body = result.body_node
        assert body is not None
        assert len(_by_role(body, "radio")) == 5
        assert _checked_indices(body) == []
        _click(_by_role(body, "radio")[0])
        assert stars.value == 1
        assert _checked_indices(body) == [0]
        _click(_by_role(body, "radio")[4])
        assert stars.value == 5
        assert _checked_indices(body) == [4]

    themed: Signal[Any] = Signal(0)
    with TestRenderer.render(_page_for(ui.Feedback, {"value": themed})) as result:
        body = result.body_node
        assert body is not None
        assert _checked_indices(body) == [0]
        _click(_by_role(body, "radio")[1])
        assert themed.value == 1
        assert _checked_indices(body) == [1]


@pytest.mark.spec("TEST-UIEDIT-005")
def test_feedback_keyboard_arrows_home_end_roving_tabindex_and_focus() -> None:
    holder: dict[str, Any] = {}
    signal: Signal[Any] = Signal(1)

    @define_component(custom_element_name=_next_name("acc-uiedit-feedback-keys"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["host"] = inject(HOST_PORT_KEY, default=None)
        return ui_headless.Feedback({"value": signal})

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        radios = _by_role(body, "radio")
        assert [_attr(radio, "type") for radio in radios] == ["button", "button"]
        assert [_attr(radio, "tabindex") for radio in radios] == ["-1", "0"]
        assert _checked_indices(body) == [1]

        _press_key(radios[1], "ArrowRight")
        assert signal.value == 0
        assert _checked_indices(body) == [0]
        assert _active_element(holder) is _by_role(body, "radio")[0]
        assert [_attr(radio, "tabindex") for radio in _by_role(body, "radio")] == ["0", "-1"]

        _press_key(_by_role(body, "radio")[0], "ArrowLeft")
        assert signal.value == 1
        assert _active_element(holder) is _by_role(body, "radio")[1]

        _press_key(_by_role(body, "radio")[1], "Home")
        assert signal.value == 0
        assert _checked_indices(body) == [0]
        assert _active_element(holder) is _by_role(body, "radio")[0]

        _press_key(_by_role(body, "radio")[0], "End")
        assert signal.value == 1
        assert _checked_indices(body) == [1]
        assert _active_element(holder) is _by_role(body, "radio")[1]


@pytest.mark.spec("TEST-UIEDIT-005")
def test_feedback_native_button_space_enter_not_intercepted_and_click_activates() -> None:
    signal: Signal[Any] = Signal(None)
    changes: list[Any] = []
    props: dict[str, Any] = {"value": signal, "on_change": changes.append}
    with TestRenderer.render(_page_for(ui_headless.Feedback, props)) as result:
        body = result.body_node
        assert body is not None
        radios = _by_role(body, "radio")
        assert [_attr(radio, "type") for radio in radios] == ["button", "button"]

        space_event = _press_key(radios[1], " ")
        assert space_event.defaultPrevented is False
        assert signal.value is None
        assert changes == []

        enter_event = _press_key(radios[1], "Enter")
        assert enter_event.defaultPrevented is False
        assert signal.value is None
        assert changes == []

        _click(_by_role(body, "radio")[1])
        assert signal.value == 1
        assert changes == [1]
        assert _checked_indices(body) == [1]


@pytest.mark.spec("TEST-UIEDIT-005")
def test_feedback_clearable_true_clears_and_false_retains() -> None:
    stars: Signal[Any] = Signal(3)
    clearable_props: dict[str, Any] = {"value": stars, "variant": "stars", "clearable": True}
    with TestRenderer.render(_page_for(ui_headless.Feedback, clearable_props)) as result:
        body = result.body_node
        assert body is not None
        assert _checked_indices(body) == [2]
        _click(_by_role(body, "radio")[2])
        assert stars.value is None
        assert _checked_indices(body) == []

    retained: Signal[Any] = Signal(3)
    retained_props: dict[str, Any] = {"value": retained, "variant": "stars", "clearable": False}
    with TestRenderer.render(_page_for(ui_headless.Feedback, retained_props)) as result:
        body = result.body_node
        assert body is not None
        _click(_by_role(body, "radio")[2])
        assert retained.value == 3
        assert _checked_indices(body) == [2]


@pytest.mark.spec("TEST-UIEDIT-005")
def test_feedback_disabled_required_and_aria_attrs() -> None:
    labelled: Signal[Any] = Signal(1)
    labelled_props: dict[str, Any] = {"value": labelled, "aria_label": "Rate us", "required": True}
    with TestRenderer.render(_page_for(ui_headless.Feedback, labelled_props)) as result:
        body = result.body_node
        assert body is not None
        root = _by_role(body, "radiogroup")[0]
        assert root.getAttribute("aria-label") == "Rate us"
        assert root.getAttribute("aria-required") == "true"
        assert root.getAttribute("name") is None
        assert root.getAttribute("required") is None
        for radio in _by_role(body, "radio"):
            assert not _is_disabled_node(radio)
            assert radio.getAttribute("aria-disabled") is None

    plain: Signal[Any] = Signal(1)
    plain_props: dict[str, Any] = {"value": plain, "required": False}
    with TestRenderer.render(_page_for(ui_headless.Feedback, plain_props)) as result:
        body = result.body_node
        assert body is not None
        root = _by_role(body, "radiogroup")[0]
        assert root.getAttribute("aria-label") is None
        assert root.getAttribute("aria-required") is None

    disabled_signal: Signal[Any] = Signal(0)
    disabled_props: dict[str, Any] = {"value": disabled_signal, "disabled": True}
    with TestRenderer.render(_page_for(ui_headless.Feedback, disabled_props)) as result:
        body = result.body_node
        assert body is not None
        for radio in _by_role(body, "radio"):
            assert _is_disabled_node(radio)
            assert radio.getAttribute("aria-disabled") == "true"
        _click(_by_role(body, "radio")[1])
        assert disabled_signal.value == 0
        _press_key(_by_role(body, "radio")[0], "ArrowRight")
        assert disabled_signal.value == 0
        _press_key(_by_role(body, "radio")[0], "End")
        assert disabled_signal.value == 0


@pytest.mark.spec("TEST-UIEDIT-005")
def test_feedback_reactive_disabled_signal_click_and_keys() -> None:
    disabled: Signal[Any] = Signal(False)
    signal: Signal[Any] = Signal(0)
    props: dict[str, Any] = {"value": signal, "disabled": disabled}
    with TestRenderer.render(_page_for(ui_headless.Feedback, props)) as result:
        body = result.body_node
        assert body is not None
        _click(_by_role(body, "radio")[1])
        assert signal.value == 1

        disabled.value = True
        for radio in _by_role(body, "radio"):
            assert _is_disabled_node(radio)
            assert radio.getAttribute("aria-disabled") == "true"
        _click(_by_role(body, "radio")[0])
        assert signal.value == 1
        _press_key(_by_role(body, "radio")[1], "ArrowLeft")
        assert signal.value == 1
        _press_key(_by_role(body, "radio")[1], "Home")
        assert signal.value == 1

        disabled.value = False
        for radio in _by_role(body, "radio"):
            assert not _is_disabled_node(radio)
            assert radio.getAttribute("aria-disabled") is None
        _click(_by_role(body, "radio")[0])
        assert signal.value == 0


@pytest.mark.spec("TEST-UIEDIT-005")
def test_feedback_dual_binding_bare_on_change_and_non_writable_raise() -> None:
    field = use_field(cast("Any", Signal(0)))
    for editor in (ui_headless.Feedback, ui.Feedback, ui_components.Feedback):
        _assert_render_raises(editor, {"field": field, "value": None}, WebComPyException)
        _assert_render_raises(editor, {"field": field, "value": 0}, WebComPyException)
        _assert_render_raises(editor, {"on_change": lambda _v: None}, WebComPyException)

    backing: Signal[Any] = Signal(0)
    computed = Computed(lambda: backing.value)
    readonly_sig = readonly(Signal(0))
    reactive_list = ReactiveList([0])
    for bad_value in (computed, readonly_sig, reactive_list):
        _assert_render_raises(ui_headless.Feedback, {"value": bad_value}, WebComPyException)
        _assert_render_raises(ui.Feedback, {"value": bad_value}, WebComPyException)


@pytest.mark.spec("TEST-UIEDIT-005")
def test_feedback_value_none_stays_bound_headless_and_themed() -> None:
    for editor in (ui_headless.Feedback, ui.Feedback, ui_components.Feedback):
        signal: Signal[Any] = Signal(None)
        changes: list[Any] = []
        props: dict[str, Any] = {"value": signal, "on_change": changes.append}
        with TestRenderer.render(_page_for(editor, props)) as result:
            body = result.body_node
            assert body is not None
            assert _checked_indices(body) == []
            _click(_by_role(body, "radio")[1])
            assert signal.value == 1
            assert changes == [1]

    static_changes: list[Any] = []
    static_props: dict[str, Any] = {"value": None, "on_change": static_changes.append}
    with TestRenderer.render(_page_for(ui_headless.Feedback, static_props)) as result:
        body = result.body_node
        assert body is not None
        _click(_by_role(body, "radio")[0])
        assert static_changes == [0]


@pytest.mark.spec("TEST-UIEDIT-005")
def test_feedback_field_formfield_gating() -> None:
    def require_value(value: Any) -> str | None:
        return "required" if value is None else None

    field = use_field(cast("Any", Signal(None)), validators=[require_value])

    @define_component(custom_element_name=_next_name("acc-uiedit-feedback-field"))
    def Page(_context: ComponentContext[None]) -> Any:
        return ui.FormField(
            {"field": field, "label": "Rating"},
            slots={"default": lambda: ui.Feedback({"field": field})},
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        root = _by_role(body, "radiogroup")[0]
        assert root.getAttribute("data-state") != "invalid"
        _dispatch(_by_role(body, "radio")[0], "blur")
        assert field.touched.value is True
        assert root.getAttribute("data-state") == "invalid"
        assert root.getAttribute("aria-invalid") == "true"
        assert root.getAttribute("aria-describedby") == _error_region_id(body)
        _click(_by_role(body, "radio")[0])
        assert field.value.value == 0
        assert field.dirty.value is True
        assert field.invalid.value is False
        assert root.getAttribute("data-state") != "invalid"
        assert root.getAttribute("aria-invalid") is None


@pytest.mark.spec("TEST-UIEDIT-006")
def test_link_button_default_slot_external_override_and_rel_dedup() -> None:
    slot = {"default": lambda: "Open docs"}
    external_props: dict[str, Any] = {
        "href": "https://example.com/docs",
        "external": True,
        "target": "_self",
        "rel": "nofollow NOOPENER",
    }
    with TestRenderer.render(_page_for(ui_headless.LinkButton, external_props, slots=slot)) as result:
        body = result.body_node
        assert body is not None
        anchor = _anchor(body)
        assert (anchor.textContent or "").strip() == "Open docs"
        assert _attr(anchor, "href") == "https://example.com/docs"
        assert _attr(anchor, "target") == "_blank"
        assert _attr(anchor, "rel") == "nofollow noopener noreferrer"
        assert _attr(anchor, "role") is None
        assert _attr(anchor, "aria-disabled") is None

    blank_props: dict[str, Any] = {
        "href": "https://example.com/docs",
        "target": "_BLANK",
        "rel": "nofollow NOOPENER",
    }
    with TestRenderer.render(_page_for(ui_headless.LinkButton, blank_props, slots=slot)) as result:
        body = result.body_node
        assert body is not None
        anchor = _anchor(body)
        assert (_attr(anchor, "target") or "").lower() == "_blank"
        assert _attr(anchor, "rel") == "nofollow noopener noreferrer"

    plain_props: dict[str, Any] = {"href": "/docs"}
    with TestRenderer.render(_page_for(ui_headless.LinkButton, plain_props, slots=slot)) as result:
        body = result.body_node
        assert body is not None
        anchor = _anchor(body)
        assert _attr(anchor, "href") == "/docs"
        assert _attr(anchor, "target") is None
        assert _attr(anchor, "rel") is None
        assert _attr(anchor, "role") is None
        assert _attr(anchor, "aria-disabled") is None

    empty_target_props: dict[str, Any] = {"href": "/docs", "target": ""}
    with TestRenderer.render(_page_for(ui_headless.LinkButton, empty_target_props, slots=slot)) as result:
        body = result.body_node
        assert body is not None
        anchor = _anchor(body)
        assert _attr(anchor, "target") is None
        assert _attr(anchor, "rel") is None

    none_target_props: dict[str, Any] = {"href": "/docs", "target": None}
    with TestRenderer.render(_page_for(ui_headless.LinkButton, none_target_props, slots=slot)) as result:
        body = result.body_node
        assert body is not None
        anchor = _anchor(body)
        assert _attr(anchor, "target") is None
        assert _attr(anchor, "rel") is None
        assert _attr(anchor, "role") is None


@pytest.mark.spec("TEST-UIEDIT-006")
def test_link_button_reactive_href_and_disabled_lifecycle() -> None:
    href: Signal[Any] = Signal("https://example.com/a")
    disabled: Signal[Any] = Signal(False)
    props: dict[str, Any] = {"href": href, "disabled": disabled, "external": True}
    slot = {"default": lambda: "Docs"}
    with TestRenderer.render(_page_for(ui_headless.LinkButton, props, slots=slot)) as result:
        body = result.body_node
        assert body is not None
        anchor = _anchor(body)
        assert _attr(anchor, "href") == "https://example.com/a"
        assert _attr(anchor, "target") == "_blank"
        assert {"noopener", "noreferrer"} <= set((_attr(anchor, "rel") or "").split())
        assert _attr(anchor, "role") is None
        assert _attr(anchor, "aria-disabled") is None

        href.value = "https://example.com/b"
        assert _attr(anchor, "href") == "https://example.com/b"

        disabled.value = True
        assert _attr(anchor, "href") is None
        assert _attr(anchor, "target") is None
        assert _attr(anchor, "rel") is None
        assert _attr(anchor, "role") == "link"
        assert _attr(anchor, "aria-disabled") == "true"

        disabled.value = False
        assert _attr(anchor, "href") == "https://example.com/b"
        assert _attr(anchor, "target") == "_blank"
        assert {"noopener", "noreferrer"} <= set((_attr(anchor, "rel") or "").split())
        assert _attr(anchor, "role") is None
        assert _attr(anchor, "aria-disabled") is None


@pytest.mark.spec("TEST-UIEDIT-006")
def test_link_button_unsafe_reactive_href_while_disabled_then_reenable() -> None:
    href: Signal[Any] = Signal("https://example.com/a")
    disabled: Signal[Any] = Signal(True)
    props: dict[str, Any] = {"href": href, "disabled": disabled, "external": True}
    slot = {"default": lambda: "Docs"}
    page = _page_for(ui_headless.LinkButton, props, slots=slot)
    with _captured_render(page) as (result, errors):
        body = result.body_node
        assert body is not None
        anchor = _anchor(body)
        assert _attr(anchor, "href") is None
        assert _attr(anchor, "target") is None
        assert _attr(anchor, "rel") is None
        assert _attr(anchor, "role") == "link"
        assert _attr(anchor, "aria-disabled") == "true"

        errors.clear()
        href.value = "javascript:1"
        value_errors = [e for e in errors if isinstance(e, ValueError)]
        assert len(value_errors) == 1
        assert _attr(anchor, "href") is None
        assert _attr(anchor, "role") == "link"

        disabled.value = False
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert _attr(anchor, "href") is None
        assert _attr(anchor, "role") == "link"
        assert _attr(anchor, "aria-disabled") is None
        assert _attr(anchor, "target") == "_blank"
        assert {"noopener", "noreferrer"} <= set((_attr(anchor, "rel") or "").split())

        href.value = "https://example.com/ok"
        assert _attr(anchor, "href") == "https://example.com/ok"
        assert _attr(anchor, "role") is None


@pytest.mark.spec("TEST-UIEDIT-006")
def test_link_button_unmount_via_switch_detaches_observer() -> None:
    href: Signal[Any] = Signal("https://example.com/a")
    show_signal: Signal[bool] = Signal(True)
    holder: dict[str, Any] = {}

    @define_component(custom_element_name=_next_name("acc-uiedit-link-switch"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return switch(
            {
                "case": show_signal,
                "generator": lambda: ui_headless.LinkButton({"href": href}, slots={"default": lambda: "Docs"}),
            },
            default=lambda: div(),
        )

    with _captured_render(Page) as (result, errors):
        body = result.body_node
        assert body is not None
        assert _attr(_anchor(body), "href") == "https://example.com/a"
        show_signal.value = False
        _flush(holder, result)
        assert _anchors(body) == []
        errors.clear()
        href.value = "javascript:1"
        _flush(holder, result)
        assert [e for e in errors if isinstance(e, ValueError)] == []
        assert href.value == "javascript:1"


@pytest.mark.spec("TEST-UIEDIT-010")
def test_link_button_url_allowlist_valid_urls_render_intact() -> None:
    valid_urls = [
        "mailto:a@b.com?subject=hi there",
        "https://example.com/my page",
        "https://example.com",
        "http://example.com/docs",
        "mailto:a@b.com",
        "/docs/guide",
    ]
    slot = {"default": lambda: "Docs"}
    for url in valid_urls:
        with TestRenderer.render(_page_for(ui_headless.LinkButton, {"href": url}, slots=slot)) as result:
            body = result.body_node
            assert body is not None
            assert _attr(_anchor(body), "href") == url


@pytest.mark.spec("TEST-UIEDIT-010")
def test_link_button_url_allowlist_initial_unsafe_raises_sync() -> None:
    bad_props: list[dict[str, Any]] = [
        {},
        {"href": None},
        {"href": ""},
        {"href": " https://example.com"},
        {"href": "//evil.example"},
        {"href": r" /\evil.example/x"},
        {"href": r"/ \evil.example/x"},
        {"href": r" \evil.example/x"},
        {"href": r"\evil.example"},
        {"href": r"\\evil.example"},
        {"href": r"/\evil.example"},
        {"href": r"\/evil.example"},
        {"href": "blob:x"},
        {"href": "javascript:1"},
        {"href": "ftp://example.com/x"},
        {"href": "ht tp://example.com"},
        {"href": "java script:1"},
        {"href": "http:foo"},
        {"href": "http://"},
        {"href": "http: //evil.com"},
        {"href": "https: //evil.com"},
        {"href": "http:/ /evil.com"},
        {"href": "https:/ /evil.com"},
        {"href": "https: / /evil.com"},
        {"href": "http://\u00a0evil.com"},
        {"href": "http://evil .com"},
        {"href": "java\tscript:1"},
        {"href": "/a\x00b"},
        {"href": "https://example.com/a\nb"},
        {"href": "\x7fjavascript:1"},
        {"href": 123},
        {"href": Signal("javascript:1")},
        {"href": "javascript:1", "disabled": True},
        {"href": Signal("javascript:1"), "disabled": True},
    ]
    for props in bad_props:
        _assert_render_raises(ui_headless.LinkButton, props, ValueError)

    for editor in (ui.LinkButton, ui_components.LinkButton):
        _assert_render_raises(editor, {"href": "javascript:1"}, ValueError)
        _assert_render_raises(editor, {"href": ""}, ValueError)


@pytest.mark.spec("TEST-UIEDIT-010")
def test_link_button_url_allowlist_reactive_unsafe_omits_href_and_reports() -> None:
    href: Signal[Any] = Signal("https://example.com/a")
    slot = {"default": lambda: "Docs"}
    page = _page_for(ui_headless.LinkButton, {"href": href}, slots=slot)
    with _captured_render(page) as (result, errors):
        body = result.body_node
        assert body is not None
        anchor = _anchor(body)
        assert _attr(anchor, "href") == "https://example.com/a"
        assert _attr(anchor, "role") is None

        errors.clear()
        href.value = "javascript:1"
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert _attr(anchor, "href") is None
        assert _attr(anchor, "role") == "link"

        href.value = cast("Any", None)
        assert len([e for e in errors if isinstance(e, ValueError)]) == 2
        assert _attr(anchor, "href") is None
        assert _attr(anchor, "role") == "link"

        href.value = cast("Any", 123)
        assert len([e for e in errors if isinstance(e, ValueError)]) == 3
        assert _attr(anchor, "href") is None
        assert _attr(anchor, "role") == "link"

        href.value = "https://example.com/b"
        assert len([e for e in errors if isinstance(e, ValueError)]) == 3
        assert _attr(anchor, "href") == "https://example.com/b"
        assert _attr(anchor, "role") is None

    disabled_href: Signal[Any] = Signal("https://example.com/a")
    disabled: Signal[Any] = Signal(True)
    disabled_props: dict[str, Any] = {"href": disabled_href, "disabled": disabled}
    disabled_page = _page_for(ui_headless.LinkButton, disabled_props, slots=slot)
    with _captured_render(disabled_page) as (result, errors):
        body = result.body_node
        assert body is not None
        anchor = _anchor(body)
        assert _attr(anchor, "href") is None
        assert _attr(anchor, "role") == "link"

        errors.clear()
        disabled_href.value = "javascript:1"
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert _attr(anchor, "href") is None

        disabled.value = False
        assert len([e for e in errors if isinstance(e, ValueError)]) == 1
        assert _attr(anchor, "href") is None
        assert _attr(anchor, "role") == "link"

        disabled_href.value = "https://example.com/b"
        assert _attr(anchor, "href") == "https://example.com/b"
        assert _attr(anchor, "role") is None


class _QueuingHostPort(FakeBrowserHostPort):
    """Fake host port queuing macro tasks until flushed."""

    def __init__(self, dom_port: Any = None) -> None:
        super().__init__(dom_port)
        self.tasks: list[Any] = []

    def schedule_macro_task(self, callback: Any) -> None:
        self.tasks.append(callback)

    def flush(self) -> None:
        while self.tasks:
            callback = self.tasks.pop(0)
            callback()


class _MenuRecordingDOMPort:
    """DOM port wrapper recording document listener registrations."""

    def __init__(self, delegate: Any) -> None:
        self.delegate = delegate
        self.document_listeners: list[dict[str, Any]] = []

    def add_document_event_listener(self, event_type: str, handler: Any, *, capture: bool = False) -> Any:
        record: dict[str, Any] = {
            "event_type": event_type,
            "handler": handler,
            "capture": capture,
            "active": True,
        }
        self.document_listeners.append(record)
        remove = self.delegate.add_document_event_listener(event_type, handler, capture=capture)

        def remove_record() -> None:
            if record["active"]:
                record["active"] = False
                remove()

        return remove_record

    def __getattr__(self, name: str) -> Any:
        delegate = object.__getattribute__(self, "delegate")
        return getattr(delegate, name)


class _MenuSpyEvent(VirtualDOMEvent):
    """Virtual event recording whether propagation was stopped."""

    def __init__(self, key: str | None = None, event_type: str = "keydown") -> None:
        super().__init__(event_type, bubbles=True, cancelable=True)
        self.key = key
        self.propagation_stopped = False

    def stopPropagation(self) -> None:
        self.propagation_stopped = True
        super().stopPropagation()


class _MenuTargetEvent:
    """Document event carrying an explicit target node."""

    def __init__(self, target: Any, event_type: str = "click", key: str | None = None) -> None:
        self.target = target
        self.type = event_type
        self.key = key
        self.bubbles = True
        self.cancelable = True
        self.defaultPrevented = False
        self.propagation_stopped = False

    def stopPropagation(self) -> None:
        self.propagation_stopped = True

    def preventDefault(self) -> None:
        self.defaultPrevented = True

    def __getattr__(self, name: str) -> Any:
        return None


def _menu_items(selected: list[str], entries: list[tuple[str, bool]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for label, disabled in entries:
        item: dict[str, Any] = {
            "label": label,
            "on_select": lambda label=label: selected.append(label),
        }
        if disabled:
            item["disabled"] = True
        items.append(item)
    return items


def _menu_page(
    props: dict[str, Any],
    holder: dict[str, Any],
    slots: dict[str, Any] | None = None,
    component: Any = None,
    use_recording: bool = False,
) -> Any:
    @define_component(custom_element_name=_next_name("acc-uiedit-menu"))
    def Page(
        _context: ComponentContext[None],
        _props: Any = props,
        _slots: Any = slots,
        _holder: Any = holder,
        _component: Any = component,
        _use_recording: bool = use_recording,
    ) -> Any:
        _holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        root_dom = inject(DOM_PORT_KEY, default=None)
        _holder["dom"] = root_dom
        queuing_host = _QueuingHostPort(root_dom)
        _holder["host"] = queuing_host
        provide(HOST_PORT_KEY, queuing_host)
        if _use_recording:
            recording = _MenuRecordingDOMPort(root_dom)
            _holder["recording"] = recording
            provide(DOM_PORT_KEY, recording)
        editor = _component if _component is not None else ui_headless.MenuButton
        if _slots is not None:
            return editor(_props, slots=_slots)
        return editor(_props)

    return Page


def _flush_menu(holder: dict[str, Any], result: Any) -> None:
    host = holder.get("host")
    for _round in range(2):
        _flush(holder, result)
        if host is not None:
            host.flush()


def _menu_active_element(holder: dict[str, Any]) -> Any:
    host = holder.get("host")
    if host is None:
        return None
    getter = host.create_js_global_getter(
        "document",
        wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
    )
    return getter()


def _menu_triggers(body: Any) -> list[Any]:
    return [node for node in _by_tag(body, "button") if _attr(node, "aria-haspopup") == "menu"]


def _menu_trigger_by_id(body: Any, trigger_id: str) -> Any:
    for node in _menu_triggers(body):
        if _attr(node, "id") == trigger_id:
            return node
    raise AssertionError(f"expected a menu trigger with id {trigger_id!r}")


def _menu_trigger_by_label(body: Any, label: str) -> Any:
    for node in _menu_triggers(body):
        if (node.textContent or "").strip() == label:
            return node
    raise AssertionError(f"expected a menu trigger labelled {label!r}")


def _menu_root(trigger: Any) -> Any:
    node = getattr(trigger, "parentNode", None)
    while node is not None:
        if _attr(node, "data-state") in {"open", "closed"}:
            return node
        node = getattr(node, "parentNode", None)
    raise AssertionError("expected a MenuButton root element")


def _open_menu_nodes(body: Any) -> list[Any]:
    return [node for node in _by_role(body, "menu") if _attr(node, "data-state") == "open"]


def _menu_item_nodes(body: Any) -> list[Any]:
    return _by_role(body, "menuitem")


def _assert_menu_open(body: Any, trigger: Any) -> Any:
    assert _attr(trigger, "aria-expanded") == "true"
    assert _attr(trigger, "data-state") == "open"
    assert _attr(_menu_root(trigger), "data-state") == "open"
    controls = _attr(trigger, "aria-controls")
    assert controls
    menus = _open_menu_nodes(body)
    assert len(menus) == 1
    assert _attr(menus[0], "id") == controls
    return menus[0]


def _assert_menu_closed(trigger: Any) -> None:
    assert _attr(trigger, "aria-expanded") == "false"
    assert _attr(trigger, "aria-controls") is None
    assert _attr(trigger, "data-state") == "closed"
    assert _attr(_menu_root(trigger), "data-state") == "closed"


def _dispatch_keydown_spy(node: Any, key: str) -> Any:
    event = _MenuSpyEvent(key=key)
    node.dispatchEvent(event)
    return event


def _nodes_with_class_token(body: Any, token: str) -> list[Any]:
    return [node for node in _find_all(body, lambda n: True) if token in (_attr(node, "class") or "").split()]


@pytest.mark.spec("TEST-UIEDIT-007")
def test_menu_button_closed_defaults_aria_and_trigger_variants(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []
    props: dict[str, Any] = {
        "id": "actions",
        "label": "Actions",
        "items": _menu_items(selected, [("Edit", False), ("Remove", True)]),
    }
    holder: dict[str, Any] = {}
    with TestRenderer.render(_menu_page(props, holder)) as result:
        body = result.body_node
        assert body is not None
        trigger = _menu_trigger_by_id(body, "actions")
        assert _attr(trigger, "type") == "button"
        assert (trigger.textContent or "").strip() == "Actions"
        assert _attr(trigger, "aria-haspopup") == "menu"
        assert _attr(trigger, "aria-disabled") is None
        assert not _is_disabled_node(trigger)
        _assert_menu_closed(trigger)
        assert _open_menu_nodes(body) == []

    slot_holder: dict[str, Any] = {}
    slot_props: dict[str, Any] = {"items": _menu_items(selected, [("Edit", False)])}
    slot = {"trigger": lambda: span(id="menu-trigger-label")["Slot actions"]}
    with TestRenderer.render(_menu_page(slot_props, slot_holder, slots=slot)) as result:
        body = result.body_node
        assert body is not None
        trigger = _menu_triggers(body)[0]
        assert (trigger.textContent or "").strip() == "Slot actions"
        _assert_menu_closed(trigger)

    empty_holder: dict[str, Any] = {}
    empty_props: dict[str, Any] = {"aria_label": "Open actions", "items": _menu_items(selected, [("Edit", False)])}
    with TestRenderer.render(_menu_page(empty_props, empty_holder)) as result:
        body = result.body_node
        assert body is not None
        trigger = _menu_triggers(body)[0]
        assert (trigger.textContent or "").strip() == ""
        assert _attr(trigger, "aria-label") == "Open actions"
        _assert_menu_closed(trigger)

    themed_holder: dict[str, Any] = {}
    themed_props: dict[str, Any] = {"label": "Themed", "items": _menu_items(selected, [("Edit", False)])}
    with TestRenderer.render(_menu_page(themed_props, themed_holder, component=ui.MenuButton)) as result:
        body = result.body_node
        assert body is not None
        trigger = _menu_trigger_by_label(body, "Themed")
        assert _attr(trigger, "type") == "button"
        _assert_menu_closed(trigger)


@pytest.mark.spec("TEST-UIEDIT-007")
def test_menu_button_open_mounts_menu_and_activation_refocuses_closes_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []
    props: dict[str, Any] = {
        "id": "actions",
        "label": "Actions",
        "items": _menu_items(selected, [("Edit", False), ("Remove", True), ("Share", False)]),
    }
    holder: dict[str, Any] = {}
    with TestRenderer.render(_menu_page(props, holder)) as result:
        body = result.body_node
        assert body is not None
        _click(_menu_trigger_by_id(body, "actions"))
        _flush_menu(holder, result)
        trigger = _menu_trigger_by_id(body, "actions")
        menu = _assert_menu_open(body, trigger)
        assert _attr(menu, "role") == "menu"
        assert _attr(trigger, "aria-controls") == "actions-menu"

        items = _menu_item_nodes(body)
        assert [(item.textContent or "").strip() for item in items] == ["Edit", "Remove", "Share"]
        assert [_attr(item, "type") for item in items] == ["button", "button", "button"]
        assert [_attr(item, "tabindex") for item in items] == ["-1", "-1", "-1"]
        assert _attr(items[0], "aria-disabled") is None
        assert _attr(items[0], "disabled") is None
        assert _attr(items[1], "aria-disabled") == "true"
        assert _attr(items[1], "disabled") is None
        assert not _is_disabled_node(items[1])
        assert _menu_active_element(holder) is items[0]

        _click(_menu_item_nodes(body)[1])
        _flush_menu(holder, result)
        assert selected == []
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        _click(_open_menu_nodes(body)[0])
        _flush_menu(holder, result)
        assert selected == []
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        _click(_menu_item_nodes(body)[2])
        _flush_menu(holder, result)
        assert selected == ["Share"]
        trigger = _menu_trigger_by_id(body, "actions")
        _assert_menu_closed(trigger)
        assert _open_menu_nodes(body) == []
        assert _menu_active_element(holder) is trigger


@pytest.mark.spec("TEST-UIEDIT-007")
def test_menu_button_empty_and_all_disabled_open_behavior(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []

    for empty_props in (
        {"label": "Empty omitted"},
        {"label": "Empty none", "items": None},
        {"label": "Empty list", "items": []},
    ):
        holder: dict[str, Any] = {}
        with TestRenderer.render(_menu_page(cast("dict[str, Any]", empty_props), holder)) as result:
            body = result.body_node
            assert body is not None
            label = str(empty_props["label"])
            _click(_menu_trigger_by_label(body, label))
            _flush_menu(holder, result)
            trigger = _menu_trigger_by_label(body, label)
            _assert_menu_closed(trigger)
            assert _open_menu_nodes(body) == []

    disabled_holder: dict[str, Any] = {}
    disabled_props: dict[str, Any] = {
        "label": "Locked",
        "items": _menu_items(selected, [("Locked A", True), ("Locked B", True)]),
    }
    with TestRenderer.render(_menu_page(disabled_props, disabled_holder)) as result:
        body = result.body_node
        assert body is not None
        _click(_menu_trigger_by_label(body, "Locked"))
        _flush_menu(disabled_holder, result)
        trigger = _menu_trigger_by_label(body, "Locked")
        _assert_menu_open(body, trigger)
        items = _menu_item_nodes(body)
        assert [_attr(item, "aria-disabled") for item in items] == ["true", "true"]
        active = _menu_active_element(disabled_holder)
        assert not any(active is item for item in items)

    none_holder: dict[str, Any] = {}
    none_props: dict[str, Any] = {
        "label": "None positioned",
        "placement": "top",
        "align": "end",
        "positioning": "none",
        "items": _menu_items(selected, [("Edit", False)]),
    }
    with TestRenderer.render(_menu_page(none_props, none_holder)) as result:
        body = result.body_node
        assert body is not None
        _click(_menu_trigger_by_label(body, "None positioned"))
        _flush_menu(none_holder, result)
        menu = _assert_menu_open(body, _menu_trigger_by_label(body, "None positioned"))
        style = _attr(menu, "style") or ""
        assert "top:" not in style
        assert "left:" not in style
        assert "right:" not in style
        assert "bottom:" not in style


@pytest.mark.spec("TEST-UIEDIT-007")
def test_menu_button_disabled_trigger_and_closed_ssr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []
    holder: dict[str, Any] = {}
    disabled_props: dict[str, Any] = {
        "label": "Disabled",
        "disabled": True,
        "items": _menu_items(selected, [("Edit", False)]),
    }
    with TestRenderer.render(_menu_page(disabled_props, holder)) as result:
        body = result.body_node
        assert body is not None
        trigger = _menu_trigger_by_label(body, "Disabled")
        assert _is_disabled_node(trigger)
        assert _attr(trigger, "aria-disabled") is None
        _click(trigger)
        _flush_menu(holder, result)
        _assert_menu_closed(_menu_trigger_by_label(body, "Disabled"))
        assert _open_menu_nodes(body) == []

    import re

    @define_component(custom_element_name=_next_name("acc-uiedit-menu-ssr"))
    def SsrPage(_context: ComponentContext[None]) -> Any:
        return ui_headless.MenuButton(
            cast("Any", {"label": "SSR actions", "items": _menu_items(selected, [("Edit", False)])})
        )

    app = create_test_app(root_component=SsrPage, base_url="/")
    html_text = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    assert 'aria-haspopup="menu"' in html_text
    assert 'aria-expanded="false"' in html_text
    assert 'data-state="closed"' in html_text
    assert "aria-controls" not in html_text
    assert re.search(r'style="[^"]*(?:top|left|right|bottom)\s*:', html_text) is None


@pytest.mark.spec("TEST-UIEDIT-013")
def test_menu_button_escape_open_stops_propagation_trigger_item_and_document_capture(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []
    ancestor_keys: list[Any] = []
    props: dict[str, Any] = {
        "id": "actions",
        "label": "Actions",
        "items": _menu_items(selected, [("Edit", False), ("Share", False)]),
    }
    holder: dict[str, Any] = {}
    with TestRenderer.render(_menu_page(props, holder, use_recording=True)) as result:
        body = result.body_node
        assert body is not None
        body.addEventListener("keydown", lambda event: ancestor_keys.append(getattr(event, "key", None)))

        closed_event = _dispatch_keydown_spy(_menu_trigger_by_id(body, "actions"), "Escape")
        assert closed_event.propagation_stopped is False
        assert ancestor_keys == ["Escape"]
        _assert_menu_closed(_menu_trigger_by_id(body, "actions"))
        ancestor_keys.clear()

        _click(_menu_trigger_by_id(body, "actions"))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))
        recording = holder["recording"]
        assert [
            record
            for record in recording.document_listeners
            if record["event_type"] == "keydown" and record["capture"] is True and record["active"]
        ]
        assert [
            record
            for record in recording.document_listeners
            if record["event_type"] == "click" and record["capture"] is True and record["active"]
        ]

        trigger_event = _dispatch_keydown_spy(_menu_trigger_by_id(body, "actions"), "Escape")
        _flush_menu(holder, result)
        assert trigger_event.propagation_stopped is True
        assert ancestor_keys == []
        trigger = _menu_trigger_by_id(body, "actions")
        _assert_menu_closed(trigger)
        assert _menu_active_element(holder) is trigger

        _click(trigger)
        _flush_menu(holder, result)
        focused_item = _menu_item_nodes(body)[0]
        item_event = _dispatch_keydown_spy(focused_item, "Escape")
        _flush_menu(holder, result)
        assert item_event.propagation_stopped is True
        assert ancestor_keys == []
        trigger = _menu_trigger_by_id(body, "actions")
        _assert_menu_closed(trigger)
        assert _menu_active_element(holder) is trigger

        _click(trigger)
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))
        document_event = _MenuSpyEvent(key="Escape")
        holder["dom"].dispatch_document_event("keydown", document_event)
        _flush_menu(holder, result)
        assert document_event.propagation_stopped is True
        assert ancestor_keys == []
        trigger = _menu_trigger_by_id(body, "actions")
        _assert_menu_closed(trigger)
        assert _menu_active_element(holder) is trigger
        assert selected == []


@pytest.mark.spec("TEST-UIEDIT-013")
def test_menu_button_escape_all_disabled_unfocused_open_stops_propagation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []
    ancestor_keys: list[Any] = []
    props: dict[str, Any] = {
        "id": "locked",
        "label": "Locked",
        "items": _menu_items(selected, [("Locked A", True), ("Locked B", True)]),
    }
    holder: dict[str, Any] = {}
    with TestRenderer.render(_menu_page(props, holder)) as result:
        body = result.body_node
        assert body is not None
        body.addEventListener("keydown", lambda event: ancestor_keys.append(getattr(event, "key", None)))

        _click(_menu_trigger_by_id(body, "locked"))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_id(body, "locked"))
        active = _menu_active_element(holder)
        assert not any(active is item for item in _menu_item_nodes(body))

        menu_event = _dispatch_keydown_spy(_open_menu_nodes(body)[0], "Escape")
        _flush_menu(holder, result)
        assert menu_event.propagation_stopped is True
        assert ancestor_keys == []
        trigger = _menu_trigger_by_id(body, "locked")
        _assert_menu_closed(trigger)
        assert _menu_active_element(holder) is trigger

        _click(trigger)
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_id(body, "locked"))
        document_event = _MenuSpyEvent(key="Escape")
        holder["dom"].dispatch_document_event("keydown", document_event)
        _flush_menu(holder, result)
        assert document_event.propagation_stopped is True
        assert ancestor_keys == []
        _assert_menu_closed(_menu_trigger_by_id(body, "locked"))
        assert selected == []


@pytest.mark.spec("TEST-UIEDIT-013")
def test_menu_button_enter_space_prevent_default_single_toggle_and_activation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []
    props: dict[str, Any] = {
        "id": "actions",
        "label": "Actions",
        "items": _menu_items(selected, [("Edit", False), ("Share", False)]),
    }
    holder: dict[str, Any] = {}
    with TestRenderer.render(_menu_page(props, holder)) as result:
        body = result.body_node
        assert body is not None

        enter_event = _dispatch_keydown_spy(_menu_trigger_by_id(body, "actions"), "Enter")
        _flush_menu(holder, result)
        assert enter_event.defaultPrevented is True
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        space_event = _dispatch_keydown_spy(_menu_trigger_by_id(body, "actions"), " ")
        _flush_menu(holder, result)
        assert space_event.defaultPrevented is True
        _assert_menu_closed(_menu_trigger_by_id(body, "actions"))
        assert _open_menu_nodes(body) == []

        _click(_menu_trigger_by_id(body, "actions"))
        _flush_menu(holder, result)
        item_enter = _dispatch_keydown_spy(_menu_item_nodes(body)[0], "Enter")
        _flush_menu(holder, result)
        assert item_enter.defaultPrevented is True
        assert selected == ["Edit"]
        _assert_menu_closed(_menu_trigger_by_id(body, "actions"))

        _click(_menu_trigger_by_id(body, "actions"))
        _flush_menu(holder, result)
        share_item = _menu_item_nodes(body)[1]
        share_item.focus()
        item_space = _dispatch_keydown_spy(share_item, " ")
        _flush_menu(holder, result)
        assert item_space.defaultPrevented is True
        assert selected == ["Edit", "Share"]
        _assert_menu_closed(_menu_trigger_by_id(body, "actions"))

    disabled_selected: list[str] = []
    disabled_holder: dict[str, Any] = {}
    disabled_props: dict[str, Any] = {
        "label": "Disabled",
        "disabled": True,
        "items": _menu_items(disabled_selected, [("Edit", False)]),
    }
    with TestRenderer.render(_menu_page(disabled_props, disabled_holder)) as result:
        body = result.body_node
        assert body is not None
        disabled_enter = _dispatch_keydown_spy(_menu_trigger_by_label(body, "Disabled"), "Enter")
        _flush_menu(disabled_holder, result)
        assert disabled_enter.defaultPrevented is False
        _assert_menu_closed(_menu_trigger_by_label(body, "Disabled"))

        disabled_space = _dispatch_keydown_spy(_menu_trigger_by_label(body, "Disabled"), " ")
        _flush_menu(disabled_holder, result)
        assert disabled_space.defaultPrevented is False
        _assert_menu_closed(_menu_trigger_by_label(body, "Disabled"))
        assert disabled_selected == []


@pytest.mark.spec("TEST-UIEDIT-013")
def test_menu_button_arrows_home_end_wrap_enabled_items_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []
    props: dict[str, Any] = {
        "label": "Actions",
        "items": _menu_items(selected, [("Alpha", False), ("Beta", True), ("Gamma", False), ("Delta", False)]),
    }
    holder: dict[str, Any] = {}
    with TestRenderer.render(_menu_page(props, holder)) as result:
        body = result.body_node
        assert body is not None
        _click(_menu_trigger_by_label(body, "Actions"))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_label(body, "Actions"))
        assert (_menu_active_element(holder).textContent or "").strip() == "Alpha"

        for key, expected in (
            ("ArrowDown", "Gamma"),
            ("ArrowDown", "Delta"),
            ("ArrowDown", "Alpha"),
            ("ArrowUp", "Delta"),
            ("Home", "Alpha"),
            ("End", "Delta"),
        ):
            active = _menu_active_element(holder)
            assert active is not None
            _dispatch_keydown_spy(active, key)
            _flush_menu(holder, result)
            active = _menu_active_element(holder)
            assert active is not None
            assert (active.textContent or "").strip() == expected
            assert selected == []
            _assert_menu_open(body, _menu_trigger_by_label(body, "Actions"))


@pytest.mark.spec("TEST-UIEDIT-013")
def test_menu_button_nested_trigger_span_containment_padding_and_outside_click(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []
    holder: dict[str, Any] = {}
    props: dict[str, Any] = {
        "id": "actions",
        "items": _menu_items(selected, [("Edit", False), ("Remove", True), ("Share", False)]),
    }

    @define_component(custom_element_name=_next_name("acc-uiedit-menu-nested"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        root_dom = inject(DOM_PORT_KEY, default=None)
        holder["dom"] = root_dom
        queuing_host = _QueuingHostPort(root_dom)
        holder["host"] = queuing_host
        provide(HOST_PORT_KEY, queuing_host)
        return div(id="menu-outside-wrap")[
            [
                ui_headless.MenuButton(
                    cast("Any", props),
                    slots={"trigger": lambda: span(id="menubutton-nested-label")["Actions"]},
                ),
                div(id="menu-outside")["Outside"],
            ]
        ]

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        _click(_menu_trigger_by_id(body, "actions"))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        nested_span = next(
            node for node in _find_all(body, lambda n: True) if _attr(node, "id") == "menubutton-nested-label"
        )
        holder["dom"].dispatch_document_event("click", _MenuTargetEvent(nested_span))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        _click(nested_span)
        _flush_menu(holder, result)
        _assert_menu_closed(_menu_trigger_by_id(body, "actions"))
        assert _open_menu_nodes(body) == []
        assert selected == []

        _click(_menu_trigger_by_id(body, "actions"))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        disabled_item = _menu_item_nodes(body)[1]
        holder["dom"].dispatch_document_event("click", _MenuTargetEvent(disabled_item))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        menu_node = _open_menu_nodes(body)[0]
        holder["dom"].dispatch_document_event("click", _MenuTargetEvent(menu_node))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        _click(_menu_item_nodes(body)[1])
        _flush_menu(holder, result)
        assert selected == []
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        _click(_open_menu_nodes(body)[0])
        _flush_menu(holder, result)
        assert selected == []
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        outside = next(node for node in _find_all(body, lambda n: True) if _attr(node, "id") == "menu-outside")
        holder["dom"].dispatch_document_event("click", _MenuTargetEvent(outside))
        _flush_menu(holder, result)
        _assert_menu_closed(_menu_trigger_by_id(body, "actions"))
        assert _open_menu_nodes(body) == []
        assert selected == []


@pytest.mark.spec("TEST-UIEDIT-013")
def test_menu_button_sibling_handoff_with_explicit_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected_a: list[str] = []
    selected_b: list[str] = []
    holder: dict[str, Any] = {}

    @define_component(custom_element_name=_next_name("acc-uiedit-menu-siblings"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        root_dom = inject(DOM_PORT_KEY, default=None)
        holder["dom"] = root_dom
        queuing_host = _QueuingHostPort(root_dom)
        holder["host"] = queuing_host
        provide(HOST_PORT_KEY, queuing_host)
        return div(id="menu-siblings")[
            [
                ui_headless.MenuButton(
                    cast(
                        "Any",
                        {"id": "menu-a", "label": "Alpha", "items": _menu_items(selected_a, [("Alpha edit", False)])},
                    )
                ),
                ui_headless.MenuButton(
                    cast(
                        "Any",
                        {"id": "menu-b", "label": "Beta", "items": _menu_items(selected_b, [("Beta edit", False)])},
                    )
                ),
            ]
        ]

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        _click(_menu_trigger_by_id(body, "menu-a"))
        _flush_menu(holder, result)
        menu_a = _assert_menu_open(body, _menu_trigger_by_id(body, "menu-a"))
        assert _attr(menu_a, "id") == "menu-a-menu"
        _assert_menu_closed(_menu_trigger_by_id(body, "menu-b"))

        holder["dom"].dispatch_document_event(
            "click",
            _MenuTargetEvent(_menu_trigger_by_id(body, "menu-b")),
        )
        _flush_menu(holder, result)
        _assert_menu_closed(_menu_trigger_by_id(body, "menu-a"))
        assert _open_menu_nodes(body) == []

        _click(_menu_trigger_by_id(body, "menu-b"))
        _flush_menu(holder, result)
        menu_b = _assert_menu_open(body, _menu_trigger_by_id(body, "menu-b"))
        assert _attr(menu_b, "id") == "menu-b-menu"
        assert _attr(menu_b, "id") != _attr(menu_a, "id")
        _assert_menu_closed(_menu_trigger_by_id(body, "menu-a"))
        assert selected_a == []
        assert selected_b == []


@pytest.mark.spec("TEST-UIEDIT-013")
def test_menu_button_reactive_disabled_auto_closes_without_stealing_focus(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []
    disabled: Signal[Any] = Signal(False)
    props: dict[str, Any] = {
        "label": "Actions",
        "disabled": disabled,
        "items": _menu_items(selected, [("Edit", False), ("Share", False)]),
    }
    holder: dict[str, Any] = {}
    with TestRenderer.render(_menu_page(props, holder)) as result:
        body = result.body_node
        assert body is not None
        _click(_menu_trigger_by_label(body, "Actions"))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_label(body, "Actions"))
        focused_item = _menu_active_element(holder)
        assert focused_item is _menu_item_nodes(body)[0]

        disabled.value = True
        _flush_menu(holder, result)
        trigger = _menu_trigger_by_label(body, "Actions")
        _assert_menu_closed(trigger)
        assert _open_menu_nodes(body) == []
        assert _menu_active_element(holder) is not trigger
        assert _is_disabled_node(trigger)
        assert selected == []

        disabled.value = False
        _flush_menu(holder, result)
        _click(_menu_trigger_by_label(body, "Actions"))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_label(body, "Actions"))


@pytest.mark.spec("TEST-UIEDIT-013")
def test_menu_button_unmount_via_switch_cleans_document_listeners(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    selected: list[str] = []
    show_signal: Signal[bool] = Signal(True)
    holder: dict[str, Any] = {}
    props: dict[str, Any] = {
        "id": "actions",
        "label": "Actions",
        "items": _menu_items(selected, [("Edit", False)]),
    }

    @define_component(custom_element_name=_next_name("acc-uiedit-menu-switch"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        root_dom = inject(DOM_PORT_KEY, default=None)
        holder["dom"] = root_dom
        queuing_host = _QueuingHostPort(root_dom)
        holder["host"] = queuing_host
        recording = _MenuRecordingDOMPort(root_dom)
        holder["recording"] = recording

        def branch() -> Any:
            @define_component(custom_element_name=_next_name("acc-uiedit-menu-switch-branch"))
            def Branch(_branch_ctx: ComponentContext[None]) -> Any:
                provide(HOST_PORT_KEY, queuing_host)
                provide(DOM_PORT_KEY, recording)
                return ui_headless.MenuButton(cast("Any", props))

            return Branch()

        return switch(
            {"case": show_signal, "generator": branch},
            default=lambda: div(id="menu-switched-off")["Off"],
        )

    with TestRenderer.render(Page) as result:
        body = result.body_node
        assert body is not None
        _click(_menu_trigger_by_id(body, "actions"))
        _flush_menu(holder, result)
        _assert_menu_open(body, _menu_trigger_by_id(body, "actions"))

        recording = holder["recording"]
        assert [
            record
            for record in recording.document_listeners
            if record["event_type"] == "click" and record["capture"] is True and record["active"]
        ]
        assert [
            record
            for record in recording.document_listeners
            if record["event_type"] == "keydown" and record["capture"] is True and record["active"]
        ]

        show_signal.value = False
        _flush_menu(holder, result)
        assert _menu_triggers(body) == []
        assert _open_menu_nodes(body) == []
        assert [
            record
            for record in recording.document_listeners
            if record["event_type"] in {"click", "keydown"} and record["capture"] is True and record["active"]
        ] == []

        document_event = _MenuSpyEvent(key="Escape")
        holder["dom"].dispatch_document_event("keydown", document_event)
        holder["dom"].dispatch_document_event("click", _MenuTargetEvent(body))
        _flush_menu(holder, result)
        assert document_event.propagation_stopped is False
        assert selected == []


@pytest.mark.spec("TEST-UIEDIT-008")
def test_uiedit_008_three_namespace_parity_tags_and_typed_dict_shapes() -> None:
    from collections.abc import Callable
    from typing import get_origin, get_type_hints

    expected_tags = {
        "DataEditor": ("headless-data-editor", "webcompy-data-editor"),
        "Pills": ("headless-pills", "webcompy-pills"),
        "TimeInput": ("headless-time-input", "webcompy-time-input"),
        "DateTimeInput": ("headless-date-time-input", "webcompy-date-time-input"),
        "Feedback": ("headless-feedback", "webcompy-feedback"),
        "LinkButton": ("headless-link-button", "webcompy-link-button"),
        "MenuButton": ("headless-menu-button", "webcompy-menu-button"),
    }
    for name, (headless_tag, themed_tag) in expected_tags.items():
        props_name = f"{name}Props"
        for namespace in (ui, ui_components, ui_headless):
            assert name in namespace.__all__
            assert props_name in namespace.__all__
        assert getattr(ui, name) is getattr(ui_components, name)
        assert getattr(ui, name) is not getattr(ui_headless, name)
        assert getattr(ui, props_name) is getattr(ui_components, props_name)
        assert getattr(ui_headless, name).custom_element_name == headless_tag
        assert getattr(ui_components, name).custom_element_name == themed_tag
        assert getattr(ui, name).custom_element_name == themed_tag

    for namespace in (ui, ui_components, ui_headless):
        for name in ("EditorColumnConfig", "PillOption", "MenuItem"):
            assert name in namespace.__all__
    assert ui.EditorColumnConfig is ui_components.EditorColumnConfig is ui_headless.EditorColumnConfig
    assert ui.PillOption is ui_components.PillOption is ui_headless.PillOption
    assert ui.MenuItem is ui_components.MenuItem is ui_headless.MenuItem

    assert ui_headless.EditorColumnConfig.__total__ is False
    assert set(getattr(ui_headless.EditorColumnConfig, "__required_keys__", frozenset())) == set()

    assert ui_headless.PillOption.__total__ is True
    assert {"value", "label"} <= set(getattr(ui_headless.PillOption, "__required_keys__", frozenset()))
    pill_hints = get_type_hints(ui_headless.PillOption, include_extras=True)
    assert set(pill_hints) == {"value", "label", "disabled"}
    assert "NotRequired" in str(pill_hints["disabled"])

    assert ui_headless.MenuItem.__total__ is True
    assert {"label", "on_select"} <= set(getattr(ui_headless.MenuItem, "__required_keys__", frozenset()))
    menu_item_hints = get_type_hints(ui_headless.MenuItem, include_extras=True)
    assert set(menu_item_hints) == {"label", "on_select", "disabled"}
    assert menu_item_hints["label"] is str
    assert get_origin(menu_item_hints["on_select"]) is Callable
    assert "NotRequired" in str(menu_item_hints["disabled"])

    expected_cls_hooks = {
        "DataEditorProps": {"cls", "cls_table", "cls_row", "cls_cell", "cls_actions"},
        "PillsProps": {"cls", "cls_pill"},
        "TimeInputProps": {"cls", "cls_input"},
        "DateTimeInputProps": {"cls", "cls_input"},
        "FeedbackProps": {"cls", "cls_option"},
        "LinkButtonProps": {"cls"},
        "MenuButtonProps": {"cls", "cls_trigger", "cls_menu", "cls_item"},
    }
    for props_name, hooks in expected_cls_hooks.items():
        headless_props = getattr(ui_headless, props_name)
        assert headless_props.__total__ is False
        assert hooks <= set(getattr(headless_props, "__annotations__", {}))

    assert set(getattr(ui_headless.MenuButtonProps, "__annotations__", {})) == {
        "label",
        "items",
        "placement",
        "align",
        "positioning",
        "id",
        "aria_label",
        "disabled",
        "cls",
        "cls_trigger",
        "cls_menu",
        "cls_item",
    }


@pytest.mark.spec("TEST-UIEDIT-008")
def test_uiedit_008_cls_hooks_render_for_all_seven_components(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

    def assert_appended(body: Any, token: str) -> None:
        nodes = _nodes_with_class_token(body, token)
        assert nodes, token
        assert any(token in (_attr(node, "class") or "").split()[1:] for node in nodes), token

    data_rows: Signal[Any] = Signal([{"name": "Alice"}])
    data_props: dict[str, Any] = {
        "value": data_rows,
        "num_rows": "dynamic",
        "cls": "x-dataeditor-root",
        "cls_table": "x-dataeditor-table",
        "cls_row": "x-dataeditor-row",
        "cls_cell": "x-dataeditor-cell",
        "cls_actions": "x-dataeditor-actions",
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, data_props)) as result:
        body = result.body_node
        assert body is not None
        for token in (
            "x-dataeditor-root",
            "x-dataeditor-table",
            "x-dataeditor-row",
            "x-dataeditor-cell",
            "x-dataeditor-actions",
        ):
            assert_appended(body, token)

    pill_value: Signal[Any] = Signal("a")
    pill_props: dict[str, Any] = {
        "value": pill_value,
        "options": [{"value": "a", "label": "A"}, {"value": "b", "label": "B"}],
        "cls": "x-pills-root",
        "cls_pill": "x-pills-pill",
    }
    with TestRenderer.render(_page_for(ui_headless.Pills, pill_props)) as result:
        body = result.body_node
        assert body is not None
        assert_appended(body, "x-pills-root")
        assert_appended(body, "x-pills-pill")

    time_props: dict[str, Any] = {"value": "09:30", "cls": "x-time-root", "cls_input": "x-time-input"}
    with TestRenderer.render(_page_for(ui_headless.TimeInput, time_props)) as result:
        body = result.body_node
        assert body is not None
        assert_appended(body, "x-time-root")
        assert_appended(body, "x-time-input")

    datetime_props: dict[str, Any] = {
        "value": "2026-01-01T09:30",
        "cls": "x-datetime-root",
        "cls_input": "x-datetime-input",
    }
    with TestRenderer.render(_page_for(ui_headless.DateTimeInput, datetime_props)) as result:
        body = result.body_node
        assert body is not None
        assert_appended(body, "x-datetime-root")
        assert_appended(body, "x-datetime-input")

    feedback_value: Signal[Any] = Signal(1)
    feedback_props: dict[str, Any] = {
        "value": feedback_value,
        "cls": "x-feedback-root",
        "cls_option": "x-feedback-option",
    }
    with TestRenderer.render(_page_for(ui_headless.Feedback, feedback_props)) as result:
        body = result.body_node
        assert body is not None
        assert_appended(body, "x-feedback-root")
        assert_appended(body, "x-feedback-option")

    link_props: dict[str, Any] = {"href": "https://example.com", "cls": "x-link-root"}
    with TestRenderer.render(
        _page_for(ui_headless.LinkButton, link_props, slots={"default": lambda: "Docs"})
    ) as result:
        body = result.body_node
        assert body is not None
        assert_appended(body, "x-link-root")
        assert "x-link-root" in (_attr(_anchor(body), "class") or "").split()

    selected: list[str] = []
    menu_holder: dict[str, Any] = {}
    menu_props: dict[str, Any] = {
        "label": "Actions",
        "items": _menu_items(selected, [("Edit", False)]),
        "cls": "x-menu-root",
        "cls_trigger": "x-menu-trigger",
        "cls_menu": "x-menu-menu",
        "cls_item": "x-menu-item",
    }
    with TestRenderer.render(_menu_page(menu_props, menu_holder)) as result:
        body = result.body_node
        assert body is not None
        trigger = _menu_trigger_by_label(body, "Actions")
        assert_appended(body, "x-menu-root")
        assert "x-menu-root" in (_attr(_menu_root(trigger), "class") or "").split()
        assert_appended(body, "x-menu-trigger")
        assert "x-menu-trigger" in (_attr(trigger, "class") or "").split()
        _click(trigger)
        _flush_menu(menu_holder, result)
        menu = _open_menu_nodes(body)[0]
        assert_appended(body, "x-menu-menu")
        assert "x-menu-menu" in (_attr(menu, "class") or "").split()
        assert_appended(body, "x-menu-item")
        assert "x-menu-item" in (_attr(_menu_item_nodes(body)[0], "class") or "").split()


@pytest.mark.spec("TEST-UIEDIT-008")
def test_uiedit_008_legacy_class_props_raise_type_error_for_all_seven() -> None:
    selected: list[str] = []
    cases: list[tuple[Any, dict[str, Any]]] = [
        (ui_headless.DataEditor, {"value": [{"name": "Alice"}]}),
        (ui_headless.Pills, {"value": "a", "options": [{"value": "a", "label": "A"}]}),
        (ui_headless.TimeInput, {"value": "09:30"}),
        (ui_headless.DateTimeInput, {"value": "2026-01-01T09:30"}),
        (ui_headless.Feedback, {"value": 1}),
        (ui_headless.LinkButton, {"href": "https://example.com"}),
        (ui_headless.MenuButton, {"label": "Actions", "items": _menu_items(selected, [("Edit", False)])}),
    ]
    for component, props in cases:
        for legacy_key in ("class_name", "class_legacy"):
            _assert_render_raises(component, {**props, legacy_key: "legacy-token"}, TypeError)

    _assert_render_raises(ui.MenuButton, {"label": "Actions", "class_name": "legacy-token"}, TypeError)
    _assert_render_raises(ui.DataEditor, {"value": [], "class_name": "legacy-token"}, TypeError)


@pytest.mark.spec("TEST-UIEDIT-009")
def test_uiedit_009_menu_button_malformed_items_and_enums_raise() -> None:
    def noop() -> None:
        return None

    valid_items: list[dict[str, Any]] = [{"label": "Edit", "on_select": noop}]
    for bad_items in ("abc", 123, b"abc", bytearray(b"abc"), memoryview(b"abc"), [123]):
        _assert_render_raises(ui_headless.MenuButton, {"label": "Actions", "items": bad_items}, TypeError)

    bad_entries: list[Any] = [
        [{"on_select": noop}],
        [{"label": 1, "on_select": noop}],
        [{"label": "Edit"}],
        [{"label": "Edit", "on_select": "no"}],
    ]
    for bad_entry_items in bad_entries:
        _assert_render_raises(ui_headless.MenuButton, {"label": "Actions", "items": bad_entry_items}, ValueError)

    for enum_props in ({"placement": "x"}, {"align": "x"}, {"positioning": "x"}):
        enum_bad_props: dict[str, Any] = {"label": "Actions", "items": valid_items, **enum_props}
        _assert_render_raises(ui_headless.MenuButton, enum_bad_props, ValueError)
        _assert_render_raises(ui.MenuButton, enum_bad_props, ValueError)


@pytest.mark.spec("TEST-UIEDIT-009")
def test_uiedit_009_feedback_variant_pills_and_temporal_invalid_inputs() -> None:
    _assert_render_raises(ui_headless.Feedback, {"value": 1, "variant": "x"}, ValueError)
    _assert_render_raises(ui.Feedback, {"value": 1, "variant": "x"}, ValueError)

    pill_options: list[dict[str, Any]] = [{"value": "a", "label": "A"}]
    for bad_options in ([], 123, "abc", b"abc", bytearray(b"abc"), memoryview(b"abc")):
        _assert_render_raises(ui_headless.Pills, {"value": "a", "options": bad_options}, ValueError)
    _assert_render_raises(ui_headless.Pills, {"value": "a", "options": [123]}, TypeError)
    _assert_render_raises(ui_headless.Pills, {"value": 1, "options": [{"value": 1}]}, ValueError)
    _assert_render_raises(ui_headless.Pills, {"value": "a", "options": [{"label": "A"}]}, ValueError)
    _assert_render_raises(ui_headless.Pills, {"value": 1, "options": [{"value": 1, "label": 2}]}, ValueError)
    _assert_render_raises(
        ui_headless.Pills,
        {"value": "a", "options": pill_options, "selection_mode": "x"},
        ValueError,
    )
    for bad_multi_value in ("abc", 123, Signal("abc")):
        _assert_render_raises(
            ui_headless.Pills,
            {"value": bad_multi_value, "options": pill_options, "selection_mode": "multi"},
            TypeError,
        )

    _assert_render_raises(ui_headless.TimeInput, {"value": datetime.time(9, 30)}, TypeError)
    _assert_render_raises(ui_headless.TimeInput, {"value": Signal(datetime.time(9, 30))}, TypeError)
    for bad_time in ("", "25:00", "12:30Z"):
        _assert_render_raises(ui_headless.TimeInput, {"value": bad_time}, ValueError)
    _assert_render_raises(ui_headless.DateTimeInput, {"value": datetime.datetime(2026, 1, 1)}, TypeError)
    _assert_render_raises(ui_headless.DateTimeInput, {"value": Signal(datetime.datetime(2026, 1, 1))}, TypeError)
    for bad_datetime in ("", "2026-02-30T10:00", "12:30Z"):
        _assert_render_raises(ui_headless.DateTimeInput, {"value": bad_datetime}, ValueError)

    with TestRenderer.render(
        _page_for(ui_headless.TimeInput, {"value": "09:30", "min": "10:00", "max": "11:00"})
    ) as result:
        body = result.body_node
        assert body is not None
        assert _dom_value(_input_by_type(body, "time")) == "09:30"


@pytest.mark.spec("TEST-UIEDIT-009")
def test_uiedit_009_dual_binding_bare_on_change_and_readonly_signalbase() -> None:
    dual_cases: list[tuple[Any, Any, Any, dict[str, Any], Any]] = [
        (
            ui_headless.DataEditor,
            ui.DataEditor,
            use_field(cast("Any", Signal([{"name": "Alice"}]))),
            {},
            [{"name": "Alice"}],
        ),
        (
            ui_headless.Pills,
            ui.Pills,
            use_field(cast("Any", Signal("a"))),
            {"options": [{"value": "a", "label": "A"}]},
            "a",
        ),
        (
            ui_headless.TimeInput,
            ui.TimeInput,
            use_field(cast("Any", Signal("09:30"))),
            {},
            "09:30",
        ),
        (
            ui_headless.DateTimeInput,
            ui.DateTimeInput,
            use_field(cast("Any", Signal("2026-01-01T09:30"))),
            {},
            "2026-01-01T09:30",
        ),
        (
            ui_headless.Feedback,
            ui.Feedback,
            use_field(cast("Any", Signal(0))),
            {},
            0,
        ),
    ]
    for headless_editor, themed_editor, field, minimal_props, dual_value in dual_cases:
        for editor in (headless_editor, themed_editor):
            _assert_render_raises(editor, {"field": field, "value": None, **minimal_props}, WebComPyException)
            _assert_render_raises(editor, {"field": field, "value": dual_value, **minimal_props}, WebComPyException)
            _assert_render_raises(editor, {"on_change": lambda *_args: None, **minimal_props}, WebComPyException)

    backing_rows: Signal[Any] = Signal([{"name": "Alice"}])
    computed_rows = Computed(lambda: backing_rows.value)
    readonly_changes: list[Any] = []
    with TestRenderer.render(
        _page_for(ui_headless.DataEditor, {"value": computed_rows, "on_change": readonly_changes.append})
    ) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Alicia")
        assert readonly_changes[-1] == [{"name": "Alicia"}]
        assert backing_rows.value == [{"name": "Alice"}]

    reactive_rows = ReactiveList([{"name": "Carol"}])
    reactive_changes: list[Any] = []
    with TestRenderer.render(
        _page_for(ui_headless.DataEditor, {"value": reactive_rows, "on_change": reactive_changes.append})
    ) as result:
        body = result.body_node
        assert body is not None
        _edit_text_cell(body, 0, 0, "Carolina")
        assert reactive_changes[-1] == [{"name": "Carolina"}]
        assert reactive_rows.value == [{"name": "Carol"}]

    pill_backing: Signal[Any] = Signal("a")
    _assert_render_raises(
        ui_headless.Pills,
        {"value": Computed(lambda: pill_backing.value), "options": [{"value": "a", "label": "A"}]},
        WebComPyException,
    )
    _assert_render_raises(
        ui_headless.Pills,
        {
            "value": ReactiveList(["a"]),
            "options": [{"value": "a", "label": "A"}],
            "selection_mode": "multi",
        },
        WebComPyException,
    )

    time_backing: Signal[Any] = Signal("09:30")
    _assert_render_raises(ui_headless.TimeInput, {"value": Computed(lambda: time_backing.value)}, WebComPyException)
    datetime_backing: Signal[Any] = Signal("2026-01-01T09:30")
    _assert_render_raises(
        ui_headless.DateTimeInput,
        {"value": Computed(lambda: datetime_backing.value)},
        WebComPyException,
    )

    feedback_backing: Signal[Any] = Signal(0)
    _assert_render_raises(
        ui_headless.Feedback,
        {"value": Computed(lambda: feedback_backing.value)},
        WebComPyException,
    )
    _assert_render_raises(ui_headless.Feedback, {"value": ReactiveList([0])}, WebComPyException)


@pytest.mark.spec("TEST-UIEDIT-002")
def test_data_editor_dynamic_empty_queryresult_add_row_renders_ready() -> None:
    qr, _calls = _make_fake_query_result(data=[])
    diffs: list[Any] = []
    props: dict[str, Any] = {
        "value": qr,
        "columns": [{"key": "name"}],
        "num_rows": "dynamic",
        "on_diff": diffs.append,
    }
    with TestRenderer.render(_page_for(ui_headless.DataEditor, props)) as result:
        body = result.body_node
        assert body is not None
        assert _root_state(body) == "empty"
        _click_add_row(body)
        assert _root_state(body) == "ready"
        assert len(_body_rows(body)) == 1
        assert len(_by_tag(body, "input")) == 1
        assert diffs[-1] == {"added": [{"name": ""}], "edited": {}, "deleted": []}
        _click_delete_row(body, 0)
        assert _root_state(body) == "empty"
