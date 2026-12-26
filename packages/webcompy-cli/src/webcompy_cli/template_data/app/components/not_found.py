"""Template not-found page component."""

from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, h3, pre
from webcompy.router import RouterContext


@define_component()
def NotFound(context: ComponentContext[RouterContext]):
    context.set_title("NotFound - WebCompy Template")

    return div[
        h3["NotFound"],
        pre[context.props.path],
    ]
