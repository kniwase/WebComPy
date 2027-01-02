"""Acceptance tests tracing DataTable controlled mode across UI and FlowUI."""

from __future__ import annotations

from typing import Any, cast

import pytest

from webcompy.aio import AsyncState
from webcompy.components import ComponentContext, define_component
from webcompy.data import QueryResult
from webcompy.elements import div, switch
from webcompy.flow import FlowUI, define_flow_component
from webcompy.signal import Signal, readonly
from webcompy.ui import DataTable
from webcompy_testing import TestRenderer, VirtualDOMEvent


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


def _buttons(body: Any) -> list[Any]:
    return _find_all(body, lambda n: getattr(n, "nodeName", "").upper() == "BUTTON")


def _inputs(body: Any) -> list[Any]:
    return _find_all(body, lambda n: getattr(n, "nodeName", "").upper() == "INPUT")


def _body_rows(body: Any) -> list[Any]:
    tbodies = _find_all(body, lambda n: getattr(n, "nodeName", "").upper() == "TBODY")
    if tbodies:
        return _find_all(tbodies[0], lambda n: getattr(n, "nodeName", "").upper() == "TR")
    return []


def _click(node: Any) -> None:
    node.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))


def _button_containing(body: Any, needle: str) -> Any:
    needle_low = needle.lower()
    for btn in _buttons(body):
        text = " ".join(
            [
                btn.getAttribute("aria-label") or "",
                btn.textContent or "",
            ]
        ).lower()
        if needle_low in text:
            return btn
    raise AssertionError(f"expected button containing {needle!r}")


def _filter_input(body: Any) -> Any:
    for node in _inputs(body):
        if (node.getAttribute("type") or "").lower() in {"search", "text"}:
            return node
    raise AssertionError("expected filter input")


@pytest.mark.spec("TEST-UIDATA-010")
def test_acceptance_data_table_controlled_pagination_sorting_export_and_swr() -> None:
    """Verify controlled pagination, sorting, export override, and SWR composition."""
    backing_page: Signal[int] = Signal(1)
    ro_page = readonly(backing_page)
    sort_by: Signal[str | None] = Signal("name")
    sort_dir: Signal[str] = Signal("ascending")
    total_rows: Signal[int] = Signal(6)
    fetching: Signal[bool] = Signal(True)
    pages: list[int] = []
    sorts: list[tuple[str | None, str]] = []
    exports: list[int] = []

    async def _refetch() -> Any:
        return None

    qr = cast("Any", QueryResult)(
        data=Signal([{"id": 2, "name": "Bob"}, {"id": 1, "name": "Alice"}]),
        error=Signal(None),
        state=Signal(AsyncState.SUCCESS),
        is_fetching=Signal(False),
        is_stale=Signal(False),
        from_cache=Signal(False),
        refetch_fn=_refetch,
    )

    @define_component(custom_element_name="accept-dt-controlled-swr")
    def Host(_ctx: ComponentContext[Any]) -> Any:
        return DataTable(
            cast(
                "Any",
                {
                    "data": qr,
                    "manual": True,
                    "manual_pagination": True,
                    "manual_sorting": True,
                    "page_size": 2,
                    "total_rows": total_rows,
                    "page": ro_page,
                    "on_page_change": pages.append,
                    "sortable": True,
                    "sort_by": sort_by,
                    "sort_direction": sort_dir,
                    "on_sort_change": lambda k, d: sorts.append((k, d)),
                    "exportable": True,
                    "on_export": lambda: exports.append(1),
                    "loading": False,
                    "fetching": fetching,
                },
            )
        )

    with TestRenderer.render(Host) as result:
        body = result.body_node
        assert len(_body_rows(body)) == 2
        assert "Updating…" in result.to_html()
        _click(_button_containing(body, "next"))
        assert pages == [2]
        assert backing_page.value == 1
        _click(_button_containing(body, "name"))
        assert sorts == [("name", "descending")]
        assert sort_dir.value == "ascending"
        _click(_button_containing(body, "export"))
        assert exports == [1]
        assert result.download_port is not None
        assert result.download_port.downloads == []


@pytest.mark.spec("TEST-UIDATA-011")
def test_acceptance_data_table_debounced_controlled_filtering() -> None:
    """Verify draft separation, debounce cancel, unmount cancel, echo-back, and validation."""
    mounted: Signal[bool] = Signal(True)
    ext_filter: Signal[str] = Signal("")
    page: Signal[int] = Signal(2)
    emitted_filters: list[str] = []
    emitted_pages: list[int] = []
    selections: list[list[Any]] = []

    @define_component(custom_element_name="accept-dt-debounced-filter")
    def Host(_ctx: ComponentContext[Any]) -> Any:
        return div[
            switch(
                {
                    "case": mounted,
                    "generator": lambda: DataTable(
                        cast(
                            "Any",
                            {
                                "data": [{"id": 1, "name": "Alice"}],
                                "row_key": "id",
                                "manual_filtering": True,
                                "filterable": True,
                                "filter_query": ext_filter,
                                "filter_debounce_ms": 200,
                                "page": page,
                                "page_size": 1,
                                "total_rows": 4,
                                "selectable": "single",
                                "on_selection_change": selections.append,
                                "on_filter_change": emitted_filters.append,
                                "on_page_change": emitted_pages.append,
                            },
                        )
                    ),
                }
            )
        ]

    with TestRenderer.render(Host) as result:
        body = result.body_node
        port = result.transition_port
        assert port is not None
        inp = _filter_input(body)
        inp.value = "a"
        inp.dispatchEvent(VirtualDOMEvent("input", bubbles=True, cancelable=True))
        port.advance_time(100)
        assert emitted_filters == []
        inp.value = "al"
        inp.dispatchEvent(VirtualDOMEvent("input", bubbles=True, cancelable=True))
        port.advance_time(200)
        assert emitted_filters == ["al"]
        assert emitted_pages == []

        checkbox = next(n for n in _inputs(body) if (n.getAttribute("type") or "").lower() == "checkbox")
        checkbox.checked = True
        checkbox.dispatchEvent(VirtualDOMEvent("change", bubbles=True, cancelable=True))
        assert selections == [[1]]
        ext_filter.value = "al"
        assert selections == [[1]]

        inp.value = "pending"
        inp.dispatchEvent(VirtualDOMEvent("input", bubbles=True, cancelable=True))
        ext_filter.value = "external"
        assert _filter_input(body).value == "external"
        port.advance_time(300)
        assert emitted_filters == ["al"]

        inp.value = "after-unmount"
        inp.dispatchEvent(VirtualDOMEvent("input", bubbles=True, cancelable=True))
        mounted.value = False
        port.advance_time(300)
        assert emitted_filters == ["al"]

    @define_component(custom_element_name="accept-dt-bad-debounce-bool")
    def BadBoolHost(_ctx: ComponentContext[Any]) -> Any:
        return DataTable(cast("Any", {"data": [], "filter_debounce_ms": True}))

    @define_component(custom_element_name="accept-dt-bad-debounce-neg")
    def BadNegHost(_ctx: ComponentContext[Any]) -> Any:
        return DataTable(cast("Any", {"data": [], "filter_debounce_ms": -1}))

    with pytest.raises(TypeError), TestRenderer.render(BadBoolHost):
        pass
    with pytest.raises(ValueError), TestRenderer.render(BadNegHost):
        pass


@pytest.mark.spec("TEST-FLOW-012")
def test_acceptance_flow_ui_data_table_controlled_mode() -> None:
    """Verify FlowUI.data_table() forwards controlled options and resolves page-2 selection."""
    page: Signal[int] = Signal(2)
    ext_filter: Signal[str] = Signal("")
    seen_filters: list[str] = []
    seen_pages: list[int] = []
    captured: dict[str, Any] = {}

    @define_flow_component("accept-flow-dt-controlled-host")
    def Host(ui: FlowUI) -> None:
        captured["single"] = ui.data_table(
            [{"name": "P2-A"}, {"name": "P2-B"}],
            selection="single",
            manual=True,
            page_size=2,
            total_rows=6,
            page=page,
            filterable=True,
            filter_query=ext_filter,
            filter_debounce_ms=50,
            on_filter_change=seen_filters.append,
            on_page_change=seen_pages.append,
            fetching=True,
        )
        captured["multi"] = ui.data_table(
            [{"name": "M2-A"}, {"name": "M2-B"}],
            selection="multi",
            manual_pagination=True,
            page_size=2,
            total_rows=6,
            page=page,
        )

    with TestRenderer.render(Host) as result:
        body = result.body_node
        port = result.transition_port
        assert port is not None
        assert "Updating…" in result.to_html()
        checkboxes = [n for n in _inputs(body) if (n.getAttribute("type") or "").lower() == "checkbox"]
        checkboxes[1].checked = True
        checkboxes[1].dispatchEvent(VirtualDOMEvent("change", bubbles=True, cancelable=True))
        checkboxes[3].checked = True
        checkboxes[3].dispatchEvent(VirtualDOMEvent("change", bubbles=True, cancelable=True))
        assert captured["single"].value == {"name": "P2-B"}
        assert captured["multi"].value == [{"name": "M2-B"}]

        inp = _filter_input(body)
        inp.value = "query"
        inp.dispatchEvent(VirtualDOMEvent("input", bubbles=True, cancelable=True))
        port.advance_time(50)
        assert seen_filters == ["query"]
        assert seen_pages == []
