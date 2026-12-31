"""Standalone docs demo: an offline analytics workbench with staged filters, KPIs, charts, and inline order editing."""

from typing import Any, ClassVar, cast

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import div, h1, h2, p, slot, span
from webcompy.reactive_view import reactive_view
from webcompy.signal import Signal, use_computed, use_state
from webcompy.ui import (
    BarChart,
    Card,
    DataEditor,
    DateRangeInput,
    EditorColumnConfig,
    Grid,
    LineChart,
    ParameterForm,
    ParameterFormController,
    Pills,
    Slider,
    Stat,
)


class AnalyticsWorkbenchDemoStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".aw-demo": {
            "font-family": "var(--font-sans)",
            "color": "var(--color-fg)",
            "background-color": "var(--color-bg)",
            "padding": "var(--space-4)",
            "display": "grid",
            "gap": "var(--space-4)",
            "max-width": "72rem",
        },
        ".aw-demo h1": {"margin": "0"},
        ".aw-lead": {"color": "var(--color-fg-muted)", "margin": "0"},
        ".aw-help": {"color": "var(--color-fg-muted)", "margin": "0"},
        ".aw-readout": {"color": "var(--color-fg-muted)", "font-size": "var(--font-size-sm)", "margin": "0"},
        ".aw-section": {
            "display": "grid",
            "gap": "var(--space-3)",
            "padding": "var(--space-4)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-card)",
        },
        ".aw-section h2": {"margin": "0"},
        ".aw-kpis": {"display": "grid", "gap": "var(--space-3)"},
        ".aw-demo .aw-kpi-grid": {"grid-template-columns": "repeat(auto-fit, minmax(min(11rem, 100%), 1fr))"},
        ".aw-demo .aw-charts-grid": {"grid-template-columns": "repeat(auto-fit, minmax(min(18rem, 100%), 1fr))"},
        ".aw-filter-grid": {
            "display": "grid",
            "grid-template-columns": "repeat(auto-fit, minmax(min(14rem, 100%), 1fr))",
            "gap": "var(--space-3)",
        },
        ".aw-label": {"font-weight": "600", "margin": "0 0 var(--space-2)"},
        ".aw-dirty": {"color": "var(--color-fg-muted)", "font-size": "var(--font-size-sm)", "margin": "0"},
        ".aw-dirty.is-dirty": {"color": "var(--color-fg)", "font-weight": "600"},
        "@media (max-width: 40rem)": {
            ".aw-demo": {"padding": "var(--space-3)"},
            ".aw-demo .aw-kpi-grid": {"grid-template-columns": "1fr"},
            ".aw-demo .aw-charts-grid": {"grid-template-columns": "1fr"},
        },
    }


def _row_amount(row: dict[str, Any]) -> float:
    raw = row.get("amount")
    if isinstance(raw, bool) or raw is None:
        return 0.0
    try:
        return float(raw)
    except (TypeError, ValueError):
        return 0.0


def _money(value: float) -> str:
    return f"${value:,.0f}" if float(value).is_integer() else f"${value:,.2f}"


def _pct_change(before: float, after: float) -> float:
    if before == 0:
        return 0.0
    return round((after - before) / before * 100, 1)


@define_component("analytics-workbench-dirty-indicator")
def AnalyticsWorkbenchDirtyIndicator(context: ComponentContext[Any]) -> Any:
    controller = context.props["controller"]
    with reactive_view:
        return p(cls="aw-dirty is-dirty" if controller.dirty.value else "aw-dirty")[
            "Unsaved filter changes — press Apply to update KPIs and charts, or Reset to discard."
            if controller.dirty.value
            else "Filters are applied. Change a control, then press Apply."
        ]


@define_component("analytics-workbench-demo-app", cls=AnalyticsWorkbenchDemoStyles.root)
def AnalyticsWorkbenchDemo(_: ComponentContext[None]) -> Any:
    rows: Signal[list[dict[str, Any]]] = use_state(
        lambda: [
            {"date": "2026-01-05", "region": "NA", "product": "Laptop Stand", "amount": 120, "active": True},
            {"date": "2026-01-08", "region": "EMEA", "product": "Analytics Pack", "amount": 340, "active": True},
            {"date": "2026-01-12", "region": "APAC", "product": "Dashboard Pro", "amount": 260, "active": True},
            {"date": "2026-01-15", "region": "LATAM", "product": "Support Plan", "amount": 80, "active": False},
            {"date": "2026-01-19", "region": "NA", "product": "Analytics Pack", "amount": 420, "active": True},
            {"date": "2026-01-22", "region": "EMEA", "product": "Laptop Stand", "amount": 95, "active": True},
            {"date": "2026-01-26", "region": "APAC", "product": "Monitoring Add-on", "amount": 210, "active": True},
            {"date": "2026-01-29", "region": "LATAM", "product": "Dashboard Pro", "amount": 150, "active": False},
        ]
    )
    committed_regions: Signal[list[str]] = use_state(lambda: [])
    committed_min_amount: Signal[int] = use_state(lambda: 0)
    committed_date_range: Signal[tuple[str | None, str | None]] = use_state(lambda: (None, None))

    editor_columns: list[EditorColumnConfig] = [
        {"key": "date", "label": "Date", "editor_type": "text", "default_value": "2026-01-15"},
        {
            "key": "region",
            "label": "Region",
            "editor_type": "select",
            "options": [
                {"value": "NA", "label": "NA"},
                {"value": "EMEA", "label": "EMEA"},
                {"value": "APAC", "label": "APAC"},
                {"value": "LATAM", "label": "LATAM"},
            ],
            "default_value": "NA",
        },
        {"key": "product", "label": "Product", "editor_type": "text", "default_value": "New order"},
        {"key": "amount", "label": "Amount", "editor_type": "number", "align": "right", "default_value": 100},
        {"key": "active", "label": "Active", "editor_type": "bool", "default_value": True},
    ]

    def _filtered_rows() -> list[dict[str, Any]]:
        regions = committed_regions.value
        min_amount = float(committed_min_amount.value or 0)
        start, end = committed_date_range.value
        filtered: list[dict[str, Any]] = []
        for row in rows.value:
            if regions and str(row.get("region") or "") not in regions:
                continue
            if _row_amount(row) < min_amount:
                continue
            date_text = str(row.get("date") or "")
            if start and date_text < start:
                continue
            if end and date_text > end:
                continue
            filtered.append(dict(row))
        return filtered

    def _active_rows(source: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [dict(row) for row in source if row.get("active") is True]

    def _revenue_by_date(active: list[dict[str, Any]]) -> list[dict[str, Any]]:
        totals: dict[str, float] = {}
        for row in active:
            date_text = str(row.get("date") or "")
            totals[date_text] = totals.get(date_text, 0.0) + _row_amount(row)
        return [{"date": date_text, "revenue": totals[date_text]} for date_text in sorted(totals)]

    def _revenue_by_region(active: list[dict[str, Any]]) -> list[dict[str, Any]]:
        totals: dict[str, float] = {}
        for row in active:
            region = str(row.get("region") or "")
            totals[region] = totals.get(region, 0.0) + _row_amount(row)
        return [
            {"region": region, "revenue": totals[region]}
            for region in ("NA", "EMEA", "APAC", "LATAM")
            if region in totals
        ]

    def _per_date_series(active: list[dict[str, Any]]) -> tuple[list[float], list[float], list[int], list[int]]:
        active_counts_by_date: dict[str, int] = {}
        high_counts_by_date: dict[str, int] = {}
        revenue_totals_by_date: dict[str, float] = {}
        for row in active:
            date_text = str(row.get("date") or "")
            active_counts_by_date[date_text] = active_counts_by_date.get(date_text, 0) + 1
            revenue_totals_by_date[date_text] = revenue_totals_by_date.get(date_text, 0.0) + _row_amount(row)
            if _row_amount(row) >= 200:
                high_counts_by_date[date_text] = high_counts_by_date.get(date_text, 0) + 1
        ordered_dates = sorted(active_counts_by_date)
        sparkline_revenue = [revenue_totals_by_date[date_text] for date_text in ordered_dates]
        sparkline_average = [
            revenue_totals_by_date[date_text] / active_counts_by_date[date_text] for date_text in ordered_dates
        ]
        sparkline_active = [active_counts_by_date[date_text] for date_text in ordered_dates]
        sparkline_high = [high_counts_by_date.get(date_text, 0) for date_text in ordered_dates]
        return sparkline_revenue, sparkline_average, sparkline_active, sparkline_high

    def _on_editor_change(new_rows: list[dict[str, Any]]) -> None:
        if rows.value != new_rows:
            rows.value = [dict(row) for row in new_rows]

    def _filter_builder(controller: ParameterFormController) -> Any:
        return div(cls="aw-filter-grid")[
            div[
                p(cls="aw-label")["Regions (empty = all)"],
                Pills(
                    value=cast("Any", controller.drafts["regions"]),
                    options=[
                        {"value": "NA", "label": "NA"},
                        {"value": "EMEA", "label": "EMEA"},
                        {"value": "APAC", "label": "APAC"},
                        {"value": "LATAM", "label": "LATAM"},
                    ],
                    selection_mode="multi",
                    clearable=True,
                    aria_label="Regions",
                ),
            ],
            div[
                p(cls="aw-label")["Minimum order amount"],
                Slider(
                    value=cast("Any", controller.drafts["min_amount"]),
                    min=0,
                    max=500,
                    step=10,
                    aria_label="Minimum order amount",
                    format_value=lambda value: f"${float(value):,.0f}",
                ),
            ],
            div[
                p(cls="aw-label")["Order date range"],
                DateRangeInput(
                    value=cast("Any", controller.drafts["date_range"]),
                    aria_label="Order date range",
                    min="2026-01-01",
                    max="2026-12-31",
                ),
            ],
            AnalyticsWorkbenchDirtyIndicator(controller=controller),
        ]

    def _compute_kpis() -> dict[str, Any]:
        filtered = _filtered_rows()
        active = _active_rows(filtered)
        total_revenue = sum(_row_amount(row) for row in active)
        average_order = total_revenue / len(active) if active else 0.0
        high_value_orders = sum(1 for row in active if _row_amount(row) >= 200)
        ordered_active = sorted(
            active,
            key=lambda row: (str(row.get("date") or ""), str(row.get("region") or ""), str(row.get("product") or "")),
        )
        split = len(ordered_active) // 2
        first_half = ordered_active[:split]
        second_half = ordered_active[split:]
        first_revenue = sum(_row_amount(row) for row in first_half)
        second_revenue = sum(_row_amount(row) for row in second_half)
        first_average = first_revenue / len(first_half) if first_half else 0.0
        second_average = second_revenue / len(second_half) if second_half else 0.0
        first_high = sum(1 for row in first_half if _row_amount(row) >= 200)
        second_high = sum(1 for row in second_half if _row_amount(row) >= 200)
        per_date_series = _per_date_series(active)
        return {
            "total_revenue": total_revenue,
            "average_order": average_order,
            "active_count": len(active),
            "high_value_orders": high_value_orders,
            "filtered_count": len(filtered),
            "total_count": len(rows.value),
            "revenue_delta": _pct_change(first_revenue, second_revenue),
            "average_delta": _pct_change(first_average, second_average),
            "active_delta": len(second_half) - len(first_half),
            "high_delta": second_high - first_high,
            "sparkline_revenue": per_date_series[0],
            "sparkline_average": per_date_series[1],
            "sparkline_active": per_date_series[2],
            "sparkline_high": per_date_series[3],
        }

    kpis = use_computed(_compute_kpis)
    revenue_by_date = use_computed(lambda: _revenue_by_date(_active_rows(_filtered_rows())))
    revenue_by_region = use_computed(lambda: _revenue_by_region(_active_rows(_filtered_rows())))

    return div(cls="aw-demo")[
        h1["Analytics Workbench"],
        p(cls="aw-lead")[
            "Edit orders below and the KPI cards and charts recalculate immediately. "
            "Use the staged filters to narrow the workbench on Apply."
        ],
        div(cls="aw-kpis")[
            Grid(columns=4, gap="var(--space-3)", cls="aw-kpi-grid")[
                Stat(
                    label="Total Revenue",
                    value=use_computed(lambda: _money(kpis.value["total_revenue"])),
                    delta=use_computed(lambda: kpis.value["revenue_delta"]),
                    delta_label="vs first half",
                    sparkline=use_computed(lambda: kpis.value["sparkline_revenue"]),
                ),
                Stat(
                    label="Avg Order Value",
                    value=use_computed(lambda: _money(kpis.value["average_order"])),
                    delta=use_computed(lambda: kpis.value["average_delta"]),
                    delta_label="vs first half",
                    sparkline=use_computed(lambda: kpis.value["sparkline_average"]),
                ),
                Stat(
                    label="Active Rows",
                    value=use_computed(lambda: kpis.value["active_count"]),
                    delta=use_computed(lambda: kpis.value["active_delta"]),
                    delta_label="vs first half",
                    sparkline=use_computed(lambda: kpis.value["sparkline_active"]),
                ),
                Stat(
                    label="High-Value Orders",
                    value=use_computed(lambda: kpis.value["high_value_orders"]),
                    delta=use_computed(lambda: kpis.value["high_delta"]),
                    delta_label="vs first half",
                    sparkline=use_computed(lambda: kpis.value["sparkline_high"]),
                ),
            ],
            p(cls="aw-readout")[
                use_computed(
                    lambda: (
                        f"Showing {kpis.value['active_count']} active of {kpis.value['filtered_count']} "
                        f"filtered orders (of {kpis.value['total_count']} total rows). "
                        "Orders of $200 or more count as high-value."
                    )
                )
            ],
        ],
        div(cls="aw-section")[
            h2["Filters"],
            p(cls="aw-help")[
                "Controls stage edits locally; nothing changes until you press Apply. Reset discards staged edits."
            ],
            ParameterForm(
                fields={
                    "regions": committed_regions,
                    "min_amount": committed_min_amount,
                    "date_range": committed_date_range,
                },
                builder=_filter_builder,
                apply_label="Apply",
                reset_label="Reset",
            ),
        ],
        div(cls="aw-section")[
            h2["Charts"],
            Grid(columns=2, gap="var(--space-4)", cls="aw-charts-grid")[
                Card()[
                    slot("header", lambda: span["Revenue by date"]),
                    slot(
                        lambda: LineChart(
                            data=revenue_by_date,
                            x="date",
                            y="revenue",
                            title="Revenue by date",
                            aria_label="Revenue by date",
                            legend=False,
                        )
                    ),
                ],
                Card()[
                    slot("header", lambda: span["Revenue by region"]),
                    slot(
                        lambda: BarChart(
                            data=revenue_by_region,
                            x="region",
                            y="revenue",
                            title="Revenue by region",
                            aria_label="Revenue by region",
                            legend=False,
                        )
                    ),
                ],
            ],
        ],
        div(cls="aw-section")[
            h2["Orders"],
            p(cls="aw-help")[
                "Change an amount, toggle Active, or add or delete a row. "
                "Revenue KPIs count active filtered orders only."
            ],
            Card()[
                slot(
                    lambda: DataEditor(
                        value=rows,
                        columns=editor_columns,
                        num_rows="dynamic",
                        on_change=_on_editor_change,
                    )
                )
            ],
        ],
    ]


app = WebComPyApp(root_component=AnalyticsWorkbenchDemo)
app.run()
