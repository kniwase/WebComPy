"""Expression-based HTML DSL factories, attribute normalization, and slot helpers."""

from __future__ import annotations

from collections.abc import Callable, Generator, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, cast, overload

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

NodeGenerator = Callable[[], ElementChildren]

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


def _compile_cls_value(raw_cls: Any) -> tuple[Any, Callable[[], Any] | None]:
    from webcompy.signal._computed import _OwnedComputed

    if raw_cls is None or raw_cls is False:
        return None, None
    if isinstance(raw_cls, (str, SignalBase)):
        return raw_cls, None
    if isinstance(raw_cls, (list, tuple)):
        items = tuple(raw_cls)
        has_signal = False
        for item in items:
            if item is None or item is False:
                continue
            if isinstance(item, SignalBase):
                has_signal = True
            elif not isinstance(item, str):
                raise TypeError(
                    f"cls sequence items must be str, SignalBase, None, or False (got {type(item).__name__})"
                )
        if not has_signal:
            seen: dict[str, None] = {}
            for item in items:
                if isinstance(item, str):
                    _append_tokens(item, seen)
            return (" ".join(seen), None) if seen else (None, None)

        def _make_list_computed() -> Any:
            def _eval() -> str | bool:
                tokens: dict[str, None] = {}
                for entry in items:
                    val = entry.value if isinstance(entry, SignalBase) else entry
                    if val is None or val is False:
                        continue
                    if val is True or not isinstance(val, str):
                        raise TypeError(
                            f"Reactive cls sequence item must resolve to str, None, or False (got {type(val).__name__})"
                        )
                    _append_tokens(val, tokens)
                return " ".join(tokens) if tokens else False

            return _OwnedComputed(_eval)

        return None, _make_list_computed
    if isinstance(raw_cls, dict):
        entries = tuple(raw_cls.items())
        has_signal = False
        for key, pred in entries:
            if not isinstance(key, str):
                raise TypeError(f"cls dict keys must be str (got {type(key).__name__})")
            if isinstance(pred, SignalBase):
                has_signal = True
            elif not isinstance(pred, bool):
                raise TypeError(f"cls dict values must be bool or SignalBase[bool] (got {type(pred).__name__})")
        if not has_signal:
            seen = {}
            for key, pred in entries:
                if pred:
                    _append_tokens(key, seen)
            return (" ".join(seen), None) if seen else (None, None)

        def _make_dict_computed() -> Any:
            def _eval() -> str | bool:
                tokens: dict[str, None] = {}
                for key, pred in entries:
                    active = pred.value if isinstance(pred, SignalBase) else pred
                    if active:
                        _append_tokens(key, tokens)
                return " ".join(tokens) if tokens else False

            return _OwnedComputed(_eval)

        return None, _make_dict_computed
    raise TypeError(f"Unsupported cls value type: {type(raw_cls).__name__}")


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
            def _eval() -> str | bool:
                parts: list[str] = []
                for prop, raw_val in frozen:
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

            return _OwnedComputed(_eval)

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

    if config.has_cls:
        static_cls, cls_factory = _compile_cls_value(config.raw_cls)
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
    )
    return Element(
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


def _flatten_children(raw: Any, *, allow_slot_entry: bool = False) -> list[Any]:
    """Recursively flatten subscript child inputs and filter falsy sentinels.

    Args:
        raw: Single child value or tuple of child values passed to ``[...]``.
        allow_slot_entry: When ``True``, preserve ``SlotEntry`` items for
            component slot partitioning.

    Returns:
        Flattened list of normalized child values.

    Raises:
        TypeError: If ``True``, a non-void factory, or an unsupported object
            is encountered.
        WebComPyComponentException: If a ``SlotEntry`` is encountered when
            ``allow_slot_entry`` is ``False``.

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


def _build_eager_slot_generator(slot_name: str, items: list[Any]) -> NodeGenerator:
    from webcompy.components._libs import WebComPyComponentException
    from webcompy.elements.types._fragment import FragmentElement

    request_count = 0

    def _gen() -> ElementChildren:
        nonlocal request_count
        request_count += 1
        if request_count == 1:
            if not items:
                return None
            if len(items) == 1:
                return items[0]
            return FragmentElement([_to_element_abstract(item) for item in items])
        raise WebComPyComponentException(
            f"Eager slot '{slot_name}' re-derivation is not yet implemented; use slot({slot_name!r}, lambda: ...)"
        )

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
def slot(name: str, generator: NodeGenerator, /) -> SlotEntry: ...


@overload
def slot(generator: NodeGenerator, /) -> SlotEntry: ...


def slot(name_or_generator: str | NodeGenerator, generator: NodeGenerator | None = None, /) -> SlotEntry:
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
            return SlotEntry(name_or_generator, generator)
        return SlotEntry(name_or_generator, None)
    if generator is not None:
        raise WebComPyComponentException("When passing two arguments to slot(), the first must be a slot name string")
    if not callable(name_or_generator):
        raise WebComPyComponentException("slot() requires a slot name string or a callable generator")
    return SlotEntry("default", name_or_generator)


__all__ = [
    "VOID_TAG_NAMES",
    "ElementFactory",
    "SlotEntry",
    "slot",
]
_ = (AttrValue, HtmlTags)
