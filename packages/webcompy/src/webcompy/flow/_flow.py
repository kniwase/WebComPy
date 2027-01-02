"""Imperative UI builder compiling builder functions into standard components.

A builder function receives a ``FlowUI`` facade and emits content through
facade calls in top-to-bottom order. ``define_flow_component`` compiles the
builder into a standard component generator, so flow components compose with
routing, declarative elements, and reactive views like any other component.
"""

from __future__ import annotations

import asyncio
import dataclasses
import inspect
import math
import sys
from collections.abc import AsyncIterable, Callable, Coroutine, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager, suppress
from types import TracebackType
from typing import TYPE_CHECKING, Any, Literal, Protocol, TypeVar, cast, overload

from webcompy import utils as _utils
from webcompy.components import (
    ComponentContext,
    ComponentDisplay,
    ComponentGenerator,
    WebComPyComponentException,
    define_component,
)
from webcompy.elements import ClassValue, div, repeat
from webcompy.elements._bind import is_bind_target
from webcompy.elements.generators import SwitchCase
from webcompy.elements.typealias._element_property import ElementChildren
from webcompy.elements.types import ElementAbstract, FragmentElement, TextElement
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal import ReadonlySignal, Signal, SignalBase, readonly, use_computed, use_state
from webcompy.signal._graph import set_active_consumer

if TYPE_CHECKING:
    from webcompy.forms import Validator
    from webcompy.ui.headless import ParameterFormController

__all__ = ["FlowUI", "define_flow_component"]

P = TypeVar("P")
T = TypeVar("T")

_UNSET: Any = object()
_QUERY_SIGNAL_NAMES = ("data", "error", "state", "is_loading", "is_fetching", "is_stale")
_BINARY_TYPES = (str, bytes, bytearray, memoryview)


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


def _peek_signal_value(signal: SignalBase[Any]) -> Any:
    """Read a signal value without registering a reactive consumer.

    Args:
        signal: Signal whose current value is read.

    Returns:
        The signal's current unwrapped value.

    """
    previous = set_active_consumer(None)
    try:
        return signal.value
    finally:
        set_active_consumer(previous)


def _copy_initial(value: Any) -> Any:
    """Return a shallow copy for mutable list and mapping initial values.

    Args:
        value: Initial value to copy.

    Returns:
        A new list or mapping for mutable inputs, otherwise the value itself.

    """
    if isinstance(value, list):
        return list(value)
    if isinstance(value, dict):
        return dict(value)
    return value


def _is_query_result(candidate: Any) -> bool:
    """Return whether ``candidate`` is a reactive query result at runtime.

    The query-result type is resolved only from an already loaded
    module in ``sys.modules``; otherwise the six reactive state
    signals plus a callable ``refetch`` are required structurally,
    without importing the data module.

    Args:
        candidate: Value to inspect.

    Returns:
        ``True`` when ``candidate`` is a query result.

    """
    if candidate is None or isinstance(candidate, (*_BINARY_TYPES, Mapping, Sequence, SignalBase)):
        return False
    data_module = sys.modules.get("webcompy.data")
    if data_module is not None:
        query_type = getattr(data_module, "QueryResult", None)
        if query_type is not None and isinstance(candidate, query_type):
            return True
    for name in _QUERY_SIGNAL_NAMES:
        if not isinstance(getattr(candidate, name, None), SignalBase):
            return False
    return callable(getattr(candidate, "refetch", None))


def _raise_on_duplicate_keys(sequence: Any, key_fn: Callable[[Any], str | int]) -> None:
    """Raise when derived keys repeat within a sequence.

    Args:
        sequence: Candidate sequence whose keys are checked.
        key_fn: Callable deriving the reconciliation key per item.

    Raises:
        WebComPyException: When a derived key appears more than once.

    """
    if sequence is None or isinstance(sequence, (str, bytes)):
        return
    try:
        items = list(sequence)
    except TypeError:
        return
    seen: set[str | int] = set()
    for item in items:
        derived = key_fn(item)
        if derived in seen:
            raise WebComPyException(f"Duplicate key: {derived!r}")
        seen.add(derived)


def _make_match_cond(value_signal: SignalBase[Any], key: Any) -> Callable[[], bool]:
    """Build a computed condition testing a signal value against a key.

    Args:
        value_signal: Signal carrying the current switch value.
        key: Mapping key compared with the signal value.

    Returns:
        A zero-argument callable returning whether the values are equal.

    """

    def _matches() -> bool:
        return bool(value_signal.value == key)

    return _matches


def _slot_value(value: Any) -> Any:
    """Convert a slot value into renderable slot content.

    Args:
        value: Raw slot value supplied by a caller.

    Returns:
        Renderable slot content, or ``None`` for an absent value.

    """
    if value is None:
        return None
    if isinstance(value, ElementAbstract):
        return value
    if isinstance(value, (str, SignalBase)):
        return TextElement(value)
    if isinstance(value, bool):
        return TextElement(str(value))
    if isinstance(value, (int, float)):
        return TextElement(str(value))
    if isinstance(value, (list, tuple)):
        converted = [_slot_value(item) for item in value]
        return FragmentElement([item for item in converted if item is not None])
    return value


def _slot_generator(value: Any) -> Callable[[], Any]:
    """Build a slot generator returning converted slot content.

    Args:
        value: Raw slot value supplied by a caller.

    Returns:
        A zero-argument generator producing the slot content.

    """

    def _generate() -> Any:
        return _slot_value(value)

    return _generate


def _normalize_option_mappings(options: Any) -> Any:
    """Normalize bare string options into value and label mappings.

    Args:
        options: Option sequence, signal holding options, or other value.

    Returns:
        Option mappings for sequence inputs, otherwise the value unchanged.

    """
    resolved = _peek_signal_value(options) if isinstance(options, SignalBase) else options
    if isinstance(resolved, Sequence) and not isinstance(resolved, (str, bytes, bytearray, memoryview)):
        return [{"value": option, "label": option} if isinstance(option, str) else option for option in resolved]
    return resolved


class _GenericContainerContext:
    """Context manager collecting children into a delegated container node."""

    def __init__(
        self,
        flow_ui: FlowUI,
        builder: Callable[[list[ElementAbstract]], ElementAbstract],
    ) -> None:
        self._flow_ui = flow_ui
        self._builder = builder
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
        self._flow_ui._collect(self._builder(list(self._collector)))
        return False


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


class _ShowContext:
    def __init__(self, flow_ui: FlowUI, cond: bool | SignalBase[bool]) -> None:
        self._flow_ui = flow_ui
        self._cond = cond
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
        cond = self._cond
        if isinstance(cond, SignalBase):
            hidden: bool | SignalBase[bool] = use_computed(lambda c=cond: not bool(c.value))
        else:
            hidden = not bool(cond)
        snapshot = list(self._collector)
        content = _collector_to_element(snapshot) if snapshot else FragmentElement([])
        self._flow_ui._collect(div(hidden=hidden)[content])
        return False


class _ParameterFormContext:
    def __init__(
        self,
        flow_ui: FlowUI,
        *,
        on_apply: Callable[[dict[str, Any]], None] | None,
        apply_label: str | None,
        reset_label: str | None,
        disabled: bool | SignalBase[bool] | None,
        cls: ClassValue,
    ) -> None:
        self._flow_ui = flow_ui
        self._on_apply = on_apply
        self._apply_label = apply_label
        self._reset_label = reset_label
        self._disabled = disabled
        self._cls = cls
        self._collector: list[ElementAbstract] = []
        self._controller: ParameterFormController | None = None
        self._registered_keys: set[str] = set()

    def __enter__(self) -> ParameterFormController:
        if self._flow_ui._active_form_context is not None:
            raise WebComPyException("Nested parameter_form blocks are not allowed")
        from webcompy.ui.headless import ParameterFormController as Controller

        controller = Controller(on_apply=self._on_apply)
        self._controller = controller
        self._flow_ui._unmounted_form_controllers.append(controller)
        self._flow_ui._stack.append(self._collector)
        self._flow_ui._active_form_context = self
        return controller

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        controller = self._controller
        try:
            self._flow_ui._pop_collector(self._collector)
            if exc_type is not None:
                return False
            if controller is None:
                return False
            self._collect_parameter_form(controller)
            return False
        finally:
            if self._flow_ui._active_form_context is self:
                self._flow_ui._active_form_context = None
            if exc_type is not None and controller is not None:
                self._flow_ui._remove_unmounted_form(controller)
                controller.dispose()

    def _collect_parameter_form(self, controller: ParameterFormController) -> None:
        from webcompy.ui import ParameterForm

        snapshot = list(self._collector)
        props: dict[str, Any] = {"controller": controller}
        if self._apply_label is not None:
            props["apply_label"] = self._apply_label
        if self._reset_label is not None:
            props["reset_label"] = self._reset_label
        if self._disabled is not None:
            props["disabled"] = self._disabled
        if self._cls is not None:
            props["cls"] = self._cls

        def _default_content() -> ElementChildren:
            if not snapshot:
                return None
            return _collector_to_element(snapshot)

        node = ParameterForm(cast("Any", props), slots={"default": _default_content})
        self._flow_ui._collect(cast("ElementAbstract", node))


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
        self._forms_mounted_state: dict[str, bool] = {"mounted": False}
        self._active_form_context: _ParameterFormContext | None = None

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

    def show(self, cond: bool | SignalBase[bool]) -> AbstractContextManager[None]:
        """Toggle visibility of the enclosed block without removing it from the DOM.

        Children inside the block stay mounted; a falsy condition only
        toggles the ``hidden`` attribute on the wrapping ``div``
        reactively for signal conditions and statically otherwise.

        Args:
            cond: Static flag or signal controlling visibility. A falsy
                value hides the enclosed children while keeping them in
                the rendered tree.

        Returns:
            A context manager collecting the enclosed children.

        """
        return _ShowContext(self, cond)

    def when(
        self,
        cond: Any,
        then: Callable[[FlowUI], None],
        otherwise: Callable[[FlowUI], None] | None = None,
    ) -> None:
        """Render one of two branches selected by a static value or signal.

        A signal condition builds a reactive switch whose branches each
        receive a scoped child facade; the outer builder is not re-run
        when the condition changes. A static condition evaluates the
        selected branch immediately. A missing ``otherwise`` branch
        renders empty.

        Args:
            cond: Static value or signal tested for truthiness.
            then: Callback receiving a scoped ``FlowUI`` for the truthy
                branch.
            otherwise: Callback receiving a scoped ``FlowUI`` for the
                falsy branch, or ``None`` to render nothing when falsy.

        """
        if isinstance(cond, SignalBase):
            from webcompy.elements import switch as elements_switch

            captured = self._active_form_context
            computed_cond = use_computed(lambda: bool(cond.value))
            node = elements_switch(
                {"case": computed_cond, "generator": self._make_branch_generator(then, captured)},
                default=self._make_branch_generator(otherwise, captured),
            )
            self._collect(cast("ElementAbstract", node))
            return
        callback = then if bool(cond) else otherwise
        if callback is None:
            self._collect(FragmentElement([]))
            return
        self._run_branch(callback)

    def switch(
        self,
        value: Any,
        cases: Mapping[Any, Callable[[FlowUI], None]],
        default: Callable[[FlowUI], None] | None = None,
    ) -> None:
        """Render the branch whose mapping key matches a static value or signal.

        Lookup uses standard mapping equality and hashing. A signal
        value builds a reactive switch with one computed condition per
        case key; a static value selects its branch immediately. A
        missing ``default`` branch renders empty for unmatched values.

        Args:
            value: Static value or signal used as the mapping lookup key.
            cases: Mapping from case keys to callbacks receiving a
                scoped ``FlowUI``.
            default: Callback receiving a scoped ``FlowUI`` for
                unmatched values, or ``None`` to render nothing when no
                case matches.

        """
        if isinstance(value, SignalBase):
            from webcompy.elements import switch as elements_switch

            captured = self._active_form_context
            switch_cases: list[SwitchCase] = []
            for key, callback in cases.items():
                cond = use_computed(_make_match_cond(value, key))
                switch_cases.append({"case": cond, "generator": self._make_branch_generator(callback, captured)})
            node = elements_switch(*switch_cases, default=self._make_branch_generator(default, captured))
            self._collect(cast("ElementAbstract", node))
            return
        callback = cases.get(value, default)
        if callback is None:
            self._collect(FragmentElement([]))
            return
        self._run_branch(callback)

    @overload
    def each(
        self,
        items: Sequence[T],
        render_fn: Callable[[FlowUI, T], None],
        key: Callable[[T], str | int] | None = None,
    ) -> None: ...

    @overload
    def each(
        self,
        items: SignalBase[list[T]],
        render_fn: Callable[[FlowUI, T], None],
        key: Callable[[T], str | int] | None = None,
    ) -> None: ...

    @overload
    def each(
        self,
        items: SignalBase[tuple[T, ...]],
        render_fn: Callable[[FlowUI, T], None],
        key: Callable[[T], str | int] | None = None,
    ) -> None: ...

    @overload
    def each(
        self,
        items: SignalBase[Sequence[T]],
        render_fn: Callable[[FlowUI, T], None],
        key: Callable[[T], str | int] | None = None,
    ) -> None: ...

    def each(
        self,
        items: Any,
        render_fn: Callable[[FlowUI, Any], None],
        key: Callable[[Any], str | int] | None = None,
    ) -> None:
        """Render one scoped branch per item of a sequence or signal sequence.

        Signal sequences build a reactive repeat element; keyed repeats
        reconcile by the derived key and raise on duplicate keys during
        a reactive update, while unkeyed repeats rebuild fully. Each
        item callback receives a scoped child facade. A callback that
        mounts nothing renders an empty fragment so keyed reconciliation
        stays aligned.

        Args:
            items: Static sequence or signal holding the items to render.
            render_fn: Callback receiving a scoped ``FlowUI`` and one
                item for each entry.
            key: Optional callable deriving a stable ``str`` or ``int``
                reconciliation key from an item. ``None`` rebuilds every
                item on change.

        """
        captured = self._active_form_context

        def _template(item: Any, *_args: Any) -> ElementChildren:
            collector: list[ElementAbstract] = []
            child = self._create_child(collector)
            child._active_form_context = captured
            try:
                render_fn(child, item)
            except BaseException:
                child._dispose_unmounted_forms()
                raise
            if not collector:
                return FragmentElement([])
            return _collector_to_element(collector)

        sequence: SignalBase[Any] = items if isinstance(items, SignalBase) else Signal(list(items))
        if key is not None:
            _raise_on_duplicate_keys(_peek_signal_value(sequence), key)
            node = repeat(cast("Any", sequence), cast("Any", _template), key=cast("Any", key))
        else:
            node = repeat(cast("Any", sequence), cast("Any", _template))
        self._collect(cast("ElementAbstract", node))

    def parameter_form(
        self,
        *,
        on_apply: Callable[[dict[str, Any]], None] | None = None,
        apply_label: str | None = None,
        reset_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> AbstractContextManager[ParameterFormController]:
        """Stage input edits inside the block until explicit Apply or Reset.

        Entering the block creates a parameter form controller, yields
        it, and registers input wrappers inside the block against it.
        Normal exit renders the themed parameter form around the
        collected children; an aborted exit disposes the controller.
        Nesting a second parameter form raises.

        Args:
            on_apply: Optional callback invoked once with the committed
                values mapping after a successful Apply.
            apply_label: Label for the Apply action button.
            reset_label: Label for the Reset action button.
            disabled: Static flag or signal disabling the Apply and
                Reset actions.
            cls: Static classes forwarded to the parameter form.

        Returns:
            A context manager yielding the parameter form controller
            that owns the staged drafts registered inside the block.

        """
        return _ParameterFormContext(
            self,
            on_apply=on_apply,
            apply_label=apply_label,
            reset_label=reset_label,
            disabled=disabled,
            cls=cls,
        )

    @overload
    def slider(
        self,
        value: Signal[float],
        *,
        field: Field[float] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        marks: Mapping[int | float, str] | None = None,
        format_value: Callable[[Any], str] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[float]: ...

    @overload
    def slider(
        self,
        value: Signal[int],
        *,
        field: Field[int] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        marks: Mapping[int | float, str] | None = None,
        format_value: Callable[[Any], str] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[int]: ...

    @overload
    def slider(
        self,
        value: SignalBase[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        marks: Mapping[int | float, str] | None = None,
        format_value: Callable[[Any], str] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def slider(
        self,
        value: Any = _UNSET,
        *,
        field: Field[T],
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        marks: Mapping[int | float, str] | None = None,
        format_value: Callable[[Any], str] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def slider(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        marks: Mapping[int | float, str] | None = None,
        format_value: Callable[[Any], str] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]: ...

    def slider(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        marks: Mapping[int | float, str] | None = None,
        format_value: Callable[[Any], str] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a slider input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel
                selecting auto-created state.
            field: Optional form field binding used instead of
                ``value``.
            validators: Optional validators applied to the staged
                field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            min: Optional lower bound forwarded to the slider.
            max: Optional upper bound forwarded to the slider.
            step: Optional step forwarded to the slider.
            marks: Optional mapping of numeric positions to labels.
            format_value: Optional callable formatting the readout.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the input.
            required: Optional required marker forwarded to the input.
            cls: Static classes forwarded to the slider.

        Returns:
            The signal bound to the rendered slider.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.slider accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.slider accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.slider 'validators' require a parameter_form block")
        from webcompy.ui import Slider

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=0
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if on_change is not None:
            props["on_change"] = on_change
        if min is not None:
            props["min"] = min
        if max is not None:
            props["max"] = max
        if step is not None:
            props["step"] = step
        if marks is not None:
            props["marks"] = marks
        if format_value is not None:
            props["format_value"] = format_value
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", Slider(cast("Any", props))))
        return cast("Signal[Any]", returned)

    @overload
    def text_input(
        self,
        value: Signal[str],
        *,
        field: Field[str] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[str]: ...

    @overload
    def text_input(
        self,
        value: SignalBase[str],
        *,
        field: Field[str] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[str]: ...

    @overload
    def text_input(
        self,
        value: Signal[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def text_input(
        self,
        value: SignalBase[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def text_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[T],
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def text_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]: ...

    def text_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a text input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel
                selecting auto-created state.
            field: Optional form field binding used instead of
                ``value``.
            validators: Optional validators applied to the staged
                field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            input_type: Optional native input type.
            placeholder: Optional placeholder text.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the input.
            required: Optional required marker forwarded to the input.
            cls: Static classes forwarded to the text input.

        Returns:
            The signal bound to the rendered text input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.text_input accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.text_input accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.text_input 'validators' require a parameter_form block")
        from webcompy.ui import Input

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=""
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if input_type is not None:
            props["input_type"] = input_type
        if placeholder is not None:
            props["placeholder"] = placeholder
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", Input(cast("Any", props))))
        return cast("Signal[Any]", returned)

    @overload
    def input(
        self,
        value: Signal[str],
        *,
        field: Field[str] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[str]: ...

    @overload
    def input(
        self,
        value: SignalBase[str],
        *,
        field: Field[str] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[str]: ...

    @overload
    def input(
        self,
        value: Signal[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def input(
        self,
        value: SignalBase[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[T],
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]: ...

    def input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        input_type: str | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a text input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel
                selecting auto-created state.
            field: Optional form field binding used instead of
                ``value``.
            validators: Optional validators applied to the staged
                field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            input_type: Optional native input type.
            placeholder: Optional placeholder text.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the input.
            required: Optional required marker forwarded to the input.
            cls: Static classes forwarded to the text input.

        Returns:
            The signal bound to the rendered text input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.input accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.input accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.input 'validators' require a parameter_form block")
        return self.text_input(
            value,
            field=field,
            validators=validators,
            name=name,
            input_type=input_type,
            placeholder=placeholder,
            on_change=on_change,
            aria_label=aria_label,
            disabled=disabled,
            required=required,
            cls=cls,
        )

    @overload
    def number_input(
        self,
        value: Signal[float],
        *,
        field: Field[float] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[float]: ...

    @overload
    def number_input(
        self,
        value: Signal[int],
        *,
        field: Field[int] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[int]: ...

    @overload
    def number_input(
        self,
        value: Signal[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def number_input(
        self,
        value: SignalBase[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def number_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[T],
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def number_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]: ...

    def number_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        placeholder: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a numeric input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel
                selecting auto-created state.
            field: Optional form field binding used instead of
                ``value``.
            validators: Optional validators applied to the staged
                field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            min: Optional lower bound forwarded to the numeric input.
            max: Optional upper bound forwarded to the numeric input.
            step: Optional step forwarded to the numeric input.
            placeholder: Optional placeholder text.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the input.
            required: Optional required marker forwarded to the input.
            cls: Static classes forwarded to the numeric input.

        Returns:
            The signal bound to the rendered numeric input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.number_input accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.number_input accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.number_input 'validators' require a parameter_form block")
        from webcompy.ui import NumberInput

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=0
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if min is not None:
            props["min"] = min
        if max is not None:
            props["max"] = max
        if step is not None:
            props["step"] = step
        if placeholder is not None:
            props["placeholder"] = placeholder
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", NumberInput(cast("Any", props))))
        return cast("Signal[Any]", returned)

    @overload
    def toggle(
        self,
        value: Signal[bool],
        *,
        field: Field[bool] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[bool]: ...

    @overload
    def toggle(
        self,
        value: SignalBase[bool],
        *,
        field: Field[bool] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[bool]: ...

    @overload
    def toggle(
        self,
        value: Signal[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def toggle(
        self,
        value: SignalBase[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def toggle(
        self,
        value: Any = _UNSET,
        *,
        field: Field[T],
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def toggle(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]: ...

    def toggle(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a switch toggle and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel
                selecting auto-created state.
            field: Optional form field binding used instead of
                ``value``.
            validators: Optional validators applied to the staged
                field inside a parameter form.
            name: Optional parameter form registration key.
            label: Optional standalone label text.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the input.
            required: Optional required marker forwarded to the input.
            cls: Static classes forwarded to the toggle.

        Returns:
            The signal bound to the rendered toggle.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.toggle accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.toggle accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.toggle 'validators' require a parameter_form block")
        from webcompy.ui import Switch

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=False
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if label is not None:
            props["label"] = label
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", Switch(cast("Any", props))))
        return cast("Signal[Any]", returned)

    @overload
    def checkbox(
        self,
        value: Signal[bool],
        *,
        field: Field[bool] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[bool]: ...

    @overload
    def checkbox(
        self,
        value: SignalBase[bool],
        *,
        field: Field[bool] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[bool]: ...

    @overload
    def checkbox(
        self,
        value: Signal[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def checkbox(
        self,
        value: SignalBase[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def checkbox(
        self,
        value: Any = _UNSET,
        *,
        field: Field[T],
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def checkbox(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]: ...

    def checkbox(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a checkbox input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel
                selecting auto-created state.
            field: Optional form field binding used instead of
                ``value``.
            validators: Optional validators applied to the staged
                field inside a parameter form.
            name: Optional parameter form registration key.
            label: Optional standalone label text.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the input.
            required: Optional required marker forwarded to the input.
            cls: Static classes forwarded to the checkbox.

        Returns:
            The signal bound to the rendered checkbox.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.checkbox accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.checkbox accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.checkbox 'validators' require a parameter_form block")
        from webcompy.ui import Checkbox

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=False
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if label is not None:
            props["label"] = label
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", Checkbox(cast("Any", props))))
        return cast("Signal[Any]", returned)

    @overload
    def combobox(
        self,
        value: Signal[T],
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        options: Sequence[Any] | SignalBase[Any] | None = None,
        multiple: bool | SignalBase[bool] | None = None,
        on_change: Callable[[Any], None] | None = None,
        placeholder: str | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def combobox(
        self,
        value: SignalBase[T],
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        options: Sequence[Any] | SignalBase[Any] | None = None,
        multiple: bool | SignalBase[bool] | None = None,
        on_change: Callable[[Any], None] | None = None,
        placeholder: str | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def combobox(
        self,
        value: Any = _UNSET,
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        options: Sequence[Any] | SignalBase[Any] | None = None,
        multiple: bool | SignalBase[bool] | None = None,
        on_change: Callable[[Any], None] | None = None,
        placeholder: str | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]: ...

    def combobox(
        self,
        value: Any = _UNSET,
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        options: Sequence[Any] | SignalBase[Any] | None = None,
        multiple: bool | SignalBase[bool] | None = None,
        on_change: Callable[[Any], None] | None = None,
        placeholder: str | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a combobox input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel
                selecting auto-created state.
            validators: Optional validators applied to the staged
                field inside a parameter form.
            name: Optional parameter form registration key.
            options: Optional choices forwarded to the combobox.
            multiple: Optional flag or signal selecting multiple values.
            on_change: Optional callback invoked with each new value.
            placeholder: Optional placeholder text.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the input.
            cls: Static classes forwarded to the combobox.

        Returns:
            The signal bound to the rendered combobox.

        Raises:
            WebComPyException: When non-``None`` ``validators`` are
                passed outside a parameter form, or when registration
                inside a parameter form fails.

        """
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.combobox 'validators' require a parameter_form block")
        from webcompy.ui import Combobox

        if isinstance(multiple, SignalBase):
            default_value: Any = [] if bool(_peek_signal_value(multiple)) else ""
        else:
            default_value = [] if multiple else ""
        render_signal, returned, _html_name = self._prepare_raw(
            value=value, validators=validators, name=name, default_value=default_value, supports_name=False
        )
        props: dict[str, Any] = {"value": render_signal}
        if options is not None:
            props["options"] = options
        if multiple is not None:
            props["multiple"] = multiple
        if on_change is not None:
            props["on_change"] = on_change
        if placeholder is not None:
            props["placeholder"] = placeholder
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", Combobox(cast("Any", props))))
        return cast("Signal[Any]", returned)

    @overload
    def range_slider(
        self,
        value: Signal[T],
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        format_value: Callable[[Any], str] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        aria_label_low: str | None = None,
        aria_label_high: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def range_slider(
        self,
        value: SignalBase[T],
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        format_value: Callable[[Any], str] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        aria_label_low: str | None = None,
        aria_label_high: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def range_slider(
        self,
        value: Any = _UNSET,
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        format_value: Callable[[Any], str] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        aria_label_low: str | None = None,
        aria_label_high: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]: ...

    def range_slider(
        self,
        value: Any = _UNSET,
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: int | float | str | SignalBase[Any] | None = None,
        max: int | float | str | SignalBase[Any] | None = None,
        step: int | float | str | SignalBase[Any] | None = None,
        format_value: Callable[[Any], str] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        aria_label_low: str | None = None,
        aria_label_high: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a dual-thumb range slider and return its bound signal.

        Args:
            value: Static pair, caller signal, or omitted sentinel
                selecting auto-created state.
            validators: Optional validators applied to the staged
                field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            min: Optional lower bound forwarded to the range slider.
            max: Optional upper bound forwarded to the range slider.
            step: Optional step forwarded to the range slider.
            format_value: Optional callable formatting the readout.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            aria_label_low: Optional accessible label for the low thumb.
            aria_label_high: Optional accessible label for the high thumb.
            disabled: Optional flag or signal disabling the input.
            cls: Static classes forwarded to the range slider.

        Returns:
            The signal bound to the rendered range slider.

        Raises:
            WebComPyException: When non-``None`` ``validators`` are
                passed outside a parameter form, or when registration
                inside a parameter form fails.

        """
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.range_slider 'validators' require a parameter_form block")
        from webcompy.ui import RangeSlider

        render_signal, returned, html_name = self._prepare_raw(
            value=value, validators=validators, name=name, default_value=(0, 0), supports_name=True
        )
        props: dict[str, Any] = {"value": render_signal}
        if html_name is not None:
            props["name"] = html_name
        if min is not None:
            props["min"] = min
        if max is not None:
            props["max"] = max
        if step is not None:
            props["step"] = step
        if format_value is not None:
            props["format_value"] = format_value
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if aria_label_low is not None:
            props["aria_label_low"] = aria_label_low
        if aria_label_high is not None:
            props["aria_label_high"] = aria_label_high
        if disabled is not None:
            props["disabled"] = disabled
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", RangeSlider(cast("Any", props))))
        return cast("Signal[Any]", returned)

    @overload
    def code_input(
        self,
        value: Signal[str],
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        language: str | None = None,
        indent: str | None = None,
        line_numbers: bool | None = None,
        rows: int | None = None,
        placeholder: str | None = None,
        readonly: bool | SignalBase[bool] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[str]: ...

    @overload
    def code_input(
        self,
        value: SignalBase[str],
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        language: str | None = None,
        indent: str | None = None,
        line_numbers: bool | None = None,
        rows: int | None = None,
        placeholder: str | None = None,
        readonly: bool | SignalBase[bool] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[str]: ...

    @overload
    def code_input(
        self,
        value: Signal[T],
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        language: str | None = None,
        indent: str | None = None,
        line_numbers: bool | None = None,
        rows: int | None = None,
        placeholder: str | None = None,
        readonly: bool | SignalBase[bool] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def code_input(
        self,
        value: SignalBase[T],
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        language: str | None = None,
        indent: str | None = None,
        line_numbers: bool | None = None,
        rows: int | None = None,
        placeholder: str | None = None,
        readonly: bool | SignalBase[bool] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def code_input(
        self,
        value: Any = _UNSET,
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        language: str | None = None,
        indent: str | None = None,
        line_numbers: bool | None = None,
        rows: int | None = None,
        placeholder: str | None = None,
        readonly: bool | SignalBase[bool] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]: ...

    def code_input(
        self,
        value: Any = _UNSET,
        *,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        language: str | None = None,
        indent: str | None = None,
        line_numbers: bool | None = None,
        rows: int | None = None,
        placeholder: str | None = None,
        readonly: bool | SignalBase[bool] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a code input and return its bound signal.

        Args:
            value: Static text, caller signal, or omitted sentinel
                selecting auto-created state.
            validators: Optional validators applied to the staged
                field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            language: Optional language label forwarded to the editor.
            indent: Optional indentation unit forwarded to the editor.
            line_numbers: Optional flag showing line numbers.
            rows: Optional visible row count forwarded to the editor.
            placeholder: Optional placeholder text.
            readonly: Optional flag or signal marking the editor read-only.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the input.
            cls: Static classes forwarded to the code input.

        Returns:
            The signal bound to the rendered code input.

        Raises:
            WebComPyException: When non-``None`` ``validators`` are
                passed outside a parameter form, or when registration
                inside a parameter form fails.

        """
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.code_input 'validators' require a parameter_form block")
        from webcompy.ui import CodeInput

        render_signal, returned, html_name = self._prepare_raw(
            value=value, validators=validators, name=name, default_value="", supports_name=True
        )
        props: dict[str, Any] = {"value": render_signal}
        if html_name is not None:
            props["name"] = html_name
        if language is not None:
            props["language"] = language
        if indent is not None:
            props["indent"] = indent
        if line_numbers is not None:
            props["line_numbers"] = line_numbers
        if rows is not None:
            props["rows"] = rows
        if placeholder is not None:
            props["placeholder"] = placeholder
        if readonly is not None:
            props["readonly"] = readonly
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", CodeInput(cast("Any", props))))
        return cast("Signal[Any]", returned)

    @overload
    def data_editor(
        self,
        value: Signal[list[dict[str, Any]]],
        *,
        field: Field[list[dict[str, Any]]] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        columns: Sequence[Any] | None = None,
        max_rows: int | None = None,
        on_change: Callable[[list[dict[str, Any]]], None] | None = None,
        on_diff: Callable[[dict[str, Any]], None] | None = None,
        row_key: str | Callable[[dict[str, Any]], Any] | None = None,
        num_rows: str | None = None,
        reset_token: SignalBase[Any] | None = None,
        cls: ClassValue = None,
    ) -> Signal[list[dict[str, Any]]]: ...

    @overload
    def data_editor(
        self,
        value: Signal[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        columns: Sequence[Any] | None = None,
        max_rows: int | None = None,
        on_change: Callable[[list[dict[str, Any]]], None] | None = None,
        on_diff: Callable[[dict[str, Any]], None] | None = None,
        row_key: str | Callable[[dict[str, Any]], Any] | None = None,
        num_rows: str | None = None,
        reset_token: SignalBase[Any] | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def data_editor(
        self,
        value: SignalBase[T],
        *,
        field: Field[T] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        columns: Sequence[Any] | None = None,
        max_rows: int | None = None,
        on_change: Callable[[list[dict[str, Any]]], None] | None = None,
        on_diff: Callable[[dict[str, Any]], None] | None = None,
        row_key: str | Callable[[dict[str, Any]], Any] | None = None,
        num_rows: str | None = None,
        reset_token: SignalBase[Any] | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def data_editor(
        self,
        value: Any = _UNSET,
        *,
        field: Field[T],
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        columns: Sequence[Any] | None = None,
        max_rows: int | None = None,
        on_change: Callable[[list[dict[str, Any]]], None] | None = None,
        on_diff: Callable[[dict[str, Any]], None] | None = None,
        row_key: str | Callable[[dict[str, Any]], Any] | None = None,
        num_rows: str | None = None,
        reset_token: SignalBase[Any] | None = None,
        cls: ClassValue = None,
    ) -> Signal[T]: ...

    @overload
    def data_editor(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        columns: Sequence[Any] | None = None,
        max_rows: int | None = None,
        on_change: Callable[[list[dict[str, Any]]], None] | None = None,
        on_diff: Callable[[dict[str, Any]], None] | None = None,
        row_key: str | Callable[[dict[str, Any]], Any] | None = None,
        num_rows: str | None = None,
        reset_token: SignalBase[Any] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]: ...

    def data_editor(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        columns: Sequence[Any] | None = None,
        max_rows: int | None = None,
        on_change: Callable[[list[dict[str, Any]]], None] | None = None,
        on_diff: Callable[[dict[str, Any]], None] | None = None,
        row_key: str | Callable[[dict[str, Any]], Any] | None = None,
        num_rows: str | None = None,
        reset_token: SignalBase[Any] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a data editor and return its bound rows signal.

        Inside a parameter form the editor always edits a staged draft
        field so invalid cells block Apply and Reset clears them.
        Outside a parameter form, a ``field`` binding returns the
        field value signal, a signal binding returns that signal, and
        static or omitted values allocate a fresh rows signal.
        Non-signal values are normalized into rows, and values that
        cannot be normalized raise ``TypeError``.

        Args:
            value: Static rows, caller signal or query result, or the
                omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of
                ``value``.
            validators: Optional validators applied to the staged
                field inside a parameter form.
            name: Optional parameter form registration key.
            columns: Optional column configurations for the editor.
            max_rows: Optional non-negative limit on materialized rows.
            on_change: Optional callback invoked with edited rows.
            on_diff: Optional callback invoked with each cell diff.
            row_key: Optional stable row key or key extractor.
            num_rows: Optional row capacity mode forwarded to the editor.
            reset_token: Optional signal whose changes reset the editor.
            cls: Static classes forwarded to the data editor.

        Returns:
            The signal bound to the rendered data editor rows.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                when a query result or an invalid external signal or
                field is used inside a parameter form, or when
                registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.data_editor accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.data_editor accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.data_editor 'validators' require a parameter_form block")
        from webcompy.ui import DataEditor

        props: dict[str, Any] = {}
        use_sync_creator = False
        if self._active_form_context is not None:
            returned = self._prepare_data_editor_inside_form(
                value=value,
                field=field,
                validators=validators,
                name=name,
                max_rows=max_rows,
            )
            props["field"] = returned[1]
            returned_signal = returned[0]
            if columns is None and returned[2] is not None:
                props["_initial_schema_columns"] = returned[2]
            if on_change is not None:
                props["on_change"] = on_change
        else:
            returned_signal, use_sync_creator = self._prepare_data_editor_outside_form(
                value=value,
                field=field,
                props=props,
                on_change=on_change,
                max_rows=max_rows,
                explicit_columns=columns,
            )
        if columns is not None:
            props["columns"] = columns
        if max_rows is not None:
            props["max_rows"] = max_rows
        if on_diff is not None:
            props["on_diff"] = on_diff
        if row_key is not None:
            props["row_key"] = row_key
        if num_rows is not None:
            props["num_rows"] = num_rows
        if reset_token is not None:
            props["reset_token"] = reset_token
        if cls is not None:
            props["cls"] = cls
        if self._active_form_context is None and use_sync_creator:
            from webcompy.ui.components._data_editor import _create_data_editor_with_sync

            mirrored_sig = cast("Signal[list[dict[str, Any]]]", returned_signal)

            def _sync_mirrored(rows: list[dict[str, Any]]) -> None:
                mirrored_sig.set_value(rows)

            node = _create_data_editor_with_sync(
                cast("Any", props),
                on_rows_sync=_sync_mirrored,
            )
            self._collect(node)
        else:
            self._collect(cast("ElementAbstract", DataEditor(cast("Any", props))))
        return cast("Signal[Any]", returned_signal)

    def heading(
        self,
        content: Any = None,
        *,
        level: int | SignalBase[Any] | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a heading and mount it into the collector.

        Args:
            content: Heading text rendered inside the default slot.
            level: Heading level (for example, ``1`` through ``6``).
            cls: Additional CSS classes applied to the heading.

        """
        from webcompy.ui import Heading

        props: dict[str, Any] = {}
        if level is not None:
            props["level"] = level
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if content is not None:
            slots["default"] = _slot_generator(content)
        self._collect_component(Heading, props, slots if slots else None)

    def text(
        self,
        content: Any = None,
        *,
        variant: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render body text and mount it into the collector.

        Args:
            content: Text content rendered inside the default slot.
            variant: Typography variant (``body``, ``muted``, or ``caption``).
            cls: Additional CSS classes applied to the text element.

        """
        from webcompy.ui import Text

        props: dict[str, Any] = {}
        if variant is not None:
            props["variant"] = variant
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if content is not None:
            slots["default"] = _slot_generator(content)
        self._collect_component(Text, props, slots if slots else None)

    def code(
        self,
        content: Any = None,
        *,
        cls: ClassValue = None,
    ) -> None:
        """Render inline code and mount it into the collector.

        Args:
            content: Code text rendered inside the default slot.
            cls: Additional CSS classes applied to the code element.

        """
        from webcompy.ui import Code

        props: dict[str, Any] = {}
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if content is not None:
            slots["default"] = _slot_generator(content)
        self._collect_component(Code, props, slots if slots else None)

    def markdown(
        self,
        content: Any = None,
        *,
        cls: ClassValue = None,
    ) -> None:
        """Render markdown content and mount it into the collector.

        Args:
            content: Markdown source forwarded to the markdown component.
            cls: Additional CSS classes applied to the markdown container.

        """
        from webcompy.ui import Markdown

        props: dict[str, Any] = {}
        if content is not None:
            props["content"] = content
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Markdown, props)

    def math(
        self,
        latex: Any = None,
        *,
        display: bool | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render mathematical notation and mount it into the collector.

        Args:
            latex: LaTeX source forwarded to the math component.
            display: Whether to render the expression in display (block) mode instead of inline.
            cls: Additional CSS classes applied to the math element.

        """
        from webcompy.ui import Math

        props: dict[str, Any] = {}
        if latex is not None:
            props["latex"] = latex
        if display is not None:
            props["display"] = display
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Math, props)

    def figure(
        self,
        src: Any = None,
        *,
        alt: str | None = None,
        mime_type: str | None = None,
        dpi: int | None = None,
        close_figure: bool | None = None,
        caption: Any = None,
        loading: str | None = None,
        zoomable: bool | None = None,
        downloadable: bool | None = None,
        filename: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a figure and mount it into the collector.

        Args:
            src: Image URL, raw bytes, Matplotlib figure/axes, PIL image, or
                reactive signal.
            alt: Alternative text describing the image.
            mime_type: MIME type used when ``src`` provides binary bytes or
                coerced figure output.
            dpi: Optional resolution forwarded to Matplotlib ``savefig``.
            close_figure: Whether to close a Matplotlib figure via an already
                loaded ``matplotlib.pyplot`` module after rendering.
            caption: Optional caption displayed beneath the image.
            loading: Whether to show a loading overlay while the image is loading.
            zoomable: Whether clicking the image opens a zoomed modal view.
            downloadable: Whether to show a download action for the image.
            filename: Suggested filename used when downloading the image.
            cls: Additional CSS classes applied to the figure.

        """
        from webcompy.ui import Figure

        props: dict[str, Any] = {}
        if src is not None:
            props["src"] = src
        if alt is not None:
            props["alt"] = alt
        if mime_type is not None:
            props["mime_type"] = mime_type
        if dpi is not None:
            props["dpi"] = dpi
        if close_figure is not None:
            props["close_figure"] = close_figure
        if caption is not None:
            props["caption"] = caption
        if loading is not None:
            props["loading"] = loading
        if zoomable is not None:
            props["zoomable"] = zoomable
        if downloadable is not None:
            props["downloadable"] = downloadable
        if filename is not None:
            props["filename"] = filename
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Figure, props)

    def json_viewer(
        self,
        data: Any = None,
        *,
        expand_depth: int | None = None,
        copyable: bool | None = None,
        root_name: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render structured data as a tree and mount it into the collector.

        Args:
            data: JSON-compatible value or signal to display as a collapsible tree.
            expand_depth: Initial nesting depth expanded by default.
            copyable: Whether to show copy actions for values and nodes.
            root_name: Optional label displayed for the root node.
            cls: Additional CSS classes applied to the JSON viewer.

        """
        from webcompy.ui import JsonViewer

        props: dict[str, Any] = {}
        if data is not None:
            props["data"] = data
        if expand_depth is not None:
            props["expand_depth"] = expand_depth
        if copyable is not None:
            props["copyable"] = copyable
        if root_name is not None:
            props["root_name"] = root_name
        if cls is not None:
            props["cls"] = cls
        self._collect_component(JsonViewer, props)

    def status_box(
        self,
        label: Any = None,
        *,
        state: str | None = None,
        expanded: bool | SignalBase[bool] | None = None,
        steps: Any = None,
        on_toggle: Callable[[Any], None] | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a titled status region and mount it into the collector.

        Args:
            label: Header label describing the status region.
            state: Current status state (``running``, ``complete``, or ``error``).
            expanded: Whether the status details start expanded or follow a boolean signal.
            steps: Optional sequence of step strings or mappings shown inside the box.
            on_toggle: Callback invoked with the new expanded state when toggled.
            cls: Additional CSS classes applied to the status box.

        """
        from webcompy.ui import StatusBox

        props: dict[str, Any] = {}
        if label is not None:
            props["label"] = label
        if state is not None:
            props["state"] = state
        if expanded is not None:
            props["expanded"] = expanded
        if steps is not None:
            props["steps"] = steps
        if on_toggle is not None:
            props["on_toggle"] = on_toggle
        if cls is not None:
            props["cls"] = cls
        self._collect_component(StatusBox, props)

    def badge(
        self,
        content: Any = None,
        *,
        variant: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a badge and mount it into the collector.

        Args:
            content: Badge label rendered inside the default slot.
            variant: Visual style variant for the badge.
            cls: Additional CSS classes applied to the badge.

        """
        from webcompy.ui import Badge

        props: dict[str, Any] = {}
        if variant is not None:
            props["variant"] = variant
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if content is not None:
            slots["default"] = _slot_generator(content)
        self._collect_component(Badge, props, slots if slots else None)

    def alert(
        self,
        content: Any = None,
        *,
        variant: str | None = None,
        dismissable: bool | None = None,
        on_dismiss: Callable[[], None] | None = None,
        dismiss_label: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render an alert and mount it into the collector.

        Args:
            content: Alert message rendered inside the default slot.
            variant: Visual style variant indicating alert severity.
            dismissable: Whether the alert renders a dismiss button.
            on_dismiss: Callback invoked when the alert is dismissed.
            dismiss_label: Accessible label for the dismiss button.
            cls: Additional CSS classes applied to the alert.

        """
        from webcompy.ui import Alert

        props: dict[str, Any] = {}
        if variant is not None:
            props["variant"] = variant
        if dismissable is not None:
            props["dismissable"] = dismissable
        if on_dismiss is not None:
            props["on_dismiss"] = on_dismiss
        if dismiss_label is not None:
            props["dismiss_label"] = dismiss_label
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if content is not None:
            slots["default"] = _slot_generator(content)
        self._collect_component(Alert, props, slots if slots else None)

    def progress(
        self,
        value: Any = None,
        *,
        min: Any = None,
        max: Any = None,
        indeterminate: bool | None = None,
        aria_label: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a progress indicator and mount it into the collector.

        Args:
            value: Current progress value or numeric signal.
            min: Minimum bound of the progress range.
            max: Maximum bound of the progress range.
            indeterminate: Whether to display an indeterminate loading animation.
            aria_label: Optional accessible label.
            cls: Additional CSS classes applied to the progress bar.

        """
        from webcompy.ui import Progress

        props: dict[str, Any] = {}
        if value is not None:
            props["value"] = value
        if min is not None:
            props["min"] = min
        if max is not None:
            props["max"] = max
        if indeterminate is not None:
            props["indeterminate"] = indeterminate
        if aria_label is not None:
            props["aria_label"] = aria_label
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Progress, props)

    def spinner(
        self,
        label: Any = None,
        *,
        aria_label: str | None = None,
        size: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a spinner and mount it into the collector.

        Args:
            label: Visible status text displayed alongside the spinner.
            aria_label: Optional accessible label.
            size: Spinner size (``sm``, ``md``, or ``lg``).
            cls: Additional CSS classes applied to the spinner.

        """
        from webcompy.ui import Spinner

        props: dict[str, Any] = {}
        if label is not None:
            props["label"] = label
        if aria_label is not None:
            props["aria_label"] = aria_label
        if size is not None:
            props["size"] = size
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Spinner, props)

    def skeleton(
        self,
        shape: Any = None,
        *,
        width: Any = None,
        height: Any = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a skeleton placeholder and mount it into the collector.

        Args:
            shape: Placeholder shape (such as text, circle, or rectangle).
            width: CSS width of the skeleton placeholder.
            height: CSS height of the skeleton placeholder.
            cls: Additional CSS classes applied to the skeleton.

        """
        from webcompy.ui import Skeleton

        props: dict[str, Any] = {}
        if shape is not None:
            props["shape"] = shape
        if width is not None:
            props["width"] = width
        if height is not None:
            props["height"] = height
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Skeleton, props)

    def divider(
        self,
        orientation: Any = None,
        *,
        cls: ClassValue = None,
    ) -> None:
        """Render a divider and mount it into the collector.

        Args:
            orientation: Layout orientation (``horizontal`` or ``vertical``).
            cls: Additional CSS classes applied to the divider.

        """
        from webcompy.ui import Divider

        props: dict[str, Any] = {}
        if orientation is not None:
            props["orientation"] = orientation
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Divider, props)

    def kbd(
        self,
        content: Any = None,
        *,
        cls: ClassValue = None,
    ) -> None:
        """Render a keyboard key hint and mount it into the collector.

        Args:
            content: Key label rendered inside the keyboard hint.
            cls: Additional CSS classes applied to the key hint.

        """
        from webcompy.ui import Kbd

        props: dict[str, Any] = {}
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if content is not None:
            slots["default"] = _slot_generator(content)
        self._collect_component(Kbd, props, slots if slots else None)

    def avatar(
        self,
        src: Any = None,
        *,
        name: str | None = None,
        alt: str | None = None,
        size: Any = None,
        cls: ClassValue = None,
    ) -> None:
        """Render an avatar and mount it into the collector.

        Args:
            src: Image source URL for the avatar.
            name: Optional display or fallback name forwarded to the avatar component.
            alt: Alternative text for the avatar image.
            size: Avatar size (``sm``, ``md``, or ``lg``).
            cls: Additional CSS classes applied to the avatar.

        """
        from webcompy.ui import Avatar

        props: dict[str, Any] = {}
        if src is not None:
            props["src"] = src
        if name is not None:
            props["name"] = name
        if alt is not None:
            props["alt"] = alt
        if size is not None:
            props["size"] = size
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Avatar, props)

    def button(
        self,
        label: Any = None,
        *,
        variant: str | None = None,
        size: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        loading: bool | None = None,
        on_click: Callable[[Any], None] | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a button whose label enters the default slot.

        Args:
            label: Button text rendered inside the default slot.
            variant: Visual style variant (``primary``, ``secondary``, ``ghost``, or ``danger``).
            size: Button size (``sm``, ``md``, or ``lg``).
            disabled: Optional flag or signal disabling the component.
            loading: Whether to show a loading state on the button.
            on_click: Optional callback invoked when the control is clicked.
            cls: Additional CSS classes applied to the button.

        """
        from webcompy.ui import Button

        props: dict[str, Any] = {}
        if variant is not None:
            props["variant"] = variant
        if size is not None:
            props["size"] = size
        if disabled is not None:
            props["disabled"] = disabled
        if loading is not None:
            props["loading"] = loading
        if on_click is not None:
            props["on_click"] = on_click
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if label is not None:
            slots["default"] = _slot_generator(label)
        self._collect_component(Button, props, slots if slots else None)

    def icon_button(
        self,
        content: Any = None,
        *,
        aria_label: str | None = None,
        variant: str | None = None,
        size: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        loading: bool | None = None,
        on_click: Callable[[Any], None] | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render an icon button and mount it into the collector.

        Args:
            content: Icon content rendered inside the button's default slot.
            aria_label: Optional accessible label.
            variant: Visual style variant (``primary``, ``secondary``, ``ghost``, or ``danger``).
            size: Button size (``sm``, ``md``, or ``lg``).
            disabled: Optional flag or signal disabling the component.
            loading: Whether to show a loading state on the button.
            on_click: Optional callback invoked when the control is clicked.
            cls: Additional CSS classes applied to the icon button.

        """
        from webcompy.ui import IconButton

        props: dict[str, Any] = {}
        if aria_label is not None:
            props["aria_label"] = aria_label
        if variant is not None:
            props["variant"] = variant
        if size is not None:
            props["size"] = size
        if disabled is not None:
            props["disabled"] = disabled
        if loading is not None:
            props["loading"] = loading
        if on_click is not None:
            props["on_click"] = on_click
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if content is not None:
            slots["default"] = _slot_generator(content)
        self._collect_component(IconButton, props, slots if slots else None)

    def stat(
        self,
        label: Any = None,
        value: Any = None,
        *,
        delta: Any = None,
        delta_label: str | None = None,
        inverse: bool | None = None,
        sparkline: Any = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a statistic summary and mount it into the collector.

        Args:
            label: Label describing the statistic.
            value: Displayed statistic value or signal.
            delta: Optional numeric change indicator.
            delta_label: Optional descriptive label accompanying ``delta``.
            inverse: Whether to invert positive/negative delta styling.
            sparkline: Optional sequence of numeric values rendered as a sparkline.
            cls: Additional CSS classes applied to the stat block.

        """
        from webcompy.ui import Stat

        props: dict[str, Any] = {}
        if label is not None:
            props["label"] = label
        if value is not None:
            props["value"] = value
        if delta is not None:
            props["delta"] = delta
        if delta_label is not None:
            props["delta_label"] = delta_label
        if inverse is not None:
            props["inverse"] = inverse
        if sparkline is not None:
            props["sparkline"] = sparkline
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Stat, props)

    def metric(
        self,
        label: Any = None,
        value: Any = None,
        *,
        delta: Any = None,
        delta_label: str | None = None,
        inverse: bool | None = None,
        sparkline: Any = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a statistic summary as a Streamlit-style metric alias.

        Args:
            label: Label describing the metric.
            value: Displayed metric value or signal.
            delta: Optional numeric change indicator.
            delta_label: Optional descriptive label accompanying ``delta``.
            inverse: Whether to invert positive/negative delta styling.
            sparkline: Optional sequence of numeric values rendered as a sparkline.
            cls: Additional CSS classes applied to the metric block.

        """
        self.stat(
            label,
            value,
            delta=delta,
            delta_label=delta_label,
            inverse=inverse,
            sparkline=sparkline,
            cls=cls,
        )

    def key_value(
        self,
        items: Any = None,
        *,
        copyable: bool | None = None,
        layout: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render key-value pairs and mount them into the collector.

        Args:
            items: Mapping or sequence of ``(key, value)`` pairs to display.
            copyable: Whether values include a copy button.
            layout: Layout style for displaying key-value pairs.
            cls: Additional CSS classes applied to the key-value list.

        """
        from webcompy.ui import KeyValue

        props: dict[str, Any] = {}
        if items is not None:
            props["items"] = items
        if copyable is not None:
            props["copyable"] = copyable
        if layout is not None:
            props["layout"] = layout
        if cls is not None:
            props["cls"] = cls
        self._collect_component(KeyValue, props)

    def empty_state(
        self,
        title: Any = None,
        *,
        description: Any = None,
        cls: ClassValue = None,
    ) -> None:
        """Render an empty-state message and mount it into the collector.

        Args:
            title: Primary heading shown in the empty state.
            description: Supporting description explaining the empty state.
            cls: Additional CSS classes applied to the empty state.

        """
        from webcompy.ui import EmptyState

        props: dict[str, Any] = {}
        if title is not None:
            props["title"] = title
        if description is not None:
            props["description"] = description
        if cls is not None:
            props["cls"] = cls
        self._collect_component(EmptyState, props)

    def chip(
        self,
        label: Any = None,
        *,
        removable: bool | None = None,
        on_remove: Callable[[], None] | None = None,
        variant: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        remove_label: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a chip and mount it into the collector.

        Args:
            label: Text label displayed inside the chip.
            removable: Whether the chip renders a remove button.
            on_remove: Callback invoked when the remove button is clicked.
            variant: Visual style variant for the chip.
            disabled: Optional flag or signal disabling the component.
            remove_label: Accessible label for the remove button.
            cls: Additional CSS classes applied to the chip.

        """
        from webcompy.ui import Chip

        props: dict[str, Any] = {}
        if label is not None:
            props["label"] = label
        if removable is not None:
            props["removable"] = removable
        if on_remove is not None:
            props["on_remove"] = on_remove
        if variant is not None:
            props["variant"] = variant
        if disabled is not None:
            props["disabled"] = disabled
        if remove_label is not None:
            props["remove_label"] = remove_label
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Chip, props)

    def pagination(
        self,
        page: Any = None,
        *,
        total_pages: int | SignalBase[Any] | None = None,
        on_page_change: Callable[[Any], None] | None = None,
        sibling_count: int | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render pagination controls and mount them into the collector.

        Args:
            page: Current 1-based page number or signal.
            total_pages: Total number of available pages.
            on_page_change: Callback invoked with the newly selected page number.
            sibling_count: Number of page buttons shown adjacent to the active page.
            cls: Additional CSS classes applied to the pagination control.

        """
        from webcompy.ui import Pagination

        props: dict[str, Any] = {}
        if page is not None:
            props["page"] = page
        if total_pages is not None:
            props["total_pages"] = total_pages
        if on_page_change is not None:
            props["on_page_change"] = on_page_change
        if sibling_count is not None:
            props["sibling_count"] = sibling_count
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Pagination, props)

    def link_button(
        self,
        label: Any = None,
        href: Any = None,
        *,
        external: bool | None = None,
        target: Any = None,
        rel: Any = None,
        disabled: bool | SignalBase[bool] | None = None,
        aria_label: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a link button carrying the label in its default slot.

        Args:
            label: Link text rendered inside the default slot.
            href: Link target forwarded to the link button.
            external: Whether to treat the destination as an external link.
            target: HTML ``target`` attribute (for example, ``_blank``).
            rel: HTML ``rel`` attribute applied to the anchor element.
            disabled: Optional flag or signal disabling the component.
            aria_label: Optional accessible label.
            cls: Additional CSS classes applied to the link button.

        """
        from webcompy.ui import LinkButton

        props: dict[str, Any] = {}
        if href is not None:
            props["href"] = href
        if external is not None:
            props["external"] = external
        if target is not None:
            props["target"] = target
        if rel is not None:
            props["rel"] = rel
        if disabled is not None:
            props["disabled"] = disabled
        if aria_label is not None:
            props["aria_label"] = aria_label
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if label is not None:
            slots["default"] = _slot_generator(label)
        self._collect_component(LinkButton, props, slots if slots else None)

    def theme_switch(
        self,
        mode: Any = None,
        *,
        aria_label: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a theme switch and mount it into the collector.

        Args:
            mode: Switch behavior (``toggle`` or ``cycle``).
            aria_label: Optional accessible label.
            cls: Additional CSS classes applied to the theme switch.

        """
        from webcompy.ui import ThemeSwitch

        props: dict[str, Any] = {}
        if mode is not None:
            props["mode"] = mode
        if aria_label is not None:
            props["aria_label"] = aria_label
        if cls is not None:
            props["cls"] = cls
        self._collect_component(ThemeSwitch, props)

    def card(
        self,
        *,
        cls: ClassValue = None,
        cls_header: ClassValue = None,
        cls_body: ClassValue = None,
        cls_footer: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect children into a card container.

        Args:
            cls: Additional CSS classes applied to the card root.
            cls_header: CSS classes applied to the header region.
            cls_body: CSS classes applied to the body region.
            cls_footer: CSS classes applied to the footer region.

        Returns:
            A context manager collecting the enclosed children into the component.

        """
        from webcompy.ui import Card

        props: dict[str, Any] = {}
        if cls is not None:
            props["cls"] = cls
        if cls_header is not None:
            props["cls_header"] = cls_header
        if cls_body is not None:
            props["cls_body"] = cls_body
        if cls_footer is not None:
            props["cls_footer"] = cls_footer
        return self._make_container_context(Card, props)

    def stack(
        self,
        *,
        direction: str | None = None,
        gap: Any = None,
        align: str | None = None,
        justify: str | None = None,
        cls: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect children into a stack container.

        Args:
            direction: Flex direction (``vertical`` or ``horizontal``).
            gap: CSS gap value between stacked children.
            align: CSS ``align-items`` value for children.
            justify: CSS ``justify-content`` value for children.
            cls: Additional CSS classes applied to the stack container.

        Returns:
            A context manager collecting the enclosed children into the component.

        """
        from webcompy.ui import Stack

        props: dict[str, Any] = {}
        if direction is not None:
            props["direction"] = direction
        if gap is not None:
            props["gap"] = gap
        if align is not None:
            props["align"] = align
        if justify is not None:
            props["justify"] = justify
        if cls is not None:
            props["cls"] = cls
        return self._make_container_context(Stack, props)

    def container(
        self,
        *,
        size: str | None = None,
        cls: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect children into a container.

        Args:
            size: Maximum width preset (``sm``, ``md``, ``lg``, ``xl``, or ``full``).
            cls: Additional CSS classes applied to the container.

        Returns:
            A context manager collecting the enclosed children into the component.

        """
        from webcompy.ui import Container

        props: dict[str, Any] = {}
        if size is not None:
            props["size"] = size
        if cls is not None:
            props["cls"] = cls
        return self._make_container_context(Container, props)

    def sidebar(
        self,
        *,
        collapsed: bool | SignalBase[bool] | None = None,
        on_toggle: Callable[[Any], None] | None = None,
        drawer_mode: bool | None = None,
        aria_label: str | None = None,
        cls: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect children into a sidebar container.

        Args:
            collapsed: Whether the sidebar starts collapsed or follows a boolean signal.
            on_toggle: Callback invoked with the new collapsed state when toggled.
            drawer_mode: Whether the sidebar renders in drawer mode.
            aria_label: Optional accessible label.
            cls: Additional CSS classes applied to the sidebar.

        Returns:
            A context manager collecting the enclosed children into the component.

        """
        from webcompy.ui import Sidebar

        props: dict[str, Any] = {}
        if collapsed is not None:
            props["collapsed"] = collapsed
        if on_toggle is not None:
            props["on_toggle"] = on_toggle
        if drawer_mode is not None:
            props["drawer_mode"] = drawer_mode
        if aria_label is not None:
            props["aria_label"] = aria_label
        if cls is not None:
            props["cls"] = cls
        return self._make_container_context(Sidebar, props)

    def app_shell(
        self,
        *,
        cls: ClassValue = None,
        cls_header: ClassValue = None,
        cls_sidebar: ClassValue = None,
        cls_main: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect children into the main region of an application shell.

        Args:
            cls: Additional CSS classes applied to the app shell root.
            cls_header: CSS classes applied to the header region.
            cls_sidebar: CSS classes applied to the sidebar region.
            cls_main: CSS classes applied to the main content region.

        Returns:
            A context manager collecting the enclosed children into the component.

        """
        from webcompy.ui import AppShell

        props: dict[str, Any] = {}
        if cls is not None:
            props["cls"] = cls
        if cls_header is not None:
            props["cls_header"] = cls_header
        if cls_sidebar is not None:
            props["cls_sidebar"] = cls_sidebar
        if cls_main is not None:
            props["cls_main"] = cls_main
        return self._make_container_context(AppShell, props, slot_name="main")

    def expander(
        self,
        label: Any = None,
        *,
        open: bool | SignalBase[bool] | None = None,
        on_toggle: Callable[[Any], None] | None = None,
        animated: bool | None = None,
        cls: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect children into a collapsible expander region.

        Args:
            label: Expander trigger label forwarded to the collapse component.
            open: Whether the expander starts open or follows a boolean signal.
            on_toggle: Callback invoked with the new open state when toggled.
            animated: Whether expand and collapse transitions are animated.
            cls: Additional CSS classes applied to the expander.

        Returns:
            A context manager collecting the enclosed children into the component.

        """
        from webcompy.ui import Collapse

        props: dict[str, Any] = {}
        if open is not None:
            props["open"] = open
        if on_toggle is not None:
            props["on_toggle"] = on_toggle
        if animated is not None:
            props["animated"] = animated
        if cls is not None:
            props["cls"] = cls
        extra_slots: dict[str, Callable[[], Any]] = {}
        if label is not None:
            extra_slots["trigger"] = _slot_generator(label)
        return self._make_container_context(Collapse, props, extra_slots=extra_slots if extra_slots else None)

    def grid(
        self,
        columns: int = 2,
        *,
        gap: Any = None,
        cls: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect children into a grid container.

        Args:
            columns: Number of columns in the grid layout.
            gap: CSS gap value between grid cells.
            cls: Additional CSS classes applied to the grid container.

        Returns:
            A context manager collecting the enclosed children into the component.

        """
        from webcompy.ui import Grid

        props: dict[str, Any] = {}
        if columns is not None:
            props["columns"] = columns
        if gap is not None:
            props["gap"] = gap
        if cls is not None:
            props["cls"] = cls
        return self._make_container_context(Grid, props)

    def chat_thread(
        self,
        *,
        bottom_threshold: Any = None,
        aria_label: str | None = None,
        jump_label: str | None = None,
        auto_scroll: bool | None = None,
        scroll_trigger: Any = None,
        cls: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect chat messages into a thread container.

        Args:
            bottom_threshold: Pixel distance from the bottom considered scrolled to the latest message.
            aria_label: Optional accessible label.
            jump_label: Label text for the jump-to-bottom button.
            auto_scroll: Whether to scroll automatically when new content arrives near the bottom.
            scroll_trigger: Signal whose updates trigger an auto-scroll check.
            cls: Additional CSS classes applied to the chat thread.

        Returns:
            A context manager collecting the enclosed children into the component.

        """
        from webcompy.ui import ChatThread

        props: dict[str, Any] = {}
        if bottom_threshold is not None:
            props["bottom_threshold"] = bottom_threshold
        if aria_label is not None:
            props["aria_label"] = aria_label
        if jump_label is not None:
            props["jump_label"] = jump_label
        if auto_scroll is not None:
            props["auto_scroll"] = auto_scroll
        if scroll_trigger is not None:
            props["scroll_trigger"] = scroll_trigger
        if cls is not None:
            props["cls"] = cls
        return self._make_container_context(ChatThread, props)

    def modal(
        self,
        *,
        open: bool | SignalBase[bool] | None = None,
        aria_label: str | None = None,
        aria_labelledby: str | None = None,
        cls: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect children into a modal overlay.

        Args:
            open: Whether the modal is open or follows a boolean signal.
            aria_label: Optional accessible label.
            aria_labelledby: ID of the element that labels this modal for assistive technologies.
            cls: Additional CSS classes applied to the modal.

        Returns:
            A context manager collecting the enclosed children into the component.

        """
        from webcompy.ui import Modal

        props: dict[str, Any] = {}
        if open is not None:
            props["open"] = open
        if aria_label is not None:
            props["aria_label"] = aria_label
        if aria_labelledby is not None:
            props["aria_labelledby"] = aria_labelledby
        if cls is not None:
            props["cls"] = cls
        return self._make_container_context(Modal, props)

    def drawer(
        self,
        *,
        open: bool | SignalBase[bool] | None = None,
        aria_label: str | None = None,
        aria_labelledby: str | None = None,
        cls: ClassValue = None,
    ) -> AbstractContextManager[None]:
        """Collect children into a drawer overlay.

        Args:
            open: Whether the drawer is open or follows a boolean signal.
            aria_label: Optional accessible label.
            aria_labelledby: ID of the element that labels this drawer for assistive technologies.
            cls: Additional CSS classes applied to the drawer.

        Returns:
            A context manager collecting the enclosed children into the component.

        """
        from webcompy.ui import Drawer

        props: dict[str, Any] = {}
        if open is not None:
            props["open"] = open
        if aria_label is not None:
            props["aria_label"] = aria_label
        if aria_labelledby is not None:
            props["aria_labelledby"] = aria_labelledby
        if cls is not None:
            props["cls"] = cls
        return self._make_container_context(Drawer, props)

    def tabs(
        self,
        tabs: Any = None,
        *,
        active: Any = None,
        on_select: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render tabbed panels and mount them into the collector.

        Args:
            tabs: Sequence of tab definitions.
            active: Key of the active tab or a signal controlling it.
            on_select: Callback invoked with the selected tab key.
            aria_label: Optional accessible label.
            cls: Additional CSS classes applied to the tabs container.

        """
        from webcompy.ui import Tabs

        props: dict[str, Any] = {}
        if tabs is not None:
            props["tabs"] = tabs
        if active is not None:
            props["active"] = active
        if on_select is not None:
            props["on_select"] = on_select
        if aria_label is not None:
            props["aria_label"] = aria_label
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Tabs, props)

    def accordion(
        self,
        items: Any = None,
        *,
        single_open: bool | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render an accordion and mount it into the collector.

        Args:
            items: Sequence of accordion section definitions.
            single_open: Whether opening one section automatically closes the others.
            cls: Additional CSS classes applied to the accordion.

        """
        from webcompy.ui import Accordion

        props: dict[str, Any] = {}
        if items is not None:
            props["items"] = items
        if single_open is not None:
            props["single_open"] = single_open
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Accordion, props)

    def split_pane(
        self,
        first: Any = None,
        second: Any = None,
        *,
        orientation: str | None = None,
        ratio: Any = None,
        min_ratio: Any = None,
        max_ratio: Any = None,
        step: Any = None,
        on_change: Callable[[Any], None] | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a split pane and mount it into the collector.

        Args:
            first: Content rendered in the first pane.
            second: Content rendered in the second pane.
            orientation: Split direction (horizontal or vertical).
            ratio: Initial size ratio between the first and second panes, or a signal.
            min_ratio: Minimum allowed ratio for the first pane.
            max_ratio: Maximum allowed ratio for the first pane.
            step: Adjustment increment used for keyboard resizing.
            on_change: Optional callback invoked with each new value.
            cls: Additional CSS classes applied to the split pane.

        """
        from webcompy.ui import SplitPane

        props: dict[str, Any] = {}
        if orientation is not None:
            props["orientation"] = orientation
        if ratio is not None:
            props["ratio"] = ratio
        if min_ratio is not None:
            props["min_ratio"] = min_ratio
        if max_ratio is not None:
            props["max_ratio"] = max_ratio
        if step is not None:
            props["step"] = step
        if on_change is not None:
            props["on_change"] = on_change
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if first is not None:
            slots["first"] = _slot_generator(first)
        if second is not None:
            slots["second"] = _slot_generator(second)
        self._collect_component(SplitPane, props, slots if slots else None)

    def select(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        options: Sequence[Any] | SignalBase[Any] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a select input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            options: Sequence of selectable option entries.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether the select input is marked as required.
            cls: Additional CSS classes applied to the select input.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.select accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.select accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.select 'validators' require a parameter_form block")
        from webcompy.ui import Select

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=""
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if options is not None:
            props["options"] = _normalize_option_mappings(options)
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", Select(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def radio_group(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        options: Sequence[Any] | SignalBase[Any] | None = None,
        legend: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a radio group input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            options: Sequence of selectable radio option entries.
            legend: Group legend displayed for the radio buttons.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether a selection is required.
            cls: Additional CSS classes applied to the radio group.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.radio_group accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.radio_group accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.radio_group 'validators' require a parameter_form block")
        from webcompy.ui import RadioGroup

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=""
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if options is not None:
            props["options"] = _normalize_option_mappings(options)
        if legend is not None:
            props["legend"] = legend
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", RadioGroup(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def select_slider(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        options: Sequence[Any] | SignalBase[Any] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a select slider input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            options: Ordered sequence of discrete option entries.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether a value is required.
            cls: Additional CSS classes applied to the select slider.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.select_slider accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.select_slider accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.select_slider 'validators' require a parameter_form block")
        from webcompy.ui import SelectSlider

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=""
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if options is not None:
            props["options"] = options
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", SelectSlider(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def segmented_control(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        options: Sequence[Any] | SignalBase[Any] | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a segmented control input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            options: Sequence of segment option entries.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether a selection is required.
            cls: Additional CSS classes applied to the segmented control.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.segmented_control accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.segmented_control accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.segmented_control 'validators' require a parameter_form block")
        from webcompy.ui import SegmentedControl

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=""
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if options is not None:
            props["options"] = options
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", SegmentedControl(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def date_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: Any = None,
        max: Any = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a date input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            min: Earliest selectable date string.
            max: Latest selectable date string.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether a date is required.
            cls: Additional CSS classes applied to the date input.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.date_input accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.date_input accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.date_input 'validators' require a parameter_form block")
        from webcompy.ui import DateInput

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=""
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if min is not None:
            props["min"] = min
        if max is not None:
            props["max"] = max
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", DateInput(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def date_range_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: Any = None,
        max: Any = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a date range input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            min: Earliest selectable date string.
            max: Latest selectable date string.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether a date range is required.
            cls: Additional CSS classes applied to the date range input.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.date_range_input accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.date_range_input accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.date_range_input 'validators' require a parameter_form block")
        from webcompy.ui import DateRangeInput

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=(None, None)
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if min is not None:
            props["min"] = min
        if max is not None:
            props["max"] = max
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", DateRangeInput(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def time_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: Any = None,
        max: Any = None,
        step: Any = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a time input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            min: Earliest selectable time string.
            max: Latest selectable time string.
            step: Step granularity in seconds for the time input.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether a time value is required.
            cls: Additional CSS classes applied to the time input.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.time_input accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.time_input accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.time_input 'validators' require a parameter_form block")
        from webcompy.ui import TimeInput

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=""
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if min is not None:
            props["min"] = min
        if max is not None:
            props["max"] = max
        if step is not None:
            props["step"] = step
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", TimeInput(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def date_time_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        min: Any = None,
        max: Any = None,
        step: Any = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a date-time input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            min: Earliest selectable date-time string.
            max: Latest selectable date-time string.
            step: Step granularity in seconds for the date-time input.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether a date-time value is required.
            cls: Additional CSS classes applied to the date-time input.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.date_time_input accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.date_time_input accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.date_time_input 'validators' require a parameter_form block")
        from webcompy.ui import DateTimeInput

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=""
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if min is not None:
            props["min"] = min
        if max is not None:
            props["max"] = max
        if step is not None:
            props["step"] = step
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", DateTimeInput(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def color_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a color input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether a color value is required.
            cls: Additional CSS classes applied to the color input.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.color_input accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.color_input accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.color_input 'validators' require a parameter_form block")
        from webcompy.ui import ColorInput

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value="#000000"
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", ColorInput(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def pills(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        options: Sequence[Any] | SignalBase[Any] | None = None,
        selection_mode: str | None = None,
        clearable: bool | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a pills selector and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            options: Sequence of pill option entries.
            selection_mode: Selection behavior (single or multiple).
            clearable: Whether the current selection can be cleared.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether a selection is required.
            cls: Additional CSS classes applied to the pills selector.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.pills accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.pills accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.pills 'validators' require a parameter_form block")
        from webcompy.ui import Pills

        draft, returned, html_name = self._prepare_standard(
            value=value,
            field=field,
            validators=validators,
            name=name,
            default_value=[] if selection_mode == "multi" else None,
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if options is not None:
            props["options"] = options
        if selection_mode is not None:
            props["selection_mode"] = selection_mode
        if clearable is not None:
            props["clearable"] = clearable
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", Pills(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def feedback(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        variant: str | None = None,
        clearable: bool | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a feedback selector and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            variant: Icon scale style used for feedback choices.
            clearable: Whether the selected feedback can be cleared.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether feedback input is required.
            cls: Additional CSS classes applied to the feedback selector.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.feedback accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.feedback accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.feedback 'validators' require a parameter_form block")
        from webcompy.ui import Feedback

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=None
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if variant is not None:
            props["variant"] = variant
        if clearable is not None:
            props["clearable"] = clearable
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", Feedback(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def textarea(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        placeholder: str | None = None,
        rows: int | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a textarea input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            placeholder: Optional placeholder text.
            rows: Visible line height of the textarea.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether text input is required.
            cls: Additional CSS classes applied to the textarea.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.textarea accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.textarea accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.textarea 'validators' require a parameter_form block")
        from webcompy.ui import Textarea

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=""
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if placeholder is not None:
            props["placeholder"] = placeholder
        if rows is not None:
            props["rows"] = rows
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", Textarea(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def file_input(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        accept: str | None = None,
        multiple: bool | SignalBase[bool] | None = None,
        on_reject: Callable[[Any], None] | None = None,
        clearable: bool | None = None,
        placeholder: str | None = None,
        button_label: str | None = None,
        clear_label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a file input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            accept: Accepted MIME types or filename extensions.
            multiple: Whether selecting multiple files is allowed.
            on_reject: Callback invoked when selected files fail validation.
            clearable: Whether selected files can be cleared.
            placeholder: Optional placeholder text.
            button_label: Label displayed on the file selection button.
            clear_label: Label displayed on the clear button.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether selecting at least one file is required.
            cls: Additional CSS classes applied to the file input.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.file_input accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.file_input accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.file_input 'validators' require a parameter_form block")
        from webcompy.ui import FileInput

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=[]
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if accept is not None:
            props["accept"] = accept
        if multiple is not None:
            props["multiple"] = multiple
        if on_reject is not None:
            props["on_reject"] = on_reject
        if clearable is not None:
            props["clearable"] = clearable
        if placeholder is not None:
            props["placeholder"] = placeholder
        if button_label is not None:
            props["button_label"] = button_label
        if clear_label is not None:
            props["clear_label"] = clear_label
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", FileInput(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def file_dropzone(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        accept: str | None = None,
        multiple: bool | SignalBase[bool] | None = None,
        on_reject: Callable[[Any], None] | None = None,
        clearable: bool | None = None,
        placeholder: str | None = None,
        hint: str | None = None,
        clear_label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a file dropzone and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            accept: Accepted MIME types or filename extensions.
            multiple: Whether selecting multiple files is allowed.
            on_reject: Callback invoked when dropped or selected files fail validation.
            clearable: Whether selected files can be cleared.
            placeholder: Optional placeholder text.
            hint: Helper text displayed inside the dropzone.
            clear_label: Label displayed on the clear button.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether selecting at least one file is required.
            cls: Additional CSS classes applied to the file dropzone.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.file_dropzone accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.file_dropzone accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.file_dropzone 'validators' require a parameter_form block")
        from webcompy.ui import FileDropzone

        draft, returned, html_name = self._prepare_standard(
            value=value, field=field, validators=validators, name=name, default_value=[]
        )
        props: dict[str, Any] = {}
        self._apply_standard_binding(props, field=field, draft=draft, returned=returned, html_name=html_name)
        if accept is not None:
            props["accept"] = accept
        if multiple is not None:
            props["multiple"] = multiple
        if on_reject is not None:
            props["on_reject"] = on_reject
        if clearable is not None:
            props["clearable"] = clearable
        if placeholder is not None:
            props["placeholder"] = placeholder
        if hint is not None:
            props["hint"] = hint
        if clear_label is not None:
            props["clear_label"] = clear_label
        if on_change is not None:
            props["on_change"] = on_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if required is not None:
            props["required"] = required
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", FileDropzone(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def file_uploader(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        accept: str | None = None,
        multiple: bool | SignalBase[bool] | None = None,
        on_reject: Callable[[Any], None] | None = None,
        clearable: bool | None = None,
        placeholder: str | None = None,
        hint: str | None = None,
        clear_label: str | None = None,
        on_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        required: bool | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a file uploader as a dropzone alias and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            field: Optional form field binding used instead of ``value``.
            validators: Optional validators applied to the staged field inside a parameter form.
            name: Optional registration key and HTML ``name`` value.
            accept: Accepted MIME types or filename extensions.
            multiple: Whether selecting multiple files is allowed.
            on_reject: Callback invoked when dropped or selected files fail validation.
            clearable: Whether selected files can be cleared.
            placeholder: Optional placeholder text.
            hint: Helper text displayed inside the uploader.
            clear_label: Label displayed on the clear button.
            on_change: Optional callback invoked with each new value.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            required: Whether selecting at least one file is required.
            cls: Additional CSS classes applied to the file uploader.

        Returns:
            The signal bound to the rendered input.

        Raises:
            WebComPyException: When ``field`` is combined with
                ``value`` or ``validators``, when non-``None``
                ``validators`` are passed outside a parameter form,
                or when registration inside a parameter form fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI.file_uploader accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI.file_uploader accepts either 'field' or 'value', not both")
        if self._active_form_context is None and validators is not None:
            raise WebComPyException("FlowUI.file_uploader 'validators' require a parameter_form block")
        return self.file_dropzone(
            value,
            field=field,
            validators=validators,
            name=name,
            accept=accept,
            multiple=multiple,
            on_reject=on_reject,
            clearable=clearable,
            placeholder=placeholder,
            hint=hint,
            clear_label=clear_label,
            on_change=on_change,
            aria_label=aria_label,
            disabled=disabled,
            required=required,
            cls=cls,
        )

    def chat_input(
        self,
        value: Any = _UNSET,
        *,
        on_change: Callable[[Any], None] | None = None,
        on_submit: Callable[[Any], None] | None = None,
        on_stop: Callable[[], None] | None = None,
        streaming: bool | SignalBase[bool] | None = None,
        placeholder: str | None = None,
        rows: int | None = None,
        max_rows: int | None = None,
        submit_label: str | None = None,
        stop_label: str | None = None,
        aria_label: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any]:
        """Render a chat input and return its bound signal.

        Args:
            value: Static value, caller signal, or omitted sentinel selecting auto-created state.
            on_change: Optional callback invoked with each new value.
            on_submit: Callback invoked with the message text when submitted.
            on_stop: Callback invoked when the stop button is clicked during streaming.
            streaming: Whether the input displays an active streaming state.
            placeholder: Optional placeholder text.
            rows: Initial visible row count for the textarea.
            max_rows: Maximum row count the textarea grows to while typing.
            submit_label: Accessible or visible label for the submit button.
            stop_label: Accessible or visible label for the stop button.
            aria_label: Optional accessible label.
            disabled: Optional flag or signal disabling the component.
            cls: Additional CSS classes applied to the chat input.

        Returns:
            The signal bound to the rendered chat input.

        """
        from webcompy.ui import ChatInput

        render_signal, returned, _html_name = self._prepare_raw(
            value=value, validators=None, name=None, default_value="", supports_name=False
        )
        props: dict[str, Any] = {"value": render_signal}
        if on_change is not None:
            props["on_change"] = on_change
        if on_submit is not None:
            props["on_submit"] = on_submit
        if on_stop is not None:
            props["on_stop"] = on_stop
        if streaming is not None:
            props["streaming"] = streaming
        if placeholder is not None:
            props["placeholder"] = placeholder
        if rows is not None:
            props["rows"] = rows
        if max_rows is not None:
            props["max_rows"] = max_rows
        if submit_label is not None:
            props["submit_label"] = submit_label
        if stop_label is not None:
            props["stop_label"] = stop_label
        if aria_label is not None:
            props["aria_label"] = aria_label
        if disabled is not None:
            props["disabled"] = disabled
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", ChatInput(cast("Any", props))))
        return cast("Signal[Any]", returned)

    def tooltip(
        self,
        trigger: Any = None,
        content: Any = None,
        *,
        open: bool | SignalBase[bool] | None = None,
        on_open_change: Callable[[bool], None] | None = None,
        placement: str | None = None,
        align: str | None = None,
        positioning: str | None = None,
        transition_name: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a tooltip and mount it into the collector.

        Args:
            trigger: Element or text placed in the ``trigger`` slot.
            content: Tooltip body rendered inside the default slot.
            open: Whether the tooltip is open or follows a boolean signal.
            on_open_change: Callback invoked with the new open state when visibility changes.
            placement: Preferred side relative to the trigger (for example, ``top`` or ``bottom``).
            align: Alignment along the trigger cross-axis.
            positioning: Positioning strategy (``anchor`` by default, or ``none`` for manual positioning).
            transition_name: Optional CSS transition name applied to open/close animations.
            disabled: Optional flag or signal disabling the component.
            cls: Additional CSS classes applied to the tooltip.

        """
        from webcompy.ui import Tooltip

        props: dict[str, Any] = {}
        if open is not None:
            props["open"] = open
        if on_open_change is not None:
            props["on_open_change"] = on_open_change
        if placement is not None:
            props["placement"] = placement
        if align is not None:
            props["align"] = align
        if positioning is not None:
            props["positioning"] = positioning
        if transition_name is not None:
            props["transition_name"] = transition_name
        if disabled is not None:
            props["disabled"] = disabled
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if trigger is not None:
            slots["trigger"] = _slot_generator(trigger)
        if content is not None:
            slots["default"] = _slot_generator(content)
        self._collect_component(Tooltip, props, slots if slots else None)

    def popover(
        self,
        trigger: Any = None,
        content: Any = None,
        *,
        open: bool | SignalBase[bool] | None = None,
        on_close: Callable[[], None] | None = None,
        on_open_change: Callable[[bool], None] | None = None,
        aria_label: str | None = None,
        aria_labelledby: str | None = None,
        placement: str | None = None,
        align: str | None = None,
        positioning: str | None = None,
        transition_name: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a popover and mount it into the collector.

        Args:
            trigger: Element or text placed in the ``trigger`` slot.
            content: Popover panel body rendered inside the default slot.
            open: Whether the popover is open or follows a boolean signal.
            on_close: Callback invoked when the popover requests to close.
            on_open_change: Callback invoked with the new open state when visibility changes.
            aria_label: Optional accessible label.
            aria_labelledby: ID of the element that labels this popover for assistive technologies.
            placement: Preferred side relative to the trigger (for example, ``top`` or ``bottom``).
            align: Alignment along the trigger cross-axis.
            positioning: Positioning strategy (``anchor`` by default, or ``none`` for manual positioning).
            transition_name: Optional CSS transition name applied to open/close animations.
            cls: Additional CSS classes applied to the popover.

        """
        from webcompy.ui import Popover

        props: dict[str, Any] = {}
        if open is not None:
            props["open"] = open
        if on_close is not None:
            props["on_close"] = on_close
        if on_open_change is not None:
            props["on_open_change"] = on_open_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if aria_labelledby is not None:
            props["aria_labelledby"] = aria_labelledby
        if placement is not None:
            props["placement"] = placement
        if align is not None:
            props["align"] = align
        if positioning is not None:
            props["positioning"] = positioning
        if transition_name is not None:
            props["transition_name"] = transition_name
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if trigger is not None:
            slots["trigger"] = _slot_generator(trigger)
        if content is not None:
            slots["default"] = _slot_generator(content)
        self._collect_component(Popover, props, slots if slots else None)

    def dropdown(
        self,
        trigger: Any = None,
        content: Any = None,
        *,
        open: bool | SignalBase[bool] | None = None,
        placement: str | None = None,
        align: str | None = None,
        positioning: str | None = None,
        transition_name: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a dropdown and mount it into the collector.

        Args:
            trigger: Element or text placed in the ``trigger`` slot.
            content: Dropdown menu content rendered inside the default slot.
            open: Whether the dropdown is open or follows a boolean signal.
            placement: Preferred side relative to the trigger.
            align: Alignment along the trigger cross-axis.
            positioning: Positioning strategy (``anchor`` by default, or ``none`` for manual positioning).
            transition_name: Optional CSS transition name applied to open/close animations.
            cls: Additional CSS classes applied to the dropdown.

        """
        from webcompy.ui import Dropdown

        props: dict[str, Any] = {}
        if open is not None:
            props["open"] = open
        if placement is not None:
            props["placement"] = placement
        if align is not None:
            props["align"] = align
        if positioning is not None:
            props["positioning"] = positioning
        if transition_name is not None:
            props["transition_name"] = transition_name
        if cls is not None:
            props["cls"] = cls
        slots: dict[str, Callable[[], Any]] = {}
        if trigger is not None:
            slots["trigger"] = _slot_generator(trigger)
        if content is not None:
            slots["default"] = _slot_generator(content)
        self._collect_component(Dropdown, props, slots if slots else None)

    def menu_button(
        self,
        label: Any = None,
        items: Any = None,
        *,
        placement: str | None = None,
        align: str | None = None,
        positioning: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        aria_label: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a menu button and mount it into the collector.

        Args:
            label: Label displayed on the trigger button.
            items: Sequence of menu item definitions.
            placement: Preferred side relative to the trigger (``top``, ``bottom``, ``left``, or ``right``).
            align: Alignment relative to the trigger (``start`` or ``end``).
            positioning: Positioning strategy (``anchor`` or ``none``).
            disabled: Optional flag or signal disabling the component.
            aria_label: Optional accessible label.
            cls: Additional CSS classes applied to the menu button.

        """
        from webcompy.ui import MenuButton

        props: dict[str, Any] = {}
        if label is not None:
            props["label"] = label
        if items is not None:
            props["items"] = items
        if placement is not None:
            props["placement"] = placement
        if align is not None:
            props["align"] = align
        if positioning is not None:
            props["positioning"] = positioning
        if disabled is not None:
            props["disabled"] = disabled
        if aria_label is not None:
            props["aria_label"] = aria_label
        if cls is not None:
            props["cls"] = cls
        self._collect_component(MenuButton, props)

    def copy_button(
        self,
        text: Any = None,
        *,
        disabled: bool | SignalBase[bool] | None = None,
        reset_key: Any = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a copy button and mount it into the collector.

        Args:
            text: Text string or signal copied to the clipboard when clicked.
            disabled: Optional flag or signal disabling the component.
            reset_key: Value whose changes reset the copied confirmation state.
            cls: Additional CSS classes applied to the copy button.

        """
        from webcompy.ui import CopyButton

        props: dict[str, Any] = {}
        if text is not None:
            props["text"] = text
        if disabled is not None:
            props["disabled"] = disabled
        if reset_key is not None:
            props["reset_key"] = reset_key
        if cls is not None:
            props["cls"] = cls
        self._collect_component(CopyButton, props)

    def download_button(
        self,
        data: Any = None,
        *,
        filename: str | None = None,
        mime_type: str | None = None,
        disabled: bool | SignalBase[bool] | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a download button and mount it into the collector.

        Args:
            data: Payload bytes, string, or callable producing the download content.
            filename: Suggested filename for the downloaded file.
            mime_type: MIME type metadata for the downloaded payload.
            disabled: Optional flag or signal disabling the component.
            cls: Additional CSS classes applied to the download button.

        """
        from webcompy.ui import DownloadButton

        props: dict[str, Any] = {}
        if data is not None:
            props["data"] = data
        if filename is not None:
            props["filename"] = filename
        if mime_type is not None:
            props["mime_type"] = mime_type
        if disabled is not None:
            props["disabled"] = disabled
        if cls is not None:
            props["cls"] = cls
        self._collect_component(DownloadButton, props)

    def tree_view(
        self,
        items: Any = None,
        *,
        selected: Any = None,
        expanded: Any = None,
        default_expanded: Any = None,
        on_select: Callable[[Any], None] | None = None,
        on_expand_change: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a tree view and mount it into the collector.

        Args:
            items: Sequence of hierarchical tree node definitions.
            selected: Selected node ID or signal controlling selection.
            expanded: Expanded node IDs or signal controlling expansion.
            default_expanded: Node IDs initially expanded when uncontrolled.
            on_select: Callback invoked with the selected node ID.
            on_expand_change: Callback invoked when node expansion changes.
            aria_label: Optional accessible label.
            cls: Additional CSS classes applied to the tree view.

        """
        from webcompy.ui import TreeView

        props: dict[str, Any] = {}
        if items is not None:
            props["items"] = items
        if selected is not None:
            props["selected"] = selected
        if expanded is not None:
            props["expanded"] = expanded
        if default_expanded is not None:
            props["default_expanded"] = default_expanded
        if on_select is not None:
            props["on_select"] = on_select
        if on_expand_change is not None:
            props["on_expand_change"] = on_expand_change
        if aria_label is not None:
            props["aria_label"] = aria_label
        if cls is not None:
            props["cls"] = cls
        self._collect_component(TreeView, props)

    def breadcrumb(
        self,
        items: Any = None,
        *,
        separator: str | None = None,
        aria_label: str | None = None,
        on_navigate: Callable[[Any], None] | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a breadcrumb trail and mount it into the collector.

        Args:
            items: Ordered sequence of breadcrumb trail entries.
            separator: Separator text rendered between breadcrumb items.
            aria_label: Optional accessible label.
            on_navigate: Callback invoked with the destination when a breadcrumb item is clicked.
            cls: Additional CSS classes applied to the breadcrumb trail.

        """
        from webcompy.ui import Breadcrumb

        props: dict[str, Any] = {}
        if items is not None:
            props["items"] = items
        if separator is not None:
            props["separator"] = separator
        if aria_label is not None:
            props["aria_label"] = aria_label
        if on_navigate is not None:
            props["on_navigate"] = on_navigate
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Breadcrumb, props)

    def stepper(
        self,
        steps: Any = None,
        *,
        active: Any = None,
        orientation: str | None = None,
        on_step_click: Callable[[Any], None] | None = None,
        aria_label: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a stepper and mount it into the collector.

        Args:
            steps: Ordered sequence of step definitions.
            active: Index or key of the active step, or a signal.
            orientation: Layout orientation of the stepper.
            on_step_click: Callback invoked when a step is clicked.
            aria_label: Optional accessible label.
            cls: Additional CSS classes applied to the stepper.

        """
        from webcompy.ui import Stepper

        props: dict[str, Any] = {}
        if steps is not None:
            props["steps"] = steps
        if active is not None:
            props["active"] = active
        if orientation is not None:
            props["orientation"] = orientation
        if on_step_click is not None:
            props["on_step_click"] = on_step_click
        if aria_label is not None:
            props["aria_label"] = aria_label
        if cls is not None:
            props["cls"] = cls
        self._collect_component(Stepper, props)

    def chat_message(
        self,
        content: Any = None,
        *,
        role: str | None = None,
        markdown: bool | None = None,
        avatar: Any = None,
        avatar_alt: str | None = None,
        name: str | None = None,
        timestamp: str | None = None,
        streaming: bool | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a chat message and mount it into the collector.

        Args:
            content: Message content forwarded to the chat message component.
            role: Message role forwarded to the chat message component.
            markdown: Whether to render message content as Markdown.
            avatar: Avatar image URL for the message sender.
            avatar_alt: Alternative text for the sender avatar image.
            name: Optional sender display name forwarded to the chat message component.
            timestamp: Optional timestamp displayed with the message.
            streaming: Whether the message is currently streaming.
            cls: Additional CSS classes applied to the chat message.

        """
        from webcompy.ui import ChatMessage

        props: dict[str, Any] = {}
        if content is not None:
            props["content"] = content
        if role is not None:
            props["role"] = role
        if markdown is not None:
            props["markdown"] = markdown
        if avatar is not None:
            props["avatar"] = avatar
        if avatar_alt is not None:
            props["avatar_alt"] = avatar_alt
        if name is not None:
            props["name"] = name
        if timestamp is not None:
            props["timestamp"] = timestamp
        if streaming is not None:
            props["streaming"] = streaming
        if cls is not None:
            props["cls"] = cls
        self._collect_component(ChatMessage, props)

    def line_chart(
        self,
        data: Any = None,
        *,
        x: Any = None,
        y: Any = None,
        max_rows: int | None = None,
        title: str | None = None,
        aria_label: str | None = None,
        legend: bool | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a line chart and mount it into the collector.

        Args:
            data: Tabular or series data plotted by the chart.
            x: Field name used for the x-axis.
            y: Field name or sequence of field names used for the y-axis.
            max_rows: Optional non-negative limit on materialized rows.
            title: Optional chart title.
            aria_label: Optional accessible label.
            legend: Whether to display the chart legend.
            cls: Additional CSS classes applied to the line chart.

        """
        from webcompy.ui import LineChart

        props: dict[str, Any] = {}
        if data is not None:
            props["data"] = data
        if x is not None:
            props["x"] = x
        if y is not None:
            props["y"] = y
        if max_rows is not None:
            props["max_rows"] = max_rows
        if title is not None:
            props["title"] = title
        if aria_label is not None:
            props["aria_label"] = aria_label
        if legend is not None:
            props["legend"] = legend
        if cls is not None:
            props["cls"] = cls
        self._collect_component(LineChart, props)

    def bar_chart(
        self,
        data: Any = None,
        *,
        x: Any = None,
        y: Any = None,
        max_rows: int | None = None,
        title: str | None = None,
        aria_label: str | None = None,
        legend: bool | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a bar chart and mount it into the collector.

        Args:
            data: Tabular or series data plotted by the chart.
            x: Field name used for the x-axis.
            y: Field name or sequence of field names used for the y-axis.
            max_rows: Optional non-negative limit on materialized rows.
            title: Optional chart title.
            aria_label: Optional accessible label.
            legend: Whether to display the chart legend.
            cls: Additional CSS classes applied to the bar chart.

        """
        from webcompy.ui import BarChart

        props: dict[str, Any] = {}
        if data is not None:
            props["data"] = data
        if x is not None:
            props["x"] = x
        if y is not None:
            props["y"] = y
        if max_rows is not None:
            props["max_rows"] = max_rows
        if title is not None:
            props["title"] = title
        if aria_label is not None:
            props["aria_label"] = aria_label
        if legend is not None:
            props["legend"] = legend
        if cls is not None:
            props["cls"] = cls
        self._collect_component(BarChart, props)

    def area_chart(
        self,
        data: Any = None,
        *,
        x: Any = None,
        y: Any = None,
        max_rows: int | None = None,
        title: str | None = None,
        aria_label: str | None = None,
        legend: bool | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render an area chart and mount it into the collector.

        Args:
            data: Tabular or series data plotted by the chart.
            x: Field name used for the x-axis.
            y: Field name or sequence of field names used for the y-axis.
            max_rows: Optional non-negative limit on materialized rows.
            title: Optional chart title.
            aria_label: Optional accessible label.
            legend: Whether to display the chart legend.
            cls: Additional CSS classes applied to the area chart.

        """
        from webcompy.ui import AreaChart

        props: dict[str, Any] = {}
        if data is not None:
            props["data"] = data
        if x is not None:
            props["x"] = x
        if y is not None:
            props["y"] = y
        if max_rows is not None:
            props["max_rows"] = max_rows
        if title is not None:
            props["title"] = title
        if aria_label is not None:
            props["aria_label"] = aria_label
        if legend is not None:
            props["legend"] = legend
        if cls is not None:
            props["cls"] = cls
        self._collect_component(AreaChart, props)

    def scatter_chart(
        self,
        data: Any = None,
        *,
        x: Any = None,
        y: Any = None,
        max_rows: int | None = None,
        title: str | None = None,
        aria_label: str | None = None,
        legend: bool | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a scatter chart and mount it into the collector.

        Args:
            data: Tabular or series data plotted by the chart.
            x: Field name used for the x-axis.
            y: Field name or sequence of field names used for the y-axis.
            max_rows: Optional non-negative limit on materialized rows.
            title: Optional chart title.
            aria_label: Optional accessible label.
            legend: Whether to display the chart legend.
            cls: Additional CSS classes applied to the scatter chart.

        """
        from webcompy.ui import ScatterChart

        props: dict[str, Any] = {}
        if data is not None:
            props["data"] = data
        if x is not None:
            props["x"] = x
        if y is not None:
            props["y"] = y
        if max_rows is not None:
            props["max_rows"] = max_rows
        if title is not None:
            props["title"] = title
        if aria_label is not None:
            props["aria_label"] = aria_label
        if legend is not None:
            props["legend"] = legend
        if cls is not None:
            props["cls"] = cls
        self._collect_component(ScatterChart, props)

    def audio_player(
        self,
        src: Any = None,
        *,
        mime_type: str | None = None,
        controls: bool | None = None,
        autoplay: bool | None = None,
        loop: bool | None = None,
        muted: bool | None = None,
        preload: str | None = None,
        start_time: Any = None,
        downloadable: bool | None = None,
        filename: str | None = None,
        aria_label: str | None = None,
        cls: ClassValue = None,
    ) -> None:
        """Render an audio player and mount it into the collector.

        Args:
            src: Audio source URL, raw bytes, or reactive signal.
            mime_type: MIME type used when ``src`` provides raw binary bytes.
            controls: Whether to display native browser playback controls.
            autoplay: Whether playback starts automatically when ready.
            loop: Whether playback restarts automatically after ending.
            muted: Whether audio starts muted.
            preload: Browser media preload hint (such as ``none``, ``metadata``, or ``auto``).
            start_time: Initial playback offset in seconds.
            downloadable: Whether to expose a download action.
            filename: Suggested filename used when downloading the audio.
            aria_label: Optional accessible label.
            cls: Additional CSS classes applied to the audio player.

        """
        from webcompy.ui import AudioPlayer

        props: dict[str, Any] = {}
        if src is not None:
            props["src"] = src
        if mime_type is not None:
            props["mime_type"] = mime_type
        if controls is not None:
            props["controls"] = controls
        if autoplay is not None:
            props["autoplay"] = autoplay
        if loop is not None:
            props["loop"] = loop
        if muted is not None:
            props["muted"] = muted
        if preload is not None:
            props["preload"] = preload
        if start_time is not None:
            props["start_time"] = start_time
        if downloadable is not None:
            props["downloadable"] = downloadable
        if filename is not None:
            props["filename"] = filename
        if aria_label is not None:
            props["aria_label"] = aria_label
        if cls is not None:
            props["cls"] = cls
        self._collect_component(AudioPlayer, props)

    def video_player(
        self,
        src: Any = None,
        *,
        mime_type: str | None = None,
        controls: bool | None = None,
        autoplay: bool | None = None,
        loop: bool | None = None,
        muted: bool | None = None,
        preload: str | None = None,
        start_time: Any = None,
        downloadable: bool | None = None,
        filename: str | None = None,
        aria_label: str | None = None,
        poster: Any = None,
        tracks: Any = None,
        cls: ClassValue = None,
    ) -> None:
        """Render a video player and mount it into the collector.

        Args:
            src: Video source URL, raw bytes, or reactive signal.
            mime_type: MIME type used when ``src`` provides raw binary bytes.
            controls: Whether to display native browser playback controls.
            autoplay: Whether playback starts automatically when ready.
            loop: Whether playback restarts automatically after ending.
            muted: Whether audio starts muted.
            preload: Browser media preload hint (such as ``none``, ``metadata``, or ``auto``).
            start_time: Initial playback offset in seconds.
            downloadable: Whether to expose a download action.
            filename: Suggested filename used when downloading the video.
            aria_label: Optional accessible label.
            poster: Poster image URL displayed before playback starts.
            tracks: Sequence of caption or subtitle track definitions.
            cls: Additional CSS classes applied to the video player.

        """
        from webcompy.ui import VideoPlayer

        props: dict[str, Any] = {}
        if src is not None:
            props["src"] = src
        if mime_type is not None:
            props["mime_type"] = mime_type
        if controls is not None:
            props["controls"] = controls
        if autoplay is not None:
            props["autoplay"] = autoplay
        if loop is not None:
            props["loop"] = loop
        if muted is not None:
            props["muted"] = muted
        if preload is not None:
            props["preload"] = preload
        if start_time is not None:
            props["start_time"] = start_time
        if downloadable is not None:
            props["downloadable"] = downloadable
        if filename is not None:
            props["filename"] = filename
        if aria_label is not None:
            props["aria_label"] = aria_label
        if poster is not None:
            props["poster"] = poster
        if tracks is not None:
            props["tracks"] = tracks
        if cls is not None:
            props["cls"] = cls
        self._collect_component(VideoPlayer, props)

    @overload
    def data_table(
        self,
        data: Any = None,
        *,
        selection: None = None,
        columns: Sequence[Any] | None = None,
        row_key: str | Callable[[Any], Any] | None = None,
        max_rows: int | None = None,
        filter_query: str | SignalBase[Any] | None = None,
        filterable: bool | SignalBase[bool] | None = None,
        sortable: bool | SignalBase[bool] | None = None,
        page_size: int | SignalBase[Any] | None = None,
        page: int | SignalBase[Any] | None = None,
        manual: bool | SignalBase[bool] | None = None,
        manual_pagination: bool | SignalBase[bool] | None = None,
        manual_sorting: bool | SignalBase[bool] | None = None,
        manual_filtering: bool | SignalBase[bool] | None = None,
        total_rows: int | SignalBase[int] | None = None,
        on_page_change: Callable[[int], None] | None = None,
        sort_by: str | None | SignalBase[Any] = None,
        sort_direction: Literal["none", "ascending", "descending"] | SignalBase[Any] | None = None,
        on_sort_change: Callable[[str | None, Literal["none", "ascending", "descending"]], None] | None = None,
        on_filter_change: Callable[[str], None] | None = None,
        filter_debounce_ms: int | None = None,
        on_export: Callable[[], None] | None = None,
        loading: bool | SignalBase[bool] | None = None,
        fetching: bool | SignalBase[bool] | None = None,
        exportable: bool | SignalBase[bool] | None = None,
        export_filename: str | SignalBase[Any] | None = None,
        empty_message: str | SignalBase[Any] | None = None,
        loading_message: str | SignalBase[Any] | None = None,
        on_selection_change: Callable[[Any], None] | None = None,
        cls: ClassValue = None,
    ) -> None: ...

    @overload
    def data_table(
        self,
        data: Any = None,
        *,
        selection: Literal["single"],
        columns: Sequence[Any] | None = None,
        row_key: str | Callable[[Any], Any] | None = None,
        max_rows: int | None = None,
        filter_query: str | SignalBase[Any] | None = None,
        filterable: bool | SignalBase[bool] | None = None,
        sortable: bool | SignalBase[bool] | None = None,
        page_size: int | SignalBase[Any] | None = None,
        page: int | SignalBase[Any] | None = None,
        manual: bool | SignalBase[bool] | None = None,
        manual_pagination: bool | SignalBase[bool] | None = None,
        manual_sorting: bool | SignalBase[bool] | None = None,
        manual_filtering: bool | SignalBase[bool] | None = None,
        total_rows: int | SignalBase[int] | None = None,
        on_page_change: Callable[[int], None] | None = None,
        sort_by: str | None | SignalBase[Any] = None,
        sort_direction: Literal["none", "ascending", "descending"] | SignalBase[Any] | None = None,
        on_sort_change: Callable[[str | None, Literal["none", "ascending", "descending"]], None] | None = None,
        on_filter_change: Callable[[str], None] | None = None,
        filter_debounce_ms: int | None = None,
        on_export: Callable[[], None] | None = None,
        loading: bool | SignalBase[bool] | None = None,
        fetching: bool | SignalBase[bool] | None = None,
        exportable: bool | SignalBase[bool] | None = None,
        export_filename: str | SignalBase[Any] | None = None,
        empty_message: str | SignalBase[Any] | None = None,
        loading_message: str | SignalBase[Any] | None = None,
        on_selection_change: Callable[[Any], None] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any | None]: ...

    @overload
    def data_table(
        self,
        data: Any = None,
        *,
        selection: Literal["multi"],
        columns: Sequence[Any] | None = None,
        row_key: str | Callable[[Any], Any] | None = None,
        max_rows: int | None = None,
        filter_query: str | SignalBase[Any] | None = None,
        filterable: bool | SignalBase[bool] | None = None,
        sortable: bool | SignalBase[bool] | None = None,
        page_size: int | SignalBase[Any] | None = None,
        page: int | SignalBase[Any] | None = None,
        manual: bool | SignalBase[bool] | None = None,
        manual_pagination: bool | SignalBase[bool] | None = None,
        manual_sorting: bool | SignalBase[bool] | None = None,
        manual_filtering: bool | SignalBase[bool] | None = None,
        total_rows: int | SignalBase[int] | None = None,
        on_page_change: Callable[[int], None] | None = None,
        sort_by: str | None | SignalBase[Any] = None,
        sort_direction: Literal["none", "ascending", "descending"] | SignalBase[Any] | None = None,
        on_sort_change: Callable[[str | None, Literal["none", "ascending", "descending"]], None] | None = None,
        on_filter_change: Callable[[str], None] | None = None,
        filter_debounce_ms: int | None = None,
        on_export: Callable[[], None] | None = None,
        loading: bool | SignalBase[bool] | None = None,
        fetching: bool | SignalBase[bool] | None = None,
        exportable: bool | SignalBase[bool] | None = None,
        export_filename: str | SignalBase[Any] | None = None,
        empty_message: str | SignalBase[Any] | None = None,
        loading_message: str | SignalBase[Any] | None = None,
        on_selection_change: Callable[[Any], None] | None = None,
        cls: ClassValue = None,
    ) -> Signal[list[Any]]: ...

    def data_table(
        self,
        data: Any = None,
        *,
        selection: str | None = None,
        columns: Sequence[Any] | None = None,
        row_key: str | Callable[[Any], Any] | None = None,
        max_rows: int | None = None,
        filter_query: str | SignalBase[Any] | None = None,
        filterable: bool | SignalBase[bool] | None = None,
        sortable: bool | SignalBase[bool] | None = None,
        page_size: int | SignalBase[Any] | None = None,
        page: int | SignalBase[Any] | None = None,
        manual: bool | SignalBase[bool] | None = None,
        manual_pagination: bool | SignalBase[bool] | None = None,
        manual_sorting: bool | SignalBase[bool] | None = None,
        manual_filtering: bool | SignalBase[bool] | None = None,
        total_rows: int | SignalBase[int] | None = None,
        on_page_change: Callable[[int], None] | None = None,
        sort_by: str | None | SignalBase[Any] = None,
        sort_direction: Literal["none", "ascending", "descending"] | SignalBase[Any] | None = None,
        on_sort_change: Callable[[str | None, Literal["none", "ascending", "descending"]], None] | None = None,
        on_filter_change: Callable[[str], None] | None = None,
        filter_debounce_ms: int | None = None,
        on_export: Callable[[], None] | None = None,
        loading: bool | SignalBase[bool] | None = None,
        fetching: bool | SignalBase[bool] | None = None,
        exportable: bool | SignalBase[bool] | None = None,
        export_filename: str | SignalBase[Any] | None = None,
        empty_message: str | SignalBase[Any] | None = None,
        loading_message: str | SignalBase[Any] | None = None,
        on_selection_change: Callable[[Any], None] | None = None,
        cls: ClassValue = None,
    ) -> Signal[Any] | None:
        """Render a data table and optionally return its selection signal.

        Args:
            data: Rows, signal, or query result forwarded to the data
                table component.
            selection: Selection mode: ``None`` returns ``None``, a
                single-selection mode returns a signal holding the
                selected key or ``None``, and a multi-selection mode
                returns a signal holding the selected keys or rows.
            columns: Optional column configurations for the table.
            row_key: Optional stable row key or key extractor.
            max_rows: Optional non-negative limit on materialized rows.
            filter_query: Optional filter query string or signal.
            filterable: Optional flag or signal enabling filtering.
            sortable: Optional flag or signal enabling sorting.
            page_size: Optional rows per page.
            page: Optional current page or page signal.
            manual: Optional shortcut enabling manual pagination,
                sorting, and filtering unless individually overridden.
            manual_pagination: Optional flag overriding ``manual`` for
                pagination slicing and page-local row indexing.
            manual_sorting: Optional flag overriding ``manual`` for
                sorting delegation.
            manual_filtering: Optional flag overriding ``manual`` for
                filtering delegation.
            total_rows: Optional total row count or signal for manual
                pagination.
            on_page_change: Optional callback invoked with the next
                1-based page number.
            sort_by: Optional controlled sort column key or signal.
            sort_direction: Optional controlled sort direction or signal.
            on_sort_change: Optional callback invoked with the next
                ``(sort_by, sort_direction)`` pair.
            on_filter_change: Optional callback invoked with committed
                filter text.
            filter_debounce_ms: Optional non-negative debounce delay in
                milliseconds for filter notifications.
            on_export: Optional callback replacing built-in CSV export.
            loading: Optional explicit initial loading flag or signal.
            fetching: Optional explicit background-fetching flag or
                signal composed with query-result SWR state.
            exportable: Optional flag or signal enabling export.
            export_filename: Optional export filename.
            empty_message: Optional empty-state message.
            loading_message: Optional loading message.
            on_selection_change: Optional callback invoked with the selected keys.
            cls: Static classes forwarded to the data table.

        Returns:
            ``None`` without selection, a single-selection signal, or a
            multi-selection signal according to ``selection``.

        Raises:
            ValueError: When ``selection`` is not ``None``, ``"single"``, or ``"multi"``.

        """
        if selection not in (None, "single", "multi"):
            raise ValueError(f"unsupported selection {selection!r}")
        from webcompy.ui import DataTable

        def _current_rows() -> list[dict[str, Any]]:
            from webcompy.ui._adapters import normalize_tabular

            resolved: Any = data
            if _is_query_result(resolved):
                resolved = _peek_signal_value(resolved.data)
            elif isinstance(resolved, SignalBase):
                resolved = _peek_signal_value(resolved)
            try:
                return normalize_tabular(resolved, max_rows=max_rows).rows
            except Exception:
                return []

        def _resolve_keys(keys: Any) -> list[Any]:
            if keys is None:
                return []
            if isinstance(keys, (list, tuple, set, frozenset)):
                return list(keys)
            return [keys]

        selection_signal: Signal[Any] | None = None
        caller_on_selection_change = on_selection_change
        if selection == "single":
            single_signal: Signal[Any] = Signal(None)
            selection_signal = single_signal

            def _handle_single(keys: Any) -> None:
                key_list = _resolve_keys(keys)
                if not key_list:
                    single_signal.value = None
                elif row_key is None:
                    index = key_list[0]
                    rows_now = _current_rows()
                    if isinstance(index, int) and not isinstance(index, bool) and 0 <= index < len(rows_now):
                        single_signal.value = dict(rows_now[index])
                    else:
                        single_signal.value = index
                else:
                    single_signal.value = key_list[0]
                if caller_on_selection_change is not None:
                    caller_on_selection_change(keys)

            handler = _handle_single
        elif selection == "multi":
            multi_signal: Signal[Any] = Signal([])
            selection_signal = multi_signal

            def _handle_multi(keys: Any) -> None:
                key_list = _resolve_keys(keys)
                if row_key is None:
                    rows_now = _current_rows()
                    resolved_rows: list[Any] = []
                    for index in key_list:
                        if isinstance(index, int) and not isinstance(index, bool) and 0 <= index < len(rows_now):
                            resolved_rows.append(dict(rows_now[index]))
                        else:
                            resolved_rows.append(index)
                    multi_signal.value = resolved_rows
                else:
                    multi_signal.value = list(key_list)
                if caller_on_selection_change is not None:
                    caller_on_selection_change(keys)

            handler = _handle_multi
        else:
            handler = caller_on_selection_change
        props: dict[str, Any] = {}
        if data is not None:
            props["data"] = data
        if selection == "single":
            props["selectable"] = "single"
        elif selection == "multi":
            props["selectable"] = "multiple"
        if handler is not None:
            props["on_selection_change"] = handler
        if columns is not None:
            props["columns"] = columns
        if row_key is not None:
            props["row_key"] = row_key
        if max_rows is not None:
            props["max_rows"] = max_rows
        if filter_query is not None:
            props["filter_query"] = filter_query
        if filterable is not None:
            props["filterable"] = filterable
        if sortable is not None:
            props["sortable"] = sortable
        if page_size is not None:
            props["page_size"] = page_size
        if page is not None:
            props["page"] = page
        if manual is not None:
            props["manual"] = manual
        if manual_pagination is not None:
            props["manual_pagination"] = manual_pagination
        if manual_sorting is not None:
            props["manual_sorting"] = manual_sorting
        if manual_filtering is not None:
            props["manual_filtering"] = manual_filtering
        if total_rows is not None:
            props["total_rows"] = total_rows
        if on_page_change is not None:
            props["on_page_change"] = on_page_change
        if sort_by is not None:
            props["sort_by"] = sort_by
        if sort_direction is not None:
            props["sort_direction"] = sort_direction
        if on_sort_change is not None:
            props["on_sort_change"] = on_sort_change
        if on_filter_change is not None:
            props["on_filter_change"] = on_filter_change
        if filter_debounce_ms is not None:
            props["filter_debounce_ms"] = filter_debounce_ms
        if on_export is not None:
            props["on_export"] = on_export
        if loading is not None:
            props["loading"] = loading
        if fetching is not None:
            props["fetching"] = fetching
        if exportable is not None:
            props["exportable"] = exportable
        if export_filename is not None:
            props["export_filename"] = export_filename
        if empty_message is not None:
            props["empty_message"] = empty_message
        if loading_message is not None:
            props["loading_message"] = loading_message
        if cls is not None:
            props["cls"] = cls
        self._collect(cast("ElementAbstract", DataTable(cast("Any", props))))
        return selection_signal

    def write(self, *args: Any) -> None:
        """Render each argument by dispatching on its runtime type.

        Args:
            *args: Values to render in order.

        """
        from webcompy.ui._adapters import is_figure_object, is_tabular_object

        for arg in args:
            if isinstance(arg, ElementAbstract):
                self.mount(arg)
            elif isinstance(arg, (bytes, bytearray, memoryview)) or is_figure_object(arg):
                self.figure(arg)
            elif isinstance(arg, str):
                self.markdown(arg)
            elif (
                _is_query_result(arg)
                or is_tabular_object(arg)
                or (
                    isinstance(arg, Sequence)
                    and not isinstance(arg, (str, bytes, bytearray, memoryview))
                    and len(arg) > 0
                    and all(
                        isinstance(item, Mapping)
                        or (dataclasses.is_dataclass(item) and not isinstance(item, type))
                        or callable(getattr(item, "to_dict", None))
                        for item in arg
                    )
                )
            ):
                self.data_table(arg)
            elif isinstance(arg, Mapping):
                self.json_viewer(arg)
            else:
                self.text(str(arg))

    def write_stream(
        self,
        stream: Iterable[Any] | AsyncIterable[Any],
        *,
        cls: ClassValue = None,
    ) -> ReadonlySignal[str]:
        """Stream chunks into a markdown component and return the text signal.

        Args:
            stream: Synchronous or asynchronous iterable of chunks.
            cls: Static classes forwarded to the markdown component.

        Returns:
            A read-only signal holding the accumulated streamed text.

        """
        from webcompy.ui import Markdown

        buffer: Signal[str] = Signal("")
        result_signal = readonly(buffer)
        md_el = Markdown(content=result_signal, cls=cls)
        self._collect(cast("ElementAbstract", md_el))
        if hasattr(stream, "__aiter__"):
            if _utils.is_live_client():
                from webcompy.elements.types._error_boundary import report_unhandled_error

                async def _consume() -> None:
                    accumulated = ""
                    try:
                        async for chunk in cast("AsyncIterable[Any]", stream):
                            accumulated += str(chunk)
                            buffer.set_value(accumulated)
                    except asyncio.CancelledError:
                        return
                    except Exception as err:
                        report_unhandled_error(err)

                coro = _consume()
                try:
                    from webcompy.di import inject
                    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

                    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
                except Exception:
                    scheduler = None
                task_box: list[Any] = [None]
                if scheduler is not None:
                    try:
                        task_box[0] = scheduler.schedule(coro, render=False)
                    except Exception as err:
                        task_box[0] = None
                        with suppress(Exception):
                            coro.close()
                        report_unhandled_error(err)
                else:
                    try:
                        asyncio.get_running_loop()
                    except RuntimeError:
                        with suppress(Exception):
                            coro.close()
                    else:
                        from webcompy.aio._aio import _aio_run_task

                        task_box[0] = _aio_run_task(coro)
                orig_remove = md_el._remove_element
                cancelled: list[bool] = [False]

                def _cancel_on_remove(*args: Any, **kwargs: Any) -> None:
                    if not cancelled[0]:
                        cancelled[0] = True
                        task_obj = task_box[0]
                        cancel = getattr(task_obj, "cancel", None)
                        if callable(cancel):
                            cancel()
                    orig_remove(*args, **kwargs)

                cast("Any", md_el)._remove_element = _cancel_on_remove
            return result_signal
        accumulated_sync = ""
        try:
            for chunk in cast("Iterable[Any]", stream):
                accumulated_sync += str(chunk)
                buffer.set_value(accumulated_sync)
        except Exception as err:
            from webcompy.elements.types._error_boundary import report_unhandled_error

            report_unhandled_error(err)
        return result_signal

    def _collect_component(
        self,
        component: Any,
        props: dict[str, Any],
        slots: dict[str, Callable[[], Any]] | None = None,
    ) -> None:
        """Collect a delegated component node into the current collector.

        Args:
            component: Themed component generator to invoke.
            props: Mapping of props passed to the delegated component.
            slots: Optional mapping of slot generators passed to the component.

        """
        node = component(cast("Any", props), slots=slots) if slots else component(cast("Any", props))
        self._collect(cast("ElementAbstract", node))

    def _make_container_context(
        self,
        component: Any,
        props: dict[str, Any],
        *,
        slot_name: str = "default",
        extra_slots: dict[str, Callable[[], Any]] | None = None,
    ) -> AbstractContextManager[None]:
        """Build a context manager delegating collected children to a container.

        Args:
            component: Themed container component generator.
            props: Props mapping forwarded to the container.
            slot_name: Slot receiving the collected children.
            extra_slots: Optional additional slot generators such as a trigger label.

        Returns:
            A context manager collecting children into the container.

        """

        def _build(children: list[ElementAbstract]) -> ElementAbstract:
            snapshot = list(children)
            slots: dict[str, Callable[[], Any]] = dict(extra_slots or {})

            def _default_content() -> Any:
                if not snapshot:
                    return FragmentElement([])
                return _collector_to_element(snapshot)

            slots[slot_name] = _default_content
            return cast("ElementAbstract", component(cast("Any", props), slots=slots))

        return _GenericContainerContext(self, _build)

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

    def _mark_forms_mounted(self) -> None:
        self._forms_mounted_state["mounted"] = True
        self._unmounted_form_controllers.clear()

    def _dispose_unmounted_forms(self) -> None:
        controllers = list(self._unmounted_form_controllers)
        self._unmounted_form_controllers.clear()
        for controller in reversed(controllers):
            dispose = getattr(controller, "dispose", None)
            if callable(dispose):
                dispose()
            elif callable(controller):
                controller()

    def _remove_unmounted_form(self, controller: Any) -> None:
        try:
            self._unmounted_form_controllers.remove(controller)
        except ValueError:
            return

    def _create_child(self, collector: list[ElementAbstract]) -> FlowUI:
        child = FlowUI(_context=self._context)
        child._stack = [collector]
        child._forms_mounted_state = self._forms_mounted_state
        if self._forms_mounted_state["mounted"]:
            child._unmounted_form_controllers = []
        else:
            child._unmounted_form_controllers = self._unmounted_form_controllers
        child._active_form_context = self._active_form_context
        return child

    def _run_branch(self, callback: Callable[[FlowUI], None]) -> None:
        collector: list[ElementAbstract] = []
        child = self._create_child(collector)
        try:
            callback(child)
        except BaseException:
            child._dispose_unmounted_forms()
            raise
        for node in collector:
            self._collect(node)

    def _make_branch_generator(
        self,
        callback: Callable[[FlowUI], None] | None,
        captured: _ParameterFormContext | None,
    ) -> Callable[[], ElementChildren]:
        """Build a switch generator running one callback in a scoped child.

        Args:
            callback: Branch callback receiving a scoped ``FlowUI``, or
                ``None`` to render an empty fragment.
            captured: Parameter form context captured when the branch
                was declared, shared with the scoped child.

        Returns:
            A generator producing the branch content element.

        """

        def _generator() -> ElementChildren:
            if callback is None:
                return FragmentElement([])
            collector: list[ElementAbstract] = []
            child = self._create_child(collector)
            child._active_form_context = captured
            try:
                callback(child)
            except BaseException:
                child._dispose_unmounted_forms()
                raise
            if not collector:
                return FragmentElement([])
            return _collector_to_element(collector)

        return _generator

    def _existing_form_keys(self, ctx: _ParameterFormContext) -> set[str]:
        controller: Any = ctx._controller
        keys = set(ctx._registered_keys)
        drafts = getattr(controller, "drafts", None)
        if isinstance(drafts, Mapping):
            keys.update(str(key) for key in drafts)
        fields = getattr(controller, "_fields", None)
        if isinstance(fields, Mapping):
            keys.update(str(key) for key in fields)
        return keys

    def _register_form_input(
        self,
        name: str | None,
        committed: Any,
        draft: Any,
    ) -> tuple[str, bool]:
        """Register a committed and draft pair with the active form.

        Args:
            name: Explicit registration key, or ``None`` for an
                automatically assigned key.
            committed: Committed field or signal target.
            draft: Staged draft field or signal target.

        Returns:
            A pair of the registration key and whether it was explicit.

        Raises:
            WebComPyException: When an explicit name is blank or
                non-string, when the resolved key is a duplicate, or
                when the pair fails controller registration checks.

        """
        ctx = self._active_form_context
        if ctx is None or ctx._controller is None:
            raise WebComPyException("FlowUI input registration requires an active parameter_form")
        controller = ctx._controller
        existing = self._existing_form_keys(ctx)
        if name is not None:
            if not isinstance(name, str) or not name.strip():
                raise WebComPyException("FlowUI parameter_form input 'name' must be a non-blank string")
            if name in existing:
                raise WebComPyException(f"FlowUI parameter_form input name '{name}' is already registered")
            key = name
            explicit = True
        else:
            index = 0
            while f"field_{index}" in existing:
                index += 1
            key = f"field_{index}"
            explicit = False
        controller.register(key, committed, draft)
        ctx._registered_keys.add(key)
        return key, explicit

    def _prepare_standard(
        self,
        *,
        value: Any,
        field: Field[Any] | None,
        validators: Sequence[Validator[Any]] | None,
        name: str | None,
        default_value: Any,
    ) -> tuple[Any, Any, str | None]:
        """Prepare binding targets for a field-capable control.

        Args:
            value: Static value, caller signal, field ``value`` sentinel
                state, or the omitted sentinel.
            field: Optional form field binding.
            validators: Optional staged validators.
            name: Optional registration name.
            default_value: Initial value used when ``value`` is omitted.

        Returns:
            A triple of the staged draft (or ``None`` outside a form),
            the signal to return to the caller, and the HTML ``name``
            to forward (or ``None``).

        Raises:
            WebComPyException: When binding modes conflict, when
                non-writable signals carry validators, or when form
                registration fails.

        """
        if field is not None and validators is not None:
            raise WebComPyException("FlowUI input accepts either 'field' or 'validators', not both")
        if field is not None and value is not _UNSET:
            raise WebComPyException("FlowUI input accepts either 'field' or 'value', not both")
        in_form = self._active_form_context is not None
        if not in_form and validators is not None:
            raise WebComPyException("FlowUI input 'validators' require a parameter_form block")
        if field is not None:
            if not in_form:
                return None, field.value, name
            draft_field: Field[Any] = Field(
                Signal(_copy_initial(_peek_signal_value(field.value))),
                validators=list(getattr(field, "_validators", ())),
                name=field.name,
            )
            _key, explicit = self._register_form_input(name, field, draft_field)
            return draft_field, field.value, name if explicit else None
        if in_form:
            if isinstance(value, SignalBase):
                if validators is not None:
                    if not is_bind_target(value):
                        raise WebComPyException("FlowUI input signal with 'validators' must be writable")
                    committed_field: Field[Any] = Field(
                        cast("Signal[Any]", value), validators=list(validators), name=name
                    )
                    draft_field = Field(
                        Signal(_copy_initial(_peek_signal_value(value))), validators=list(validators), name=name
                    )
                    _key, explicit = self._register_form_input(name, committed_field, draft_field)
                    return draft_field, value, name if explicit else None
                draft_signal: Signal[Any] = Signal(_copy_initial(_peek_signal_value(value)))
                _key, explicit = self._register_form_input(name, value, draft_signal)
                return draft_signal, value, name if explicit else None
            initial = _copy_initial(default_value if value is _UNSET else value)
            if validators is not None:
                committed = Field(Signal(_copy_initial(initial)), validators=list(validators), name=name)
                draft = Field(Signal(_copy_initial(initial)), validators=list(validators), name=name)
                _key, explicit = self._register_form_input(name, committed, draft)
                return draft, committed.value, name if explicit else None
            committed_signal = Signal(_copy_initial(initial))
            draft_signal = Signal(_copy_initial(initial))
            _key, explicit = self._register_form_input(name, committed_signal, draft_signal)
            return draft_signal, committed_signal, name if explicit else None
        if isinstance(value, SignalBase):
            return None, value, name
        if value is _UNSET:
            return None, use_state(lambda: _copy_initial(default_value)), name
        return None, use_state(lambda: _copy_initial(value)), name

    def _prepare_raw(
        self,
        *,
        value: Any,
        validators: Sequence[Validator[Any]] | None,
        name: str | None,
        default_value: Any,
        supports_name: bool,
    ) -> tuple[Any, Any, str | None]:
        """Prepare binding targets for a raw-signal control.

        Args:
            value: Static value, caller signal, or the omitted sentinel.
            validators: Optional staged validators.
            name: Optional registration name.
            default_value: Initial value used when ``value`` is omitted.
            supports_name: Whether the control accepts an HTML ``name``.

        Returns:
            A triple of the signal to render, the signal to return to
            the caller, and the HTML ``name`` to forward (or ``None``).

        Raises:
            WebComPyException: When non-writable signals carry
                validators, or when form registration fails.

        """
        in_form = self._active_form_context is not None
        if not in_form:
            if validators is not None:
                raise WebComPyException("FlowUI input 'validators' require a parameter_form block")
            if isinstance(value, SignalBase):
                return value, value, name if supports_name else None
            if value is _UNSET:
                created = use_state(lambda: _copy_initial(default_value))
                return created, created, name if supports_name else None
            created_static = use_state(lambda: _copy_initial(value))
            return created_static, created_static, name if supports_name else None
        if isinstance(value, SignalBase):
            if validators is not None:
                if not is_bind_target(value):
                    raise WebComPyException("FlowUI input signal with 'validators' must be writable")
                committed_field = Field(cast("Signal[Any]", value), validators=list(validators), name=name)
                draft_field = Field(
                    Signal(_copy_initial(_peek_signal_value(value))), validators=list(validators), name=name
                )
                _key, explicit = self._register_form_input(name, committed_field, draft_field)
                html_name = name if explicit and supports_name else None
                return draft_field.value, value, html_name
            draft_signal = Signal(_copy_initial(_peek_signal_value(value)))
            _key, explicit = self._register_form_input(name, value, draft_signal)
            html_name = name if explicit and supports_name else None
            return draft_signal, value, html_name
        initial = _copy_initial(default_value if value is _UNSET else value)
        if validators is not None:
            committed = Field(Signal(_copy_initial(initial)), validators=list(validators), name=name)
            draft = Field(Signal(_copy_initial(initial)), validators=list(validators), name=name)
            _key, explicit = self._register_form_input(name, committed, draft)
            html_name = name if explicit and supports_name else None
            return draft.value, committed.value, html_name
        committed_signal = Signal(_copy_initial(initial))
        draft_signal = Signal(_copy_initial(initial))
        _key, explicit = self._register_form_input(name, committed_signal, draft_signal)
        html_name = name if explicit and supports_name else None
        return draft_signal, committed_signal, html_name

    def _apply_standard_binding(
        self,
        props: dict[str, Any],
        *,
        field: Field[Any] | None,
        draft: Any,
        returned: Any,
        html_name: str | None,
    ) -> None:
        """Populate binding props for a field-capable control.

        Args:
            props: Props mapping to populate.
            field: Original field binding, if any.
            draft: Staged draft inside a form, or ``None`` outside.
            returned: Signal returned to the caller outside a form.
            html_name: HTML ``name`` to forward, or ``None``.

        """
        if draft is not None:
            if isinstance(draft, Field):
                props["field"] = draft
            else:
                props["value"] = draft
        elif field is not None:
            props["field"] = field
        else:
            props["value"] = returned
        if html_name is not None:
            props["name"] = html_name

    def _prepare_data_editor_inside_form(
        self,
        *,
        value: Any,
        field: Field[Any] | None,
        validators: Sequence[Validator[Any]] | None,
        name: str | None,
        max_rows: int | None = None,
    ) -> tuple[Any, Field[Any], list[str] | None]:
        """Prepare staged data-editor targets inside a parameter form.

        Args:
            value: Static rows, caller signal, or the omitted sentinel.
            field: Optional form field binding.
            validators: Optional staged validators.
            name: Optional registration name.
            max_rows: Optional non-negative limit on materialized rows.

        Returns:
            A triple of the signal to return to the caller, the draft
            field to render, and any preserved schema column names.

        Raises:
            WebComPyException: When a query result, a non-writable or
                non-list external signal or field, or non-dict rows
                are supplied, or when registration fails.

        """
        from webcompy.ui._adapters import normalize_tabular

        if _is_query_result(value):
            raise WebComPyException("FlowUI.data_editor does not accept a query result inside a parameter_form")
        if field is not None:
            field_rows = _peek_signal_value(field.value)
            if not isinstance(field_rows, list) or not all(isinstance(row, dict) for row in field_rows):
                raise WebComPyException("FlowUI.data_editor field value must be a list of row mappings")
            if not is_bind_target(field.value):
                raise WebComPyException("FlowUI.data_editor field value signal must be writable")
            draft = Field(
                Signal([dict(row) for row in field_rows]),
                validators=list(getattr(field, "_validators", ())),
                name=field.name,
            )
            self._register_form_input(name, field, draft)
            return field.value, draft, None
        if isinstance(value, SignalBase):
            if not is_bind_target(value):
                raise WebComPyException("FlowUI.data_editor signal must be writable")
            signal_rows = _peek_signal_value(value)
            if not isinstance(signal_rows, list) or not all(isinstance(row, dict) for row in signal_rows):
                raise WebComPyException("FlowUI.data_editor signal value must be a list of row mappings")
            effective = () if validators is None else validators
            committed = Field(cast("Signal[Any]", value), validators=list(effective), name=name)
            draft = Field(Signal([dict(row) for row in signal_rows]), validators=list(effective), name=name)
            self._register_form_input(name, committed, draft)
            return value, draft, None
        tabular = normalize_tabular(None if value is _UNSET else value, max_rows=max_rows)
        normalized = tabular.rows
        effective = () if validators is None else validators
        committed = Field(Signal([dict(row) for row in normalized]), validators=list(effective), name=name)
        draft = Field(Signal([dict(row) for row in normalized]), validators=list(effective), name=name)
        self._register_form_input(name, committed, draft)
        return committed.value, draft, tabular.columns

    def _prepare_data_editor_outside_form(
        self,
        *,
        value: Any,
        field: Field[Any] | None,
        props: dict[str, Any],
        on_change: Callable[[list[dict[str, Any]]], None] | None,
        max_rows: int | None = None,
        explicit_columns: Sequence[Any] | None = None,
    ) -> tuple[Any, bool]:
        """Prepare data-editor binding props outside a parameter form.

        Non-signal values are normalized into rows; values that cannot
        be normalized raise ``TypeError`` or ``ValueError`` from the
        normalization step. Query results seed a mirrored signal
        synchronously when ready without raising, leaving the editor as
        the sole error reporter on materialization.

        Args:
            value: Static rows, caller signal or query result, or the
                omitted sentinel.
            field: Optional form field binding.
            props: Props mapping to populate with the binding.
            on_change: Optional caller callback for edited rows.
            max_rows: Optional non-negative limit on materialized rows.
            explicit_columns: Explicit column configuration, if supplied.

        Returns:
            A pair of the signal to return to the caller and whether
            the synchronized query-result creator must be used.

        """
        from webcompy.ui._adapters import normalize_tabular

        if field is not None:
            props["field"] = field
            if on_change is not None:
                props["on_change"] = on_change
            return field.value, False
        if _is_query_result(value):
            initial_seed: list[dict[str, Any]] = []
            try:
                if _peek_signal_value(value.error) is None and not bool(_peek_signal_value(value.is_loading)):
                    raw_seed = _peek_signal_value(value.data)
                    if raw_seed is not None:
                        initial_seed = normalize_tabular(raw_seed, max_rows=max_rows).rows
            except (TypeError, ValueError):
                initial_seed = []
            mirrored_sig: Signal[list[dict[str, Any]]] = use_state(lambda: initial_seed)
            props["value"] = value
            if on_change is not None:
                props["on_change"] = on_change
            return mirrored_sig, True
        if isinstance(value, SignalBase):
            props["value"] = value
            if on_change is not None:
                props["on_change"] = on_change
            return value, False
        tabular = normalize_tabular(None if value is _UNSET else value, max_rows=max_rows)
        normalized = tabular.rows
        created: Signal[list[dict[str, Any]]] = use_state(lambda: [dict(row) for row in normalized])
        props["value"] = created
        if explicit_columns is None and tabular.columns is not None:
            props["_initial_schema_columns"] = tabular.columns
        if on_change is not None:
            props["on_change"] = on_change
        return created, False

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


def _chain_forms_mounted_hooks(context: ComponentContext[Any], ui: FlowUI) -> None:
    get_hooks = getattr(context, "__get_lifecyclehooks__", None)
    existing = get_hooks() if callable(get_hooks) else {}

    def _wrap_hook(user_hook: Any) -> Any:
        if user_hook is None:
            return ui._mark_forms_mounted
        if inspect.iscoroutinefunction(user_hook):

            async def _async_chained() -> Any:
                ui._mark_forms_mounted()
                return await user_hook()

            return _async_chained

        def _sync_chained() -> Any:
            ui._mark_forms_mounted()
            return user_hook()

        return _sync_chained

    context.on_after_rendering(_wrap_hook(existing.get("on_after_rendering")))
    context.on_mounted(_wrap_hook(existing.get("on_mounted")))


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
                _chain_forms_mounted_hooks(context, ui)
                return ui._finalize()

            _async_setup.__name__ = builder_name
            _async_setup.__qualname__ = getattr(builder, "__qualname__", builder_name)
            _async_setup.__module__ = getattr(builder, "__module__", _async_setup.__module__)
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
            _chain_forms_mounted_hooks(context, ui)
            return ui._finalize()

        _sync_setup.__name__ = builder_name
        _sync_setup.__qualname__ = getattr(builder, "__qualname__", builder_name)
        _sync_setup.__module__ = getattr(builder, "__module__", _sync_setup.__module__)
        return component_decorator(_sync_setup)

    return cast("_FlowComponentDecorator", _decorator)
