"""Unit tests for DataTable, ColumnConfig, and Pagination."""

from __future__ import annotations

import contextlib
import dataclasses
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, cast

import pytest

from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.data import QueryResult
from webcompy.di._scope import DIScope
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOWNLOAD_PORT_KEY, TRANSITION_PORT_KEY
from webcompy.signal import ReadonlySignal, Signal, readonly, use_computed
from webcompy_server.ports import ServerDownloadPort, VirtualDOMEvent
from webcompy_testing import TestRenderer, run_sync

_page_counter = 0


@dataclass
class _NestedProfile:
    """Nested value used to verify shallow dataclass extraction."""

    city: str


@dataclass
class _LockRow:
    """Dataclass row holding uncopyable and nested fields."""

    id: int
    name: str
    profile: _NestedProfile = field(default_factory=lambda: _NestedProfile(city="Paris"))
    lock: Any = field(default_factory=threading.Lock, repr=False)


@dataclass
class _PersonRow:
    """Simple dataclass row."""

    id: int
    name: str


class _DictRow:
    """Row object exposing a ``to_dict`` mapping."""

    def __init__(self, id: int, name: str) -> None:
        self._id = id
        self._name = name

    def to_dict(self) -> dict[str, Any]:
        """Return the row as a mapping."""
        return {"id": self._id, "name": self._name}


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


def _find_all_tag(body: Any, tag: str) -> list[Any]:
    return _find_all(body, lambda n: getattr(n, "nodeName", "").upper() == tag.upper())


def _element(component: Any, props: dict[str, Any], slots: dict[str, Any] | None = None) -> Any:
    if slots is None:
        return lambda: component(cast("Any", dict(props)))
    return lambda: component(cast("Any", dict(props)), slots=dict(slots))


def _page(factory: Any) -> Any:
    @define_component(custom_element_name=_next_page_name("test-data-table-page"))
    def Page(ctx: ComponentContext[Any], _factory: Any = factory) -> Any:
        return _factory()

    return Page


def _render(factory: Any, parent_scope: Any = None) -> Any:
    page = _page(factory)
    if parent_scope is None:
        return TestRenderer.render(page)
    return TestRenderer.render(page, parent_scope=parent_scope)


def _render_raises(factory: Any, exc_type: Any, match: str, parent_scope: Any = None) -> None:
    with pytest.raises(exc_type, match=match), _render(factory, parent_scope=parent_scope):
        pass


def _dispatch(node: Any, event_type: str, **attrs: Any) -> None:
    event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
    for name, value in attrs.items():
        setattr(event, name, value)
    node.dispatchEvent(event)


def _click(node: Any) -> None:
    _dispatch(node, "click")


def _drain(result: Any) -> None:
    run_sync(result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())


def _buttons(body: Any) -> list[Any]:
    return _find_all_tag(body, "button")


def _is_disabled(node: Any) -> bool:
    return (
        node.getAttribute("disabled") is not None
        or node.getAttribute("aria-disabled") == "true"
        or bool(getattr(node, "disabled", False))
    )


def _label_of(node: Any) -> str:
    parts = [
        node.getAttribute("aria-label") or "",
        node.getAttribute("title") or "",
        (node.textContent or "").strip(),
    ]
    return " ".join(parts).strip().lower()


def _prev_button(body: Any) -> Any:
    for node in _buttons(body):
        label = _label_of(node)
        if "previous" in label or label.split()[:1] == ["prev"] or label.strip() == "prev":
            return node
    raise AssertionError("expected a Previous button")


def _next_button(body: Any) -> Any:
    for node in _buttons(body):
        label = _label_of(node)
        if "next" in label:
            return node
    raise AssertionError("expected a Next button")


def _retry_button(body: Any) -> Any:
    for node in _buttons(body):
        if "retry" in _label_of(node):
            return node
    raise AssertionError("expected a Retry button")


def _export_button(body: Any) -> Any:
    for node in _buttons(body):
        if "export" in _label_of(node):
            return node
    raise AssertionError("expected an Export button")


def _current_page_label(body: Any) -> str:
    nodes = [n for n in _find_all(body, lambda n: n.getAttribute("aria-current") == "page")]
    assert nodes, "expected an element with aria-current='page'"
    return (nodes[0].textContent or "").strip()


def _page_button_labels(body: Any) -> list[str]:
    labels: list[str] = []
    for node in _buttons(body):
        text = (node.textContent or "").strip()
        if text.isdigit():
            labels.append(text)
    return labels


def _body_rows(body: Any) -> list[Any]:
    tbodies = _find_all_tag(body, "tbody")
    if tbodies:
        rows: list[Any] = []
        for tbody in tbodies:
            rows.extend(_find_all_tag(tbody, "tr"))
        return rows
    return [tr for tr in _find_all_tag(body, "tr") if not _find_all_tag(tr, "th")]


def _row_cell_texts(body: Any) -> list[list[str]]:
    return [[(td.textContent or "").strip() for td in _find_all_tag(row, "td")] for row in _body_rows(body)]


def _header_row(body: Any) -> Any:
    headers = _find_all_tag(body, "th")
    assert headers, "expected header cells"
    return headers


def _header_by_label(body: Any, label: str) -> Any:
    for header in _header_row(body):
        if label.lower() in (header.textContent or "").lower():
            return header
    raise AssertionError(f"expected a header containing {label!r}")


def _click_header(body: Any, label: str) -> Any:
    header = _header_by_label(body, label)
    buttons = _find_all_tag(header, "button")
    _click(buttons[0] if buttons else header)
    return _header_by_label(body, label)


def _aria_sort(body: Any, label: str) -> str:
    header = _header_by_label(body, label)
    return header.getAttribute("aria-sort") or "none"


def _filter_input(body: Any) -> Any:
    candidates: list[Any] = []
    for node in _find_all_tag(body, "input"):
        input_type = (node.getAttribute("type") or "text").lower()
        if input_type in {"text", "search"}:
            candidates.append(node)
    assert candidates, "expected a filter text input"
    for node in candidates:
        hint = " ".join(
            [
                node.getAttribute("aria-label") or "",
                node.getAttribute("placeholder") or "",
                node.getAttribute("name") or "",
                node.getAttribute("id") or "",
            ]
        ).lower()
        if "filter" in hint or "search" in hint:
            return node
    return candidates[0]


def _type_filter(body: Any, value: str) -> None:
    node = _filter_input(body)
    node.value = value
    with contextlib.suppress(Exception):
        node.setAttribute("value", value)
    _dispatch(node, "input")
    with contextlib.suppress(Exception):
        node.setAttribute("value", value)


def _row_checkboxes(body: Any) -> list[Any]:
    checkboxes: list[Any] = []
    for row in _body_rows(body):
        for node in _find_all_tag(row, "input"):
            if (node.getAttribute("type") or "").lower() == "checkbox":
                checkboxes.append(node)
    return checkboxes


def _set_row_selected(body: Any, index: int, selected: bool = True) -> None:
    checkboxes = _row_checkboxes(body)
    assert len(checkboxes) > index, "expected a row selection checkbox"
    checkbox = checkboxes[index]
    checkbox.checked = selected
    _click(checkbox)
    _dispatch(checkbox, "change")


def _selected_row_texts(body: Any) -> list[str]:
    selected: list[str] = []
    for row in _body_rows(body):
        is_selected = row.getAttribute("aria-selected") == "true" or row.getAttribute("data-selected") == "true"
        if not is_selected:
            for checkbox in _find_all_tag(row, "input"):
                if bool(getattr(checkbox, "checked", False)) or checkbox.getAttribute("aria-checked") == "true":
                    is_selected = True
                    break
        if is_selected:
            selected.append((row.textContent or "").strip())
    return selected


def _make_query_result(
    *,
    data: Any = None,
    error: Any = None,
    state: AsyncState = AsyncState.SUCCESS,
    is_fetching: bool = False,
    is_stale: bool = False,
) -> tuple[Any, list[str]]:
    calls: list[str] = []

    async def _refetch() -> Any:
        calls.append("refetch")
        return data

    query_result = cast("Any", QueryResult)(
        data=Signal(data),
        error=Signal(error),
        state=Signal(state),
        is_fetching=Signal(is_fetching),
        is_stale=Signal(is_stale),
        from_cache=Signal(False),
        refetch_fn=_refetch,
    )
    return query_result, calls


def _parent_with_download(port: Any) -> DIScope:
    parent = DIScope()
    parent.provide(DOWNLOAD_PORT_KEY, port)
    return parent


def _name_column(names_rows: list[list[str]], index: int = 1) -> list[str]:
    return [row[index] for row in names_rows if len(row) > index]


@pytest.mark.spec("TEST-UIDATA-004")
class TestPagination:
    """Pagination bounded controls, clamping, and ellipsis."""

    def test_total_pages_zero_disables_both_buttons(self) -> None:
        from webcompy.ui.headless import Pagination

        with _render(_element(Pagination, {"page": 1, "total_pages": 0})) as result:
            body = result.body_node
            assert _is_disabled(_prev_button(body))
            assert _is_disabled(_next_button(body))

    def test_total_pages_one_disables_both_buttons(self) -> None:
        from webcompy.ui import Pagination

        with _render(_element(Pagination, {"page": 1, "total_pages": 1})) as result:
            body = result.body_node
            assert _is_disabled(_prev_button(body))
            assert _is_disabled(_next_button(body))
            assert _current_page_label(body) == "1"

    def test_previous_disabled_on_first_page(self) -> None:
        from webcompy.ui.headless import Pagination

        with _render(_element(Pagination, {"page": 1, "total_pages": 10})) as result:
            body = result.body_node
            assert _is_disabled(_prev_button(body))
            assert not _is_disabled(_next_button(body))
            assert _current_page_label(body) == "1"

    def test_next_disabled_on_last_page(self) -> None:
        from webcompy.ui.headless import Pagination

        with _render(_element(Pagination, {"page": 10, "total_pages": 10})) as result:
            body = result.body_node
            assert not _is_disabled(_prev_button(body))
            assert _is_disabled(_next_button(body))
            assert _current_page_label(body) == "10"

    def test_out_of_range_high_page_clamped_to_last(self) -> None:
        from webcompy.ui.headless import Pagination

        with _render(_element(Pagination, {"page": 99, "total_pages": 10})) as result:
            body = result.body_node
            assert _current_page_label(body) == "10"
            assert _is_disabled(_next_button(body))
            assert not _is_disabled(_prev_button(body))

    def test_out_of_range_low_page_clamped_to_first(self) -> None:
        from webcompy.ui.headless import Pagination

        with _render(_element(Pagination, {"page": 0, "total_pages": 10})) as result:
            body = result.body_node
            assert _current_page_label(body) == "1"
            assert _is_disabled(_prev_button(body))
            assert not _is_disabled(_next_button(body))

    def test_click_next_moves_aria_current_and_notifies(self) -> None:
        from webcompy.ui.headless import Pagination

        changes: list[int] = []
        props = {"page": 1, "total_pages": 10, "on_page_change": changes.append}
        with _render(_element(Pagination, props)) as result:
            body = result.body_node
            assert _current_page_label(body) == "1"
            _click(_next_button(body))
            assert _current_page_label(body) == "2"
            assert changes == [2]
            _click(_prev_button(body))
            assert _current_page_label(body) == "1"
            assert changes == [2, 1]

    def test_click_page_number_moves_aria_current_and_notifies(self) -> None:
        from webcompy.ui import Pagination

        changes: list[int] = []
        props = {"page": 1, "total_pages": 10, "on_page_change": changes.append}
        with _render(_element(Pagination, props)) as result:
            body = result.body_node
            target = next(b for b in _buttons(body) if (b.textContent or "").strip() == "3")
            _click(target)
            assert _current_page_label(body) == "3"
            assert changes == [3]

    def test_ellipsis_collapses_distant_pages(self) -> None:
        from webcompy.ui.headless import Pagination

        with _render(_element(Pagination, {"page": 5, "total_pages": 10})) as result:
            body = result.body_node
            html_text = result.to_html()
            assert "…" in html_text or "..." in html_text
            assert _current_page_label(body) == "5"
            labels = _page_button_labels(body)
            assert "1" in labels
            assert "10" in labels
            assert "5" in labels
            assert len(labels) < 10


@pytest.mark.spec("TEST-UIDATA-002")
class TestDataTableRowNormalization:
    """DataTable row forms, QueryResult states, and non-sequence rejection."""

    def test_mapping_rows_render_with_explicit_columns(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        props = {
            "data": [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}],
            "columns": [ColumnConfig(key="id"), ColumnConfig(key="name", label="Name")],
        }
        with _render(_element(DataTable, props)) as result:
            html_text = result.to_html()
            assert "Alice" in html_text
            assert "Bob" in html_text
            assert _row_cell_texts(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_mapping_rows_infer_columns_from_keys(self) -> None:
        from webcompy.ui import DataTable

        with _render(_element(DataTable, {"data": [{"id": 1, "name": "Alice"}]})) as result:
            headers = [(h.textContent or "").strip() for h in _header_row(result.body_node)]
            assert any("id" in h for h in headers)
            assert any("name" in h.lower() for h in headers)
            assert _row_cell_texts(result.body_node) == [["1", "Alice"]]

    def test_inferred_columns_are_ordered_union_across_rows(self) -> None:
        from webcompy.ui import DataTable

        rows = [
            {"id": 1, "name": "Alice"},
            {"id": 2, "city": "Paris", "name": "Bob"},
        ]
        with _render(_element(DataTable, {"data": rows})) as result:
            headers = [(h.textContent or "").strip() for h in _header_row(result.body_node)]
            assert headers == ["id", "name", "city"]
            assert _row_cell_texts(result.body_node) == [["1", "Alice", ""], ["2", "Bob", "Paris"]]

    def test_rows_extracted_once_across_pipeline_recomputes(self) -> None:
        from webcompy.ui.headless import DataTable

        calls: list[int] = []

        class _CountingRow:
            def __init__(self, row_id: int, name: str) -> None:
                self._id = row_id
                self._name = name

            def to_dict(self) -> dict[str, Any]:
                calls.append(1)
                return {"id": self._id, "name": self._name}

        filter_sig: Signal[Any] = Signal("")
        rows = [_CountingRow(1, "Alice"), _CountingRow(2, "Bob")]
        props = {"data": rows, "filterable": True, "filter_query": filter_sig}
        with _render(_element(DataTable, props)) as result:
            assert len(calls) == 2
            filter_sig.value = "ali"
            assert _row_cell_texts(result.body_node) == [["1", "Alice"]]
            assert len(calls) == 2

    def test_dataclass_rows_shallow_extraction_with_uncopyable_lock(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        rows = [_LockRow(id=1, name="Alice"), _LockRow(id=2, name="Bob")]
        props = {
            "data": rows,
            "columns": [ColumnConfig(key="id"), ColumnConfig(key="name", label="Name")],
        }
        with _render(_element(DataTable, props)) as result:
            assert _row_cell_texts(result.body_node) == [["1", "Alice"], ["2", "Bob"]]
            assert rows[0].lock is not None

    def test_to_dict_rows_render(self) -> None:
        from webcompy.ui.headless import DataTable

        props = {"data": [_DictRow(1, "Alice"), _DictRow(2, "Bob")]}
        with _render(_element(DataTable, props)) as result:
            assert _row_cell_texts(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_column_formatter_and_align_applied(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        props = {
            "data": [{"id": 1, "score": 10}],
            "columns": [
                ColumnConfig(key="id"),
                ColumnConfig(key="score", label="Score", formatter=lambda v: f"{v} pts", align="right"),
            ],
        }
        with _render(_element(DataTable, props)) as result:
            assert "10 pts" in result.to_html()
            assert "right" in result.to_html().lower()

    def test_query_result_loading_view(self) -> None:
        from webcompy.ui.headless import DataTable

        query_result, _calls = _make_query_result(data=None, state=AsyncState.LOADING)
        props = {"data": query_result, "loading_message": "Loading data…"}
        with _render(_element(DataTable, props)) as result:
            assert "Loading data…" in result.to_html()
            assert "Alice" not in result.to_html()

    def test_query_result_fetching_indicator_keeps_rows(self) -> None:
        from webcompy.ui.headless import DataTable

        query_result, _calls = _make_query_result(data=[{"id": 1, "name": "Alice"}], is_fetching=True)
        with _render(_element(DataTable, {"data": query_result})) as result:
            html_text = result.to_html()
            assert "Alice" in html_text
            lowered = html_text.lower()
            assert (
                "fetch" in lowered
                or "updating" in lowered
                or "loading" in lowered
                or 'aria-busy="true"' in lowered
                or "aria-busy='true'" in lowered
            )

    def test_query_result_stale_indicator_keeps_rows(self) -> None:
        from webcompy.ui.headless import DataTable

        query_result, _calls = _make_query_result(data=[{"id": 1, "name": "Alice"}], is_stale=True)
        with _render(_element(DataTable, {"data": query_result})) as result:
            html_text = result.to_html()
            assert "Alice" in html_text
            lowered = html_text.lower()
            assert "stale" in lowered or "outdated" in lowered or 'aria-busy="true"' in lowered

    def test_query_result_error_view_and_retry_schedules_refetch(self) -> None:
        from webcompy.ui.headless import DataTable

        query_result, calls = _make_query_result(data=None, error=RuntimeError("boom"), state=AsyncState.ERROR)
        with _render(_element(DataTable, {"data": query_result})) as result:
            body = result.body_node
            html_text = result.to_html()
            assert "boom" in html_text or "error" in html_text.lower()
            _click(_retry_button(body))
            assert calls == []
            _drain(result)
            assert calls == ["refetch"]

    def test_query_result_none_data_renders_empty_view(self) -> None:
        from webcompy.ui.headless import DataTable

        query_result, _calls = _make_query_result(data=None, state=AsyncState.SUCCESS)
        props = {"data": query_result, "empty_message": "Nothing here"}
        with _render(_element(DataTable, props)) as result:
            assert "Nothing here" in result.to_html()

    def test_empty_list_renders_empty_view(self) -> None:
        from webcompy.ui import DataTable

        props = {"data": [], "empty_message": "No rows available"}
        with _render(_element(DataTable, props)) as result:
            assert "No rows available" in result.to_html()

    def test_query_result_empty_list_renders_empty_view(self) -> None:
        from webcompy.ui.headless import DataTable

        query_result, _calls = _make_query_result(data=[], state=AsyncState.SUCCESS)
        props = {"data": query_result, "empty_message": "Query empty"}
        with _render(_element(DataTable, props)) as result:
            assert "Query empty" in result.to_html()

    def test_query_result_resolved_dataclass_rows(self) -> None:
        from webcompy.ui.headless import DataTable

        query_result, _calls = _make_query_result(data=[_PersonRow(id=1, name="Alice"), _PersonRow(id=2, name="Bob")])
        with _render(_element(DataTable, {"data": query_result})) as result:
            assert _row_cell_texts(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_query_result_state_transitions_reactively(self) -> None:
        from webcompy.ui.headless import DataTable

        query_result, _calls = _make_query_result(data=None, state=AsyncState.LOADING)
        props = {"data": query_result, "loading_message": "Loading data…"}
        with _render(_element(DataTable, props)) as result:
            assert "Loading data…" in result.to_html()
            query_result.state.value = AsyncState.SUCCESS
            query_result.data.value = [{"id": 1, "name": "Alice"}]
            assert "Alice" in result.to_html()
            assert "Loading data…" not in result.to_html()

    @pytest.mark.parametrize("bad_data", [123, "abc", b"abc"])
    def test_non_sequence_data_raises_type_error(self, bad_data: Any) -> None:
        from webcompy.ui.headless import DataTable

        with pytest.raises(TypeError), _render(_element(DataTable, {"data": bad_data})):
            pass


@pytest.mark.spec("TEST-UIDATA-003")
class TestDataTablePipeline:
    """DataTable filter-sort-paginate pipeline, selection, and CSV export."""

    def test_filter_sort_paginate_pipeline_order(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        rows = [
            {"id": 1, "name": "alpha", "score": 30},
            {"id": 2, "name": "alphabet", "score": 20},
            {"id": 3, "name": "alp", "score": 10},
            {"id": 4, "name": "beta", "score": 5},
        ]
        props = {
            "data": rows,
            "columns": [
                ColumnConfig(key="id"),
                ColumnConfig(key="name", label="Name"),
                ColumnConfig(key="score", label="Score"),
            ],
            "row_key": "id",
            "filter_query": "alp",
            "page_size": 2,
            "page": 1,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            assert _name_column(_row_cell_texts(body)) == ["alpha", "alphabet"]
            _click_header(body, "Score")
            assert _name_column(_row_cell_texts(body)) == ["alp", "alphabet"]

    def test_non_filterable_column_excluded_from_filter(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        rows = [
            {"id": 1, "name": "Alice", "city": "Paris"},
            {"id": 2, "name": "Bob", "city": "London"},
        ]
        props = {
            "data": rows,
            "columns": [
                ColumnConfig(key="id"),
                ColumnConfig(key="name", label="Name"),
                ColumnConfig(key="city", label="City", filterable=False),
            ],
            "filter_query": "paris",
            "empty_message": "No matching rows",
        }
        with _render(_element(DataTable, props)) as result:
            assert _row_cell_texts(result.body_node) == []
            assert "No matching rows" in result.to_html()

    def test_aria_sort_cycles_none_ascending_descending_none(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        rows = [
            {"id": 1, "name": "Charlie"},
            {"id": 2, "name": "Alice"},
            {"id": 3, "name": "Bob"},
        ]
        props = {
            "data": rows,
            "columns": [ColumnConfig(key="id"), ColumnConfig(key="name", label="Name")],
            "row_key": "id",
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            assert _aria_sort(body, "Name") == "none"
            assert _name_column(_row_cell_texts(body)) == ["Charlie", "Alice", "Bob"]

            header = _click_header(body, "Name")
            assert (header.getAttribute("aria-sort") or "none") == "ascending"
            assert _aria_sort(body, "Name") == "ascending"
            assert _name_column(_row_cell_texts(body)) == ["Alice", "Bob", "Charlie"]

            header = _click_header(body, "Name")
            assert (header.getAttribute("aria-sort") or "none") == "descending"
            assert _aria_sort(body, "Name") == "descending"
            assert _name_column(_row_cell_texts(body)) == ["Charlie", "Bob", "Alice"]

            header = _click_header(body, "Name")
            assert (header.getAttribute("aria-sort") or "none") == "none"
            assert _aria_sort(body, "Name") == "none"
            assert _name_column(_row_cell_texts(body)) == ["Charlie", "Alice", "Bob"]

    def test_aria_sort_emitted_only_on_sortable_columns(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        rows = [{"id": 1, "name": "Alice"}]
        props = {
            "data": rows,
            "columns": [
                ColumnConfig(key="id", label="Id", sortable=False),
                ColumnConfig(key="name", label="Name"),
            ],
            "row_key": "id",
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            assert _header_by_label(body, "Id").getAttribute("aria-sort") is None
            assert _header_by_label(body, "Name").getAttribute("aria-sort") == "none"

        props_unsortable = {
            "data": rows,
            "columns": [ColumnConfig(key="name", label="Name")],
            "row_key": "id",
            "sortable": False,
        }
        with _render(_element(DataTable, props_unsortable)) as result:
            assert _header_by_label(result.body_node, "Name").getAttribute("aria-sort") is None

    def test_row_key_reconciliation_preserves_selection_by_key_after_reorder(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        rows_signal: Signal[Any] = Signal(
            [
                {"id": 1, "name": "Alice"},
                {"id": 2, "name": "Bob"},
                {"id": 3, "name": "Charlie"},
            ]
        )
        props = {
            "data": rows_signal,
            "columns": [ColumnConfig(key="id"), ColumnConfig(key="name", label="Name")],
            "row_key": "id",
            "selectable": "multiple",
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            _set_row_selected(body, 1, True)
            assert any("Bob" in text for text in _selected_row_texts(body))
            rows_signal.value = [
                {"id": 3, "name": "Charlie"},
                {"id": 2, "name": "Bob"},
                {"id": 1, "name": "Alice"},
            ]
            assert _name_column(_row_cell_texts(body)) == ["Charlie", "Bob", "Alice"]
            selected = _selected_row_texts(body)
            assert len(selected) == 1
            assert "Bob" in selected[0]

    def test_single_selection_replaces_previous(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        calls: list[list[Any]] = []

        def _record(keys: Any) -> None:
            calls.append(list(keys))

        rows = [
            {"id": 1, "name": "Alice"},
            {"id": 2, "name": "Bob"},
            {"id": 3, "name": "Charlie"},
        ]
        props = {
            "data": rows,
            "columns": [ColumnConfig(key="id"), ColumnConfig(key="name", label="Name")],
            "row_key": "id",
            "selectable": "single",
            "on_selection_change": _record,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            _set_row_selected(body, 0, True)
            selected = _selected_row_texts(body)
            assert len(selected) == 1 and "Alice" in selected[0]
            assert calls and set(calls[-1]) == {1}

            _set_row_selected(body, 1, True)
            selected = _selected_row_texts(body)
            assert len(selected) == 1 and "Bob" in selected[0]
            assert calls and set(calls[-1]) == {2}

    def test_multi_selection_with_selected_keys_prop(self) -> None:
        from webcompy.ui import ColumnConfig, DataTable

        calls: list[list[Any]] = []

        def _record(keys: Any) -> None:
            calls.append(list(keys))

        rows = [
            {"id": 1, "name": "Alice"},
            {"id": 2, "name": "Bob"},
            {"id": 3, "name": "Charlie"},
        ]
        props = {
            "data": rows,
            "columns": [ColumnConfig(key="id"), ColumnConfig(key="name", label="Name")],
            "row_key": "id",
            "selectable": "multiple",
            "selected_keys": [1, 3],
            "on_selection_change": _record,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            selected = _selected_row_texts(body)
            assert len(selected) == 2
            assert any("Alice" in text for text in selected)
            assert any("Charlie" in text for text in selected)

            _set_row_selected(body, 1, True)
            selected = _selected_row_texts(body)
            assert len(selected) == 3
            assert calls and set(calls[-1]) == {1, 2, 3}

    def test_selection_resets_on_filter_change(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        calls: list[list[Any]] = []

        def _record(keys: Any) -> None:
            calls.append(list(keys))

        rows = [
            {"id": 1, "name": "Alice"},
            {"id": 2, "name": "Bob"},
            {"id": 3, "name": "Charlie"},
        ]
        props = {
            "data": rows,
            "columns": [ColumnConfig(key="id"), ColumnConfig(key="name", label="Name")],
            "row_key": "id",
            "selectable": "multiple",
            "filterable": True,
            "on_selection_change": _record,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            _set_row_selected(body, 0, True)
            assert _selected_row_texts(body)
            call_count_after_select = len(calls)

            _type_filter(body, "bob")
            assert _name_column(_row_cell_texts(body)) == ["Bob"]
            assert _selected_row_texts(body) == []
            assert len(calls) > call_count_after_select
            assert calls[-1] == []

    def test_selection_resets_on_page_change(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        calls: list[list[Any]] = []

        def _record(keys: Any) -> None:
            calls.append(list(keys))

        rows = [
            {"id": 1, "name": "Alice"},
            {"id": 2, "name": "Bob"},
            {"id": 3, "name": "Charlie"},
            {"id": 4, "name": "Dave"},
        ]
        props = {
            "data": rows,
            "columns": [ColumnConfig(key="id"), ColumnConfig(key="name", label="Name")],
            "row_key": "id",
            "selectable": "multiple",
            "page_size": 2,
            "page": 1,
            "on_selection_change": _record,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            assert _name_column(_row_cell_texts(body)) == ["Alice", "Bob"]
            _set_row_selected(body, 0, True)
            assert _selected_row_texts(body)
            call_count_after_select = len(calls)

            _click(_next_button(body))
            assert _name_column(_row_cell_texts(body)) == ["Charlie", "Dave"]
            assert _selected_row_texts(body) == []
            assert len(calls) > call_count_after_select
            assert calls[-1] == []

    def test_csv_export_rfc4180_via_fake_download_port(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        rows = [
            {"id": 1, "name": "Alice, A.", "score": -42},
            {"id": 2, "name": 'Bob "B"', "score": 7},
        ]
        props = {
            "data": rows,
            "columns": [
                ColumnConfig(key="id"),
                ColumnConfig(key="name", label="Name"),
                ColumnConfig(key="score", label="Score"),
            ],
            "row_key": "id",
            "exportable": True,
            "export_filename": "rows.csv",
        }
        with _render(_element(DataTable, props)) as result:
            assert result.download_port is not None
            assert result.download_port.downloads == []
            _click(_export_button(result.body_node))
            downloads = result.download_port.downloads
            assert len(downloads) == 1
            record = downloads[0]
            assert record.filename == "rows.csv"
            assert record.mime_type == "text/csv;charset=utf-8"
            text = record.data.decode("utf-8")
            assert "\r\n" in text
            lines = text.split("\r\n")
            assert lines[0] == "id,name,score"
            assert lines[1] == '1,"Alice, A.",-42'
            assert lines[2] == '2,"Bob ""B""",7'
            assert "'-42" not in text

    def test_csv_export_ssr_noop_with_server_download_port(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        server_port = ServerDownloadPort()
        assert server_port.noop is True
        rows = [{"id": 1, "name": "Alice", "score": -42}]
        props = {
            "data": rows,
            "columns": [
                ColumnConfig(key="id"),
                ColumnConfig(key="name", label="Name"),
                ColumnConfig(key="score", label="Score"),
            ],
            "exportable": True,
            "export_filename": "rows.csv",
        }
        with _render(_element(DataTable, props), parent_scope=_parent_with_download(server_port)) as result:
            _click(_export_button(result.body_node))
            assert result.download_port is server_port

    def test_export_button_hidden_when_not_exportable(self) -> None:
        from webcompy.ui.headless import DataTable

        with _render(_element(DataTable, {"data": [{"id": 1, "name": "Alice"}]})) as result:
            assert all("export" not in _label_of(b) for b in _buttons(result.body_node))


_COMPONENT_KEBAB: dict[str, str] = {
    "SplitPane": "split-pane",
    "DataTable": "data-table",
    "Pagination": "pagination",
    "Stat": "stat",
    "KeyValue": "key-value",
    "EmptyState": "empty-state",
    "Chip": "chip",
}


def _minimal_props(name: str) -> dict[str, Any]:
    if name == "SplitPane":
        return {"ratio": 0.5}
    if name == "DataTable":
        return {"data": [{"id": 1, "name": "Alice"}]}
    if name == "Pagination":
        return {"page": 1, "total_pages": 3}
    if name == "Stat":
        return {"label": "Revenue", "value": 42}
    if name == "KeyValue":
        return {"items": [("Model", "v2")]}
    if name == "EmptyState":
        return {"title": "No data"}
    if name == "Chip":
        return {"label": "tag-a"}
    raise AssertionError(name)


@pytest.mark.spec("TEST-UIDATA-008")
class TestClsAndThreeNamespaceParity:
    """cls ordering, legacy rejection, tags, and namespace parity for all 7."""

    def test_all_seven_custom_element_names_and_namespace_parity(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        for name, kebab_name in _COMPONENT_KEBAB.items():
            assert getattr(ui_ns, name) is getattr(components_ns, name), name
            assert getattr(ui_ns, name) is not getattr(headless_ns, name), name
            assert getattr(headless_ns, name).custom_element_name == f"headless-{kebab_name}", name
            assert getattr(components_ns, name).custom_element_name == f"webcompy-{kebab_name}", name
            assert name in ui_ns.__all__, name
            assert name in components_ns.__all__, name
            assert name in headless_ns.__all__, name
            assert f"{name}Props" in ui_ns.__all__, name
            assert f"{name}Props" in components_ns.__all__, name
            assert f"{name}Props" in headless_ns.__all__, name

        assert "ColumnConfig" in ui_ns.__all__
        assert "ColumnConfig" in components_ns.__all__
        assert "ColumnConfig" in headless_ns.__all__

    def test_column_config_identity_defaults_and_frozen(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        assert ui_ns.ColumnConfig is components_ns.ColumnConfig
        assert ui_ns.ColumnConfig is headless_ns.ColumnConfig

        config = ui_ns.ColumnConfig(key="name")
        assert config.key == "name"
        assert config.label is None
        assert config.sortable is True
        assert config.filterable is True
        assert config.formatter is None
        assert config.align == "left"
        assert dataclasses.is_dataclass(config)
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(config, "key", "other")  # noqa: B010

    @pytest.mark.parametrize("namespace", ["headless", "themed"])
    @pytest.mark.parametrize("component_name", list(_COMPONENT_KEBAB))
    @pytest.mark.parametrize("legacy_key", ["class_name", "class_legacy"])
    def test_all_seven_reject_legacy_class_props(self, namespace: str, component_name: str, legacy_key: str) -> None:
        if namespace == "headless":
            import webcompy.ui.headless as ns
        else:
            import webcompy.ui.components as ns

        component = getattr(ns, component_name)
        props = _minimal_props(component_name)
        props[legacy_key] = "legacy"
        slots = None
        if component_name == "SplitPane":
            slots = {"first": lambda: "Left", "second": lambda: "Right"}
        _render_raises(_element(component, props, slots), TypeError, legacy_key)

    def _assert_order(self, html_text: str, framework_class: str, user_class: str) -> None:
        assert framework_class in html_text, framework_class
        assert user_class in html_text, user_class
        assert html_text.index(framework_class) < html_text.index(user_class), (framework_class, user_class)

    def test_all_seven_cls_and_part_hooks_append_after_defaults(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.headless as headless_ns

        # (component name, minimal props, slots, {part suffix: cls prop})
        cases: list[tuple[str, dict[str, Any], dict[str, Any] | None, dict[str, str]]] = [
            (
                "SplitPane",
                {"ratio": 0.5},
                {"first": lambda: "Left", "second": lambda: "Right"},
                {"first": "cls_first", "second": "cls_second", "handle": "cls_handle"},
            ),
            (
                "Stat",
                {"label": "Revenue", "value": 42, "delta": 1, "sparkline": [1, 2]},
                None,
                {
                    "label": "cls_label",
                    "value": "cls_value",
                    "delta": "cls_delta",
                    "sparkline": "cls_sparkline",
                },
            ),
            (
                "KeyValue",
                {"items": [("Model", "v2")], "copyable": True},
                None,
                {"item": "cls_item", "key": "cls_key", "value": "cls_value", "copy": "cls_copy"},
            ),
            (
                "EmptyState",
                {"title": "No data", "description": "Nothing here"},
                {"icon": lambda: "ICON", "action": lambda: "ACT"},
                {
                    "icon": "cls_icon",
                    "title": "cls_title",
                    "description": "cls_description",
                    "action": "cls_action",
                },
            ),
            (
                "Chip",
                {"label": "tag-a", "removable": True, "on_remove": lambda: None},
                None,
                {"label": "cls_label", "remove": "cls_remove"},
            ),
            (
                "DataTable",
                {
                    "data": [{"id": 1, "name": "Alice"}],
                    "columns": None,
                    "filterable": True,
                    "exportable": True,
                    "page_size": 10,
                    "page": 1,
                },
                None,
                {
                    "toolbar": "cls_toolbar",
                    "table": "cls_table",
                    "thead": "cls_thead",
                    "tbody": "cls_tbody",
                    "row": "cls_row",
                    "cell": "cls_cell",
                    "header": "cls_header",
                    "footer": "cls_footer",
                },
            ),
            (
                "Pagination",
                {"page": 5, "total_pages": 10},
                None,
                {
                    "list": "cls_list",
                    "item": "cls_item",
                    "button": "cls_button",
                    "prev": "cls_prev",
                    "next": "cls_next",
                    "ellipsis": "cls_ellipsis",
                },
            ),
        ]

        for name, base_props, slots, parts in cases:
            kebab_name = _COMPONENT_KEBAB[name]
            for _namespace, component_map, prefix in (
                ("headless", headless_ns, f"webcompy-headless-{kebab_name}"),
                ("themed", ui_ns, f"webcompy-{kebab_name}"),
            ):
                component = getattr(component_map, name)
                props: dict[str, Any] = {}
                for key, value in base_props.items():
                    if value is not None:
                        props[key] = value
                props["cls"] = f"user-{name.lower()}-root"
                for suffix, cls_prop in parts.items():
                    props[cls_prop] = f"user-{name.lower()}-{suffix}"
                if name == "DataTable":
                    from webcompy.ui.headless import ColumnConfig

                    props["columns"] = [ColumnConfig(key="id"), ColumnConfig(key="name", label="Name")]
                with _render(_element(component, props, slots)) as result:
                    html_text = result.to_html()
                    self._assert_order(html_text, prefix, f"user-{name.lower()}-root")
                    for suffix, _cls_prop in parts.items():
                        self._assert_order(html_text, f"{prefix}-{suffix}", f"user-{name.lower()}-{suffix}")

    def test_data_table_state_cls_hooks_append_after_defaults(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.headless as headless_ns

        for component_map, prefix in (
            (headless_ns, "webcompy-headless-data-table"),
            (ui_ns, "webcompy-data-table"),
        ):
            component = cast("Any", component_map).DataTable

            with _render(
                _element(
                    component,
                    {"data": [], "empty_message": "Empty!", "cls_empty": "user-dt-empty"},
                )
            ) as result:
                self._assert_order(result.to_html(), f"{prefix}-empty", "user-dt-empty")

            query_result, _calls = _make_query_result(data=None, state=AsyncState.LOADING)
            with _render(
                _element(
                    component,
                    {
                        "data": query_result,
                        "loading_message": "Loading!",
                        "cls_loading": "user-dt-loading",
                    },
                )
            ) as result:
                self._assert_order(result.to_html(), f"{prefix}-loading", "user-dt-loading")

            error_result, _err_calls = _make_query_result(data=None, error=RuntimeError("boom"), state=AsyncState.ERROR)
            with _render(_element(component, {"data": error_result, "cls_error": "user-dt-error"})) as result:
                self._assert_order(result.to_html(), f"{prefix}-error", "user-dt-error")

    def test_themed_data_table_emits_control_classes(self) -> None:
        from webcompy.ui import DataTable

        query_result, _calls = _make_query_result(
            data=[{"id": "1", "name": "Alpha"}],
            state=AsyncState.SUCCESS,
            is_fetching=True,
        )
        with _render(
            _element(
                DataTable,
                {
                    "data": query_result,
                    "filterable": True,
                    "exportable": True,
                    "sortable": True,
                },
            )
        ) as result:
            html_text = result.to_html()
            for cls_name in (
                "webcompy-data-table-filter",
                "webcompy-data-table-export",
                "webcompy-data-table-status",
                "webcompy-data-table-header-button",
            ):
                assert cls_name in html_text, f"missing themed class {cls_name!r}"

        error_result, _err_calls = _make_query_result(
            data=None,
            error=RuntimeError("boom"),
            state=AsyncState.ERROR,
        )
        with _render(_element(DataTable, {"data": error_result})) as result:
            assert "webcompy-data-table-retry" in result.to_html()

    def test_data_table_updates_row_cells_when_columns_change_reactively(self) -> None:
        from webcompy.signal import Signal
        from webcompy.ui.headless import DataTable

        rows_sig = Signal([{"id": "a", "name": "Alpha"}])
        with _render(_element(DataTable, {"data": rows_sig, "row_key": "id"})) as result:
            body = result.body_node
            assert len(_find_all_tag(body, "th")) == 2
            assert len(_find_all_tag(_body_rows(body)[0], "td")) == 2

            rows_sig.value = [
                {"id": "a", "name": "Alpha", "extra": "X"},
                {"id": "b", "name": "Beta", "extra": "Y"},
            ]
            headers = [_label_of(th) for th in _find_all_tag(body, "th")]
            assert headers == ["id", "name", "extra"]
            assert _row_cell_texts(body)[0] == ["a", "Alpha", "X"]

    def test_data_table_filters_once_per_reactive_update(self) -> None:
        from webcompy.signal import Signal
        from webcompy.ui.headless import DataTable

        calls = [0]

        class _CountingText:
            def __init__(self, text: str, count: bool = False) -> None:
                self._text = text
                self._count = count

            def __str__(self) -> str:
                if self._count:
                    calls[0] += 1
                return self._text

        rows = [{"id": str(i), "name": _CountingText(f"Row {i}", count=(i == 4))} for i in range(5)]
        filter_sig = Signal("")

        with _render(_element(DataTable, {"data": rows, "filter_query": filter_sig, "page_size": 2})):
            calls[0] = 0
            filter_sig.value = "row"
            assert calls[0] == 1

    def test_data_table_shows_updating_and_stale_simultaneously(self) -> None:
        from webcompy.ui.headless import DataTable

        query_result, _calls = _make_query_result(
            data=[{"id": "1", "name": "Alpha"}],
            state=AsyncState.SUCCESS,
            is_fetching=True,
            is_stale=True,
        )
        with _render(_element(DataTable, {"data": query_result})) as result:
            html_text = result.to_html()
            assert "Updating" in html_text
            assert "Stale data" in html_text

    def test_data_table_checkbox_without_checked_attr_toggles_once_on_click_and_change(self) -> None:
        from webcompy.ui.headless import DataTable

        selections: list[Any] = []
        rows = [{"id": "a", "name": "Alpha"}]
        with _render(
            _element(
                DataTable,
                {
                    "data": rows,
                    "row_key": "id",
                    "selectable": "multiple",
                    "on_selection_change": selections.append,
                },
            )
        ) as result:
            checkbox = _row_checkboxes(result.body_node)[0]
            _click(checkbox)
            _dispatch(checkbox, "change")
            assert len(selections) == 1
            assert selections[0] == ["a"]

    def test_data_table_replaces_rows_cleanly_and_detaches_data_signal_on_unmount(self) -> None:
        from webcompy.signal import Signal
        from webcompy.ui.headless import DataTable

        rows_sig = Signal([{"id": "1", "name": "First"}])
        with _render(_element(DataTable, {"data": rows_sig, "row_key": "id"})) as result:
            body = result.body_node
            assert _row_cell_texts(body) == [["1", "First"]]
            rows_sig.value = []
            rows_sig.value = [{"id": "1", "name": "Replaced"}]
            assert _row_cell_texts(body) == [["1", "Replaced"]]
            result._instance._remove_element()
            assert rows_sig.consumers is None

    def test_data_table_sorts_non_finite_floats_and_none_deterministically(self) -> None:
        from webcompy.ui.headless import ColumnConfig, DataTable

        rows = [
            {"id": "nan", "val": float("nan")},
            {"id": "pos_inf", "val": float("inf")},
            {"id": "one", "val": 1.0},
            {"id": "none", "val": None},
            {"id": "neg", "val": -5.0},
            {"id": "zero", "val": 0.0},
            {"id": "neg_inf", "val": float("-inf")},
        ]
        columns = [ColumnConfig(key="id", sortable=False), ColumnConfig(key="val", sortable=True)]
        with _render(_element(DataTable, {"data": rows, "columns": columns, "row_key": "id"})) as result:
            body = result.body_node
            _click_header(body, "val")
            ids_asc = [row[0] for row in _row_cell_texts(body)]
            assert ids_asc[:5] == ["neg_inf", "neg", "zero", "one", "pos_inf"]
            assert set(ids_asc[5:]) == {"nan", "none"}

    def test_selectable_table_row_uses_data_selected_without_aria_selected(self) -> None:
        from webcompy.ui.headless import DataTable

        rows = [{"id": "a", "name": "Alpha"}]
        with _render(_element(DataTable, {"data": rows, "row_key": "id", "selectable": "single"})) as result:
            body = result.body_node
            row = _body_rows(body)[0]
            assert row.getAttribute("aria-selected") is None
            assert row.getAttribute("data-selected") == "false"
            _set_row_selected(body, 0, True)
            assert row.getAttribute("aria-selected") is None
            assert row.getAttribute("data-selected") == "true"

    def test_controlled_filter_resets_page_and_selection_once(self) -> None:
        from webcompy.signal import Signal
        from webcompy.ui.headless import DataTable

        rows = [{"id": str(i), "name": f"Row {i}"} for i in range(6)]
        filter_sig = Signal("")
        page_sig = Signal(2)
        selection_calls: list[list[Any]] = []
        with _render(
            _element(
                DataTable,
                {
                    "data": rows,
                    "row_key": "id",
                    "filterable": True,
                    "filter_query": filter_sig,
                    "page_size": 2,
                    "page": page_sig,
                    "selectable": "multiple",
                    "on_selection_change": lambda keys: selection_calls.append(list(keys)),
                },
            )
        ) as result:
            body = result.body_node
            _set_row_selected(body, 0, True)
            selection_calls.clear()
            _type_filter(body, "Row 0")
            assert filter_sig.value == "Row 0"
            assert page_sig.value == 1
            assert selection_calls == [[]]


class NAType:
    """Fake pandas ``NAType`` sentinel."""

    def __repr__(self) -> str:
        """Return the pandas-style repr."""
        return "<NA>"


class NaTType:
    """Fake pandas ``NaTType`` sentinel."""

    def __repr__(self) -> str:
        """Return the pandas-style repr."""
        return "NaT"


class Timestamp:
    """Fake pandas ``Timestamp`` carrying a ``to_pydatetime()`` conversion."""

    def __init__(self, value: datetime | None = None, *, invalid: bool = False) -> None:
        self._value = value
        self._invalid = invalid

    def to_pydatetime(self) -> datetime:
        """Return the wrapped datetime, raising for NaT-like values."""
        if self._invalid or self._value is None:
            raise ValueError("NaT out of range")
        return self._value


class _SciNumpyScalar:
    """Fake NumPy 0D scalar exposing ``item()``, ``dtype`` and ``ndim``."""

    def __init__(self, value: Any) -> None:
        self._value = value
        self.dtype = "int64"
        self.ndim = 0

    def item(self) -> Any:
        """Return the wrapped Python primitive."""
        return self._value

    def tolist(self) -> Any:
        """Return the wrapped Python primitive."""
        return self._value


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


def _sci_header_texts(body: Any) -> list[str]:
    return [(h.textContent or "").strip() for h in _find_all_tag(body, "th")]


def _sci_nodes_with_state(body: Any, state: str) -> list[Any]:
    def _matches(node: Any) -> bool:
        get_attribute = getattr(node, "getAttribute", None)
        return get_attribute is not None and get_attribute("data-state") == state

    return _find_all(body, _matches)


@pytest.mark.spec("REQ-UIDATA-009")
class TestDataTableScientificAdapters:
    """DataTable duck-typed scientific tabular inputs and max_rows."""

    def test_pandas_dataframe_mock_renders_cleanly(self) -> None:
        from webcompy.ui.headless import DataTable

        with _render(_element(DataTable, {"data": _sci_pandas_frame()})) as result:
            assert _row_cell_texts(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_polars_dataframe_mock_renders_cleanly(self) -> None:
        from webcompy.ui.headless import DataTable

        with _render(_element(DataTable, {"data": _sci_polars_frame()})) as result:
            assert _row_cell_texts(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_pyarrow_table_mock_renders_cleanly(self) -> None:
        from webcompy.ui.headless import DataTable

        with _render(_element(DataTable, {"data": _sci_pyarrow_table()})) as result:
            assert _row_cell_texts(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_arrow_table_bytes_mock_renders_cleanly(self) -> None:
        from webcompy.ui.headless import DataTable

        with _render(_element(DataTable, {"data": _sci_arrow_bytes()})) as result:
            assert _row_cell_texts(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_columnar_dict_renders_cleanly(self) -> None:
        from webcompy.ui.headless import DataTable

        data = {"id": [1, 2], "name": ["Alice", "Bob"]}
        with _render(_element(DataTable, {"data": data})) as result:
            assert _row_cell_texts(result.body_node) == [["1", "Alice"], ["2", "Bob"]]

    def test_numpy_1d_ndarray_renders_value_column(self) -> None:
        from webcompy.ui.headless import DataTable

        with _render(_element(DataTable, {"data": _sci_ndarray_1d([10, 20, 30])})) as result:
            assert _sci_header_texts(result.body_node) == ["value"]
            assert _row_cell_texts(result.body_node) == [["10"], ["20"], ["30"]]

    def test_numpy_2d_ndarray_renders_generated_columns(self) -> None:
        from webcompy.ui.headless import DataTable

        with _render(_element(DataTable, {"data": _sci_ndarray_2d([[1, 2], [3, 4]])})) as result:
            assert _sci_header_texts(result.body_node) == ["col_0", "col_1"]
            assert _row_cell_texts(result.body_node) == [["1", "2"], ["3", "4"]]

    def test_numpy_0d_scalar_cells_render_cleanly(self) -> None:
        from webcompy.ui.headless import DataTable

        data = [{"v": _SciNumpyScalar(42)}, {"v": _SciNumpyScalar(7)}]
        with _render(_element(DataTable, {"data": data})) as result:
            assert _row_cell_texts(result.body_node) == [["42"], ["7"]]

    def test_pandas_sentinels_and_timestamp_render_cleanly(self) -> None:
        from webcompy.ui.headless import DataTable

        moment = datetime(2024, 1, 2, 3, 4, 5)
        rows = [
            {"id": 1, "when": Timestamp(moment), "note": NAType()},
            {"id": 2, "when": NaTType(), "note": "ok"},
        ]
        data = _sci_pandas_frame(rows, ["id", "when", "note"])
        with _render(_element(DataTable, {"data": data})) as result:
            html_text = result.to_html()
            assert "<NA>" not in html_text
            assert "NaT" not in html_text
            cells = _row_cell_texts(result.body_node)
            assert "2024-01-02" in cells[0][1]
            assert cells[0][2] == ""
            assert cells[1][1] == ""
            assert cells[1][2] == "ok"

    def test_zero_row_pandas_preserves_headers_empty_state_and_csv_header(self) -> None:
        from webcompy.ui.headless import DataTable

        props = {
            "data": _sci_pandas_frame([], ["id", "name"]),
            "empty_message": "No rows available",
            "exportable": True,
            "export_filename": "empty.csv",
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            headers = _sci_header_texts(body)
            assert any("id" in header for header in headers)
            assert any("name" in header for header in headers)
            assert _sci_nodes_with_state(body, "empty")
            assert "No rows available" in result.to_html()
            assert _row_cell_texts(body) == []
            _click(_export_button(body))
            downloads = result.download_port.downloads
            assert len(downloads) == 1
            text = downloads[0].data.decode("utf-8")
            assert text.splitlines()[0] == "id,name"

    def test_max_rows_caps_rows(self) -> None:
        from webcompy.ui.headless import DataTable

        rows = [{"id": i, "name": f"Row {i}"} for i in range(4)]
        with _render(_element(DataTable, {"data": rows, "max_rows": 2})) as result:
            assert _row_cell_texts(result.body_node) == [["0", "Row 0"], ["1", "Row 1"]]

    def test_max_rows_true_raises_type_error(self) -> None:
        from webcompy.ui.headless import DataTable

        with pytest.raises(TypeError), _render(_element(DataTable, {"data": [{"id": 1}], "max_rows": True})):
            pass

    def test_max_rows_negative_raises_value_error(self) -> None:
        from webcompy.ui.headless import DataTable

        with pytest.raises(ValueError), _render(_element(DataTable, {"data": [{"id": 1}], "max_rows": -1})):
            pass

    def test_mismatched_columnar_dict_raises_value_error(self) -> None:
        from webcompy.ui.headless import DataTable

        with pytest.raises(ValueError), _render(_element(DataTable, {"data": {"a": [1, 2, 3], "b": [1]}})):
            pass

    def test_0d_ndarray_raises_value_error(self) -> None:
        from webcompy.ui.headless import DataTable

        with pytest.raises(ValueError), _render(_element(DataTable, {"data": _sci_ndarray_0d()})):
            pass

    def test_3d_ndarray_raises_value_error(self) -> None:
        from webcompy.ui.headless import DataTable

        with pytest.raises(ValueError), _render(_element(DataTable, {"data": _sci_ndarray_3d()})):
            pass

    @pytest.mark.parametrize("bad_data", [{}, {"a": 1}, [1, 2, 3]], ids=["empty-dict", "scalar-dict", "scalars"])
    def test_invalid_shapes_still_raise_type_error(self, bad_data: Any) -> None:
        from webcompy.ui.headless import DataTable

        with pytest.raises(TypeError), _render(_element(DataTable, {"data": bad_data})):
            pass

    def test_signal_holding_pandas_mock_updates_cleanly(self) -> None:
        from webcompy.ui.headless import DataTable

        data_signal: Signal[Any] = Signal(_sci_pandas_frame([{"id": 1, "name": "Alice"}], ["id", "name"]))
        with _render(_element(DataTable, {"data": data_signal})) as result:
            body = result.body_node
            assert _row_cell_texts(body) == [["1", "Alice"]]
            data_signal.value = _sci_pandas_frame([{"id": 2, "name": "Bob"}], ["id", "name"])
            assert _row_cell_texts(body) == [["2", "Bob"]]

    def test_signal_holding_2d_ndarray_updates_cleanly(self) -> None:
        from webcompy.ui.headless import DataTable

        data_signal: Signal[Any] = Signal(_sci_ndarray_2d([[1, 2]]))
        with _render(_element(DataTable, {"data": data_signal})) as result:
            body = result.body_node
            assert _row_cell_texts(body) == [["1", "2"]]
            data_signal.value = _sci_ndarray_2d([[3, 4], [5, 6]])
            assert _row_cell_texts(body) == [["3", "4"], ["5", "6"]]


@pytest.mark.spec("REQ-UIDATA-010")
class TestDataTableControlledPaginationSortingExportSWR:
    """DataTable manual/controlled pagination, sorting, export, and SWR props."""

    def test_manual_shortcut_and_explicit_override(self) -> None:
        from webcompy.ui.headless import DataTable

        rows = [
            {"id": 1, "name": "Charlie"},
            {"id": 2, "name": "Alice"},
            {"id": 3, "name": "Bob"},
        ]
        props = {
            "data": rows,
            "row_key": "id",
            "manual": True,
            "manual_sorting": False,
            "page_size": 2,
            "total_rows": 10,
            "sortable": True,
            "filterable": True,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            assert len(_body_rows(body)) == 3
            assert _page_button_labels(body)[-1] == "5"
            _click_header(body, "name")
            assert _row_cell_texts(body) == [["2", "Alice"], ["3", "Bob"], ["1", "Charlie"]]
            _type_filter(body, "Alice")
            assert len(_body_rows(body)) == 3

    @pytest.mark.parametrize(
        "total_rows,page_size,expected_last,expected_disabled",
        [
            (0, 2, "1", True),
            (-5, 2, "1", True),
            (None, 2, "2", False),
            (9, 4, "3", False),
        ],
        ids=["zero", "negative", "none-fallback", "positive"],
    )
    def test_manual_pagination_total_rows_boundaries(
        self,
        total_rows: int | None,
        page_size: int,
        expected_last: str,
        expected_disabled: bool,
    ) -> None:
        from webcompy.ui.headless import DataTable

        rows = [{"id": i, "name": f"R{i}"} for i in range(3)]
        props: dict[str, Any] = {
            "data": rows,
            "manual_pagination": True,
            "page_size": page_size,
            "total_rows": total_rows,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            assert len(_body_rows(body)) == 3
            assert _page_button_labels(body)[-1] == expected_last
            assert _is_disabled(_next_button(body)) is expected_disabled

    def test_manual_pagination_total_rows_signal_updates_pages(self) -> None:
        from webcompy.ui.headless import DataTable

        total: Signal[int] = Signal(4)
        props = {
            "data": [{"id": 1, "name": "A"}],
            "manual_pagination": True,
            "page_size": 2,
            "total_rows": total,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            assert _page_button_labels(body)[-1] == "2"
            total.value = 10
            assert _page_button_labels(body)[-1] == "5"

    def test_manual_pagination_row_key_none_uses_page_local_position(self) -> None:
        from webcompy.ui.headless import DataTable

        page: Signal[int] = Signal(2)
        selected: list[Any] = []
        props = {
            "data": [{"name": "P2-0"}, {"name": "P2-1"}],
            "manual_pagination": True,
            "page_size": 2,
            "total_rows": 6,
            "page": page,
            "selectable": "single",
            "on_selection_change": selected.append,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            _set_row_selected(body, 1, True)
            assert selected == [[1]]

    def test_controlled_page_delegates_without_prewrite_and_supports_readonly_signal(self) -> None:
        from webcompy.ui.headless import DataTable

        backing: Signal[int] = Signal(1)
        seen_pages: list[int] = []
        page_at_callback: list[int] = []
        selection_events: list[list[Any]] = []

        def _on_page(new_page: int) -> None:
            page_at_callback.append(backing.value)
            seen_pages.append(new_page)

        props = {
            "data": [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}],
            "row_key": "id",
            "manual_pagination": True,
            "page_size": 2,
            "total_rows": 6,
            "page": backing,
            "on_page_change": _on_page,
            "selectable": "single",
            "on_selection_change": selection_events.append,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            _set_row_selected(body, 0, True)
            assert selection_events == [[1]]
            _click(_next_button(body))
            assert seen_pages == [2]
            assert page_at_callback == [1]
            assert backing.value == 1
            assert len(selection_events) == 1
            backing.value = 2
            assert _current_page_label(body) == "2"
            assert selection_events == [[1], []]

        readonly_source: Signal[int] = Signal(1)
        ro_page: ReadonlySignal[int] = readonly(readonly_source)
        ro_calls: list[int] = []
        ro_props = {
            "data": [{"id": 1, "name": "A"}],
            "manual_pagination": True,
            "page_size": 1,
            "total_rows": 3,
            "page": ro_page,
            "on_page_change": ro_calls.append,
        }
        with _render(_element(DataTable, ro_props)) as result:
            _click(_next_button(result.body_node))
            assert ro_calls == [2]
            assert ro_page.value == 1

    def test_controlled_page_with_computed_signal(self) -> None:
        from webcompy.ui.headless import DataTable

        state: Signal[int] = Signal(1)
        calls: list[int] = []

        @define_component(custom_element_name=_next_page_name("test-computed-page"))
        def Host(_ctx: ComponentContext[Any]) -> Any:
            page_comp = use_computed(lambda: state.value)
            return DataTable(
                cast(
                    "Any",
                    {
                        "data": [{"id": 1, "name": "A"}],
                        "manual_pagination": True,
                        "page_size": 1,
                        "total_rows": 3,
                        "page": page_comp,
                        "on_page_change": calls.append,
                    },
                )
            )

        with TestRenderer.render(Host) as result:
            _click(_next_button(result.body_node))
            assert calls == [2]
            assert state.value == 1
            state.value = 2
            assert _current_page_label(result.body_node) == "2"

    def test_manual_and_controlled_sorting_delegates_without_prewrite(self) -> None:
        from webcompy.ui.headless import DataTable

        sort_by: Signal[str | None] = Signal("name")
        sort_dir: Signal[str] = Signal("ascending")
        calls: list[tuple[str | None, str]] = []

        def _on_sort(key: str | None, direction: str) -> None:
            calls.append((key, direction))
            assert sort_by.value == "name"
            assert sort_dir.value == "ascending"

        rows = [{"id": 2, "name": "Bob"}, {"id": 1, "name": "Alice"}]
        props = {
            "data": rows,
            "row_key": "id",
            "manual_sorting": True,
            "sortable": True,
            "sort_by": sort_by,
            "sort_direction": sort_dir,
            "on_sort_change": _on_sort,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            assert _row_cell_texts(body) == [["2", "Bob"], ["1", "Alice"]]
            assert _aria_sort(body, "name") == "ascending"
            _click_header(body, "name")
            assert calls == [("name", "descending")]
            assert _aria_sort(body, "name") == "ascending"
            sort_dir.value = "descending"
            assert _aria_sort(body, "name") == "descending"
            _click_header(body, "name")
            assert calls[-1] == (None, "none")
            sort_by.value = None
            sort_dir.value = "none"
            assert _aria_sort(body, "name") == "none"
            _click_header(body, "id")
            assert calls[-1] == ("id", "ascending")

    def test_on_export_overrides_builtin_csv_download(self) -> None:
        from webcompy.ui.headless import DataTable

        exported: list[str] = []
        props = {
            "data": [{"id": 1, "name": "Alice"}],
            "exportable": True,
            "on_export": lambda: exported.append("called"),
        }
        with _render(_element(DataTable, props)) as result:
            _click(_export_button(result.body_node))
            assert exported == ["called"]
            assert result.download_port.downloads == []

    def test_explicit_loading_and_fetching_swr_compose_with_query_result(self) -> None:
        from webcompy.ui.headless import DataTable

        loading: Signal[bool] = Signal(False)
        fetching: Signal[bool] = Signal(True)
        props = {
            "data": [{"id": 1, "name": "Alice"}],
            "loading": loading,
            "fetching": fetching,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            root = _find_all(body, lambda n: "webcompy-headless-data-table" in (n.getAttribute("class") or ""))[0]
            assert root.getAttribute("data-fetching") == "true"
            assert root.getAttribute("aria-busy") == "true"
            assert "Updating…" in result.to_html()
            assert _row_cell_texts(body) == [["1", "Alice"]]
            loading.value = True
            assert _sci_nodes_with_state(body, "loading")
            loading.value = False
            fetching.value = False
            assert root.getAttribute("data-fetching") is None
            assert root.getAttribute("aria-busy") is None

        qr, _calls = _make_query_result(
            data=[{"id": 9, "name": "Cached"}],
            state=AsyncState.SUCCESS,
            is_fetching=False,
            is_stale=False,
        )
        ext_fetching: Signal[bool] = Signal(True)
        with _render(_element(DataTable, {"data": qr, "fetching": ext_fetching})) as result:
            html_text = result.to_html()
            assert "Updating…" in html_text
            assert _row_cell_texts(result.body_node) == [["9", "Cached"]]

    def test_themed_data_table_forwards_controlled_props(self) -> None:
        from webcompy.ui.components import DataTable as ThemedDataTable

        exported: list[int] = []
        pages: list[int] = []
        sorts: list[tuple[str | None, str]] = []
        filters: list[str] = []
        props = {
            "data": [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}],
            "manual": True,
            "page_size": 2,
            "total_rows": 6,
            "filterable": True,
            "sortable": True,
            "exportable": True,
            "on_page_change": pages.append,
            "on_sort_change": lambda k, d: sorts.append((k, d)),
            "on_filter_change": filters.append,
            "on_export": lambda: exported.append(1),
            "fetching": True,
        }
        with _render(_element(ThemedDataTable, props)) as result:
            body = result.body_node
            assert "Updating…" in result.to_html()
            _click(_next_button(body))
            _click_header(body, "name")
            _type_filter(body, "bo")
            _click(_export_button(body))
            assert pages == [2]
            assert sorts == [("name", "ascending")]
            assert filters == ["bo"]
            assert exported == [1]


@pytest.mark.spec("REQ-UIDATA-011")
class TestDataTableDebouncedControlledFilter:
    """DataTable draft_filter, virtual-clock debounce, echo-back, and atomic filter."""

    def test_debounce_cancels_rapid_input_and_emits_only_final_value(self) -> None:
        from webcompy.ui.headless import DataTable

        ext_filter: Signal[str] = Signal("")
        page: Signal[int] = Signal(3)
        emitted_filters: list[str] = []
        emitted_pages: list[int] = []
        props = {
            "data": [{"id": 1, "name": "Alice"}],
            "manual_filtering": True,
            "filterable": True,
            "filter_query": ext_filter,
            "filter_debounce_ms": 200,
            "page": page,
            "page_size": 1,
            "total_rows": 5,
            "on_filter_change": emitted_filters.append,
            "on_page_change": emitted_pages.append,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            port = result._scope.inject(TRANSITION_PORT_KEY)
            _type_filter(body, "a")
            port.advance_time(100)
            assert emitted_filters == []
            assert ext_filter.value == ""
            _type_filter(body, "al")
            port.advance_time(150)
            assert emitted_filters == []
            port.advance_time(50)
            assert emitted_filters == ["al"]
            assert emitted_pages == []

    def test_unmount_cancels_pending_debounce_timer(self) -> None:
        from webcompy.ui.headless import DataTable

        emitted: list[str] = []
        with _render(
            _element(
                DataTable,
                {
                    "data": [{"id": 1, "name": "Alice"}],
                    "manual_filtering": True,
                    "filterable": True,
                    "filter_debounce_ms": 250,
                    "on_filter_change": emitted.append,
                },
            ),
        ) as result:
            port = result._scope.inject(TRANSITION_PORT_KEY)
            _type_filter(result.body_node, "abc")
            assert emitted == []
            result._instance._remove_element()
            port.advance_time(500)
            assert emitted == []

    def test_echo_back_suppression_and_programmatic_external_sync(self) -> None:
        from webcompy.ui.headless import DataTable

        ext_filter: Signal[str] = Signal("")
        selection_events: list[list[Any]] = []
        emitted: list[str] = []

        def _on_filter(value: str) -> None:
            emitted.append(value)

        props = {
            "data": [{"id": 1, "name": "Alice"}],
            "row_key": "id",
            "manual_filtering": True,
            "filterable": True,
            "filter_query": ext_filter,
            "filter_debounce_ms": 100,
            "selectable": "single",
            "on_selection_change": selection_events.append,
            "on_filter_change": _on_filter,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            port = result._scope.inject(TRANSITION_PORT_KEY)
            _type_filter(body, "ali")
            port.advance_time(100)
            assert emitted == ["ali"]
            _set_row_selected(body, 0, True)
            assert len(selection_events) == 1
            ext_filter.value = "ali"
            assert len(selection_events) == 1
            assert _filter_input(body).value == "ali"

            _type_filter(body, "draft-pending")
            ext_filter.value = "reset-by-parent"
            assert _filter_input(body).value == "reset-by-parent"
            port.advance_time(200)
            assert emitted == ["ali"]

    def test_manual_filtering_with_uncontrolled_page_resets_internal_page_to_one(self) -> None:
        from webcompy.ui.headless import DataTable

        emitted: list[str] = []
        props = {
            "data": [{"id": 1, "name": "A"}],
            "manual_filtering": True,
            "manual_pagination": True,
            "page_size": 1,
            "total_rows": 5,
            "filterable": True,
            "on_filter_change": emitted.append,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            _click(_next_button(body))
            assert _current_page_label(body) == "2"
            _type_filter(body, "x")
            assert emitted == ["x"]
            assert _current_page_label(body) == "1"

    def test_invalid_filter_debounce_ms_raises(self) -> None:
        from webcompy.ui.headless import DataTable

        with pytest.raises(TypeError), _render(_element(DataTable, {"data": [], "filter_debounce_ms": True})):
            pass
        with pytest.raises(TypeError), _render(_element(DataTable, {"data": [], "filter_debounce_ms": 1.5})):
            pass
        with pytest.raises(ValueError), _render(_element(DataTable, {"data": [], "filter_debounce_ms": -1})):
            pass

    def test_non_manual_external_filter_with_callback_resets_writable_page_signal(self) -> None:
        from webcompy.ui.headless import DataTable

        ext_filter: Signal[str] = Signal("")
        page: Signal[int] = Signal(3)
        emitted: list[str] = []

        def _on_filter(value: str) -> None:
            emitted.append(value)
            ext_filter.value = value

        props = {
            "data": [{"id": i, "name": f"Row {i}"} for i in range(6)],
            "manual_filtering": False,
            "filterable": True,
            "filter_query": ext_filter,
            "page": page,
            "page_size": 2,
            "on_filter_change": _on_filter,
        }
        with _render(_element(DataTable, props)) as result:
            _type_filter(result.body_node, "Row")
            assert emitted == ["Row"]
            assert page.value == 1

    def test_out_of_order_async_echoes_are_suppressed(self) -> None:
        from webcompy.ui.headless import DataTable

        ext_filter: Signal[str] = Signal("")
        emitted: list[str] = []
        props = {
            "data": [{"id": 1, "name": "Alice"}],
            "manual_filtering": True,
            "filterable": True,
            "filter_query": ext_filter,
            "on_filter_change": emitted.append,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            _type_filter(body, "a")
            _type_filter(body, "ab")
            assert emitted == ["a", "ab"]
            ext_filter.value = "a"
            assert _filter_input(body).value == "ab"
            ext_filter.value = "ab"
            assert _filter_input(body).value == "ab"

    def test_unwritable_external_filter_does_not_arm_suppression_or_reset(self) -> None:
        from webcompy.ui.headless import DataTable

        backing: Signal[str] = Signal("")
        ro_filter: ReadonlySignal[str] = readonly(backing)
        page: Signal[int] = Signal(2)
        selection_events: list[list[Any]] = []
        props = {
            "data": [{"id": 1, "name": "Alice"}],
            "row_key": "id",
            "filterable": True,
            "filter_query": ro_filter,
            "page": page,
            "page_size": 1,
            "selectable": "single",
            "on_selection_change": selection_events.append,
        }
        with _render(_element(DataTable, props)) as result:
            body = result.body_node
            _set_row_selected(body, 0, True)
            assert len(selection_events) == 1
            _type_filter(body, "ali")
            assert page.value == 2
            assert len(selection_events) == 1
            backing.value = "ali"
            assert page.value == 1
            assert len(selection_events) == 2
