from __future__ import annotations

import asyncio

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.router import Router, RouterContext, RouterView
from webcompy.rpc import batch, notify
from webcompy.signal import use_state
from webcompy.worker import WorkerExecutionError, use_worker, use_worker_executor
from worker_app.compute import (
    ExecBinaryReq,
    PicklePayload,
    busy_compute_ms,
    get_executor_slot_id,
    process_pickle_payload,
    raise_exec_failure,
    transform_exec_binary,
)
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
def WorkerHomePage(context: ComponentContext[RouterContext]):
    context.set_title("Web Worker CLI E2E")
    client = use_worker(worker)
    executor = use_worker_executor(max_workers=2, min_workers=0, idle_timeout=2.0, serializer="codec")
    pickle_executor = use_worker_executor(
        max_workers=1,
        min_workers=0,
        idle_timeout=2.0,
        serializer="pickle",
        shared=False,
    )

    unary_result = use_state(lambda: "pending")
    binary_result = use_state(lambda: "pending")
    stream_result = use_state(lambda: "pending")
    batch_result = use_state(lambda: "pending")
    notify_result = use_state(lambda: "pending")
    status_text = use_state(lambda: "idle")
    error_text = use_state(lambda: "")

    exec_status = use_state(lambda: "idle")
    exec_parallel = use_state(lambda: "pending")
    exec_binary = use_state(lambda: "pending")
    exec_pickle = use_state(lambda: "pending")
    exec_cancel = use_state(lambda: "pending")
    exec_error = use_state(lambda: "pending")
    exec_unexpected_err = use_state(lambda: "")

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

    async def run_executor_tests(_event) -> None:
        exec_status.value = "running"
        exec_unexpected_err.value = ""
        try:
            await executor.warm_up(2)
            r1, r2 = await asyncio.gather(
                executor.submit(busy_compute_ms, 250, "a"),
                executor.submit(busy_compute_ms, 250, "b"),
            )
            s1, t1 = r1.split(":", 1)
            s2, t2 = r2.split(":", 1)
            exec_parallel.value = f"{s1 != s2}:{t1},{t2}"

            bin_out = await executor.submit(
                transform_exec_binary,
                ExecBinaryReq(label="z", payload=b"wxyz", buf=bytearray(b"codec")),
            )
            exec_binary.value = (
                f"{bin_out.label}:{bin_out.reversed_payload.decode()}:"
                f"{bin_out.upper_buf.decode()}:{isinstance(bin_out.upper_buf, bytearray)}"
            )

            p_out = await pickle_executor.submit(
                process_pickle_payload,
                PicklePayload("box", b"123", [1, 2]),
                10,
            )
            exec_pickle.value = f"{p_out.title}:{p_out.data.decode()}:{p_out.values}"

            fut_long = executor.submit(busy_compute_ms, 20_000, "long")
            fut_other = executor.submit(get_executor_slot_id)
            other_id = await fut_other
            await asyncio.sleep(0.05)
            graceful_ok = fut_long.cancel(force=False)
            forced_ok = fut_long.cancel(force=True)
            cancelled = False
            try:
                await fut_long
            except asyncio.CancelledError:
                cancelled = True
            recovered = await executor.submit(busy_compute_ms, 10, "ok")
            exec_cancel.value = f"{graceful_ok}:{forced_ok}:{cancelled}:{bool(other_id)}:{recovered.endswith(':ok')}"

            try:
                await executor.submit(raise_exec_failure, "bad-input")
            except WorkerExecutionError as exc:
                has_msg = "executor-fail:bad-input" in exc.remote_message
                exec_error.value = f"{exc.remote_type}:{has_msg}:{bool(exc.remote_traceback)}"

            exec_status.value = "done"
        except Exception as exc:
            exec_unexpected_err.value = repr(exc)
            exec_status.value = "error"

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
        html.SECTION(
            {"data-testid": "executor-section"},
            html.H2({}, "WorkerPoolExecutor E2E"),
            html.BUTTON(
                {"data-testid": "run-executor-tests", "@click": run_executor_tests},
                "Run Executor Tests",
            ),
            html.DIV({"data-testid": "executor-status"}, exec_status),
            html.DIV({"data-testid": "executor-parallel"}, exec_parallel),
            html.DIV({"data-testid": "executor-binary"}, exec_binary),
            html.DIV({"data-testid": "executor-pickle"}, exec_pickle),
            html.DIV({"data-testid": "executor-cancel"}, exec_cancel),
            html.DIV({"data-testid": "executor-error"}, exec_error),
            html.DIV({"data-testid": "executor-unexpected-error"}, exec_unexpected_err),
        ),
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
