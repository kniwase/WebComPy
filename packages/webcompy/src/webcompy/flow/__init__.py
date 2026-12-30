"""Imperative UI builder compiling builder functions into standard components.

A builder function receives a ``FlowUI`` facade and emits content through
facade calls in top-to-bottom order. ``define_flow_component`` compiles the
builder into a standard component generator, so flow components compose with
routing, declarative elements, and reactive views like any other component.
"""

from __future__ import annotations

import inspect
import math
import sys
from collections.abc import Callable, Coroutine, Mapping, Sequence
from contextlib import AbstractContextManager
from types import TracebackType
from typing import TYPE_CHECKING, Any, Protocol, TypeVar, cast, overload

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
from webcompy.signal import Signal, SignalBase, use_computed, use_state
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


def _incoming_candidate() -> tuple[bool, Any]:
    """Read the incoming value from the setter frame invoking a callback.

    ``on_before_updating`` callbacks receive the previous value and run
    before the new value is stored, so the incoming sequence is read
    from the ``set_value`` or reactive-list mutation frame currently
    on the call stack.

    Returns:
        A pair of whether a candidate was found and the candidate
        sequence to validate.

    """
    current_frame = inspect.currentframe()
    current = current_frame.f_back if current_frame is not None else None
    try:
        while current is not None:
            frame_name = current.f_code.co_name
            frame_locals = current.f_locals
            if frame_name == "set_value" and "new_value" in frame_locals:
                return True, frame_locals["new_value"]
            if frame_name == "method" and "args" in frame_locals and "instance" in frame_locals:
                args = frame_locals["args"]
                instance = frame_locals["instance"]
                method_name = getattr(frame_locals.get("reactive_obj_method"), "__name__", "")
                if not isinstance(instance, SignalBase):
                    return False, None
                try:
                    base = list(_peek_signal_value(instance))
                except Exception:
                    return False, None
                if method_name == "append" and len(args) >= 2:
                    base.append(args[1])
                    return True, base
                if method_name == "extend" and len(args) >= 2:
                    base.extend(list(args[1]))
                    return True, base
                if method_name == "insert" and len(args) >= 3:
                    base.insert(args[1], args[2])
                    return True, base
                if method_name == "__setitem__" and len(args) >= 3:
                    try:
                        base[args[1]] = args[2]
                    except Exception:
                        return False, None
                    return True, base
                return False, None
            current = current.f_back
        return False, None
    finally:
        current = None
        if current_frame is not None:
            del current_frame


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
            if isinstance(items, SignalBase):

                def _validate_before(_old_value: Any) -> None:
                    found, candidate = _incoming_candidate()
                    if found:
                        _raise_on_duplicate_keys(candidate, key)

                validator_node = items.on_before_updating(_validate_before)
                cast("Any", node)._add_callback_node(validator_node)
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

        default_value: Any = [] if multiple is True else ""
        render_signal, returned, html_name = self._prepare_raw(
            value=value, validators=validators, name=name, default_value=default_value, supports_name=False
        )
        props: dict[str, Any] = {"value": render_signal}
        if html_name is not None:
            props["name"] = html_name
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

    def data_editor(
        self,
        value: Any = _UNSET,
        *,
        field: Field[Any] | None = None,
        validators: Sequence[Validator[Any]] | None = None,
        name: str | None = None,
        columns: Sequence[Any] | None = None,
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
        if self._active_form_context is not None:
            returned = self._prepare_data_editor_inside_form(value=value, field=field, validators=validators, name=name)
            props["field"] = returned[1]
            returned_signal = returned[0]
            if on_change is not None:
                props["on_change"] = on_change
        else:
            returned_signal = self._prepare_data_editor_outside_form(
                value=value, field=field, props=props, on_change=on_change
            )
        if columns is not None:
            props["columns"] = columns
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
        self._collect(cast("ElementAbstract", DataEditor(cast("Any", props))))
        return cast("Signal[Any]", returned_signal)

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

    def _remove_unmounted_form(self, controller: Any) -> None:
        try:
            self._unmounted_form_controllers.remove(controller)
        except ValueError:
            return

    def _create_child(self, collector: list[ElementAbstract]) -> FlowUI:
        child = FlowUI(_context=self._context)
        child._stack = [collector]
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
                Signal(_peek_signal_value(field.value)),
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
                    draft_field = Field(Signal(_peek_signal_value(value)), validators=list(validators), name=name)
                    _key, explicit = self._register_form_input(name, committed_field, draft_field)
                    return draft_field, value, name if explicit else None
                draft_signal: Signal[Any] = Signal(_peek_signal_value(value))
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
                draft_field = Field(Signal(_peek_signal_value(value)), validators=list(validators), name=name)
                _key, explicit = self._register_form_input(name, committed_field, draft_field)
                html_name = name if explicit and supports_name else None
                return draft_field.value, value, html_name
            draft_signal = Signal(_peek_signal_value(value))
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
    ) -> tuple[Any, Field[Any]]:
        """Prepare staged data-editor targets inside a parameter form.

        Args:
            value: Static rows, caller signal, or the omitted sentinel.
            field: Optional form field binding.
            validators: Optional staged validators.
            name: Optional registration name.

        Returns:
            A pair of the signal to return to the caller and the draft
            field to render.

        Raises:
            WebComPyException: When a query result, a non-writable or
                non-list external signal or field, or non-dict rows
                are supplied, or when registration fails.

        """
        from webcompy.ui.headless._data_editor import _normalize_rows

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
            return field.value, draft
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
            return value, draft
        normalized = _normalize_rows(None if value is _UNSET else value)
        effective = () if validators is None else validators
        committed = Field(Signal([dict(row) for row in normalized]), validators=list(effective), name=name)
        draft = Field(Signal([dict(row) for row in normalized]), validators=list(effective), name=name)
        self._register_form_input(name, committed, draft)
        return committed.value, draft

    def _prepare_data_editor_outside_form(
        self,
        *,
        value: Any,
        field: Field[Any] | None,
        props: dict[str, Any],
        on_change: Callable[[list[dict[str, Any]]], None] | None,
    ) -> Any:
        """Prepare data-editor binding props outside a parameter form.

        Non-signal values are normalized into rows; values that cannot
        be normalized raise ``TypeError`` from the normalization step.

        Args:
            value: Static rows, caller signal or query result, or the
                omitted sentinel.
            field: Optional form field binding.
            props: Props mapping to populate with the binding.
            on_change: Optional caller callback for edited rows.

        Returns:
            The signal to return to the caller.

        """
        from webcompy.ui.headless._data_editor import _normalize_rows

        if field is not None:
            props["field"] = field
            if on_change is not None:
                props["on_change"] = on_change
            return field.value
        if _is_query_result(value):
            mirrored: Signal[list[dict[str, Any]]] = use_state(lambda: [])
            props["value"] = value

            def _sync_rows(rows: list[dict[str, Any]]) -> None:
                mirrored.value = [dict(row) for row in rows]
                if on_change is not None:
                    on_change(rows)

            props["on_change"] = _sync_rows
            return mirrored
        if isinstance(value, SignalBase):
            props["value"] = value
            if on_change is not None:
                props["on_change"] = on_change
            return value
        normalized = _normalize_rows(None if value is _UNSET else value)
        created: Signal[list[dict[str, Any]]] = use_state(lambda: [dict(row) for row in normalized])
        props["value"] = created
        if on_change is not None:
            props["on_change"] = on_change
        return created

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
