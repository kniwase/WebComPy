from dataclasses import dataclass
from typing import Any

from webcompy.aio import AsyncWrapper
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html, repeat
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


@define_component()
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

    return html.DIV(
        {"class": "ww-demo"},
        html.H1({}, "Web Worker Showcase"),
        html.P(
            {"class": "ww-lead"},
            "Every button below runs Python inside a background Pyodide worker. "
            "The main-thread counter keeps responding while the worker is busy.",
        ),
        html.SECTION(
            {"class": "ww-card"},
            html.H2({}, "1. Offload CPU work"),
            html.DIV(
                {"class": "ww-row"},
                *tuple(
                    html.BUTTON(
                        {
                            "type": "button",
                            "class": use_computed(
                                lambda limit=limit: "active" if selected_limit.value == limit else ""
                            ),
                            "@click": _select_limit(limit),
                        },
                        f"{limit:,}",
                    )
                    for limit in PRIME_LIMITS
                ),
                html.BUTTON(
                    {
                        "type": "button",
                        "class": "primary-btn",
                        "data-testid": "run-primes",
                        "@click": _run_primes,
                    },
                    "Count primes",
                ),
            ),
            html.P({"class": "ww-result", "data-testid": "primes-result"}, primes_output),
        ),
        html.SECTION(
            {"class": "ww-card"},
            html.H2({}, "2. Stream progress and cancel"),
            html.DIV(
                {"class": "ww-row"},
                html.BUTTON(
                    {
                        "type": "button",
                        "class": "primary-btn",
                        "data-testid": "start-stream",
                        "@click": _start_stream,
                    },
                    "Start stream",
                ),
                html.BUTTON(
                    {"type": "button", "data-testid": "cancel-stream", "@click": _cancel_stream},
                    "Cancel stream",
                ),
            ),
            html.P(
                {"class": "ww-result", "data-testid": "stream-status"},
                use_computed(lambda: f"Status: {stream_status.value}"),
            ),
            html.UL(
                {"class": "ww-log", "data-testid": "stream-log"},
                repeat(stream_log, lambda entry: html.LI({}, entry)),
            ),
        ),
        html.SECTION(
            {"class": "ww-card"},
            html.H2({}, "3. Transfer binary data"),
            html.DIV(
                {"class": "ww-row"},
                html.BUTTON(
                    {
                        "type": "button",
                        "class": "primary-btn",
                        "data-testid": "run-binary",
                        "@click": _run_binary,
                    },
                    "Transform bytes",
                ),
            ),
            html.P({"class": "ww-result", "data-testid": "binary-result"}, binary_output),
        ),
        html.SECTION(
            {"class": "ww-card"},
            html.H2({}, "4. Main thread stays responsive"),
            html.DIV(
                {"class": "ww-row"},
                html.BUTTON(
                    {"type": "button", "data-testid": "main-counter-btn", "@click": _bump_main},
                    "+1 on main thread",
                ),
                html.SPAN(
                    {"class": "ww-result", "data-testid": "main-counter"},
                    use_computed(lambda: f"Main-thread clicks: {main_clicks.value}"),
                ),
            ),
        ),
    )


WebWorkersDemo.scoped_style = {
    ".ww-demo": {
        "font-family": "var(--font-sans, sans-serif)",
        "padding": "var(--space-3)",
        "color": "var(--color-fg)",
        "max-width": "40rem",
    },
    ".ww-demo h1": {
        "margin": "0 0 var(--space-2) 0",
        "font-size": "var(--font-size-xl, 1.25rem)",
    },
    ".ww-demo h2": {
        "margin": "0 0 var(--space-2) 0",
        "font-size": "var(--font-size-base, 1rem)",
    },
    ".ww-lead": {
        "margin": "0 0 var(--space-3) 0",
        "color": "var(--color-fg-muted)",
    },
    ".ww-card": {
        "background": "var(--color-bg-card)",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-md, 0.5rem)",
        "padding": "var(--space-3)",
        "margin": "0 0 var(--space-3) 0",
    },
    ".ww-row": {
        "display": "flex",
        "flex-wrap": "wrap",
        "align-items": "center",
        "gap": "var(--space-2)",
    },
    ".ww-result": {
        "font-weight": "600",
        "margin": "var(--space-2) 0 0 0",
        "overflow-wrap": "anywhere",
    },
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

app = WebComPyApp(root_component=WebWorkersDemo)
app.workers.register(compute)
app.run()
