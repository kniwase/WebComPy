"""Component system: definitions, lifecycle hooks, context, and host styling hooks."""

from webcompy.components._component import Component
from webcompy.components._context_manager import (
    ComponentRenderState,
    component_context,
)
from webcompy.components._generator import (
    ComponentDisplay,
    ComponentGenerator,
    define_component,
)
from webcompy.components._hooks import (
    _active_component_context,
    on_after_rendering,
    on_before_destroy,
    on_before_rendering,
    on_error_captured,
    on_mounted,
    on_unmounted,
    use_async,
    use_async_result,
)
from webcompy.components._libs import (
    ComponentContext,
    ComponentProperty,
    WebComPyComponentException,
)

__all__ = [
    "Component",
    "ComponentContext",
    "ComponentDisplay",
    "ComponentGenerator",
    "ComponentProperty",
    "ComponentRenderState",
    "WebComPyComponentException",
    "_active_component_context",
    "component_context",
    "define_component",
    "on_after_rendering",
    "on_before_destroy",
    "on_before_rendering",
    "on_error_captured",
    "on_mounted",
    "on_unmounted",
    "use_async",
    "use_async_result",
]
