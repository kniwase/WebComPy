from dataclasses import dataclass
from typing import Any
from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.aio import AsyncWrapper
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import button, div, h1, h2, li, p, section, span, ul
from webcompy.reactive_view import reactive_view
from webcompy.rpc import Procedure, RpcStream, StreamingProcedure
from webcompy.signal import use_computed, use_reactive_list, use_state
from webcompy.worker import WebWorker, use_worker

PRIME_LIMITS = (50_000, 150_000, 400_000)
STREAM_STEPS = 12
STREAM_DELAY_MS = 250
SAMPLE_PAYLOAD = bytes(range(256)) * 16
SAMPLE_MASK = 0x5A


@dataclass
class PrimeParams:
    limit: int


@dataclass
class PrimeResult:
    limit: int
    count: int
    largest: int
    duration_ms: int


@dataclass
class StepParams:
    steps: int
    delay_ms: int


@dataclass
class StepChunk:
    step: int
    total: int
    value: int


@dataclass
class MaskJob:
    payload: bytes
    mask: int


@dataclass
class MaskResult:
    payload: bytes
    length: int
    checksum: int


count_primes = Procedure("compute.primes", PrimeParams, PrimeResult)
stream_steps = StreamingProcedure("compute.stream_steps", StepParams, StepChunk)
xor_mask = Procedure("compute.xor_mask", MaskJob, MaskResult)

compute = WebWorker("compute", script="/_demos/web_workers/worker.py")


class WebWorkersDemoStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".ww-demo": {
            "font-family": "var(--font-sans, sans-serif)",
            "padding": "var(--space-3)",
            "color": "var(--color-fg)",
            "max-width": "40rem",
        },
        ".ww-demo h1": {"margin": "0 0 var(--space-2) 0", "font-size": "var(--font-size-xl, 1.25rem)"},
        ".ww-demo h2": {"margin": "0 0 var(--space-2) 0", "font-size": "var(--font-size-base, 1rem)"},
        ".ww-lead": {"margin": "0 0 var(--space-3) 0", "color": "var(--color-fg-muted)"},
        ".ww-card": {
            "background": "var(--color-bg-card)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md, 0.5rem)",
            "padding": "var(--space-3)",
            "margin": "0 0 var(--space-3) 0",
        },
        ".ww-row": {"display": "flex", "flex-wrap": "wrap", "align-items": "center", "gap": "var(--space-2)"},
        ".ww-result": {"font-weight": "600", "margin": "var(--space-2) 0 0 0", "overflow-wrap": "anywhere"},
        ".ww-log": {
            "list-style": "none",
            "padding": "0",
            "margin": "var(--space-2) 0 0 0",
            "max-height": "12rem",
            "overflow-y": "auto",
        },
        ".ww-log li": {
            "font-family": "var(--font-mono, monospace)",
            "font-size": "0.85rem",
            "padding": "0.2rem 0.5rem",
            "border-bottom": "1px solid var(--color-border)",
        },
        ".ww-demo button": {
            "padding": "0.35rem 0.75rem",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "background": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
            "cursor": "pointer",
        },
        ".ww-demo button.active": {
            "background": "var(--color-bg-card)",
            "border-color": "var(--color-link)",
            "color": "var(--color-link)",
            "font-weight": "600",
        },
        ".ww-demo button.primary-btn": {
            "border-color": "var(--color-accent)",
            "background": "var(--color-accent)",
            "color": "var(--color-on-accent)",
        },
    }


@define_component(cls=WebWorkersDemoStyles.root)
def WebWorkersDemo(_: ComponentContext[None]):
    client = use_worker(compute)

    selected_limit = use_state(lambda: PRIME_LIMITS[0])
    primes_output = use_state(lambda: "Pick a limit and click Count primes.")
    primes_busy = use_state(lambda: False)

    stream_log = use_reactive_list(lambda: [])
    stream_status = use_state(lambda: "idle")
    active_stream: dict[str, RpcStream[StepChunk] | None] = {"stream": None}

    binary_output = use_state(lambda: "Click Transform bytes to send a binary payload.")
    main_clicks = use_state(lambda: 0)

    def _select_limit(limit: int):
        def _on_click(_ev: Any) -> None:
            selected_limit.value = limit

        return _on_click

    @AsyncWrapper()
    async def _run_primes(_ev: Any) -> None:
        if primes_busy.value:
            return
        primes_busy.value = True
        primes_output.value = f"Counting primes up to {selected_limit.value:,} in the worker..."
        try:
            result = await count_primes(client, PrimeParams(limit=selected_limit.value))
            primes_output.value = (
                f"count={result.count:,} · largest={result.largest:,} · "
                f"{result.duration_ms} ms in worker (limit {result.limit:,})"
            )
        except Exception as err:
            primes_output.value = f"error: {err}"
        finally:
            primes_busy.value = False

    @AsyncWrapper()
    async def _start_stream(_ev: Any) -> None:
        if active_stream["stream"] is not None:
            return
        stream_log.clear()
        stream_status.value = "streaming"
        stream = stream_steps(client, StepParams(steps=STREAM_STEPS, delay_ms=STREAM_DELAY_MS))
        active_stream["stream"] = stream
        last_step = 0
        try:
            async for chunk in stream:
                last_step = chunk.step
                stream_log.append(f"step {chunk.step}/{chunk.total} → sum of squares {chunk.value}")
            if last_step == STREAM_STEPS:
                stream_status.value = f"completed ({last_step}/{STREAM_STEPS})"
            else:
                stream_status.value = f"cancelled at {last_step}/{STREAM_STEPS}"
        except Exception as err:
            stream_status.value = f"error: {err}"
        finally:
            active_stream["stream"] = None

    def _cancel_stream(_ev: Any) -> None:
        stream = active_stream["stream"]
        if stream is not None:
            stream.close()

    @AsyncWrapper()
    async def _run_binary(_ev: Any) -> None:
        binary_output.value = "Transferring bytes to the worker..."
        try:
            result = await xor_mask(client, MaskJob(payload=SAMPLE_PAYLOAD, mask=SAMPLE_MASK))
            restored = bytes(b ^ SAMPLE_MASK for b in result.payload)
            verdict = "round-trip verified" if restored == SAMPLE_PAYLOAD else "round-trip mismatch"
            binary_output.value = (
                f"{result.length} bytes transformed · checksum {result.checksum} · "
                f"head {result.payload[:6].hex()} · {verdict}"
            )
        except Exception as err:
            binary_output.value = f"error: {err}"

    def _bump_main(_ev: Any) -> None:
        main_clicks.value += 1

    with reactive_view() as log_view:
        log_view.set(ul(cls="ww-log")[[li[entry] for entry in stream_log.value]])

    return div(cls="ww-demo")[
        h1["Web Worker Showcase"],
        p(cls="ww-lead")[
            "Every button below runs Python inside a background Pyodide worker. "
            "The main-thread counter keeps responding while the worker is busy."
        ],
        section(cls="ww-card")[
            h2["1. Offload CPU work"],
            div(cls="ww-row")[
                [
                    button(
                        type="button",
                        cls=use_computed(lambda limit=limit: "active" if selected_limit.value == limit else ""),
                        on_click=_select_limit(limit),
                    )[f"{limit:,}"]
                    for limit in PRIME_LIMITS
                ],
                button(type="button", cls="primary-btn", on_click=_run_primes)["Count primes"],
            ],
            p(cls="ww-result primes-result")[primes_output],
        ],
        section(cls="ww-card")[
            h2["2. Stream progress and cancel"],
            div(cls="ww-row")[
                button(type="button", cls="primary-btn", on_click=_start_stream)["Start stream"],
                button(type="button", on_click=_cancel_stream)["Cancel stream"],
            ],
            p(cls="ww-result stream-status")[use_computed(lambda: f"Status: {stream_status.value}")],
            log_view,
        ],
        section(cls="ww-card")[
            h2["3. Transfer binary data"],
            div(cls="ww-row")[button(type="button", cls="primary-btn", on_click=_run_binary)["Transform bytes"],],
            p(cls="ww-result binary-result")[binary_output],
        ],
        section(cls="ww-card")[
            h2["4. Main thread stays responsive"],
            div(cls="ww-row")[
                button(type="button", on_click=_bump_main)["+1 on main thread"],
                span(cls="ww-result main-counter")[use_computed(lambda: f"Main-thread clicks: {main_clicks.value}")],
            ],
        ],
    ]


app = WebComPyApp(root_component=WebWorkersDemo)
app.workers.register(compute)
app.run()
