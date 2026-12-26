"""Template home page component."""

from webcompy.components import ComponentContext, define_component
from webcompy.elements import h3
from webcompy.router import RouterContext


@define_component()
def HomePage(context: ComponentContext[RouterContext]):
    context.set_title("WebCompy Template")

    return h3["WebCompy Template"]
