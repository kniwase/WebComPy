import sys
from dataclasses import dataclass
from typing import Any

from webcompy.aio import AsyncWrapper
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component, on_after_rendering
from webcompy.elements import DOMEvent, DomNodeRef, html, switch
from webcompy.files import download_bytes, use_blob_url
from webcompy.rpc import Procedure
from webcompy.signal import use_computed, use_state
from webcompy.worker import WebWorker, use_worker

DAMPING_PRESETS = (("None", 0.0), ("Light", 0.05), ("Strong", 0.2))


@dataclass
class ChartParams:
    harmonics: int
    damping: float


@dataclass
class ChartResult:
    png: bytes
    render_ms: int
    numpy_version: str
    matplotlib_version: str


render_chart = Procedure("chart.render", ChartParams, ChartResult)

# The worker clears the page's local interpreter and lock file so that NumPy and Matplotlib
# resolve from the default PyScript runtime. It still inherits the app archive from the page.
chart_worker = WebWorker(
    "chart",
    script="/_demos/worker_matplotlib/worker.py",
    config={"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None},
)


def _main_has_heavy_modules() -> str:
    return str("numpy" in sys.modules or "matplotlib" in sys.modules)


@define_component()
def ChartPanel(context: ComponentContext[dict]):
    props = context.props
    client = use_worker(chart_worker)

    status = use_state(lambda: "Starting the worker...")
    metrics = use_state(lambda: "")
    png_bytes = use_state(lambda: None)
    image_url = use_blob_url(png_bytes, mime_type="image/png")
    busy = use_state(lambda: False)

    @AsyncWrapper()
    async def _render(_ev: Any = None) -> None:
        if busy.value:
            return
        busy.value = True
        status.value = "Rendering in the worker (the first run downloads NumPy and Matplotlib)..."
        try:
            result = await render_chart(
                client,
                ChartParams(harmonics=int(props["harmonics"].value), damping=float(props["damping"].value)),
            )
            png_bytes.value = result.png
            status.value = "Chart rendered in the worker."
            metrics.value = (
                f"{len(result.png):,} PNG bytes · {result.render_ms} ms in worker · "
                f"NumPy {result.numpy_version} · Matplotlib {result.matplotlib_version}"
            )
            props["after_micropip"].value = str("micropip" in sys.modules)
            props["after_heavy"].value = _main_has_heavy_modules()
        except Exception as err:
            status.value = f"error: {err}"
        finally:
            busy.value = False

    def _on_download(_ev: Any) -> None:
        data = png_bytes.value
        if data is None:
            return
        download_bytes(
            data,
            filename=f"square-wave-h{int(props['harmonics'].value)}.png",
            mime_type="image/png",
        )

    props["bridge"]["render"] = _render
    on_after_rendering(lambda: _render(None))

    return html.DIV(
        {"class": "wm-panel"},
        html.P({"class": "wm-status"}, status),
        html.IMG(
            {
                "class": "wm-chart",
                "alt": "Square wave chart rendered by Matplotlib in a Web Worker",
                "src": use_computed(lambda: image_url.value or ""),
                "style": use_computed(lambda: "" if image_url.value else "display: none;"),
            }
        ),
        html.DIV(
            {
                "class": "wm-row wm-actions",
                "style": use_computed(lambda: "" if image_url.value else "display: none;"),
            },
            html.BUTTON(
                {"type": "button", "class": "download-btn", "@click": _on_download},
                "Download PNG",
            ),
        ),
        html.P({"class": "wm-metrics"}, metrics),
    )


ChartPanel.scoped_style = {
    ".wm-panel": {
        "margin": "var(--space-3) 0 0 0",
    },
    ".wm-status": {
        "margin": "0 0 var(--space-2) 0",
        "font-weight": "600",
        "color": "var(--color-fg)",
    },
    ".wm-chart": {
        "display": "block",
        "max-width": "100%",
        "height": "auto",
        "background": "#ffffff",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-sm)",
    },
    ".wm-metrics": {
        "margin": "var(--space-2) 0 0 0",
        "font-family": "var(--font-mono, monospace)",
        "font-size": "0.85rem",
        "color": "var(--color-fg-muted)",
        "overflow-wrap": "anywhere",
    },
}


@define_component()
def WorkerMatplotlibDemo(_: ComponentContext[None]):
    harmonics_ref = DomNodeRef()
    harmonics = use_state(lambda: 5)
    damping = use_state(lambda: 0.0)
    started = use_state(lambda: False)
    main_clicks = use_state(lambda: 0)

    mount_micropip = use_state(lambda: str("micropip" in sys.modules))
    mount_heavy = use_state(_main_has_heavy_modules)
    after_micropip = use_state(lambda: "not yet measured")
    after_heavy = use_state(lambda: "not yet measured")

    bridge: dict[str, Any] = {}

    def _on_harmonics(_ev: DOMEvent) -> None:
        harmonics.value = int(harmonics_ref.value)

    def _select_damping(value: float):
        def _on_click(_ev: Any) -> None:
            damping.value = value

        return _on_click

    def _on_render(_ev: Any) -> None:
        render = bridge.get("render")
        if render is None:
            started.value = True
        else:
            render(None)

    def _bump_main(_ev: Any) -> None:
        main_clicks.value += 1

    panel_props = {
        "harmonics": harmonics,
        "damping": damping,
        "bridge": bridge,
        "after_micropip": after_micropip,
        "after_heavy": after_heavy,
    }

    return html.DIV(
        {"class": "wm-demo"},
        html.H1({}, "Matplotlib in a Web Worker"),
        html.P(
            {"class": "wm-lead"},
            "This page starts without loading NumPy or Matplotlib. They are downloaded and imported only "
            "inside a background worker after you click Render chart.",
        ),
        html.SECTION(
            {"class": "wm-card"},
            html.H2({}, "1. Main thread"),
            html.P({"class": "wm-result wm-mount-micropip"}, "Main micropip at mount: ", mount_micropip),
            html.P({"class": "wm-result wm-mount-heavy"}, "numpy/matplotlib loaded on main: ", mount_heavy),
            html.P({"class": "wm-result wm-after-micropip"}, "Main micropip after worker RPC: ", after_micropip),
            html.P({"class": "wm-result wm-after-heavy"}, "numpy/matplotlib on main after worker RPC: ", after_heavy),
        ),
        html.SECTION(
            {"class": "wm-card"},
            html.H2({}, "2. Chart in the worker"),
            html.DIV(
                {"class": "wm-row"},
                html.LABEL(
                    {},
                    "Harmonics: ",
                    html.SPAN({"class": "wm-harmonics-value"}, harmonics),
                ),
                html.INPUT(
                    {
                        "@change": _on_harmonics,
                        ":ref": harmonics_ref,
                        "type": "range",
                        "min": 1,
                        "max": 15,
                        "step": 1,
                        "value": harmonics,
                    }
                ),
            ),
            html.DIV(
                {"class": "wm-row"},
                html.SPAN({}, "Damping:"),
                *tuple(
                    html.BUTTON(
                        {
                            "type": "button",
                            "class": use_computed(lambda value=value: "active" if damping.value == value else ""),
                            "@click": _select_damping(value),
                        },
                        label,
                    )
                    for label, value in DAMPING_PRESETS
                ),
            ),
            html.DIV(
                {"class": "wm-row"},
                html.BUTTON(
                    {"type": "button", "class": "primary-btn render-btn", "@click": _on_render},
                    "Render chart in Worker",
                ),
            ),
            switch(
                {"case": started, "generator": lambda: ChartPanel(panel_props)},
                default=None,
            ),
        ),
        html.SECTION(
            {"class": "wm-card"},
            html.H2({}, "3. Main thread stays responsive"),
            html.DIV(
                {"class": "wm-row"},
                html.BUTTON(
                    {"type": "button", "class": "main-bump", "@click": _bump_main},
                    "+1 on main thread",
                ),
                html.SPAN(
                    {"class": "wm-result wm-main-counter"},
                    use_computed(lambda: f"Main-thread clicks: {main_clicks.value}"),
                ),
            ),
        ),
    )


WorkerMatplotlibDemo.scoped_style = {
    ".wm-demo": {
        "font-family": "var(--font-sans, sans-serif)",
        "padding": "var(--space-3)",
        "color": "var(--color-fg)",
        "max-width": "40rem",
    },
    ".wm-demo h1": {
        "margin": "0 0 var(--space-2) 0",
        "font-size": "var(--font-size-xl, 1.25rem)",
    },
    ".wm-demo h2": {
        "margin": "0 0 var(--space-2) 0",
        "font-size": "var(--font-size-base, 1rem)",
    },
    ".wm-lead": {
        "margin": "0 0 var(--space-3) 0",
        "color": "var(--color-fg-muted)",
    },
    ".wm-card": {
        "background": "var(--color-bg-card)",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-md, 0.5rem)",
        "padding": "var(--space-3)",
        "margin": "0 0 var(--space-3) 0",
    },
    ".wm-row": {
        "display": "flex",
        "flex-wrap": "wrap",
        "align-items": "center",
        "gap": "var(--space-2)",
        "margin": "0 0 var(--space-2) 0",
    },
    ".wm-result": {
        "font-weight": "600",
        "margin": "0 0 var(--space-1, 0.25rem) 0",
        "overflow-wrap": "anywhere",
    },
    ".wm-demo button": {
        "padding": "0.35rem 0.75rem",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-sm)",
        "background": "var(--color-bg-elevated)",
        "color": "var(--color-fg)",
        "cursor": "pointer",
    },
    ".wm-demo button.active": {
        "background": "var(--color-bg-card)",
        "border-color": "var(--color-link)",
        "color": "var(--color-link)",
        "font-weight": "600",
    },
    ".wm-demo button.primary-btn": {
        "border-color": "var(--color-accent)",
        "background": "var(--color-accent)",
        "color": "var(--color-on-accent)",
    },
}

app = WebComPyApp(root_component=WorkerMatplotlibDemo)
app.workers.register(chart_worker)
app.run()
