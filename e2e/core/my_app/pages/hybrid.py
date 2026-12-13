from __future__ import annotations

from webcompy.components import ComponentContext, define_component
from webcompy.elements import html, repeat
from webcompy.router import RouterLink
from webcompy.signal import use_reactive_list, use_state
from webcompy.worker import use_worker

from ..hybrid_worker import UpperReq, hybrid_worker, upper_proc


@define_component()
def HybridPage(context: ComponentContext[None]):
    context.set_title("Hybrid Runtime - E2E")

    replay_count = use_state(lambda: 0)
    signal_count = use_state(lambda: 0)
    items = use_reactive_list(lambda: ["alpha", "beta"])
    rpc_result = use_state(lambda: "pending")
    rpc_error = use_state(lambda: "")
    compute = use_worker(hybrid_worker)

    def on_replay(_event) -> None:
        replay_count.value += 1

    def on_signal_inc(_event) -> None:
        signal_count.value += 1

    def on_add_item(_event) -> None:
        items.append(f"item-{len(items.value) + 1}")

    def on_remove_item(_event) -> None:
        if len(items.value) > 0:
            items.pop()

    async def on_run_rpc(_event) -> None:
        rpc_error.value = ""
        try:
            rpc_result.value = await upper_proc(compute, UpperReq(text="hello hybrid"))
        except Exception as exc:
            rpc_error.value = repr(exc)

    return html.DIV(
        {"data-testid": "hybrid-page"},
        html.H2({}, "Hybrid Runtime E2E"),
        html.DIV(
            {"data-testid": "hybrid-phase1-box"},
            html.BUTTON(
                {
                    "id": "hybrid-local-toggle",
                    "data-testid": "hybrid-local-toggle",
                    "data-wc-state": "open=false",
                    "data-wc-local": "click:toggle:open",
                    "data-wc-bind-attr": "aria-expanded=open?true:false",
                    "data-wc-bind-class": "is-open=open",
                },
                "Toggle Local Panel",
            ),
            html.SPAN(
                {
                    "id": "hybrid-local-status",
                    "data-testid": "hybrid-local-status",
                    "data-wc-bind-text": "open?Open:Closed",
                },
                "Closed",
            ),
            html.BUTTON(
                {
                    "id": "hybrid-replay-btn",
                    "data-testid": "hybrid-replay-btn",
                    "data-wc-replay": "click",
                    "@click": on_replay,
                },
                "Replay Increment",
            ),
            html.SPAN({"data-testid": "hybrid-replay-count"}, replay_count),
        ),
        html.DIV(
            {"data-testid": "hybrid-phase2-box"},
            html.BUTTON(
                {"data-testid": "hybrid-signal-inc-btn", "@click": on_signal_inc},
                "Increment Signal",
            ),
            html.SPAN({"data-testid": "hybrid-signal-count"}, signal_count),
            html.BUTTON({"data-testid": "hybrid-list-add", "@click": on_add_item}, "Add List Item"),
            html.BUTTON({"data-testid": "hybrid-list-remove", "@click": on_remove_item}, "Remove List Item"),
            html.UL(
                {"data-testid": "hybrid-list"},
                repeat(
                    items,
                    lambda item: html.LI({"data-testid": "hybrid-list-item"}, item),
                ),
            ),
        ),
        html.DIV(
            {"data-testid": "hybrid-worker-box"},
            html.BUTTON({"data-testid": "hybrid-rpc-btn", "@click": on_run_rpc}, "Run Compute RPC"),
            html.SPAN({"data-testid": "hybrid-rpc-result"}, rpc_result),
            html.SPAN({"data-testid": "hybrid-rpc-error"}, rpc_error),
        ),
        html.NAV(
            {},
            RouterLink(
                to="/reactive",
                text=["To Reactive"],
                attrs={"data-testid": "hybrid-to-reactive"},
            ),
        ),
    )
