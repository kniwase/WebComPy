"""Component generators: ``define_component`` decorator, registry, and scoped style rendering."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Coroutine, Iterable, Mapping
from re import compile as re_compile
from types import CodeType, FunctionType
from typing import (
    TYPE_CHECKING,
    Any,
    Final,
    Generic,
    Literal,
    TypeAlias,
    TypeGuard,
    TypeVar,
    cast,
    get_args,
    overload,
)

from webcompy.components._component import Component
from webcompy.components._css_utils import (
    _contains_top_level_ampersand,
    _insert_cid,
    _is_declaration_body_at_rule,
    _is_host_syntax,
    _is_keyframes_rule,
    _raise_nesting_unsupported,
    _reject_host_forms,
    _resolve_host_part,
    _scope_selector,
)
from webcompy.components._libs import (
    ComponentContext,
    ComponentTemplateResult,
    NodeGenerator,
    WebComPyComponentException,
    generate_id,
)
from webcompy.components._reactive_scoped_style import ReactiveScopedStyle
from webcompy.utils._casing import pascal_to_kebab

if TYPE_CHECKING:
    from webcompy.app._app import WebComPyApp
    from webcompy.elements._dsl import ClassValue

T = TypeVar("T")


def _instantiate(cls: type[T]) -> T:
    return cls()


class ComponentStore:
    """Registry of named components.

    Attributes:
        components: Mapping of registered component names to their
            generators.

    """

    _components: dict[str, ComponentGenerator[Any]]
    _custom_element_names: dict[str, str]

    def __init__(self) -> None:
        self._components = {}
        self._custom_element_names = {}

    def add_component(self, name: str, component_generator: ComponentGenerator[Any]):
        """Register a component generator under ``name``.

        Args:
            name: Registered name of the component.
            component_generator: Generator to associate with the name.

        Raises:
            WebComPyComponentException: If the component name or its
                custom element name is already registered.

        """
        if name in self._components:
            raise WebComPyComponentException(f"Duplicated Component Name: '{name}'")
        custom_element_name = component_generator.custom_element_name
        existing = self._custom_element_names.get(custom_element_name)
        if existing is not None and existing != name:
            raise WebComPyComponentException(
                f"Duplicated Custom Element Name: '{custom_element_name}' (components '{existing}' and '{name}')"
            )
        self._custom_element_names[custom_element_name] = name
        self._components[name] = component_generator

    @property
    def components(self) -> dict[str, ComponentGenerator[Any]]:
        """Return the mapping of component names to generators.

        Returns:
            The name-to-generator registry contents.

        """
        return self._components


PropsType = TypeVar("PropsType")
FuncComponentDef: TypeAlias = (
    Callable[[ComponentContext[PropsType]], ComponentTemplateResult]
    | Callable[[ComponentContext[PropsType]], Coroutine[Any, Any, ComponentTemplateResult]]
)

StyleDeclaration: TypeAlias = str | Mapping[str, "StyleDeclaration"]
StyleDict: TypeAlias = Mapping[str, StyleDeclaration]

ComponentDisplay: TypeAlias = Literal[
    "contents",
    "block",
    "inline",
    "inline-block",
    "flex",
    "inline-flex",
    "grid",
    "inline-grid",
    "flow-root",
]
"""Supported CSS ``display`` modes for named components."""

_VALID_DISPLAY_VALUES: Final = frozenset(get_args(ComponentDisplay))


def _is_component_display(value: str) -> TypeGuard[ComponentDisplay]:
    return value in _VALID_DISPLAY_VALUES


_all_component_generators: list[ComponentGenerator[Any]] = []


def _classify_nested_key(key: str) -> str:
    if key.startswith("@"):
        return "at-rule"
    elif key.startswith(":"):
        return "pseudo"
    else:
        return "combinator"


def _format_properties(props: dict[str, str]) -> str:
    return " ".join(f"{name}: {value};" for name, value in props.items())


def _process_style_declaration(declaration: Mapping[str, StyleDeclaration]) -> dict[str, StyleDeclaration]:
    result: dict[str, StyleDeclaration] = {}
    for key, value in declaration.items():
        if isinstance(value, Mapping):
            result[key] = _process_style_declaration(value)
        elif isinstance(value, str):
            result[key] = value.strip().rstrip(";").rstrip()
        else:
            raise TypeError(
                f"Invalid style value type for key '{key}': expected str or dict, got {type(value).__name__}"
            )
    return result


def _render_declaration_at_rule(selector: str, declaration: Mapping[str, StyleDeclaration]) -> str:
    props: dict[str, str] = {}
    nested: dict[str, Mapping[str, StyleDeclaration]] = {}
    for key, value in declaration.items():
        if isinstance(value, Mapping):
            nested[key] = value
        elif isinstance(value, str):
            props[key] = value
    parts: list[str] = []
    if props:
        parts.append(f"{selector} {{ {_format_properties(props)} }}")
    for nested_selector, nested_declaration in nested.items():
        parts.append(_render_declaration_at_rule(nested_selector.strip(), nested_declaration))
    return " ".join(parts)


def _render_at_rule_inner(style_dict: StyleDict, cid: str, host_tag: str) -> list[str]:
    inner_parts: list[str] = []
    for inner_sel, inner_styles in style_dict.items():
        stripped_inner = inner_sel.strip()
        if _is_keyframes_rule(stripped_inner):
            key_parts: list[str] = []
            for k, v in cast("Mapping[str, StyleDeclaration]", inner_styles).items():
                key_parts.append(_generate_css_recursive(k.strip(), cast("Mapping[str, StyleDeclaration]", v)))
            inner_parts.append(f"{stripped_inner} {{ {' '.join(key_parts)} }}")
        elif _is_declaration_body_at_rule(stripped_inner):
            inner_parts.append(
                _render_declaration_at_rule(stripped_inner, cast("Mapping[str, StyleDeclaration]", inner_styles))
            )
        elif _classify_nested_key(stripped_inner) == "at-rule":
            nested_parts = _render_at_rule_inner(cast("StyleDict", inner_styles), cid, host_tag)
            inner_parts.append(f"{stripped_inner} {{ {' '.join(nested_parts)} }}")
        elif _classify_nested_key(stripped_inner) == "pseudo":
            resolved = _resolve_host_part(stripped_inner, host_tag)
            if _is_host_syntax(stripped_inner):
                scoped = _insert_cid(resolved, cid)
            else:
                scoped = f"*[webcompy-cid-{cid}]{stripped_inner}"
            inner_parts.append(_generate_css_recursive(scoped, cast("Mapping[str, StyleDeclaration]", inner_styles)))
        elif _classify_nested_key(stripped_inner) == "combinator":
            scoped_inner = _scope_selector(stripped_inner, cid, host_tag=host_tag)
            inner_parts.append(
                _generate_css_recursive(scoped_inner, cast("Mapping[str, StyleDeclaration]", inner_styles))
            )
    return inner_parts


def _generate_css_recursive(selector: str, style_dict: Mapping[str, StyleDeclaration]) -> str:
    result = ""
    props: dict[str, str] = {}
    nested: dict[str, StyleDeclaration] = {}
    for key, value in style_dict.items():
        if isinstance(value, Mapping):
            nested[key] = value
        elif isinstance(value, str):
            props[key] = value
    if props:
        result += f"{selector} {{ {_format_properties(props)} }}"
    for nested_selector, nested_styles in nested.items():
        key_type = _classify_nested_key(nested_selector)
        if key_type == "at-rule":
            inner_css = _generate_css_recursive(selector, cast("Mapping[str, StyleDeclaration]", nested_styles))
            result += f"{nested_selector} {{ {inner_css} }}"
        elif key_type == "pseudo":
            _reject_host_forms(nested_selector)
            combined = f"{selector}{nested_selector}"
            result += _generate_css_recursive(combined, cast("Mapping[str, StyleDeclaration]", nested_styles))
        else:
            if _contains_top_level_ampersand(nested_selector):
                _raise_nesting_unsupported(nested_selector)
            combined = f"{selector} {nested_selector}"
            result += _generate_css_recursive(combined, cast("Mapping[str, StyleDeclaration]", nested_styles))
    return result


def _render_scoped_style_css(
    style: Mapping[str, StyleDict],
    cid: str,
    host_tag: str,
    *,
    leading_rules: Iterable[str] = (),
) -> str:
    parts: list[str] = list(leading_rules)
    for selector, style_dict in style.items():
        stripped = selector.strip()
        if _is_keyframes_rule(stripped):
            inner_parts: list[str] = []
            for inner_sel, inner_styles in style_dict.items():
                inner_parts.append(
                    _generate_css_recursive(
                        inner_sel.strip(),
                        cast("dict[str, StyleDeclaration]", inner_styles),
                    )
                )
            parts.append(f"{stripped} {{ {' '.join(inner_parts)} }}")
        elif _is_declaration_body_at_rule(stripped):
            parts.append(_render_declaration_at_rule(stripped, style_dict))
        elif _classify_nested_key(stripped) == "at-rule":
            inner_parts = _render_at_rule_inner(style_dict, cid, host_tag)
            parts.append(f"{stripped} {{ {' '.join(inner_parts)} }}")
        else:
            parts.append(_generate_css_recursive(selector, style_dict))
    body = " ".join(parts)
    if not body.strip():
        return ""
    return f"@layer webcompy-scope {{ {body} }}"


_UNSET: Any = object()


class ComponentGenerator(Generic[PropsType]):
    """Component instance factory created by ``define_component``.

    Calling a generator (``MyComponent(prop=value)[...]``, zero-arg
    ``MyComponent()``, or with named ``slot(...)`` entries) produces a
    ``Component`` element node. The generator also owns the component's
    scoped style declarations, custom element name, observed attribute
    list, and ``display`` mode, and registers itself in the active
    ``ComponentStore``.

    Args:
        name: Custom element name assigned to the component.
        component_def: The component setup function.
        custom_element_name: Validated custom element tag name.
        observed_attributes: Attribute names mirrored into props.
        display: CSS ``display`` mode applied to the component element.
        cls: Static host wrapper ``ClassValue`` styling classes.

    Attributes:
        custom_element_name: Validated custom element tag name.
        observed_attributes: Attribute names mirrored into props.
        observed_prop_keys: Mapping of attribute names to prop keys.
        definition_key: Key identifying this generator's custom element
            definition for registry compatibility checks.
        display: CSS ``display`` mode applied to the component element.
        scoped_style: Compiled scoped style declarations of the
            component.

    """

    _name: str
    _cid: str
    _style: dict[str, StyleDict]
    _registered: bool
    _registered_app: WebComPyApp | None
    _custom_element_name: str
    _display: ComponentDisplay | None
    _observed_attributes: tuple[str, ...]
    _observed_prop_keys: dict[str, str]

    def __init__(
        self,
        name: str,
        component_def: FuncComponentDef[PropsType],
        *,
        custom_element_name: str,
        observed_attributes: tuple[str, ...] = (),
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
    ) -> None:
        from webcompy.css._class import CssClass
        from webcompy.elements._dsl import _compile_static_cls_value

        self._style = {}
        self._reactive_styles: list[ReactiveScopedStyle] = []
        self._component_def = component_def
        self._name: str = name
        self._cid = generate_id(name)
        self._registered = False
        self._registered_app = None
        self._custom_element_name = custom_element_name
        self._display = display
        self._display_class: CssClass | None = None
        if display is not None:
            digest = hashlib.sha256(f"webcompy-display:{display}".encode()).hexdigest()[:8]
            token = f"wc-{digest}"
            self._display_class = CssClass(token, rule_css=f":where(.{token}) {{ display: {display}; }}")
        self._cls_value, self._cls_refs = _compile_static_cls_value(cls)
        self._observed_attributes = observed_attributes
        self._observed_prop_keys: dict[str, str] = {attr: attr.replace("-", "_") for attr in observed_attributes}
        self._try_register()
        _all_component_generators.append(self)

    @property
    def _id(self) -> str:
        return self._cid

    @property
    def custom_element_name(self) -> str:
        """Return the custom element tag name.

        Returns:
            The custom element tag name.

        """
        return self._custom_element_name

    @property
    def display(self) -> ComponentDisplay | None:
        """Return the assigned CSS ``display`` mode.

        Returns:
            The ``display`` mode, or ``None`` when not assigned.

        """
        return self._display

    @property
    def observed_attributes(self) -> tuple[str, ...]:
        """Return the attribute names mirrored into props.

        Returns:
            A tuple of observed attribute names.

        """
        return self._observed_attributes

    @property
    def observed_prop_keys(self) -> dict[str, str]:
        """Return the mapping of attribute names to props keys.

        Returns:
            Mapping of observed attribute name to its props key.

        """
        return self._observed_prop_keys

    @property
    def definition_key(self) -> str:
        """Return a stable identifier of the custom element definition.

        Returns:
            A versioned key combining the tag name and sorted observed
            attributes.

        """
        ordered_attributes = ",".join(sorted(self._observed_attributes))
        return f"webcompy-v1:{self._custom_element_name}:{ordered_attributes}"

    def _try_register(self) -> bool:
        from webcompy.di import inject
        from webcompy.di._keys import _APP_KEY, _COMPONENT_STORE_KEY

        store = inject(_COMPONENT_STORE_KEY, default=None)
        if store is None:
            return False
        app = inject(_APP_KEY, default=None)
        if self._registered_app is not None and app is not None and self._registered_app is not app:
            return True
        if self._name not in store.components:
            store.add_component(self._name, self)
            self._inject_scoped_style_if_new()
        self._registered = True
        if app is not None:
            self._registered_app = app
        return True

    def _inject_scoped_style_if_new(self) -> None:
        from webcompy.di import inject
        from webcompy.utils import is_live_client

        if not is_live_client() or not self._style:
            return
        css = self.scoped_style
        if not css:
            return
        cid = self._id
        from webcompy.ports._keys import DOM_PORT_KEY

        _dom = inject(DOM_PORT_KEY, default=None)
        if _dom is None:
            return
        if _dom.query_selector(f'style[data-webcompy-cid="{cid}"]'):
            return
        head_el = _dom.query_selector("head")
        if not head_el:
            return
        el = _dom.create_element("style")
        el.setAttribute("data-webcompy-cid", cid)
        el.textContent = css
        head_el.appendChild(el)

    @overload
    def __call__(
        self,
        /,
        *,
        slots: dict[str, NodeGenerator] | None = None,
        key: str | int | None = None,
    ) -> Component: ...

    @overload
    def __call__(
        self,
        props: PropsType,
        /,
        *,
        slots: dict[str, NodeGenerator] | None = None,
        key: str | int | None = None,
    ) -> Component: ...

    @overload
    def __call__(
        self,
        /,
        *,
        slots: dict[str, NodeGenerator] | None = None,
        key: str | int | None = None,
        **props: Any,
    ) -> Component: ...

    def __call__(
        self,
        props: Any = _UNSET,
        /,
        *,
        slots: dict[str, NodeGenerator] | None = None,
        key: str | int | None = None,
        **kw_props: Any,
    ) -> Component:
        """Create a deferred ``Component`` instance.

        Accepts zero arguments (``props=None``), a single positional ``props``
        object, or keyword props (excluding the reserved ``slots`` and ``key``
        parameters).

        Args:
            props: Optional positional props object.
            slots: Optional mapping of slot names to lazy child generators.
            key: Optional reconciliation key (``str`` or ``int``).
            **kw_props: Keyword props assembled into a ``dict``.

        Returns:
            A deferred ``Component`` whose setup runs on materialization.

        Raises:
            TypeError: If positional and keyword props are mixed, or if
                ``key`` is not ``str``, ``int``, or ``None``.

        """
        if key is not None and (isinstance(key, bool) or not isinstance(key, (str, int))):
            raise TypeError(f"key must be str, int, or None, got {type(key).__name__}")
        if props is not _UNSET and kw_props:
            raise TypeError("Cannot mix positional props with keyword props")
        if props is _UNSET:
            resolved_props: Any = dict(kw_props) if kw_props else None
        else:
            resolved_props = props
        has_explicit_slots = bool(slots)
        dsl_spec: dict[str, Any] | None = None
        if not has_explicit_slots:
            dsl_spec = {
                "component_def": self._component_def,
                "props": resolved_props,
                "generator": self,
                "key": key,
                "named_eager": {},
                "named_lazy": {},
                "default_items": [],
            }
        return Component(
            self._component_def,
            resolved_props,
            {**slots} if slots else {},
            generator=self,
            _defer_setup=True,
            _key=key,
            _has_explicit_slots=has_explicit_slots,
            _dsl_spec=dsl_spec,
        )

    def __getitem__(self, children: Any) -> Component:
        """Return a deferred component with subscript slots projected onto it.

        Args:
            children: Single child or tuple of children (including ``slot()``
                entries) passed in ``[...]``.

        Returns:
            A new not-yet-set-up ``Component`` carrying the projected slots.

        """
        return self()[children]

    @property
    def scoped_style(self) -> str:
        """Return the rendered component-scoped CSS.

        Includes the leading ``display`` rule when a display mode is
        assigned. Assigning a style declaration to this property scopes
        every selector with the component id.

        Returns:
            The rendered ``@layer webcompy-scope`` CSS text.

        """
        leading_rules: tuple[str, ...] = ()
        if self._display is not None:
            leading_rules = (f"{self._custom_element_name}[webcompy-cid-{self._id}] {{ display: {self._display}; }}",)
        return _render_scoped_style_css(
            self._style,
            self._id,
            host_tag=self._custom_element_name,
            leading_rules=leading_rules,
        )

    @scoped_style.setter
    def scoped_style(self, style: Mapping[str, StyleDict]):
        cid = self._id
        host_tag = self._custom_element_name
        style_items: list[tuple[str, dict[str, StyleDeclaration]]] = []
        for selector, declaration in style.items():
            if _classify_nested_key(selector.strip()) == "at-rule":
                processed_selector = selector.strip()
            else:
                stripped = selector.strip()
                processed_selector = _scope_selector(stripped, cid, host_tag=host_tag)
            style_items.append((processed_selector, _process_style_declaration(declaration)))
        self._style = dict(style_items)
        self._inject_scoped_style_if_new()


_CUSTOM_ELEMENT_NAME_RE = re_compile(r"^[a-z][a-z0-9._-]*$")

_RESERVED_CUSTOM_ELEMENT_NAMES = frozenset(
    {
        "annotation-xml",
        "color-profile",
        "font-face",
        "font-face-src",
        "font-face-uri",
        "font-face-format",
        "font-face-name",
        "missing-glyph",
    }
)


def _validate_custom_element_name(name: str) -> None:
    if not isinstance(name, str) or "-" not in name or _CUSTOM_ELEMENT_NAME_RE.fullmatch(name) is None:
        raise WebComPyComponentException(
            f"Invalid custom element name: {name!r}. Custom element names must be lowercase and contain a hyphen. "
            "Single-word component names cannot form a valid custom element name; "
            "rename the component to a multi-word name (e.g., 'App' -> 'TodoApp' -> 'todo-app')."
        )
    if name in _RESERVED_CUSTOM_ELEMENT_NAMES:
        raise WebComPyComponentException(
            f"Invalid custom element name: {name!r}. The name is reserved by the custom elements specification."
        )


def _normalize_observed_attributes(observed_attributes: Iterable[str]) -> tuple[str, ...]:
    if isinstance(observed_attributes, str):
        raise WebComPyComponentException(
            "observed_attributes must be an iterable of attribute name strings, not a single string"
        )
    seen: list[str] = []
    seen_set: set[str] = set()
    for raw in observed_attributes:
        if not isinstance(raw, str) or not raw:
            raise WebComPyComponentException("Observed attribute names must be non-empty strings")
        name = raw.lower()
        if name in seen_set:
            raise WebComPyComponentException(f"Duplicate observed attribute: '{name}'")
        if name.startswith("webcompy-"):
            raise WebComPyComponentException(f"Framework attribute cannot be observed: '{name}'")
        seen.append(name)
        seen_set.add(name)
    keys: set[str] = set()
    for name in seen:
        key = name.replace("-", "_")
        if key in keys:
            raise WebComPyComponentException(f"Observed attributes collide on prop key '{key}': '{name}'")
        keys.add(key)
    return tuple(seen)


def _create_generator(
    setup: FuncComponentDef[PropsType],
    custom_element_name: str,
    observed_attributes: tuple[str, ...],
    display: ComponentDisplay | None,
    cls: ClassValue = None,
) -> ComponentGenerator[PropsType]:
    cast("Any", setup).__webcompy_component_definition__ = True
    return ComponentGenerator(
        cast("Any", setup).__name__,
        setup,
        custom_element_name=custom_element_name,
        observed_attributes=observed_attributes,
        display=display,
        cls=cls,
    )


def define_component(
    custom_element_name: str | None = None,
    *,
    observed_attributes: Iterable[str] = (),
    display: ComponentDisplay | None = None,
    cls: ClassValue = None,
) -> Callable[[FuncComponentDef[PropsType]], ComponentGenerator[PropsType]]:
    """Decorate a setup function into a named component generator.

    The decorator factory must be called (``@define_component(...)``).
    When ``custom_element_name`` is provided, its value forms the
    custom element tag and is validated against the custom-element
    naming rules; the setup function's name is not compared to it.
    When omitted, the tag is derived from the decorated function's
    name by converting PascalCase/camelCase to kebab-case, and only
    the derived value is validated. Non-round-tripping names such as
    acronyms are accepted in derived mode.

    The component setup function receives the ``ComponentContext`` and
    returns the component template. The decorated function keeps its
    name and becomes callable as ``ComponentName(prop=value)[...]``,
    zero-arg ``ComponentName()``, or with named ``slot(...)`` entries.

    See https://webcompy.net/llms.txt for LLM-readable component docs.

    Args:
        custom_element_name: Custom element tag name (lowercase, must
            contain a hyphen). Derived from the decorated function's
            name when omitted.
        observed_attributes: Attribute names mirrored into the props
            mapping.
        display: CSS ``display`` mode applied to the component element.
        cls: Static host wrapper ``ClassValue`` styling classes.

    Returns:
        A decorator producing a ``ComponentGenerator`` for the component.

    Raises:
        WebComPyComponentException: If the decorator factory is applied
            without being called, if arguments are invalid, if the
            explicit or derived custom element name violates the
            custom-element naming rules, or if the decorated object is
            already a component definition.

    """
    if callable(custom_element_name):
        raise WebComPyComponentException(
            "'define_component' must be used as a decorator factory: apply @define_component(...) with parentheses."
        )
    if custom_element_name is not None:
        _validate_custom_element_name(custom_element_name)
    normalized = _normalize_observed_attributes(observed_attributes)
    if display is not None and (not isinstance(display, str) or not _is_component_display(display)):
        valid = ", ".join(get_args(ComponentDisplay))
        raise WebComPyComponentException(f"Invalid display value: {display!r}. Valid values: {valid}")
    from webcompy.elements._dsl import _compile_static_cls_value

    _compile_static_cls_value(cls)

    def _decorator(component_def: FuncComponentDef[PropsType]) -> ComponentGenerator[PropsType]:
        if isinstance(component_def, ComponentGenerator):
            raise WebComPyComponentException("A ComponentGenerator cannot be used as a component definition.")
        if getattr(component_def, "__webcompy_component_definition__", False):
            raise WebComPyComponentException(
                f"'{getattr(component_def, '__name__', component_def)}' is already "
                "a component definition and cannot be decorated again."
            )
        if custom_element_name is None:
            try:
                resolved = pascal_to_kebab(cast("Any", component_def).__name__)
                _validate_custom_element_name(resolved)
            except WebComPyComponentException as exc:
                raise WebComPyComponentException(
                    f"Cannot derive a valid custom element name from the component "
                    f"definition name '{cast('Any', component_def).__name__}': {exc} "
                    "Rename the function to a multi-word PascalCase name "
                    "(e.g., 'TodoApp'), or pass an explicit tag: "
                    '@define_component("<your-tag>").'
                ) from None
        else:
            resolved = custom_element_name
        if isinstance(component_def, FunctionType) and _code_references_reactive_view(component_def.__code__):
            from webcompy.reactive_view._transform import maybe_transform_component_def

            component_def = cast("FuncComponentDef[PropsType]", maybe_transform_component_def(component_def))
        return _create_generator(component_def, resolved, normalized, display, cls=cls)

    return _decorator


def _code_references_reactive_view(code: CodeType) -> bool:
    if "reactive_view" in code.co_names or "reactive_view" in code.co_freevars or "reactive_view" in code.co_varnames:
        return True
    return any(isinstance(const, CodeType) and _code_references_reactive_view(const) for const in code.co_consts)


def _register_deferred_components() -> None:
    for gen in _all_component_generators:
        gen._try_register()
