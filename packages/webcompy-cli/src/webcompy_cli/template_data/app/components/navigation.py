"""Template navigation component."""

from webcompy.components import ComponentContext, define_component
from webcompy.elements import li, nav, ul
from webcompy.router import RouterLink


@define_component()
def SiteNavigation(context: ComponentContext[None]):
    return nav[
        ul[
            li[RouterLink(to="/")["Home"]],
            li[RouterLink(to="/fizzbuzz")["FizzBuzz"]],
            li[RouterLink(to="/input")["Text Input Sample"]],
        ]
    ]
