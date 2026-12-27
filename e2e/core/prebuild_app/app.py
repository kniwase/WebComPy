from __future__ import annotations

from dataclasses import dataclass

from webcompy import load_text
from webcompy.ajax import HttpClient
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.router import Router, RouterContext, RouterLink, RouterView
from webcompy.rpc import Procedure, RpcHttpClient
from webcompy.signal import use_state


@dataclass
class GreetParams:
    name: str


greet_proc = Procedure("greet", GreetParams, str)


def _greet_impl(params: GreetParams) -> str:
    return f"hello:{params.name}"


@define_component()
def PrebuildHomePage(context: ComponentContext[RouterContext]):
    context.set_title("Prebuild Home")
    count = use_state(lambda: 0)
    rpc_result = use_state(lambda: "pending")
    api_result = use_state(lambda: "pending")

    async def call_rpc(_) -> None:
        rpc_result.value = await greet_proc(RpcHttpClient(), GreetParams(name="WebComPy"))

    async def call_api(_) -> None:
        resp = await HttpClient.get("/api/ping")
        api_result.value = resp.text

    def increment(_) -> None:
        count.value += 1

    return html.DIV(
        {"data-testid": "home-page"},
        html.H1({}, "Prebuild Home"),
        html.SPAN({"data-testid": "count"}, count),
        html.BUTTON({"data-testid": "inc-btn", "@click": increment}, "Inc"),
        html.BUTTON({"data-testid": "rpc-btn", "@click": call_rpc}, "Call RPC"),
        html.SPAN({"data-testid": "rpc-result"}, rpc_result),
        html.BUTTON({"data-testid": "api-btn", "@click": call_api}, "Call API"),
        html.SPAN({"data-testid": "api-result"}, api_result),
        RouterLink(to="/dynamic", text=["Go Dynamic"], attrs={"data-testid": "nav-dynamic"}),
    )


@define_component()
async def PrebuildDynamicPage(context: ComponentContext[RouterContext]):
    context.set_title("Prebuild Dynamic")
    msg = await load_text("assets/msg.txt")
    dyn_count = use_state(lambda: 10)

    def bump(_) -> None:
        dyn_count.value += 1

    return html.DIV(
        {"data-testid": "dyn-page"},
        html.H1({}, "Dynamic Page"),
        html.SPAN({"data-testid": "dyn-resource"}, msg),
        html.SPAN({"data-testid": "dyn-count"}, dyn_count),
        html.BUTTON({"data-testid": "dyn-inc-btn", "@click": bump}, "Bump"),
    )


@define_component()
def PrebuildNotFoundPage(_context: ComponentContext[RouterContext]):
    return html.DIV({"data-testid": "not-found-page"}, "404 Not Found")


@define_component()
def PrebuildRoot(_context: ComponentContext[None]):
    return html.DIV({}, RouterView())


router = Router(
    {"path": "/", "component": PrebuildHomePage},
    {"path": "/dynamic", "component": PrebuildDynamicPage, "prerender": False},
    default=PrebuildNotFoundPage,
    mode="history",
    preload=False,
)

app = WebComPyApp(
    root_component=PrebuildRoot,
    router=router,
    config=WebComPyAppConfig(),
)
app.rpc.bind(greet_proc, _greet_impl)

router_all = Router(
    {"path": "/", "component": PrebuildHomePage},
    {"path": "/dynamic", "component": PrebuildDynamicPage},
    default=PrebuildNotFoundPage,
    mode="history",
    preload=False,
)

app_all = WebComPyApp(
    root_component=PrebuildRoot,
    router=router_all,
    config=WebComPyAppConfig(),
)
app_all.rpc.bind(greet_proc, _greet_impl)
