from __future__ import annotations

import asyncio

from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.elements.generators import suspense
from webcompy.router import RouterContext


@define_component()
async def AsyncGreeting(context: ComponentContext[None]):
    await asyncio.sleep(0.01)
    return html.DIV({"data-testid": "suspense-data"}, html.H2({}, "Resolved!"))


@define_component()
def SuspensePage(context: ComponentContext[RouterContext]):
    context.set_title("Suspense - E2E")

    return html.DIV(
        {"data-testid": "suspense-page"},
        html.H2({}, "Suspense Test"),
        suspense(
            fallback=lambda: html.P({"data-testid": "fallback"}, "Loading..."),
            children=lambda: AsyncGreeting(None),
        ),
    )
