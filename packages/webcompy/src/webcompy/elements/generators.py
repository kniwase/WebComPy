"""Generator functions building reactive element trees."""

from __future__ import annotations

from collections.abc import Callable
from typing import (
    Any,
    TypeAlias,
    TypedDict,
    TypeVar,
    cast,
    overload,
)

from webcompy.elements.typealias._element_property import ElementChildren
from webcompy.elements.types._client_only import ClientOnlyElement
from webcompy.elements.types._repeat import MultiLineTextElement, RepeatElement
from webcompy.elements.types._suspense import SuspenseElement
from webcompy.elements.types._switch import SwitchElement
from webcompy.elements.types._text import RawHTMLElement, TextElement
from webcompy.signal import SignalBase

T = TypeVar("T")
K = TypeVar("K", str, int)
V = TypeVar("V")

NodeGenerator: TypeAlias = Callable[[], ElementChildren]


@overload
def repeat(
    sequence: SignalBase[dict[K, V]],
    template: Callable[[V, K], ElementChildren],
) -> RepeatElement: ...


@overload
def repeat(
    sequence: SignalBase[list[V]],
    template: Callable[[V], ElementChildren],
) -> RepeatElement: ...


@overload
def repeat(
    sequence: SignalBase[list[V]],
    template: Callable[[V, K], ElementChildren],
    key: Callable[[V], K],
) -> RepeatElement: ...


def repeat(
    sequence: SignalBase[dict[K, V]] | SignalBase[list[V]],
    template: Callable[[V], ElementChildren] | Callable[[V, K], ElementChildren],
    key: Callable[[V], K] | None = None,
) -> RepeatElement:
    """Create an element repeating ``template`` for each item of a reactive sequence.

    The sequence may be a ``ReactiveList`` or ``ReactiveDict`` signal. Dict
    sequences and keyed lists (with ``key``) pass ``(value, key)`` to
    ``template`` and reconcile by key; unkeyed lists pass ``(value)`` and
    rebuild fully on change.

    Args:
        sequence: Reactive list or dict signal providing the items.
        template: Callable building children for one item: ``(value, key)``
            for dicts and keyed lists, or ``(value)`` for unkeyed lists.
        key: Callable deriving a stable key from a list item; disallowed
            for dict sequences, which are keyed by definition.

    Returns:
        A ``RepeatElement`` that re-renders as the sequence changes.

    """
    return RepeatElement(cast("Any", sequence), cast("Any", template), cast("Any", key))


class SwitchCase(TypedDict):
    """Condition and content generator pairing for one ``switch`` branch.

    Attributes:
        case: Reactive condition tested for truthiness.
        generator: Generator producing the branch content when this
            case is the first truthy one.

    """

    case: SignalBase[Any]
    generator: NodeGenerator


def switch(
    *cases: SwitchCase,
    default: NodeGenerator | None = None,
):
    """Create an element rendering the first case whose condition is truthy.

    Args:
        *cases: ``SwitchCase`` pairs of a reactive condition and a child
            generator.
        default: Generator rendered when no case condition is truthy.

    Returns:
        A ``SwitchElement`` swapping its children as conditions change.

    """
    return SwitchElement(
        [(case["case"], case["generator"]) for case in cases],
        default,
    )


def suspense(
    *,
    fallback: NodeGenerator,
    children: NodeGenerator,
    error_fallback: NodeGenerator | None = None,
    timeout: float = 10.0,
) -> SuspenseElement:
    """Create an element awaiting async child setup before showing children.

    The fallback renders while children's async setup resolves; on server
    environments resolution block rendering up to ``timeout`` seconds.

    Args:
        fallback: Generator rendered while the children are pending.
        children: Generator producing the content shown once resolved.
        error_fallback: Generator rendered when child async setup raises.
        timeout: Seconds to wait for async resolution before falling back.

    Returns:
        A ``SuspenseElement`` managing the pending/resolved states.

    """
    return SuspenseElement(
        fallback=fallback,
        children=children,
        error_fallback=error_fallback,
        timeout=timeout,
    )


def client_only(
    children: Callable[[], ElementChildren],
    fallback: Callable[[], ElementChildren] | None = None,
) -> ClientOnlyElement:
    """Create an element rendered only in the browser.

    On server rendering and static generation the ``fallback`` (or nothing)
    is emitted instead, keeping browser-only content out of the prerender.

    Args:
        children: Generator producing the browser-only content.
        fallback: Generator producing server-side placeholder content.

    Returns:
        A ``ClientOnlyElement`` switching content by environment.

    """
    return ClientOnlyElement(children, fallback)


def text(text: str | SignalBase[Any], enable_multiline: bool = True):
    """Create a text node element, replacing line breaks with newline elements.

    Args:
        text: Static string or reactive value rendered as text.
        enable_multiline: When ``True`` render each line as a text node
            followed by a ``NewLine``; otherwise render the plain string.

    Returns:
        A ``TextElement`` or ``MultiLineTextElement``.

    """
    if enable_multiline:
        return MultiLineTextElement(text)
    else:
        return TextElement(text)


def raw_html(html: str | SignalBase[Any], *, wrapper: str = "span") -> RawHTMLElement:
    """Create an element injecting raw HTML into a wrapper element.

    Args:
        html: HTML string or reactive value set as ``innerHTML``.
        wrapper: Tag name of the element the HTML is injected into.

    Returns:
        A ``RawHTMLElement`` rendering the raw HTML.

    """
    return RawHTMLElement(html, wrapper=wrapper)
