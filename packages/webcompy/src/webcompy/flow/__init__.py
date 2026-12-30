"""Imperative UI builder compiling builder functions into standard components.

A builder function receives a ``FlowUI`` facade and emits content through
facade calls in top-to-bottom order. ``define_flow_component`` compiles the
builder into a standard component generator, so flow components compose with
routing, declarative elements, and reactive views like any other component.
"""

from __future__ import annotations

import inspect
import math
from collections.abc import Callable, Coroutine
from contextlib import AbstractContextManager
from types import TracebackType
from typing import Any, Protocol, TypeVar, cast, overload

from webcompy.components import (
    ComponentContext,
    ComponentDisplay,
    ComponentGenerator,
    WebComPyComponentException,
    define_component,
)
from webcompy.elements import ClassValue, div
from webcompy.elements.typealias._element_property import ElementChildren
from webcompy.elements.types import ElementAbstract, FragmentElement, TextElement
from webcompy.signal import SignalBase

__all__ = ["FlowUI", "define_flow_component"]

P = TypeVar("P")


def _validate_flex_factor(name: str, value: int | float) -> None:
    """Validate a flex factor value.

    Args:
        name: Factor name used in error messages.
        value: Candidate flex grow or shrink value.

    Raises:
        ValueError: If the value is boolean, not a number, not finite, or negative.

    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number greater than or equal to 0, got {value!r}")
    try:
        is_finite = math.isfinite(value)
    except OverflowError as err:
        raise ValueError(f"{name} must be a finite number greater than or equal to 0, got {value!r}") from err
    if not is_finite or value < 0:
        raise ValueError(f"{name} must be a finite number greater than or equal to 0, got {value!r}")


def _append_slot_content(collector: list[ElementAbstract], content: Any) -> None:
    if content is None or isinstance(content, bool):
        return
    if isinstance(content, ElementAbstract):
        collector.append(content)
        return
    if isinstance(content, (str, SignalBase)):
        collector.append(TextElement(content))
        return
    if isinstance(content, (list, tuple)):
        for item in content:
            _append_slot_content(collector, item)
        return
    if isinstance(content, (int, float)):
        collector.append(TextElement(str(content)))


def _collector_to_element(children: list[ElementAbstract]) -> ElementAbstract:
    if len(children) == 1:
        return children[0]
    return FragmentElement(list(children))


class _ColumnsContext:
    def __init__(self, flow_ui: FlowUI, cols: int, gap: str | None, cls: ClassValue) -> None:
        self._flow_ui = flow_ui
        self._cols = cols
        self._gap = gap
        self._cls = cls
        self._collector: list[ElementAbstract] = []

    def __enter__(self) -> None:
        self._flow_ui._stack.append(self._collector)
        return None

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        self._flow_ui._pop_collector(self._collector)
        if exc_type is not None:
            return False
        node = self._flow_ui._build_columns_node(list(self._collector), cols=self._cols, gap=self._gap, cls=self._cls)
        self._flow_ui._collect(node)
        return False


class _FlowComponentDecorator(Protocol):
    """Decorator returned by ``define_flow_component``."""

    @overload
    def __call__(self, component: Callable[[FlowUI], None]) -> ComponentGenerator[Any]: ...

    @overload
    def __call__(self, component: Callable[[FlowUI], Coroutine[Any, Any, None]]) -> ComponentGenerator[Any]: ...

    @overload
    def __call__(self, component: Callable[[FlowUI, ComponentContext[P]], None]) -> ComponentGenerator[P]: ...

    @overload
    def __call__(
        self, component: Callable[[FlowUI, ComponentContext[P]], Coroutine[Any, Any, None]]
    ) -> ComponentGenerator[P]: ...


class FlowUI:
    """Facade that collects builder calls into a component subtree.

    The facade is created by ``define_flow_component`` for each builder
    invocation and appends the emitted elements, in call order, to the
    collector backing the component being built. Container context
    managers push a child collector onto an explicit stack and always
    unwind that stack on exit, discarding partial content when the
    block raises.

    Args:
        _context: Component context supplying props and slot content for
            the component being built, or ``None`` outside a component setup.

    """

    def __init__(self, _context: ComponentContext[Any] | None = None) -> None:
        self._context = _context
        self._stack: list[list[ElementAbstract]] = [[]]
        self._unmounted_form_controllers: list[Any] = []

    def mount(
        self,
        target: ComponentGenerator[Any] | ElementAbstract,
        *,
        span: int | None = None,
        grow: int | float | None = None,
        shrink: int | float | None = None,
        width: str | None = None,
        height: str | None = None,
        align: str | None = None,
        justify: str | None = None,
        padding: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Mount a target element or zero-argument component into the collector.

        When every layout keyword and ``cls`` is ``None``, the target is
        appended directly with no wrapper element. Otherwise the target is
        wrapped in a ``div`` carrying the mapped layout styles and classes.

        Args:
            target: Element to mount, or a zero-argument component
                generator invoked with no arguments.
            span: Grid column span written as ``span <n>``; must be a
                non-boolean integer greater than or equal to 1.
            grow: Flex grow factor; must be a finite non-boolean number
                greater than or equal to 0.
            shrink: Flex shrink factor; must be a finite non-boolean
                number greater than or equal to 0.
            width: CSS width value forwarded to the wrapper.
            height: CSS height value forwarded to the wrapper.
            align: CSS ``align-self`` value forwarded to the wrapper.
            justify: CSS ``justify-self`` value forwarded to the wrapper.
            padding: CSS padding value forwarded to the wrapper.
            cls: Static classes applied to the wrapper element.

        Raises:
            TypeError: If ``target`` is neither a component generator nor
                a declarative element.
            ValueError: If ``span``, ``grow``, or ``shrink`` is invalid.

        """
        if isinstance(target, ComponentGenerator):
            node: ElementAbstract = target()
        elif isinstance(target, ElementAbstract):
            node = target
        else:
            raise TypeError(
                f"ui.mount target must be a ComponentGenerator or ElementAbstract, got {type(target).__name__!r}"
            )
        all_none = (
            span is None
            and grow is None
            and shrink is None
            and width is None
            and height is None
            and align is None
            and justify is None
            and padding is None
            and cls is None
        )
        if all_none:
            self._collect(node)
            return
        style: dict[str, Any] = {}
        if span is not None:
            if isinstance(span, bool) or not isinstance(span, int) or span < 1:
                raise ValueError(f"span must be an integer greater than or equal to 1, got {span!r}")
            style["grid-column"] = f"span {span}"
        if grow is not None:
            _validate_flex_factor("grow", grow)
            style["flex-grow"] = grow
        if shrink is not None:
            _validate_flex_factor("shrink", shrink)
            style["flex-shrink"] = shrink
        if width is not None:
            style["width"] = width
        if height is not None:
            style["height"] = height
        if padding is not None:
            style["padding"] = padding
        if align is not None:
            style["align-self"] = align
        if justify is not None:
            style["justify-self"] = justify
        self._collect(div(cls=cls, style=style)[node])

    def slot(self, name: str = "default") -> None:
        """Project the named slot content supplied by the parent component.

        Args:
            name: Name of the slot to project.

        """
        if self._context is None or not self._stack:
            return
        content = self._context.slots(name)
        _append_slot_content(self._stack[-1], content)

    def columns(
        self,
        cols: int = 2,
        *,
        gap: str | None = None,
        cls: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect children into a grid container.

        Children mounted inside the ``with`` block are delegated to the
        themed grid component on normal exit. When the block raises, the
        collector stack is unwound and the partial container is discarded.

        Args:
            cols: Number of grid columns.
            gap: CSS gap value forwarded to the grid container.
            cls: Static classes forwarded to the grid container.

        Returns:
            A context manager collecting mounted children into a grid.

        """
        return _ColumnsContext(self, cols, gap, cls)

    def _collect(self, node: ElementAbstract) -> None:
        if not self._stack:
            self._stack.append([])
        self._stack[-1].append(node)

    def _pop_collector(self, collector: list[ElementAbstract]) -> None:
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index] is collector:
                del self._stack[index]
                return

    def _build_root(self) -> ElementAbstract:
        if not self._stack:
            return FragmentElement([])
        return _collector_to_element(self._stack[0])

    def _finalize(self) -> ElementAbstract:
        return self._build_root()

    def _dispose_unmounted_forms(self) -> None:
        controllers = list(self._unmounted_form_controllers)
        self._unmounted_form_controllers.clear()
        for controller in reversed(controllers):
            dispose = getattr(controller, "dispose", None)
            if callable(dispose):
                dispose()
            elif callable(controller):
                controller()

    def _create_child(self, collector: list[ElementAbstract]) -> FlowUI:
        child = FlowUI(_context=self._context)
        child._stack = [collector]
        child._unmounted_form_controllers = self._unmounted_form_controllers
        return child

    def _build_columns_node(
        self,
        children: list[ElementAbstract],
        *,
        cols: int,
        gap: str | None,
        cls: ClassValue,
    ) -> ElementAbstract:
        from webcompy.ui import Grid

        snapshot = list(children)

        def _default_content() -> ElementChildren:
            if not snapshot:
                return None
            return _collector_to_element(snapshot)

        return Grid(columns=cols, gap=gap, cls=cls, slots={"default": _default_content})


def define_flow_component(
    custom_element_name: str | None = None,
    *,
    display: ComponentDisplay | None = None,
    cls: ClassValue = None,
) -> _FlowComponentDecorator:
    """Compile an imperative builder function into a component generator.

    The decorator factory must be called with parentheses. When
    ``custom_element_name`` is omitted, the tag is derived from the builder
    function's name by converting PascalCase to kebab-case. The builder
    receives a ``FlowUI`` facade and, for two-argument builders, the
    component context carrying the component props.

    Args:
        custom_element_name: Custom element tag name (lowercase, must
            contain a hyphen). Derived from the builder function's name
            when omitted.
        display: CSS ``display`` mode applied to the component element.
        cls: Static host wrapper ``ClassValue`` styling classes.

    Returns:
        A decorator producing a ``ComponentGenerator`` for the builder:
        one-argument builders yield a generator over untyped props, and
        two-argument builders yield a generator over the props type taken
        from the builder's context annotation.

    Raises:
        WebComPyComponentException: If the decorator factory is applied
            without being called, if the explicit or derived custom
            element name violates the custom-element naming rules, or if
            ``display`` is invalid.

    """
    if callable(custom_element_name):
        raise WebComPyComponentException(
            "'define_flow_component' must be used as a decorator factory: apply @define_flow_component(...) with parentheses."
        )
    component_decorator = define_component(custom_element_name, display=display, cls=cls)

    def _decorator(builder: Any) -> ComponentGenerator[Any]:
        if isinstance(builder, ComponentGenerator):
            raise WebComPyComponentException("A ComponentGenerator cannot be used as a flow component builder.")
        if getattr(builder, "__webcompy_component_definition__", False):
            raise WebComPyComponentException(
                f"'{getattr(builder, '__name__', builder)}' is already a component definition "
                "and cannot be decorated again."
            )
        builder_name = getattr(builder, "__name__", None)
        if not isinstance(builder_name, str) or not builder_name:
            raise WebComPyComponentException(
                "Flow component builder must have a name to derive the custom element tag."
            )
        try:
            signature = inspect.signature(builder)
        except (TypeError, ValueError) as err:
            raise WebComPyComponentException(f"Cannot inspect flow component builder '{builder_name}': {err}") from err
        positional = [
            parameter
            for parameter in signature.parameters.values()
            if parameter.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        if len(positional) not in (1, 2):
            raise WebComPyComponentException(
                f"Flow component builder '{builder_name}' must accept 1 argument (ui) or 2 arguments (ui, context), "
                f"got {len(positional)} positional argument(s)."
            )
        accepts_context = len(positional) == 2
        if inspect.iscoroutinefunction(builder):

            async def _async_setup(context: ComponentContext[Any]) -> ElementAbstract:
                ui = FlowUI(_context=context)
                try:
                    if accepts_context:
                        await builder(ui, context)
                    else:
                        await builder(ui)
                except BaseException:
                    ui._dispose_unmounted_forms()
                    raise
                return ui._finalize()

            _async_setup.__name__ = builder_name
            _async_setup.__qualname__ = getattr(builder, "__qualname__", builder_name)
            return component_decorator(_async_setup)

        def _sync_setup(context: ComponentContext[Any]) -> ElementAbstract:
            ui = FlowUI(_context=context)
            try:
                if accepts_context:
                    builder(ui, context)
                else:
                    builder(ui)
            except BaseException:
                ui._dispose_unmounted_forms()
                raise
            return ui._finalize()

        _sync_setup.__name__ = builder_name
        _sync_setup.__qualname__ = getattr(builder, "__qualname__", builder_name)
        return component_decorator(_sync_setup)

    return cast("_FlowComponentDecorator", _decorator)
