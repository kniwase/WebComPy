"""Charts & Science components documentation page."""

from typing import Any, ClassVar

from webcompy.components import ComponentContext, define_component, on_mounted
from webcompy.css import StyleSheet
from webcompy.elements import button, div, h3, label, p, span
from webcompy.reactive_view import reactive_view
from webcompy.router import RouterContext
from webcompy.signal import Signal, use_state
from webcompy.template import load_markdown_document
from webcompy.ui import (
    AreaChart,
    BarChart,
    Figure,
    Input,
    LineChart,
    Markdown,
    Math,
    ScatterChart,
    Textarea,
)

from ...components.docs_page import docs_page_template


class ChartsAndScienceDemoStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".charts-demo": {"display": "grid", "gap": "var(--space-4)", "margin": "var(--space-4) 0"},
        ".charts-demo-row": {
            "display": "flex",
            "flex-wrap": "wrap",
            "gap": "var(--space-2)",
            "align-items": "center",
        },
        ".charts-demo-button": {
            "padding": "var(--space-2) var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "background-color": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
            "font-size": "var(--font-size-sm)",
            "cursor": "pointer",
        },
        ".charts-demo-button.is-active": {
            "background-color": "var(--color-accent)",
            "color": "var(--color-on-accent)",
            "border-color": "var(--color-accent)",
        },
        ".charts-demo-preview": {
            "padding": "var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background-color": "var(--color-bg-card)",
        },
        ".charts-demo-field": {"display": "grid", "gap": "var(--space-2)", "flex": "1"},
        ".charts-demo-field label": {
            "font-size": "var(--font-size-sm)",
            "font-weight": "600",
            "color": "var(--color-fg)",
        },
        ".charts-demo .webcompy-input": {"width": "100%", "box-sizing": "border-box"},
        ".charts-demo .webcompy-textarea": {"width": "100%", "box-sizing": "border-box"},
        ".charts-demo-note": {"font-size": "var(--font-size-sm)", "color": "var(--color-fg-muted)"},
    }


@define_component(cls=ChartsAndScienceDemoStyles.root)
def ChartsAndScienceDemo(context: ComponentContext[None]):
    line_mode = use_state(lambda: "revenue")
    bar_mode = use_state(lambda: "revenue")
    area_mode = use_state(lambda: "traffic")
    scatter_mode = use_state(lambda: "positive")
    latex_text = use_state(lambda: r"E = mc^2")
    markdown_text = use_state(
        lambda: (
            "# Live Markdown preview\n\n"
            "Edit the textarea and watch **headings**, lists, and code update.\n\n"
            "- `heading_ids` adds slug ids to headings\n"
            "- `copyable_code_blocks` adds copy buttons to code\n\n"
            "```python\nprint('hello from Markdown')\n```"
        )
    )

    quarter_revenue_rows: list[dict[str, Any]] = [
        {"quarter": "Q1", "revenue": 42, "cost": 30},
        {"quarter": "Q2", "revenue": 58, "cost": 36},
        {"quarter": "Q3", "revenue": 64, "cost": 44},
        {"quarter": "Q4", "revenue": 89, "cost": 52},
    ]
    quarter_latency_rows: list[dict[str, Any]] = [
        {"quarter": "Q1", "latency": 120, "errors": 12},
        {"quarter": "Q2", "latency": 105, "errors": 9},
        {"quarter": "Q3", "latency": 98, "errors": 7},
        {"quarter": "Q4", "latency": 86, "errors": 4},
    ]
    traffic_rows: list[dict[str, Any]] = [
        {"month": "Jan", "visitors": 120, "signups": 18},
        {"month": "Feb", "visitors": 145, "signups": 24},
        {"month": "Mar", "visitors": 138, "signups": 22},
        {"month": "Apr", "visitors": 172, "signups": 31},
        {"month": "May", "visitors": 195, "signups": 38},
        {"month": "Jun", "visitors": 220, "signups": 45},
    ]
    area_revenue_rows: list[dict[str, Any]] = [
        {"month": "Jan", "revenue": 40, "cost": 28},
        {"month": "Feb", "revenue": 48, "cost": 31},
        {"month": "Mar", "revenue": 46, "cost": 34},
        {"month": "Apr", "revenue": 57, "cost": 37},
        {"month": "May", "revenue": 64, "cost": 41},
        {"month": "Jun", "revenue": 74, "cost": 45},
    ]
    positive_scatter_rows: list[dict[str, Any]] = [
        {"hours": 1, "score": 55},
        {"hours": 2, "score": 62},
        {"hours": 3, "score": 70},
        {"hours": 4, "score": 74},
        {"hours": 5, "score": 83},
        {"hours": 6, "score": 88},
        {"hours": 8, "score": 95},
    ]
    negative_scatter_rows: list[dict[str, Any]] = [
        {"hours": 1, "score": 92},
        {"hours": 2, "score": 85},
        {"hours": 3, "score": 80},
        {"hours": 4, "score": 71},
        {"hours": 5, "score": 66},
        {"hours": 6, "score": 57},
        {"hours": 8, "score": 46},
    ]

    def _make_malformed(_event: Any = None) -> None:
        latex_text.value = r"\frac{1}{2"

    def _restore_valid_latex(_event: Any = None) -> None:
        latex_text.value = r"E = mc^2"

    with reactive_view() as line_controls_view:
        line_controls_view.set(
            div(cls="charts-demo-row")[
                button(
                    type="button",
                    cls={"charts-demo-button": True, "is-active": line_mode.value == "revenue"},
                    aria_pressed="true" if line_mode.value == "revenue" else "false",
                    on_click=lambda _e: setattr(line_mode, "value", "revenue"),
                )["Revenue vs Cost"],
                button(
                    type="button",
                    cls={"charts-demo-button": True, "is-active": line_mode.value == "latency"},
                    aria_pressed="true" if line_mode.value == "latency" else "false",
                    on_click=lambda _e: setattr(line_mode, "value", "latency"),
                )["Latency vs Errors"],
            ]
        )

    with reactive_view() as line_view:
        if line_mode.value == "revenue":
            line_view.set(
                LineChart(
                    data=quarter_revenue_rows,
                    x="quarter",
                    y=["revenue", "cost"],
                    title="Quarterly Revenue vs Cost",
                    aria_label="Line chart of quarterly revenue and cost",
                    legend=True,
                )
            )
        else:
            line_view.set(
                LineChart(
                    data=quarter_latency_rows,
                    x="quarter",
                    y=["latency", "errors"],
                    title="Quarterly Latency vs Errors",
                    aria_label="Line chart of quarterly latency and errors",
                    legend=True,
                )
            )

    with reactive_view() as bar_controls_view:
        bar_controls_view.set(
            div(cls="charts-demo-row")[
                button(
                    type="button",
                    cls={"charts-demo-button": True, "is-active": bar_mode.value == "revenue"},
                    aria_pressed="true" if bar_mode.value == "revenue" else "false",
                    on_click=lambda _e: setattr(bar_mode, "value", "revenue"),
                )["Revenue vs Cost"],
                button(
                    type="button",
                    cls={"charts-demo-button": True, "is-active": bar_mode.value == "latency"},
                    aria_pressed="true" if bar_mode.value == "latency" else "false",
                    on_click=lambda _e: setattr(bar_mode, "value", "latency"),
                )["Latency vs Errors"],
            ]
        )

    with reactive_view() as bar_view:
        if bar_mode.value == "revenue":
            bar_view.set(
                BarChart(
                    data=quarter_revenue_rows,
                    x="quarter",
                    y=["revenue", "cost"],
                    title="Quarterly Revenue vs Cost (bars)",
                    aria_label="Bar chart of quarterly revenue and cost",
                    legend=True,
                )
            )
        else:
            bar_view.set(
                BarChart(
                    data=quarter_latency_rows,
                    x="quarter",
                    y=["latency", "errors"],
                    title="Quarterly Latency vs Errors (bars)",
                    aria_label="Bar chart of quarterly latency and errors",
                    legend=True,
                )
            )

    with reactive_view() as area_controls_view:
        area_controls_view.set(
            div(cls="charts-demo-row")[
                button(
                    type="button",
                    cls={"charts-demo-button": True, "is-active": area_mode.value == "traffic"},
                    aria_pressed="true" if area_mode.value == "traffic" else "false",
                    on_click=lambda _e: setattr(area_mode, "value", "traffic"),
                )["Traffic"],
                button(
                    type="button",
                    cls={"charts-demo-button": True, "is-active": area_mode.value == "revenue"},
                    aria_pressed="true" if area_mode.value == "revenue" else "false",
                    on_click=lambda _e: setattr(area_mode, "value", "revenue"),
                )["Revenue"],
            ]
        )

    with reactive_view() as area_view:
        if area_mode.value == "traffic":
            area_view.set(
                AreaChart(
                    data=traffic_rows,
                    x="month",
                    y=["visitors", "signups"],
                    title="Monthly Traffic",
                    aria_label="Area chart of monthly visitors and signups",
                    legend=True,
                )
            )
        else:
            area_view.set(
                AreaChart(
                    data=area_revenue_rows,
                    x="month",
                    y=["revenue", "cost"],
                    title="Monthly Revenue vs Cost",
                    aria_label="Area chart of monthly revenue and cost",
                    legend=True,
                )
            )

    with reactive_view() as scatter_controls_view:
        scatter_controls_view.set(
            div(cls="charts-demo-row")[
                button(
                    type="button",
                    cls={"charts-demo-button": True, "is-active": scatter_mode.value == "positive"},
                    aria_pressed="true" if scatter_mode.value == "positive" else "false",
                    on_click=lambda _e: setattr(scatter_mode, "value", "positive"),
                )["Positive correlation"],
                button(
                    type="button",
                    cls={"charts-demo-button": True, "is-active": scatter_mode.value == "negative"},
                    aria_pressed="true" if scatter_mode.value == "negative" else "false",
                    on_click=lambda _e: setattr(scatter_mode, "value", "negative"),
                )["Negative correlation"],
            ]
        )

    with reactive_view() as scatter_view:
        if scatter_mode.value == "positive":
            scatter_view.set(
                ScatterChart(
                    data=positive_scatter_rows,
                    x="hours",
                    y=["score"],
                    title="Study Hours vs Score (positive)",
                    aria_label="Scatter chart showing a positive correlation between study hours and score",
                    legend=True,
                )
            )
        else:
            scatter_view.set(
                ScatterChart(
                    data=negative_scatter_rows,
                    x="hours",
                    y=["score"],
                    title="Study Hours vs Score (negative)",
                    aria_label="Scatter chart showing a negative correlation between study hours and score",
                    legend=True,
                )
            )

    with reactive_view() as math_preview_view:
        if latex_text.value.strip():
            math_preview_view.set(Math(latex=latex_text.value, display=True))
        else:
            math_preview_view.set(p["Type a LaTeX expression above to preview it."])

    with reactive_view() as markdown_preview_view:
        markdown_preview_view.set(
            Markdown(
                content=markdown_text.value,
                heading_ids=True,
                code_blocks=True,
                copyable_code_blocks=True,
            )
        )

    svg_text = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360" width="640" height="360" role="img">'
        '<rect width="640" height="360" fill="#0f172a"/>'
        '<rect x="40" y="36" width="560" height="288" rx="16" fill="none" stroke="#60a5fa" stroke-opacity="0.4" stroke-width="2"/>'
        '<polyline points="90,280 230,200 370,225 510,110" fill="none" stroke="#60a5fa" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'
        '<circle cx="90" cy="280" r="10" fill="#facc15"/>'
        '<circle cx="230" cy="200" r="10" fill="#facc15"/>'
        '<circle cx="370" cy="225" r="10" fill="#facc15"/>'
        '<circle cx="510" cy="110" r="10" fill="#facc15"/>'
        '<text x="90" y="318" text-anchor="middle" fill="#e6edf3" font-family="system-ui, sans-serif" font-size="22">Q1</text>'
        '<text x="230" y="318" text-anchor="middle" fill="#e6edf3" font-family="system-ui, sans-serif" font-size="22">Q2</text>'
        '<text x="370" y="318" text-anchor="middle" fill="#e6edf3" font-family="system-ui, sans-serif" font-size="22">Q3</text>'
        '<text x="510" y="318" text-anchor="middle" fill="#e6edf3" font-family="system-ui, sans-serif" font-size="22">Q4</text>'
        "</svg>"
    )
    figure_src: Signal[bytes | None] = use_state(lambda: None)

    @on_mounted
    def _populate_figure_src() -> None:
        figure_src.value = svg_text.encode("utf-8")

    return div(cls="charts-demo")[
        h3["LineChart"],
        line_controls_view,
        div(cls="charts-demo-preview")[line_view],
        h3["BarChart"],
        bar_controls_view,
        div(cls="charts-demo-preview")[bar_view],
        h3["AreaChart"],
        area_controls_view,
        div(cls="charts-demo-preview")[area_view],
        h3["ScatterChart"],
        scatter_controls_view,
        div(cls="charts-demo-preview")[scatter_view],
        h3["Figure"],
        div(cls="charts-demo-preview")[
            Figure(
                src=figure_src,
                alt="Sample SVG diagram showing a rising line across four quarters",
                mime_type="image/svg+xml",
                caption="Sample diagram rendered from inline SVG bytes, converted to a blob URL with zoom and download.",
                zoomable=True,
                downloadable=True,
                filename="sample-diagram.svg",
            )
        ],
        h3["Math"],
        p[
            "Inline math: ",
            Math(latex=r"E = mc^2"),
            " — and a block display equation below.",
        ],
        div(cls="charts-demo-preview")[Math(latex=r"\sum_{i=1}^{n} i = \frac{n(n+1)}{2}", display=True)],
        div(cls="charts-demo-field")[
            label[
                "Live LaTeX preview (edit the expression)",
                Input(
                    value=latex_text,
                    aria_label="LaTeX expression",
                    placeholder=r"E = mc^2",
                ),
            ],
        ],
        div(cls="charts-demo-row")[
            button(type="button", cls="charts-demo-button", on_click=_make_malformed)["Test malformed LaTeX fallback"],
            button(type="button", cls="charts-demo-button", on_click=_restore_valid_latex)["Restore valid example"],
        ],
        div(cls="charts-demo-preview")[math_preview_view],
        span(cls="charts-demo-note")["Malformed LaTeX falls back to escaped source text instead of breaking the page."],
        h3["Markdown"],
        div(cls="charts-demo-field")[
            label[
                "Live Markdown preview (edit the source)",
                Textarea(
                    value=markdown_text,
                    aria_label="Markdown source",
                    placeholder="Write Markdown here...",
                    rows=7,
                ),
            ],
        ],
        div(cls="charts-demo-preview")[markdown_preview_view],
    ]


@define_component()
async def UiChartsAndSciencePage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/ui_charts_and_science.md",
        copyable_code_blocks=True,
        heading_anchors=True,
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(
        doc,
        context.props.path,
        extra_content=ChartsAndScienceDemo(),
        before_heading_id="notes--caveats",
    )
