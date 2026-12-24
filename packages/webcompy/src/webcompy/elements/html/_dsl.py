"""Expression-based HTML DSL factories, attribute normalization, and slot helpers."""

from __future__ import annotations

from collections.abc import Callable, Generator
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
        from webcompy.elements.types._element import Element
        from webcompy.elements.types._text import NewLine

        if self._tag_name == "br" and not kwargs:
            return NewLine()
        config = _DslElementConfig(
            tag_name=self._tag_name,
            is_void=self._is_void,
            attrs=dict(kwargs),
        )
        return Element(cast("HtmlTags", self._tag_name), dict(kwargs), _dsl_config=config)

    def __getitem__(self, children: Any) -> Element:
        """Construct an element with the supplied child sequence.

        Args:
            children: Single child or tuple of children passed in ``[...]``.

        Returns:
            A new ``Element`` containing the flattened children.

        Raises:
            WebComPyException: If this factory represents a void HTML tag.

        """
        from webcompy.elements.types._element import Element
        from webcompy.exception import WebComPyException

        if self._is_void:
            raise WebComPyException(f"Void element '<{self._tag_name}>' cannot have children")
        flat = _flatten_children(children)
        config = _DslElementConfig(
            tag_name=self._tag_name,
            is_void=False,
            has_children=True,
        )
        return Element(cast("HtmlTags", self._tag_name), {}, children=flat, _dsl_config=config)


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
        self._items: list[ElementChildren] | None = None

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
            NotImplementedError: Raised by the initial stub before implementation.

        """
        raise NotImplementedError("SlotEntry.__getitem__ is not implemented yet")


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
        NotImplementedError: Raised by the initial stub before implementation.

    """
    raise NotImplementedError("slot() is not implemented yet")


__all__ = [
    "VOID_TAG_NAMES",
    "ElementFactory",
    "SlotEntry",
    "slot",
]
_ = (AttrValue, HtmlTags)
