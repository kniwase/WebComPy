from dataclasses import dataclass
from typing import Any

from webcompy.aio import AsyncWrapper
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import DomNodeRef, html, noderef
from webcompy.rpc import Procedure
from webcompy.signal import use_computed, use_state
from webcompy.storage import use_local_storage
from webcompy.utils import IS_WORKER, is_live_client
from webcompy.worker import WebWorker, use_worker

SAMPLE_COUNTS = (20_000, 60_000, 120_000)


@dataclass
class MonteCarloParams:
    samples: int
    seed: int = 42


@dataclass
class MonteCarloResult:
    samples: int
    inside: int
    pi_estimate: float
    duration_ms: int


estimate_pi = Procedure("hybrid.estimate_pi", MonteCarloParams, MonteCarloResult)
hybrid_compute = WebWorker("hybrid-compute", script="/_demos/hybrid_runtime/worker.py")


@define_component()
def HybridRuntimeDemo(_: ComponentContext[None]):
    compute_client = use_worker(hybrid_compute)
    card_ref = DomNodeRef()

    selected_samples = use_state(lambda: SAMPLE_COUNTS[1])
    pipeline_busy = use_state(lambda: False)
    pipeline_output = use_state(lambda: "Click Run Worker Pipeline to estimate pi in the P2P compute worker.")
    rect_output = use_state(lambda: "Not measured yet.")
    ui_pings = use_state(lambda: 0)
    inspector_open = use_state(lambda: False)
    notes = use_local_storage("wc-hybrid-notes", "Persisted via StoragePort")

    live_flag = is_live_client()
    runtime_label = "MicroPython v1.28+ (Main Thread) + Pyodide App Worker" if IS_WORKER else "Direct / TestRenderer"

    def _select_samples(count: int):
        def _on_click(_ev: Any) -> None:
            selected_samples.value = count

        return _on_click

    def _toggle_inspector(_ev: Any) -> None:
        inspector_open.value = not inspector_open.value

    def _ping_ui(_ev: Any) -> None:
        ui_pings.value += 1

    def _on_notes_input(ev: Any) -> None:
        notes.value = str(getattr(ev.target, "value", "") or "")

    @AsyncWrapper()
    async def _measure_card(_ev: Any) -> None:
        rect = await card_ref.get_bounding_client_rect()
        rect_output.value = (
            f"{rect['width']:.0f} x {rect['height']:.0f} px (top={rect['top']:.0f}, left={rect['left']:.0f})"
        )

    @AsyncWrapper()
    async def _run_pipeline(_ev: Any) -> None:
        if pipeline_busy.value:
            return
        pipeline_busy.value = True
        pipeline_output.value = f"Running {selected_samples.value:,} Monte Carlo samples over P2P MessageChannel..."
        try:
            result = await estimate_pi(compute_client, MonteCarloParams(samples=selected_samples.value, seed=42))
            pipeline_output.value = (
                f"pi ≈ {result.pi_estimate:.5f} ({result.inside:,}/{result.samples:,} inside, "
                f"{result.duration_ms} ms in P2P worker)"
            )
        except Exception as err:
            pipeline_output.value = f"error: {err}"
        finally:
            pipeline_busy.value = False

    return html.DIV(
        {
            "id": "hybrid-demo-root",
            "style": (
                "font-family: system-ui, sans-serif; padding: 16px; display: flex; "
                "flex-direction: column; gap: 14px; color: var(--color-fg);"
            ),
        },
        html.DIV(
            {
                noderef: card_ref,
                "id": "hybrid-telemetry-card",
                "style": (
                    "padding: 12px 14px; border: 1px solid var(--color-border); "
                    "border-radius: 8px; background: var(--color-bg-card);"
                ),
            },
            html.H2({"style": "margin: 0 0 8px 0; font-size: 1.05rem;"}, "Hybrid Runtime Telemetry"),
            html.DIV(
                {"id": "hybrid-runtime-mode", "style": "font-size: 0.9rem; margin-bottom: 4px;"},
                f"Runtime: {runtime_label}",
            ),
            html.DIV(
                {"id": "hybrid-runtime-flags", "style": "font-size: 0.85rem; color: var(--color-fg-muted);"},
                f"IS_WORKER={IS_WORKER} | is_live_client()={live_flag}",
            ),
        ),
        html.DIV(
            {
                "style": (
                    "padding: 12px 14px; border: 1px solid var(--color-border); "
                    "border-radius: 8px; display: flex; flex-direction: column; gap: 8px;"
                ),
            },
            html.STRONG({}, "1. App Worker + P2P Compute Worker Pipeline"),
            html.DIV(
                {"style": "display: flex; gap: 8px; flex-wrap: wrap; align-items: center;"},
                *[
                    html.BUTTON(
                        {
                            "type": "button",
                            "data-samples": str(count),
                            "@click": _select_samples(count),
                            "style": use_computed(
                                lambda c=count: (
                                    "padding: 4px 10px; border-radius: 6px; cursor: pointer; "
                                    + (
                                        "background: var(--color-accent); color: var(--color-on-accent); border: 1px solid var(--color-accent);"
                                        if selected_samples.value == c
                                        else "background: var(--color-bg-elevated); color: var(--color-fg); border: 1px solid var(--color-border);"
                                    )
                                )
                            ),
                        },
                        f"{count:,} samples",
                    )
                    for count in SAMPLE_COUNTS
                ],
                html.BUTTON(
                    {
                        "id": "hybrid-run-pipeline-btn",
                        "type": "button",
                        "@click": _run_pipeline,
                        "style": (
                            "padding: 6px 12px; border-radius: 6px; cursor: pointer; "
                            "background: var(--color-accent); color: var(--color-on-accent); border: none;"
                        ),
                    },
                    use_computed(lambda: "Running..." if pipeline_busy.value else "Run Worker Pipeline"),
                ),
                html.BUTTON(
                    {
                        "id": "hybrid-ping-btn",
                        "type": "button",
                        "@click": _ping_ui,
                        "style": (
                            "padding: 6px 12px; border-radius: 6px; cursor: pointer; "
                            "background: var(--color-bg-elevated); color: var(--color-fg); "
                            "border: 1px solid var(--color-border);"
                        ),
                    },
                    use_computed(lambda: f"UI Ping ({ui_pings.value})"),
                ),
            ),
            html.DIV(
                {"id": "hybrid-pipeline-output", "style": "font-family: monospace; font-size: 0.85rem;"},
                pipeline_output,
            ),
        ),
        html.DIV(
            {
                "style": (
                    "padding: 12px 14px; border: 1px solid var(--color-border); "
                    "border-radius: 8px; display: flex; flex-direction: column; gap: 8px;"
                ),
            },
            html.STRONG({}, "2. Async Layout Measurement (DomNodeRef.get_bounding_client_rect)"),
            html.DIV(
                {"style": "display: flex; gap: 10px; align-items: center; flex-wrap: wrap;"},
                html.BUTTON(
                    {
                        "id": "hybrid-measure-btn",
                        "type": "button",
                        "@click": _measure_card,
                        "style": (
                            "padding: 6px 12px; border-radius: 6px; cursor: pointer; "
                            "background: var(--color-bg-elevated); color: var(--color-fg); "
                            "border: 1px solid var(--color-border);"
                        ),
                    },
                    "Measure Telemetry Card",
                ),
                html.SPAN(
                    {"id": "hybrid-rect-output", "style": "font-family: monospace; font-size: 0.85rem;"}, rect_output
                ),
            ),
        ),
        html.DIV(
            {
                "style": (
                    "padding: 12px 14px; border: 1px solid var(--color-border); "
                    "border-radius: 8px; display: flex; flex-direction: column; gap: 8px;"
                ),
            },
            html.STRONG({}, "3. StoragePort Persistence & Inspector Toggle"),
            html.INPUT(
                {
                    "id": "hybrid-notes-input",
                    "type": "text",
                    "value": notes,
                    "@input": _on_notes_input,
                    "style": (
                        "padding: 6px 10px; border-radius: 6px; border: 1px solid var(--color-border); "
                        "background: var(--color-bg); color: var(--color-fg);"
                    ),
                }
            ),
            html.DIV(
                {"style": "display: flex; gap: 10px; align-items: center;"},
                html.BUTTON(
                    {
                        "id": "hybrid-inspector-toggle",
                        "type": "button",
                        "@click": _toggle_inspector,
                        "style": (
                            "padding: 5px 10px; border-radius: 6px; cursor: pointer; "
                            "background: var(--color-bg-elevated); color: var(--color-fg); "
                            "border: 1px solid var(--color-border);"
                        ),
                    },
                    use_computed(lambda: "Hide Details" if inspector_open.value else "Show Details"),
                ),
                html.SPAN(
                    {"id": "hybrid-inspector-status", "style": "font-size: 0.85rem; color: var(--color-fg-muted);"},
                    use_computed(
                        lambda: (
                            f"Notes length: {len(notes.value)} chars" if inspector_open.value else "Details collapsed"
                        )
                    ),
                ),
            ),
        ),
    )


app = WebComPyApp(
    root_component=HybridRuntimeDemo,
    config=WebComPyAppConfig(hydrate=False),
)
app.workers.register(hybrid_compute)
