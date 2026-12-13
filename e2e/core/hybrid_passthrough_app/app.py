from __future__ import annotations

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html
from webcompy.router import Router, RouterView
from webcompy.signal import use_state


@define_component()
def HybridPassthroughPage(context: ComponentContext[None]):
    context.set_title("Hybrid Passthrough - E2E")
    replay_count = use_state(lambda: 0)

    def on_replay(_event) -> None:
        replay_count.value += 1

    return html.DIV(
        {"data-testid": "hybrid-page"},
        html.H2({}, "Hybrid Passthrough Phase 1 E2E"),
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
    )


@define_component()
def HybridPassthroughRoot(_context: ComponentContext[None]):
    return html.DIV({}, RouterView())


router = Router(
    {"path": "/", "component": HybridPassthroughPage},
    {"path": "/hybrid", "component": HybridPassthroughPage},
    mode="history",
)

app = WebComPyApp(
    root_component=HybridPassthroughRoot,
    router=router,
    config=WebComPyAppConfig(
        base_url="/",
        loading={"mode": "content", "interaction": "passthrough"},
    ),
)
