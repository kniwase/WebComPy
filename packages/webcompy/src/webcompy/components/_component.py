"""The ``Component`` element node hosting user-defined component setup functions."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine, Generator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from inspect import iscoroutinefunction
from typing import TYPE_CHECKING, Any, TypeAlias, TypeGuard, cast
from uuid import UUID, uuid4

from webcompy.components._context_manager import component_context
from webcompy.components._libs import (
    ComponentProperty,
    ComponentTemplateResult,
    Context,
    WebComPyComponentException,
    generate_id,
)
from webcompy.di._scope import DIScope, _active_di_scope, _get_app_di_scope
from webcompy.elements.typealias._element_property import ElementChildren
from webcompy.elements.typealias._html_tag_names import HtmlTags
from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._element import Element, ElementBase
from webcompy.exception import WebComPyException
from webcompy.ports._dom import DOMNode
from webcompy.signal import ReactiveDict, SignalBase, computed_property

if TYPE_CHECKING:
    from webcompy.app._render_context import RenderContext
    from webcompy.components._generator import ComponentGenerator

_active_app_context: ContextVar[RenderContext | None] = ContextVar("_active_app_context", default=None)

_app_instance: Any = None


def _noop_lifecycle_hook() -> None:
    return None


cast("Any", _noop_lifecycle_hook).__webcompy_noop__ = True


def _set_app_instance(app: Any | None) -> None:
    global _app_instance
    _app_instance = app


def _get_app_instance() -> Any:
    return _app_instance


def _is_hydration_payload_open() -> bool:
    """Return True if the hydration transfer payload may still be consumed.

    The payload is scoped to the initial hydration window. The window is
    tracked on the active ``RenderContext`` (``_hydration_payload_closed``).
    Resolution mirrors ``_resolve_active_render_context``: the active
    ``RenderContext`` is looked up via ``_active_app_context``, falling back
    to the per-app ``_render_context_cv`` and then the module-level
    ``_app_instance`` fallback, so the window closes and the check remains
    consistent even when the render task does not carry ``ContextVar``
    propagation (e.g., a Pyodide JavaScript-originated callback). When no
    channel yields a context (e.g., unit tests) the function returns
    ``True`` — the default open state.
    """
    ctx = _active_app_context.get()
    if ctx is not None:
        return not getattr(ctx, "_hydration_payload_closed", False)
    fallback = _get_app_instance()
    if fallback is not None:
        app = getattr(fallback, "_app", None)
        if app is not None and hasattr(app, "_render_context_cv"):
            try:
                per_app_ctx = app._render_context_cv.get()
            except LookupError:
                per_app_ctx = None
            if per_app_ctx is not None:
                return not getattr(per_app_ctx, "_hydration_payload_closed", False)
        return not getattr(fallback, "_hydration_payload_closed", False)
    return True


def start_defer_after_rendering() -> None:
    app = _active_app_context.get() or _get_app_instance()
    if app is not None:
        app._defer_depth += 1
    else:
        pass


def end_defer_after_rendering() -> list[Callable[[], None]]:
    app = _active_app_context.get() or _get_app_instance()
    if app is not None:
        app._defer_depth -= 1
        callbacks = app._deferred_callbacks[:]
        app._deferred_callbacks.clear()
        return callbacks
    return []


def _find_staging_deferred_callbacks(element: ElementAbstract) -> list[Callable[..., Any]] | None:
    current: ElementAbstract | None = element
    while current is not None:
        callbacks = getattr(current, "_staging_deferred_callbacks", None)
        if callbacks is not None:
            return cast("list[Callable[..., Any]]", callbacks)
        current = getattr(current, "_parent", None)
    return None


FuncComponentDef: TypeAlias = (
    Callable[[Context[Any]], ComponentTemplateResult]
    | Callable[[Context[Any]], Coroutine[Any, Any, ComponentTemplateResult]]
)


def _is_function_style_component_def(obj: Any) -> TypeGuard[FuncComponentDef]:
    return bool(callable(obj) and getattr(obj, "__webcompy_component_definition__", None))


def _normalize_component_template(template: ComponentTemplateResult | None) -> list[ElementChildren]:
    if template is None:
        return []
    if isinstance(template, list):
        normalized: list[ElementChildren] = template
    elif isinstance(template, tuple):
        normalized = list(template)
    else:
        normalized = [template]
    from webcompy.elements._dsl import SlotEntry

    for child in normalized:
        if isinstance(child, SlotEntry):
            raise WebComPyComponentException(
                f"slot({child.name!r}) can only be used directly inside a component subscript '[...]'"
            )
        if not isinstance(child, (ElementAbstract, SignalBase, str, type(None))):
            raise WebComPyComponentException(
                "Component children must be elements, text, or signals; "
                f"nested sequences are not allowed (got {type(child).__name__})"
            )
    return normalized


class HeadPropsStore:
    def __init__(self) -> None:
        self.titles = ReactiveDict[UUID, str]({})
        self.head_metas = ReactiveDict[UUID, dict[str, dict[str, str]]]({})
        self._app_title: str | None = None

    @computed_property
    def title(self):
        values = tuple(self.titles.values())
        return values[-1] if values else self._app_title

    @computed_property
    def head_meta(self):
        return {key: attributes for meta in self.head_metas.values() for key, attributes in meta.items()}


class Component(ElementBase):
    """Element node that runs a component definition and renders its result.

    A ``Component`` wraps a function-style component definition: it creates
    the component ``Context`` (props, slots, lifecycle hooks, title/meta
    access), runs the setup function to obtain the template, and drives the
    lifecycle hooks (``on_before_rendering``, ``on_after_rendering``,
    ``on_before_destroy``, ``on_mounted``, ``on_unmounted``) around
    rendering, mounting, and removal. Async setup functions are supported
    through a two-phase render pipeline.

    Normally obtained by calling a ``ComponentGenerator`` (the object
    returned by ``define_component``); the framework constructs one per
    component instantiation site.

    Args:
        component_def: The component setup function.
        props: Props object passed to the setup function.
        slots: Mapping of slot names to child generators.
        generator: The ``ComponentGenerator`` producing custom element
            metadata for named components.
        _defer_setup: When ``True``, defer running setup until the component
            is adopted, rendered, hydrated, or mounted.
        _key: Optional reconciliation key associated with this instance.
        _has_explicit_slots: Whether explicit ``slots=`` or subscript slots
            were already supplied on this instance.
        _dsl_spec: Retained invocation metadata used to re-derive eager slot
            content on subsequent requests.
        _captured_di_scope: DI scope captured at invocation time for deferred
            setup execution.
        _captured_app_context: App render context captured at invocation time
            for deferred setup execution.

    """

    def __init__(
        self,
        component_def: FuncComponentDef,
        props: Any,
        slots: dict[str, Callable[[], ElementChildren]],
        generator: ComponentGenerator[Any] | None = None,
        *,
        _defer_setup: bool = False,
        _key: str | int | None = None,
        _has_explicit_slots: bool = False,
        _dsl_spec: Any = None,
        _captured_di_scope: DIScope | None = None,
        _captured_app_context: Any = None,
    ) -> None:
        self._instance_id = uuid4()
        self._attrs = {}
        self._event_handlers = {}
        self._ref = None
        self._children = []
        self._head_props: HeadPropsStore | None = None
        self._generator = generator
        if generator is not None:
            self._tag_name = cast("HtmlTags", generator.custom_element_name)
        self._pending_async_template: Coroutine[Any, Any, ComponentTemplateResult] | None = None
        self._parent_di_scope: DIScope | None = None
        self._child_di_scope: DIScope | None = None
        self._pending_async_cleanup_done: bool = False
        self._pending_css_refs: tuple[Any, ...] = ()
        self._async_results: list = []
        self._async_setup_extracted: bool = False
        self._error_captured_hooks: list[Callable[[Exception], Any]] = []
        self._observed_props: ReactiveDict[str, Any] | None = None
        self._custom_element_binding: Any = None
        self._custom_element_port: Any = None
        self._host_port: Any = None
        self._mount_delivered: bool = False
        self._flush_scheduled: bool = False
        self._destroyed: bool = False
        self._setup_done: bool = False
        self._reconciliation_key: str | int | None = _key
        self._has_explicit_slots: bool = _has_explicit_slots
        self._dsl_spec: Any = _dsl_spec
        self._render_state: Any = None
        self._pending_setup: tuple[FuncComponentDef, Any, dict[str, Callable[[], ElementChildren]]] | None = (
            component_def,
            props,
            slots,
        )
        super().__init__()
        if _defer_setup:
            self._captured_di_scope: DIScope | None = (
                _captured_di_scope
                if _captured_di_scope is not None
                else (_active_di_scope.get(None) or _get_app_di_scope())
            )
            self._captured_app_context: Any = (
                _captured_app_context
                if _captured_app_context is not None
                else (_active_app_context.get() or _get_app_instance())
            )
            if isinstance(self._dsl_spec, dict):
                self._dsl_spec.setdefault("captured_di_scope", self._captured_di_scope)
                self._dsl_spec.setdefault("captured_app_context", self._captured_app_context)
        else:
            self._captured_di_scope = _captured_di_scope
            self._captured_app_context = _captured_app_context
            self._ensure_setup()

    def _ensure_setup(self) -> None:
        if self._setup_done:
            return
        pending = self._pending_setup
        if pending is None:
            return
        self._pending_setup = None
        self._setup_done = True
        component_def, props, slots = pending
        property = self.__setup(component_def, props, slots)
        self._property = property
        if self._pending_async_template is None:
            self._init_component(property)

    @property
    def _parent(self) -> Any:
        return ElementBase._parent.fget(self)  # type: ignore[misc]

    @_parent.setter
    def _parent(self, parent: Any) -> None:
        ElementBase._parent.fset(self, parent)  # type: ignore[misc]
        self._ensure_setup()

    def __getitem__(self, children: Any) -> Component:
        """Return a new deferred component with subscript slots attached.

        Args:
            children: Single child or tuple of children (including ``slot()``
                entries) passed in ``[...]``.

        Returns:
            A new not-yet-set-up ``Component`` carrying the projected slots.

        Raises:
            WebComPyComponentException: If setup has already run, if explicit
                ``slots=`` or subscript slots were already supplied, if a
                ``slot("name")`` entry has no children, or if duplicate slot
                names are declared.

        """
        from webcompy.elements._dsl import (
            SlotEntry,
            _build_eager_slot_generator,
            _flatten_children,
        )

        if self._setup_done:
            raise WebComPyComponentException("Cannot subscript a component after its setup has already run")
        if self._has_explicit_slots:
            raise WebComPyComponentException("Cannot combine subscript slots '[...]' with explicit slots=")
        pending = self._pending_setup
        if pending is None:
            raise WebComPyComponentException("Cannot subscript a component without pending setup")
        component_def, props, existing_slots = pending

        flat = _flatten_children(children, allow_slot_entry=True)
        named_eager: dict[str, list[Any]] = {}
        named_lazy: dict[str, Callable[[], ElementChildren]] = {}
        default_items: list[Any] = []

        for item in flat:
            if isinstance(item, SlotEntry):
                target = item.name
                if target in named_eager or target in named_lazy or (target == "default" and default_items):
                    raise WebComPyComponentException(f"Duplicate slot '{target}' on component subscript")
                if item.is_lazy:
                    assert item._generator is not None
                    named_lazy[target] = item._generator
                else:
                    if item._items is None:
                        raise WebComPyComponentException(
                            f"Named slot({target!r}) must be subscripted with children or given a generator callable"
                        )
                    named_eager[target] = list(item._items)
            else:
                if "default" in named_eager or "default" in named_lazy:
                    raise WebComPyComponentException(
                        "Cannot mix regular default children with explicit slot('default') or slot(generator)"
                    )
                default_items.append(item)

        merged_slots: dict[str, Callable[[], ElementChildren]] = dict(existing_slots)
        for name, gen in named_lazy.items():
            merged_slots[name] = gen
        for name, items in named_eager.items():
            merged_slots[name] = _build_eager_slot_generator(name, items)
        if default_items:
            merged_slots["default"] = _build_eager_slot_generator("default", default_items)

        dsl_spec = {
            "component_def": component_def,
            "props": props,
            "generator": self._generator,
            "key": self._reconciliation_key,
            "named_eager": named_eager,
            "named_lazy": named_lazy,
            "default_items": default_items,
            "captured_di_scope": self._captured_di_scope,
            "captured_app_context": self._captured_app_context,
        }
        return Component(
            component_def,
            props,
            merged_slots,
            generator=self._generator,
            _defer_setup=True,
            _key=self._reconciliation_key,
            _has_explicit_slots=True,
            _dsl_spec=dsl_spec,
            _captured_di_scope=self._captured_di_scope,
            _captured_app_context=self._captured_app_context,
        )

    @contextmanager
    def _di_setup_scope(self) -> Generator[None]:
        from webcompy.di import _pending_di_parent

        parent = self._parent_di_scope
        if parent is None:
            yield
            return
        pending_token = _pending_di_parent.set(parent)
        active_scope_token = _active_di_scope.set(parent)
        try:
            yield
        finally:
            current = _active_di_scope.get(None)
            if (
                current is not None
                and current is not parent
                and current._parent is parent
                and self._child_di_scope is None
            ):
                self._child_di_scope = current
            _active_di_scope.reset(active_scope_token)
            _pending_di_parent.reset(pending_token)

    def __setup(
        self,
        component_def: FuncComponentDef,
        props: Any,
        slots: dict[str, Callable[[], ElementChildren]],
    ) -> ComponentProperty:
        from webcompy.components._context_manager import ComponentRenderState, component_context
        from webcompy.di import inject
        from webcompy.di._keys import _HEAD_PROPS_KEY
        from webcompy.signal._effect import create_effect_scope

        component_name = getattr(component_def, "__name__", repr(component_def))
        captured = self._captured_di_scope
        if captured is not None and captured._disposed:
            captured = None
        self._parent_di_scope = captured or _active_di_scope.get(None) or _get_app_di_scope()
        self._child_di_scope = None
        with self._di_setup_scope():
            head_props = inject(_HEAD_PROPS_KEY)
        self._head_props = head_props
        props_for_context = self._prepare_props_for_setup(props)
        app_ctx = self._captured_app_context or _active_app_context.get() or _get_app_instance()
        next_transfer_id = getattr(app_ctx, "_next_transfer_id", None)
        transfer_id = next_transfer_id(component_name) if next_transfer_id is not None else generate_id(component_name)
        context = Context(
            props_for_context,
            slots,
            component_name,
            lambda: head_props.title.value,
            lambda: head_props.head_meta.value,
            self._set_title,
            self._set_meta,
            generator=self._generator,
            transfer_id=transfer_id,
        )
        scope = create_effect_scope()

        def _framework_cleanup():
            if self._child_di_scope is not None:
                self._child_di_scope.dispose()
            scope.dispose()

        self._render_state = ComponentRenderState(
            context=context,
            effect_scope=scope,
            framework_cleanup=_framework_cleanup,
        )

        app_ctx_token = None
        if app_ctx is not None and _active_app_context.get() is not app_ctx:
            app_ctx_token = _active_app_context.set(app_ctx)
        try:
            with component_context(self._render_state), self._di_setup_scope():
                if iscoroutinefunction(component_def):
                    coro = component_def(context)
                    self._pending_async_template = coro
                    template: ComponentTemplateResult | None = None
                else:
                    template = cast("ComponentTemplateResult", component_def(context))
        finally:
            if app_ctx_token is not None:
                _active_app_context.reset(app_ctx_token)

        self._async_results = list(context._async_results)
        self._error_captured_hooks = list(context._error_captured_hooks)
        self._merge_transferables(context)

        if self._pending_async_template is None:
            self._async_setup_extracted = True

        hooks = context.__get_lifecyclehooks__()
        original_on_before_destroy = hooks.get("on_before_destroy", lambda: None)

        def on_before_destroy_with_scope_cleanup():
            self._render_state.framework_cleanup()
            original_on_before_destroy()

        return {
            "component_id": generate_id(component_name),
            "component_name": component_name,
            "transfer_id": transfer_id,
            "template": template,
            "on_before_rendering": hooks.get("on_before_rendering", lambda: None),
            "on_after_rendering": hooks.get("on_after_rendering", lambda: None),
            "on_before_destroy": on_before_destroy_with_scope_cleanup,
            "on_mounted": hooks.get("on_mounted", _noop_lifecycle_hook),
            "on_unmounted": hooks.get("on_unmounted", _noop_lifecycle_hook),
        }

    def _prepare_props_for_setup(self, props: Any) -> Any:
        if self._generator is None or not self._generator.observed_attributes:
            return props
        if props is None:
            props_for_context: ReactiveDict[str, Any] = ReactiveDict({})
        elif isinstance(props, ReactiveDict):
            props_for_context = ReactiveDict(dict(props.value))
        elif isinstance(props, Mapping):
            props_for_context = ReactiveDict(dict(props))
        else:
            raise WebComPyComponentException("Components with observed_attributes require mapping props (or None)")
        for prop_key in self._generator.observed_prop_keys.values():
            if prop_key not in props_for_context.value:
                props_for_context[prop_key] = None
        self._observed_props = props_for_context
        return props_for_context

    def _init_component(self, property: ComponentProperty):
        generator = self._generator
        if generator is not None:
            self._tag_name = cast("HtmlTags", generator.custom_element_name)
            host_classes: list[str] = []
            pending_refs: list[Any] = []
            if generator._display_class is not None:
                host_classes.append(str(generator._display_class))
                pending_refs.append(generator._display_class)
            if generator._cls_value:
                host_classes.append(generator._cls_value)
                pending_refs.extend(generator._cls_refs)
            self._attrs = {"webcompy-component": property["component_name"]}
            if host_classes:
                self._attrs["class"] = " ".join(host_classes)
            self._pending_css_refs = tuple(pending_refs)
            if self._pending_css_refs:
                from webcompy.css._collector import _record_css_refs

                _record_css_refs(self._pending_css_refs)
            self._event_handlers = {}
            self._ref = None
            self._preserve_children = False
            self._init_children(_normalize_component_template(property["template"]))
            self._property = property
            return
        # Framework-internal path (AppDocumentRoot only): generator is None.
        # The mount-point node cannot be a custom element, so this branch
        # adopts the template root element as the component node.
        node = property["template"]
        if not isinstance(node, Element):
            raise WebComPyException("Root Node of Component must be instance of 'Element'")
        self._tag_name = node._tag_name
        self._attrs = {
            **node._attrs,
            "webcompy-component": property["component_name"],
        }
        self._pending_css_refs = tuple(getattr(node, "_pending_css_refs", ()))
        if hasattr(node, "__signal_members__"):
            for member_name, member_sig in node.__signal_members__.items():
                self.__set_signal_member__(member_name, member_sig)
            node.__signal_members__.clear()
        if hasattr(node, "_deferred_computed_attrs") and node._deferred_computed_attrs:
            self._deferred_computed_attrs = dict(node._deferred_computed_attrs)
            node._deferred_computed_attrs.clear()
        self._event_handlers = node._event_handlers
        self._ref = node._ref
        self._preserve_children = node._preserve_children
        self._init_children(node._children)
        self._property = property

    def _clear_head_props(self) -> None:
        if self._head_props is not None:
            if self._instance_id in self._head_props.titles:
                del self._head_props.titles[self._instance_id]
            if self._instance_id in self._head_props.head_metas:
                del self._head_props.head_metas[self._instance_id]

    def _cleanup_pending_async(self):
        if self._pending_async_cleanup_done:
            return
        self._pending_async_cleanup_done = True
        self._pending_async_template = None
        self._clear_head_props()
        try:
            if self._render_state is not None:
                hooks = self._render_state.context.__get_lifecyclehooks__()
                user_on_before_destroy = hooks.get("on_before_destroy", lambda: None)
                framework_cleanup = self._render_state.framework_cleanup

                def on_before_destroy_with_scope_cleanup():
                    framework_cleanup()
                    user_on_before_destroy()

                self._property["on_before_destroy"] = on_before_destroy_with_scope_cleanup
            self._property["on_before_destroy"]()
        except Exception as err:
            from webcompy.elements.types._error_boundary import route_error_deferred

            route_error_deferred(self, err)
        finally:
            self._property["on_before_destroy"] = lambda: None
        self._error_captured_hooks.clear()
        for cb in self._callback_nodes:
            from webcompy.signal._graph import consumer_destroy

            consumer_destroy(cb)
        self._callback_nodes.clear()
        self.__purge_signal_members__()

    def _merge_transferables(self, context: Any) -> None:
        for key, sig in context._transferable_signals.items():
            self.__set_signal_member__(key, sig)

    def _refresh_async_setup_results(self) -> None:
        if self._render_state is None:
            return
        context = self._render_state.context
        hooks = context.__get_lifecyclehooks__()
        self._property["on_before_rendering"] = hooks.get("on_before_rendering", lambda: None)
        self._property["on_after_rendering"] = hooks.get("on_after_rendering", lambda: None)
        user_on_before_destroy = hooks.get("on_before_destroy", lambda: None)
        framework_cleanup = self._render_state.framework_cleanup

        def on_before_destroy_with_scope_cleanup():
            framework_cleanup()
            user_on_before_destroy()

        self._property["on_before_destroy"] = on_before_destroy_with_scope_cleanup
        self._property["on_mounted"] = hooks.get("on_mounted", lambda: None)
        self._property["on_unmounted"] = hooks.get("on_unmounted", lambda: None)
        self._async_results = list(context._async_results)
        self._error_captured_hooks = list(context._error_captured_hooks)
        self._merge_transferables(context)
        self._async_setup_extracted = True

    async def _render(self):
        self._ensure_setup()
        if self._pending_async_template is not None:
            from webcompy.di import inject
            from webcompy.di._keys import SUSPENSE_RESOLVING_KEY

            if not inject(SUSPENSE_RESOLVING_KEY, default=False):
                try:
                    with component_context(self._render_state), self._di_setup_scope():
                        template = await self._pending_async_template
                except (asyncio.CancelledError, Exception):
                    self._cleanup_pending_async()
                    try:
                        parent = self._parent
                    except AttributeError:
                        parent = None
                    if parent is not None and self in parent._children:
                        parent._children.remove(self)
                    raise
                self._pending_async_template = None
                property = self._property
                property["template"] = template
                self._refresh_async_setup_results()
                self._init_component(property)
                if self._node_cache is not None and self._custom_element_binding is not None:
                    self._schedule_connection_flush()
        if not self._async_setup_extracted and self._render_state is not None:
            self._refresh_async_setup_results()
        on_before = self._property["on_before_rendering"]
        try:
            if iscoroutinefunction(on_before):
                await on_before()
            else:
                on_before()
        except Exception as err:
            from webcompy.elements.types._error_boundary import route_error_deferred

            route_error_deferred(self, err)
            return
        await super()._render()
        on_after = self._property["on_after_rendering"]
        staging_callbacks = _find_staging_deferred_callbacks(self)
        if staging_callbacks is not None:
            staging_callbacks.append(on_after)
            return
        app = _active_app_context.get() or _get_app_instance()
        if app is not None and app._defer_depth > 0:
            app._deferred_callbacks.append(on_after)
        else:
            try:
                if iscoroutinefunction(on_after):
                    await on_after()
                else:
                    on_after()
            except Exception as err:
                from webcompy.elements.types._error_boundary import route_error_deferred

                route_error_deferred(self, err)

    def _remove_element(self, recursive: bool = True, remove_node: bool = True):
        if not self._setup_done:
            self._pending_setup = None
            self._dispose_custom_element_binding()
            return
        if self._pending_async_template is not None:
            self._cleanup_pending_async()
            self._dispose_custom_element_binding()
            return
        self._clear_head_props()
        node = self._node_cache
        if remove_node and node is not None and self._mount_delivered:
            node.remove()
            early_removed = True
        else:
            early_removed = False
        if self._mount_delivered:
            port = self._custom_element_port
            connected = False
            if node is not None:
                if port is not None:
                    connected = port.is_document_connected(node)
                else:
                    connected = bool(getattr(node, "isConnected", False))
            self._mount_delivered = False
            if not connected:
                self._invoke_hook("on_unmounted")
        try:
            self._property["on_before_destroy"]()
        except Exception as err:
            from webcompy.elements.types._error_boundary import route_error_deferred

            route_error_deferred(self, err)
        self._error_captured_hooks.clear()
        super()._remove_element(recursive, remove_node and not early_removed)
        self._dispose_custom_element_binding()

    def _detach_from_node(self) -> None:
        if not self._setup_done:
            self._pending_setup = None
            self._dispose_custom_element_binding()
            return
        if self._pending_async_template is not None:
            self._cleanup_pending_async()
            self._dispose_custom_element_binding()
            return
        self._clear_head_props()
        node = self._node_cache
        if self._mount_delivered:
            port = self._custom_element_port
            connected = False
            if node is not None:
                if port is not None:
                    connected = port.is_document_connected(node)
                else:
                    connected = bool(getattr(node, "isConnected", False))
            self._mount_delivered = False
            if not connected:
                self._invoke_hook("on_unmounted")
        try:
            self._property["on_before_destroy"]()
        except Exception as err:
            from webcompy.elements.types._error_boundary import route_error_deferred

            route_error_deferred(self, err)
        self._error_captured_hooks.clear()
        super()._detach_from_node()
        self._dispose_custom_element_binding()

    def _get_belonging_component(self):
        self._ensure_setup()
        return self._property["component_id"]

    def _get_belonging_components(self) -> tuple[Component, ...]:
        return (*self._parent._get_belonging_components(), self)

    def _preserves_all_node_attributes(self) -> bool:
        return self._generator is not None

    def _create_node(self) -> DOMNode:
        self._ensure_setup()
        generator = self._generator
        if generator is not None:
            from webcompy.di import inject
            from webcompy.ports._keys import CUSTOM_ELEMENT_PORT_KEY

            port = inject(CUSTOM_ELEMENT_PORT_KEY, default=None)
            if port is None:
                raise WebComPyComponentException(
                    f"Custom element port is not available for named component '{generator.custom_element_name}'"
                )
            port.ensure_defined(
                generator.custom_element_name,
                generator.observed_attributes,
                generator.definition_key,
            )
        return super()._create_node()

    def _init_new_node(self, node: DOMNode) -> None:
        super()._init_new_node(node)
        self._bind_custom_element(node)

    def _adopt_node(self, node: DOMNode) -> None:
        self._ensure_setup()
        super()._adopt_node(node)
        self._bind_custom_element(node)

    def _hydrate_node(self):
        self._ensure_setup()
        if self._pending_async_template is not None:
            return None
        return super()._hydrate_node()

    def _has_connection_hooks(self) -> bool:
        if self._pending_async_template is not None:
            return True
        prop = getattr(self, "_property", None)
        if prop is None:
            return True
        return (
            prop.get("on_mounted") is not _noop_lifecycle_hook or prop.get("on_unmounted") is not _noop_lifecycle_hook
        )

    def _bind_custom_element(self, node: DOMNode) -> None:
        generator = self._generator
        if generator is None:
            return
        from webcompy.di import inject
        from webcompy.ports._keys import CUSTOM_ELEMENT_PORT_KEY, HOST_PORT_KEY

        port = inject(CUSTOM_ELEMENT_PORT_KEY, default=None)
        if port is None:
            raise WebComPyComponentException(
                f"Custom element port is not available for named component '{generator.custom_element_name}'"
            )
        self._custom_element_port = port
        self._host_port = inject(HOST_PORT_KEY, default=None)
        if self._host_port is None:
            raise WebComPyComponentException(
                f"Host port is not available for named component '{generator.custom_element_name}'"
            )
        if self._custom_element_binding is not None:
            self._custom_element_binding.dispose()
            self._custom_element_binding = None
        # Unlike _dispose_custom_element_binding (destroy paths), a re-bind of
        # the same instance keeps _mount_delivered: the node may have stayed
        # connected across the re-init, so a move must not re-fire on_mounted.
        self._destroyed = False
        port.ensure_defined(
            generator.custom_element_name,
            generator.observed_attributes,
            generator.definition_key,
        )
        has_conn = self._has_connection_hooks()
        binding = port.bind(
            node,
            observed_attributes=generator.observed_attributes,
            on_connected=self._on_custom_element_connected if has_conn else _noop_lifecycle_hook,
            on_disconnected=self._on_custom_element_disconnected if has_conn else _noop_lifecycle_hook,
            on_attribute_changed=self._on_custom_element_attribute_changed,
        )
        self._custom_element_binding = binding
        self._sync_observed_attributes(node)
        if has_conn and port.is_document_connected(node) and self._pending_async_template is None:
            self._schedule_connection_flush()

    def _dispose_custom_element_binding(self) -> None:
        self._destroyed = True
        self._mount_delivered = False
        binding = self._custom_element_binding
        self._custom_element_binding = None
        if binding is not None:
            binding.dispose()

    def _sync_observed_attributes(self, node: DOMNode) -> None:
        if self._observed_props is None or self._generator is None:
            return
        from webcompy.di import inject
        from webcompy.ports._keys import FFI_PORT_KEY

        ffi = inject(FFI_PORT_KEY, default=None)
        for attr_name, prop_key in self._generator.observed_prop_keys.items():
            raw = node.getAttribute(attr_name)
            if raw is None or (ffi is not None and ffi.is_none(raw)):
                continue
            value = str(raw)
            if self._observed_props.value.get(prop_key) != value:
                self._observed_props[prop_key] = value

    def _on_custom_element_attribute_changed(self, name: str, new_value: str | None) -> None:
        if self._observed_props is None or self._generator is None:
            return
        prop_key = self._generator.observed_prop_keys.get(name)
        if prop_key is None:
            return
        if self._observed_props.value.get(prop_key) != new_value:
            self._observed_props[prop_key] = new_value

    def _on_custom_element_connected(self) -> None:
        self._schedule_connection_flush()

    def _on_custom_element_disconnected(self) -> None:
        self._schedule_connection_flush()

    def _schedule_connection_flush(self) -> None:
        if self._destroyed or self._flush_scheduled:
            return
        self._flush_scheduled = True
        host_port = self._host_port
        if host_port is None:
            raise WebComPyComponentException("Host port is not available for custom element connection scheduling")
        host_port.schedule_macro_task(self._flush_connection_state)

    def _flush_connection_state(self) -> None:
        self._flush_scheduled = False
        if self._destroyed:
            return
        if self._pending_async_template is not None:
            return
        node = self._node_cache
        if node is None:
            return
        port = self._custom_element_port
        connected = port.is_document_connected(node) if port is not None else bool(getattr(node, "isConnected", False))
        if connected and not self._mount_delivered:
            self._mount_delivered = True
            self._invoke_hook("on_mounted")
        elif not connected and self._mount_delivered:
            self._mount_delivered = False
            self._invoke_hook("on_unmounted")

    def _invoke_hook(self, key: str) -> None:
        hook = self._property.get(key)
        if hook is None:
            return
        if iscoroutinefunction(hook):
            from webcompy.aio import resolve_async
            from webcompy.elements.types._error_boundary import route_error_deferred

            resolve_async(hook(), on_error=lambda err: route_error_deferred(self, err))
            return
        try:
            hook()
        except Exception as err:
            from webcompy.elements.types._error_boundary import route_error_deferred

            route_error_deferred(self, err)

    def _set_title(self, title: str):
        if self._head_props is not None:
            self._head_props.titles[self._instance_id] = title

    def _set_meta(self, key: str, attributes: dict[str, str]):
        if self._head_props is not None:
            meta = self._head_props.head_metas.get(self._instance_id, {})
            meta[key] = attributes
            self._head_props.head_metas[self._instance_id] = meta
