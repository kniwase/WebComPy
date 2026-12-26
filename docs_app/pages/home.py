from webcompy.components import ComponentContext, define_component
from webcompy.elements import div
from webcompy.router import RouterContext

from ..templates.home import HomeContent


@define_component()
def HomePage(context: ComponentContext[RouterContext]):
    return div[HomeContent()]
