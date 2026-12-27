"""Expression-based HTML DSL factories, attribute normalization, and slot helpers."""

from __future__ import annotations

from collections.abc import Callable, Generator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, TypeAlias, cast, overload

from webcompy.elements.typealias._element_property import (
    AttrValue,
    ElementChildren,
    EventHandler,
)
from webcompy.elements.typealias._html_tag_names import HtmlTags
from webcompy.signal import SignalBase

if TYPE_CHECKING:
    from webcompy.elements.types._element import Element
    from webcompy.elements.types._refference import DomNodeRef
    from webcompy.elements.types._text import NewLine
    from webcompy.signal._computed import _OwnedComputed

NodeGenerator = Callable[[], ElementChildren]

ClassValue: TypeAlias = (
    str | SignalBase[Any] | Sequence["ClassValue"] | Mapping[str, bool | SignalBase[bool]] | Literal[False] | None
)
"""Recursive class attribute value accepted by ``cls`` attributes and styling hooks."""

VOID_TAG_NAMES: frozenset[str] = frozenset(
    {
        "area",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "param",
        "source",
        "track",
        "wbr",
    }
)
"""HTML void tag names supported by the lowercase tag factory catalog."""


@dataclass
class _DslElementConfig:
    """Retained pre-expansion configuration for immutable element subscripting."""

    tag_name: str
    is_void: bool
    attrs: dict[str, Any] = field(default_factory=dict)
    events: dict[str, EventHandler] = field(default_factory=dict)
    raw_cls: Any = None
    has_cls: bool = False
    raw_style: Any = None
    has_style: bool = False
    raw_bind: Any = None
    has_bind: bool = False
    ref: DomNodeRef | None = None
    preserve_children: bool = False
    key: str | int | None = None
    has_children: bool = False
    ref_consumed: bool = False
    raw_children: tuple[Any, ...] = ()


def _append_flattened(item: Any, out: list[Any], *, allow_slot_entry: bool) -> None:
    from webcompy.components._libs import WebComPyComponentException
    from webcompy.elements.types._abstract import ElementAbstract
    from webcompy.elements.types._element import Element
    from webcompy.elements.types._text import NewLine

    if item is None or item is False:
        return
    if item is True:
        raise TypeError("Boolean True is not a valid child node")
    if isinstance(item, (list, tuple, Generator)):
        for sub in item:
            _append_flattened(sub, out, allow_slot_entry=allow_slot_entry)
        return
    if isinstance(item, ElementFactory):
        if item.is_void:
            out.append(NewLine() if item.tag_name == "br" else Element(cast("HtmlTags", item.tag_name)))
            return
        raise TypeError(f"Non-void element factory <{item.tag_name}> must be called or subscripted before use")
    if isinstance(item, SlotEntry):
        if allow_slot_entry:
            out.append(item)
            return
        raise WebComPyComponentException(
            f"slot({item.name!r}) can only be used directly inside a component subscript '[...]'"
        )
    if isinstance(item, (int, float)):
        out.append(str(item))
        return
    if isinstance(item, (ElementAbstract, SignalBase, str)):
        out.append(item)
        return
    raise TypeError(f"Unsupported child type: {type(item).__name__}")


def _normalize_attr_name(name: str) -> str:
    if name in ("cls", "class_"):
        return "class"
    if name == "for_":
        return "for"
    stripped = name[:-1] if name.endswith("_") else name
    return stripped.replace("_", "-")


def _append_tokens(value: str, seen: dict[str, None]) -> None:
    for token in value.split():
        seen[token] = None


def _resolve_owned_computed(value: Any, inner_owned: list[_OwnedComputed[Any]]) -> Any:
    from webcompy.signal._computed import _OwnedComputed

    if isinstance(value, _OwnedComputed):
        owned: Any = value
        clone_fn = getattr(owned, "_clone", None)
        if owned._claimed and callable(clone_fn):
            owned = clone_fn()
        inner_owned.append(owned)
        return owned
    return value


def _normalize_cls_node(raw: Any, refs: list[Any]) -> tuple[tuple[Any, ...], bool]:
    from webcompy.css._class import CssClass

    if raw is None or raw is False:
        return ("static", ()), False
    if raw is True:
        raise TypeError("cls cannot be boolean True")
    if isinstance(raw, CssClass):
        if raw:
            refs.append(raw)
        return ("static", tuple(raw.split())), False
    if isinstance(raw, str):
        return ("static", tuple(raw.split())), False
    if isinstance(raw, SignalBase):
        return ("signal", raw), True
    if isinstance(raw, (list, tuple)):
        children: list[tuple[Any, ...]] = []
        has_signal = False
        for item in raw:
            child, child_has_signal = _normalize_cls_node(item, refs)
            children.append(child)
            has_signal = has_signal or child_has_signal
        return ("seq", tuple(children)), has_signal
    if isinstance(raw, Mapping):
        entries: list[tuple[str, Any]] = []
        has_signal = False
        for key, pred in raw.items():
            if not isinstance(key, str):
                raise TypeError(
                    f"cls dict keys must be str, or nested ClassValue sequences/dicts (got {type(key).__name__})"
                )
            if isinstance(key, CssClass) and (isinstance(pred, SignalBase) or pred):
                refs.append(key)
            if isinstance(pred, SignalBase):
                has_signal = True
            elif not isinstance(pred, bool):
                raise TypeError(f"cls dict values must be bool or SignalBase[bool] (got {type(pred).__name__})")
            entries.append((key, pred))
        return ("map", tuple(entries)), has_signal
    raise TypeError(f"Unsupported cls value type: {type(raw).__name__}")


def _append_cls_tokens(value: str, tokens: dict[str, None]) -> None:
    for token in value.split():
        tokens[token] = None


def _eval_static_cls_node(node: tuple[Any, ...], tokens: dict[str, None]) -> None:
    kind = node[0]
    if kind == "static":
        for token in node[1]:
            tokens[token] = None
    elif kind == "seq":
        for child in node[1]:
            _eval_static_cls_node(child, tokens)
    elif kind == "map":
        for key, pred in node[1]:
            if pred:
                _append_cls_tokens(key, tokens)


def _eval_runtime_cls_node(node: tuple[Any, ...], tokens: dict[str, None]) -> None:
    from webcompy.css._class import CssClass
    from webcompy.css._collector import _record_css_class

    kind = node[0]
    if kind == "static":
        for token in node[1]:
            tokens[token] = None
    elif kind == "seq":
        for child in node[1]:
            _eval_runtime_cls_node(child, tokens)
    elif kind == "signal":
        value = node[1].value
        if value is None or value is False or value == "":
            return
        if isinstance(value, bool) or not isinstance(value, str):
            raise TypeError(f"cls signal must resolve to str, None, or False (got {type(value).__name__})")
        if isinstance(value, CssClass):
            _record_css_class(value)
        _append_cls_tokens(value, tokens)
    elif kind == "map":
        for key, pred in node[1]:
            active = pred.value if isinstance(pred, SignalBase) else pred
            if not isinstance(active, bool):
                raise TypeError(f"cls dict predicates must resolve to bool (got {type(active).__name__})")
            if active:
                if isinstance(key, CssClass):
                    _record_css_class(key)
                _append_cls_tokens(key, tokens)


def _freeze_cls_node(node: tuple[Any, ...], inner_owned: list[Any]) -> tuple[Any, ...]:
    kind = node[0]
    if kind == "signal":
        return ("signal", _resolve_owned_computed(node[1], inner_owned))
    if kind == "seq":
        return ("seq", tuple(_freeze_cls_node(child, inner_owned) for child in node[1]))
    if kind == "map":
        return ("map", tuple((key, _resolve_owned_computed(pred, inner_owned)) for key, pred in node[1]))
    return node


def _compile_cls_value(raw_cls: Any) -> tuple[Any, Callable[[], Any] | None, tuple[Any, ...]]:
    from webcompy.signal._computed import _OwnedComputed

    refs: list[Any] = []
    node, has_signal = _normalize_cls_node(raw_cls, refs)
    unique_refs: list[Any] = []
    seen_refs: set[str] = set()
    for ref in refs:
        token = str(ref)
        if token not in seen_refs:
            seen_refs.add(token)
            unique_refs.append(ref)
    refs_tuple = tuple(unique_refs)
    if not has_signal:
        tokens: dict[str, None] = {}
        _eval_static_cls_node(node, tokens)
        if not tokens:
            return None, None, refs_tuple
        return " ".join(tokens), None, refs_tuple

    def _make_computed() -> Any:
        inner_owned: list[Any] = []
        frozen = _freeze_cls_node(node, inner_owned)

        def _eval() -> str | bool:
            tokens: dict[str, None] = {}
            _eval_runtime_cls_node(frozen, tokens)
            return " ".join(tokens) if tokens else False

        outer: Any = _OwnedComputed(_eval)
        if inner_owned:
            outer._inner_owned = tuple(inner_owned)
        return outer

    return None, _make_computed, refs_tuple


def _compile_cls_attr(prefix: str, value: Any) -> Any:
    raw: Any = [prefix, value] if prefix else value
    static_cls, factory, refs = _compile_cls_value(raw)
    if refs:
        from webcompy.css._collector import _record_css_refs

        _record_css_refs(refs)
    if factory is not None:
        return factory()
    return static_cls


def _compile_static_cls_value(raw_cls: Any) -> tuple[Any, tuple[Any, ...]]:
    static_cls, factory, refs = _compile_cls_value(raw_cls)
    if factory is not None:
        raise TypeError("cls must be a static ClassValue without SignalBase values")
    return static_cls, refs


def _compile_cls_evaluator(
    raw_cls: Any,
) -> tuple[Any, Callable[[], Any] | None, tuple[Any, ...], tuple[_OwnedComputed[Any], ...]]:
    refs: list[Any] = []
    node, has_signal = _normalize_cls_node(raw_cls, refs)
    unique_refs: list[Any] = []
    seen_refs: set[str] = set()
    for ref in refs:
        token = str(ref)
        if token not in seen_refs:
            seen_refs.add(token)
            unique_refs.append(ref)
    refs_tuple = tuple(unique_refs)
    inner_owned: list[_OwnedComputed[Any]] = []
    if not has_signal:
        tokens: dict[str, None] = {}
        _eval_static_cls_node(node, tokens)
        return (" ".join(tokens) if tokens else None), None, refs_tuple, tuple(inner_owned)

    frozen = _freeze_cls_node(node, inner_owned)

    def _eval() -> str | bool:
        tokens: dict[str, None] = {}
        _eval_runtime_cls_node(frozen, tokens)
        return " ".join(tokens) if tokens else False

    return None, _eval, refs_tuple, tuple(inner_owned)


def _normalize_css_prop(name: str) -> str:
    if name.startswith("--"):
        return name
    return name.replace("_", "-")


def _compile_style_value(raw_style: Any) -> tuple[Any, Callable[[], Any] | None]:
    from webcompy.signal._computed import _OwnedComputed

    if raw_style is None or raw_style is False:
        return None, None
    if isinstance(raw_style, (str, SignalBase)):
        return raw_style, None
    if isinstance(raw_style, dict):
        entries: list[tuple[str, Any]] = []
        has_signal = False
        for raw_key, raw_val in raw_style.items():
            if not isinstance(raw_key, str):
                raise TypeError(f"style dict keys must be str (got {type(raw_key).__name__})")
            prop = _normalize_css_prop(raw_key)
            if isinstance(raw_val, SignalBase):
                has_signal = True
            elif raw_val is True:
                raise TypeError(f"style property '{prop}' cannot be boolean True")
            elif raw_val is None or raw_val is False or raw_val == "":
                pass
            elif not isinstance(raw_val, (str, int, float)):
                raise TypeError(
                    f"style property '{prop}' must be str, int, float, None, False, or SignalBase (got {type(raw_val).__name__})"
                )
            entries.append((prop, raw_val))
        frozen = tuple(entries)
        if not has_signal:
            parts = [f"{prop}: {val};" for prop, val in frozen if val is not None and val is not False and val != ""]
            return (" ".join(parts), None) if parts else (None, None)

        def _make_style_computed() -> Any:
            inner_owned: list[_OwnedComputed[Any]] = []
            resolved_frozen = tuple((prop, _resolve_owned_computed(raw_val, inner_owned)) for prop, raw_val in frozen)

            def _eval() -> str | bool:
                parts: list[str] = []
                for prop, raw_val in resolved_frozen:
                    val = raw_val.value if isinstance(raw_val, SignalBase) else raw_val
                    if val is True:
                        raise TypeError(f"style property '{prop}' cannot be boolean True")
                    if val is None or val is False or val == "":
                        continue
                    if not isinstance(val, (str, int, float)):
                        raise TypeError(
                            f"style property '{prop}' must resolve to str, int, float, None, or False (got {type(val).__name__})"
                        )
                    parts.append(f"{prop}: {val};")
                return " ".join(parts) if parts else False

            outer: Any = _OwnedComputed(_eval)
            if inner_owned:
                outer._inner_owned = tuple(inner_owned)
            return outer

        return None, _make_style_computed
    raise TypeError(f"Unsupported style value type: {type(raw_style).__name__}")


def _normalize_dsl_kwargs(tag_name: str, is_void: bool, kwargs: dict[str, Any]) -> _DslElementConfig:
    from webcompy.elements.types._refference import DomNodeRef

    if "cls" in kwargs and "class_" in kwargs:
        raise TypeError("Cannot pass both 'cls' and 'class_' in the same element call")

    attrs: dict[str, Any] = {}
    events: dict[str, EventHandler] = {}
    raw_attrs: Any = None
    has_raw_attrs = False
    raw_cls: Any = None
    has_cls = False
    raw_style: Any = None
    has_style = False
    raw_bind: Any = None
    has_bind = False
    ref: DomNodeRef | None = None
    preserve_children = False
    key: str | int | None = None

    for name, value in kwargs.items():
        if name == "attrs":
            raw_attrs = value
            has_raw_attrs = True
            continue
        if name == "bind":
            raw_bind = value
            has_bind = True
            continue
        if name == "ref":
            if value is not None and not isinstance(value, DomNodeRef):
                raise TypeError(f"ref must be a DomNodeRef or None, got {type(value).__name__}")
            ref = value
            continue
        if name == "preserve_children":
            if not isinstance(value, bool):
                raise TypeError(f"preserve_children must be bool, got {type(value).__name__}")
            preserve_children = value
            continue
        if name == "key":
            if value is not None and (isinstance(value, bool) or not isinstance(value, (str, int))):
                raise TypeError(f"key must be str, int, or None, got {type(value).__name__}")
            key = value
            continue
        if name.startswith("on_") and len(name) > 3:
            if not callable(value):
                raise TypeError(f"Event handler '{name}' must be callable, got {type(value).__name__}")
            events[name[3:]] = value
            continue
        effective = _normalize_attr_name(name)
        if effective in attrs or (effective == "class" and has_cls) or (effective == "style" and has_style):
            raise TypeError(f"Duplicate effective HTML attribute '{effective}'")
        if effective == "class":
            raw_cls = value
            has_cls = True
            continue
        if effective == "style":
            raw_style = value
            has_style = True
            continue
        attrs[effective] = value

    if has_raw_attrs and raw_attrs is not None:
        if not isinstance(raw_attrs, Mapping):
            raise TypeError(f"attrs must be a mapping, got {type(raw_attrs).__name__}")
        for raw_key, raw_value in raw_attrs.items():
            if not isinstance(raw_key, str):
                raise TypeError(f"attrs keys must be str, got {type(raw_key).__name__}")
            if (
                raw_key in attrs
                or (raw_key == "class" and has_cls)
                or (raw_key == "style" and has_style)
                or (raw_key == ":bind" and has_bind)
            ):
                raise TypeError(f"Duplicate effective HTML attribute '{raw_key}'")
            attrs[raw_key] = raw_value

    return _DslElementConfig(
        tag_name=tag_name,
        is_void=is_void,
        attrs=attrs,
        events=events,
        raw_cls=raw_cls,
        has_cls=has_cls,
        raw_style=raw_style,
        has_style=has_style,
        raw_bind=raw_bind,
        has_bind=has_bind,
        ref=ref,
        preserve_children=preserve_children,
        key=key,
    )


def _build_element_from_config(
    config: _DslElementConfig,
    children: list[Any],
    *,
    has_children: bool,
) -> Element:
    from webcompy.elements.types._element import Element

    attrs = dict(config.attrs)
    deferred_computed_attrs: dict[str, Callable[[], Any]] = {}

    cls_refs: tuple[Any, ...] = ()
    if config.has_cls:
        static_cls, cls_factory, cls_refs = _compile_cls_value(config.raw_cls)
        if cls_refs:
            from webcompy.css._collector import _record_css_refs

            _record_css_refs(cls_refs)
        if cls_factory is not None:
            deferred_computed_attrs["class"] = cls_factory
        elif static_cls is not None:
            attrs["class"] = static_cls

    if config.has_style:
        static_style, style_factory = _compile_style_value(config.raw_style)
        if style_factory is not None:
            deferred_computed_attrs["style"] = style_factory
        elif static_style is not None:
            attrs["style"] = static_style

    if config.has_bind:
        attrs[":bind"] = config.raw_bind

    derived = _DslElementConfig(
        tag_name=config.tag_name,
        is_void=config.is_void,
        attrs=dict(config.attrs),
        events=dict(config.events),
        raw_cls=config.raw_cls,
        has_cls=config.has_cls,
        raw_style=config.raw_style,
        has_style=config.has_style,
        raw_bind=config.raw_bind,
        has_bind=config.has_bind,
        ref=config.ref,
        preserve_children=config.preserve_children,
        key=config.key,
        has_children=has_children,
        raw_children=tuple(children),
    )
    element = Element(
        cast("HtmlTags", config.tag_name),
        attrs,
        dict(config.events),
        config.ref,
        children,
        preserve_children=config.preserve_children,
        _dsl_config=derived,
        _deferred_computed_attrs=deferred_computed_attrs,
        _defer_bind_computed=True,
        _key=config.key,
    )
    element._pending_css_refs = cls_refs
    return element


def _flatten_children(raw: Any, *, allow_slot_entry: bool = False) -> list[Any]:
    """Recursively flatten subscript child inputs and filter falsy sentinels.

    Args:
        raw: Single child value or tuple of child values passed to ``[...]``.
        allow_slot_entry: When ``True``, preserve ``SlotEntry`` items for
            component slot partitioning.

    Returns:
        Flattened list of normalized child values.

    """
    out: list[Any] = []
    if isinstance(raw, tuple):
        for item in raw:
            _append_flattened(item, out, allow_slot_entry=allow_slot_entry)
    else:
        _append_flattened(raw, out, allow_slot_entry=allow_slot_entry)
    return out


class ElementFactory:
    """Callable and subscriptable factory for one lowercase HTML tag.

    Args:
        tag_name: Canonical lowercase HTML tag name.

    """

    def __init__(self, tag_name: str) -> None:
        self._tag_name = tag_name
        self._is_void = tag_name in VOID_TAG_NAMES

    @property
    def tag_name(self) -> str:
        """Return the canonical lowercase HTML tag name.

        Returns:
            The tag name string produced by this factory.

        """
        return self._tag_name

    @property
    def is_void(self) -> bool:
        """Return whether this factory represents an HTML void tag.

        Returns:
            ``True`` for void HTML elements, ``False`` otherwise.

        """
        return self._is_void

    def __call__(self, **kwargs: Any) -> Element | NewLine:
        """Construct an element configured with normalized keyword attributes.

        Args:
            **kwargs: Normalized HTML attributes, directive keywords, or
                event handler keywords.

        Returns:
            A new ``Element`` (or ``NewLine`` for bare ``br()``).

        """
        from webcompy.elements.types._text import NewLine

        if self._tag_name == "br" and not kwargs:
            return NewLine()
        config = _normalize_dsl_kwargs(self._tag_name, self._is_void, kwargs)
        return _build_element_from_config(config, [], has_children=False)

    def __getitem__(self, children: Any) -> Element:
        """Construct an element with the supplied child sequence.

        Args:
            children: Single child or tuple of children passed in ``[...]``.

        Returns:
            A new ``Element`` containing the flattened children.

        Raises:
            WebComPyException: If this factory represents a void HTML tag.

        """
        from webcompy.exception import WebComPyException

        if self._is_void:
            raise WebComPyException(f"Void element '<{self._tag_name}>' cannot have children")
        flat = _flatten_children(children)
        config = _DslElementConfig(
            tag_name=self._tag_name,
            is_void=False,
        )
        return _build_element_from_config(config, flat, has_children=True)


def _to_element_abstract(item: Any) -> Any:
    from webcompy.elements.types._text import TextElement

    if isinstance(item, (str, SignalBase)):
        return TextElement(item)
    return item


def _rederive_node(node: Any, slot_name: str) -> Any:
    from webcompy.components._component import Component
    from webcompy.components._libs import WebComPyComponentException
    from webcompy.elements.types._element import Element
    from webcompy.elements.types._text import NewLine

    if node is None or isinstance(node, (str, SignalBase)):
        return node
    if isinstance(node, NewLine):
        return NewLine()
    if isinstance(node, Element):
        config = getattr(node, "_dsl_config", None)
        if config is None:
            raise WebComPyComponentException(
                f"Eager slot '{slot_name}' contains a non-re-derivable Element (<{node._tag_name}>) "
                f"and cannot be rendered more than once; use lazy slot({slot_name!r}, lambda: ...) instead."
            )
        rederived_children = [_rederive_node(child, slot_name) for child in config.raw_children]
        return _build_element_from_config(config, rederived_children, has_children=config.has_children)
    if isinstance(node, Component):
        spec = getattr(node, "_dsl_spec", None)
        if spec is None:
            raise WebComPyComponentException(
                f"Eager slot '{slot_name}' contains a non-re-derivable Component "
                f"and cannot be rendered more than once; use lazy slot({slot_name!r}, lambda: ...) instead."
            )
        named_eager = {k: [_rederive_node(item, k) for item in v] for k, v in spec["named_eager"].items()}
        named_lazy = dict(spec["named_lazy"])
        default_items = [_rederive_node(item, "default") for item in spec["default_items"]]
        merged_slots: dict[str, NodeGenerator] = dict(named_lazy)
        for name, items in named_eager.items():
            merged_slots[name] = _build_eager_slot_generator(name, items)
        if default_items:
            merged_slots["default"] = _build_eager_slot_generator("default", default_items)
        new_spec = {
            **spec,
            "named_eager": named_eager,
            "named_lazy": named_lazy,
            "default_items": default_items,
        }
        return Component(
            spec["component_def"],
            spec["props"],
            merged_slots,
            generator=spec["generator"],
            _defer_setup=True,
            _key=spec["key"],
            _has_explicit_slots=bool(named_eager or named_lazy or default_items),
            _dsl_spec=new_spec,
            _captured_di_scope=spec.get("captured_di_scope"),
            _captured_app_context=spec.get("captured_app_context"),
        )
    raise WebComPyComponentException(
        f"Eager slot '{slot_name}' contains a non-re-derivable node ({type(node).__name__}) "
        f"and cannot be rendered more than once; use lazy slot({slot_name!r}, lambda: ...) instead."
    )


def _build_eager_slot_generator(slot_name: str, items: list[Any]) -> NodeGenerator:
    from webcompy.elements.types._fragment import FragmentElement

    request_count = 0

    def _gen() -> ElementChildren:
        nonlocal request_count
        request_count += 1
        current_items = items if request_count == 1 else [_rederive_node(item, slot_name) for item in items]
        if not current_items:
            return None
        if len(current_items) == 1:
            return current_items[0]
        return FragmentElement([_to_element_abstract(item) for item in current_items])

    return _gen


class SlotEntry:
    """Declarative slot projection entry accepted only inside component subscripts.

    Args:
        name: Target slot name on the receiving component.
        generator: Zero-argument callable for lazy slots, or ``None`` for
            eager slots populated via ``[...]``.

    """

    def __init__(self, name: str, generator: NodeGenerator | None = None) -> None:
        self._name = name
        self._generator = generator
        self._items: list[Any] | None = None

    @property
    def name(self) -> str:
        """Return the target slot name.

        Returns:
            The slot name string.

        """
        return self._name

    @property
    def is_lazy(self) -> bool:
        """Return whether this entry wraps a lazy slot generator callable.

        Returns:
            ``True`` when backed by a lazy callable, ``False`` otherwise.

        """
        return self._generator is not None

    def __getitem__(self, children: Any) -> SlotEntry:
        """Attach eager child nodes to a named slot entry.

        Args:
            children: Single child or tuple of children passed in ``[...]``.

        Returns:
            A new eager ``SlotEntry`` carrying the flattened children.

        Raises:
            WebComPyComponentException: If this entry is lazy or already
                populated with children.

        """
        from webcompy.components._libs import WebComPyComponentException

        if self._generator is not None:
            raise WebComPyComponentException(f"Lazy slot({self._name!r}, generator) cannot be subscripted")
        if self._items is not None:
            raise WebComPyComponentException(f"slot({self._name!r}) already has children")
        entry = SlotEntry(self._name, None)
        entry._items = _flatten_children(children)
        return entry


@overload
def slot(name: str, /) -> SlotEntry: ...


@overload
def slot(name: str, generator: Callable[[], ElementChildren | Sequence[ElementChildren]], /) -> SlotEntry: ...


@overload
def slot(generator: Callable[[], ElementChildren | Sequence[ElementChildren]], /) -> SlotEntry: ...


def slot(
    name_or_generator: str | Callable[[], ElementChildren | Sequence[ElementChildren]],
    generator: Callable[[], ElementChildren | Sequence[ElementChildren]] | None = None,
    /,
) -> SlotEntry:
    """Create a named or lazy slot projection entry for a component subscript.

    Supported forms are ``slot("name")[children]`` (eager named slot),
    ``slot("name", fn)`` (lazy named slot), and ``slot(fn)`` (lazy default
    slot).

    Args:
        name_or_generator: Slot name string, or zero-argument generator
            callable for the default slot.
        generator: Optional zero-argument generator callable when a slot name
            is supplied as the first argument.

    Returns:
        A ``SlotEntry`` to pass inside a component ``[...]`` subscript.

    Raises:
        WebComPyComponentException: If arguments do not match a valid slot
            declaration form.

    """
    from webcompy.components._libs import WebComPyComponentException

    if isinstance(name_or_generator, str):
        if not name_or_generator:
            raise WebComPyComponentException("Slot name must be a non-empty string")
        if generator is not None:
            if not callable(generator):
                raise WebComPyComponentException("Slot generator must be callable")
            return SlotEntry(name_or_generator, cast("NodeGenerator", generator))
        return SlotEntry(name_or_generator, None)
    if generator is not None:
        raise WebComPyComponentException("When passing two arguments to slot(), the first must be a slot name string")
    if not callable(name_or_generator):
        raise WebComPyComponentException("slot() requires a slot name string or a callable generator")
    return SlotEntry("default", cast("NodeGenerator", name_or_generator))


__all__ = [
    "VOID_TAG_NAMES",
    "ClassValue",
    "ElementFactory",
    "SlotEntry",
    "slot",
]
_ = (AttrValue, HtmlTags)
