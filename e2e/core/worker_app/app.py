from __future__ import annotations

import asyncio

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html
from webcompy.router import Router, RouterView
from webcompy.rpc import batch, notify
from webcompy.signal import use_state
from webcompy.worker import use_worker
from worker_app.contracts import (
    AddParams,
    BinaryReq,
    StreamParams,
    add_proc,
    binary_proc,
    cancel_stream_proc,
    get_stats_proc,
    record_notify_proc,
    stream_proc,
)
from worker_app.workers import worker


@define_component()
def WorkerHomePage(context: ComponentContext[None]):
    context.set_title("Web Worker CLI E2E")
    client = use_worker(worker)
    unary_result = use_state(lambda: "pending")
    binary_result = use_state(lambda: "pending")
    stream_result = use_state(lambda: "pending")
    batch_result = use_state(lambda: "pending")
    notify_result = use_state(lambda: "pending")
    status_text = use_state(lambda: "idle")
    error_text = use_state(lambda: "")

    async def run_all(_event) -> None:
        status_text.value = "running"
        error_text.value = ""
        try:
            unary_val = await add_proc(client, AddParams(a=19, b=23))
            unary_result.value = str(unary_val)

            bin_val = await binary_proc(
                client,
                BinaryReq(label="ok", data=b"abcd", buf=bytearray(b"hello")),
            )
            binary_result.value = (
                f"{bin_val.label}:{bin_val.reversed_bytes.decode()}:"
                f"{bin_val.upper_buf.decode()}:{isinstance(bin_val.upper_buf, bytearray)}"
            )

            chunks = [c async for c in stream_proc(client, StreamParams(count=3))]
            cancellable = cancel_stream_proc(client, StreamParams(count=20))
            first_tick = await cancellable.__anext__()
            cancellable.close()
            cancelled_total = 0
            for _ in range(40):
                cancelled_total = await get_stats_proc(client, StreamParams(count=2))
                if cancelled_total >= 1:
                    break
                await asyncio.sleep(0.05)
            stream_summary = ",".join(f"{c.index}:{c.payload.decode()}" for c in chunks)
            stream_result.value = f"{stream_summary}|cancel:{first_tick.payload.decode()}:{cancelled_total}"

            batch_vals = await batch(
                add_proc(client, AddParams(a=10, b=5)),
                add_proc(client, AddParams(a=7, b=8)),
            )
            batch_result.value = f"{batch_vals[0]},{batch_vals[1]}"

            await notify(
                record_notify_proc(client, StreamParams(count=11)),
                record_notify_proc(client, StreamParams(count=22)),
            )
            notify_total = 0
            for _ in range(40):
                notify_total = await get_stats_proc(client, StreamParams(count=1))
                if notify_total == 33:
                    break
                await asyncio.sleep(0.05)
            notify_result.value = str(notify_total)
            status_text.value = "done"
        except Exception as exc:
            error_text.value = repr(exc)
            status_text.value = "error"

    return html.DIV(
        {"data-testid": "worker-page"},
        html.H1({}, "Web Worker CLI E2E"),
        html.BUTTON({"data-testid": "run-worker-tests", "@click": run_all}, "Run Worker Tests"),
        html.DIV({"data-testid": "status"}, status_text),
        html.DIV({"data-testid": "unary-result"}, unary_result),
        html.DIV({"data-testid": "binary-result"}, binary_result),
        html.DIV({"data-testid": "stream-result"}, stream_result),
        html.DIV({"data-testid": "batch-result"}, batch_result),
        html.DIV({"data-testid": "notify-result"}, notify_result),
        html.DIV({"data-testid": "error"}, error_text),
    )


@define_component()
def WorkerAppRoot(_context: ComponentContext[None]):
    return html.DIV({}, RouterView())


router = Router(
    {"path": "/", "component": WorkerHomePage},
    mode="history",
    preload=False,
)

app = WebComPyApp(
    root_component=WorkerAppRoot,
    router=router,
    config=WebComPyAppConfig(),
)
app.workers.register(worker)
