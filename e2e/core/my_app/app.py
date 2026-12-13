from collections.abc import AsyncIterator, Iterator

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.i18n import I18N_KEY, I18nManager

from .hybrid_worker import hybrid_worker
from .keys import E2E_ACCENT_STYLE, E2E_COOKIE_STYLE, AppThemeKey
from .layout import AppRoot
from .router import router
from .rpc_schema import AddParams, CountUpParams, TickerParams, add, count_up, count_up_sync, fail_midway, ticker

_E2E_I18N_CATALOGS: dict[str, dict[str, object]] = {
    "en": {"adv": {"greeting": "Hello Hybrid"}},
    "ja": {"adv": {"greeting": "こんにちはハイブリッド"}},
}


def make_e2e_i18n() -> I18nManager:
    return I18nManager(
        _E2E_I18N_CATALOGS,
        default_locale="en",
        supported_locales={"en", "ja"},
        persist=True,
    )


def _add(p: AddParams) -> int:
    return p.a + p.b


async def _ticker(p: TickerParams) -> AsyncIterator[dict]:
    import asyncio
    import itertools

    for i in itertools.count(1):
        await asyncio.sleep(0.1)
        yield {"seq": i}


async def _count_up(p: CountUpParams) -> AsyncIterator[int]:
    import asyncio

    for i in range(1, p.n + 1):
        await asyncio.sleep(0.05)
        yield i


def _count_up_sync(p: CountUpParams) -> Iterator[int]:
    yield from range(1, p.n + 1)


async def _fail_midway(p: CountUpParams) -> AsyncIterator[int]:
    for i in range(1, p.n + 1):
        if i == 3:
            raise RuntimeError("midway failure")
        yield i


app = WebComPyApp(
    root_component=AppRoot,
    router=router,
    config=WebComPyAppConfig(
        base_url="/",
        plugins=[
            "my_app.plugins:ErudaPlugin",
            "my_app.plugins:MockFetchPlugin",
            "my_app.plugins:MockRpcPlugin",
        ],
    ),
)
app.workers.register(hybrid_worker)
app.provide(AppThemeKey, "app-dark-theme")
app.provide(I18N_KEY, make_e2e_i18n)
app.append_style(E2E_ACCENT_STYLE)
app.append_style(E2E_COOKIE_STYLE)
app.rpc.bind(add, _add)
app.rpc.bind(count_up, _count_up)
app.rpc.bind(count_up_sync, _count_up_sync)
app.rpc.bind(fail_midway, _fail_midway)
app.rpc.bind(ticker, _ticker)
app.set_head(
    {
        "title": "WebComPy E2E Test",
        "meta": {
            "charset": {
                "charset": "utf-8",
            },
            "viewport": {
                "name": "viewport",
                "content": "width=device-width, initial-scale=1.0",
            },
        },
    }
)
