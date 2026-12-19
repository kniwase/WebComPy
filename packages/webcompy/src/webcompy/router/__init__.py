"""Client-side routing: ``Router``, ``RouterLink``, ``RouterView``, and helpers."""

from webcompy.router._component import RoutedComponent, create_typed_route
from webcompy.router._composables import use_router
from webcompy.router._context import RouterContext
from webcompy.router._keys import RouterKey
from webcompy.router._lazy import LazyComponentGenerator, lazy
from webcompy.router._link import RouterLink
from webcompy.router._router import Router
from webcompy.router._sub_router import SubRouter
from webcompy.router._view import RouterView

__all__ = [
    "LazyComponentGenerator",
    "RoutedComponent",
    "Router",
    "RouterContext",
    "RouterKey",
    "RouterLink",
    "RouterView",
    "SubRouter",
    "create_typed_route",
    "lazy",
    "use_router",
]
