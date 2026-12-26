"""Template root component."""

from webcompy.components import ComponentContext, define_component
from webcompy.elements import div
from webcompy.router import RouterView

from .navigation import SiteNavigation


@define_component()
def AppRoot(_: ComponentContext[None]):
    return div[
        SiteNavigation(),
        RouterView(),
    ]
