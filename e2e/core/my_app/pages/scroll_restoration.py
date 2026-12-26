from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.router import RouterContext, RouterLink


@define_component()
def ScrollLongPage(context: ComponentContext[RouterContext]):
    context.set_title("Scroll Long - E2E")
    return html.DIV(
        {"data-testid": "scroll-long-page"},
        html.H2({}, "Scroll Restoration Long Page"),
        html.DIV({"style": "height: 3000px;"}, html.P({}, "Tall content")),
        RouterLink(
            to="/scroll-target",
            text=["Go to target"],
            attrs={"data-testid": "scroll-nav-target"},
        ),
        RouterLink(
            to="/scroll-async",
            text=["Go to async target"],
            attrs={"data-testid": "scroll-nav-async-target"},
        ),
    )


@define_component()
def ScrollTargetPage(context: ComponentContext[RouterContext]):
    context.set_title("Scroll Target - E2E")
    return html.DIV(
        {"data-testid": "scroll-target-page"},
        html.H2({}, "Scroll Restoration Target Page"),
    )


@define_component()
async def ScrollAsyncTargetPage(context: ComponentContext[RouterContext]):
    import asyncio

    context.set_title("Scroll Async Target - E2E")
    await asyncio.sleep(0.05)
    return html.DIV(
        {"data-testid": "scroll-async-target-page"},
        html.H2({}, "Scroll Restoration Async Target Page"),
        html.P({"data-testid": "scroll-async-ready"}, "async-loaded"),
    )
