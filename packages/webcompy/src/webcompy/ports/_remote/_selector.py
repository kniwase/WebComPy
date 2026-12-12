"""Pure-Python shadow-DOM CSS selector parser and matcher for core WebComPy."""

from __future__ import annotations

import re
from dataclasses import dataclass

from webcompy.ports._dom import DOMNode

_DESCENDANT = " "
_CHILD = ">"

_TAG_START_RE = re.compile(r"[A-Za-z_]")
_TAG_BODY_RE = re.compile(r"[-A-Za-z0-9_]*")
_TOKEN_RE = re.compile(r"[-A-Za-z0-9_]+")
_ATTR_NAME_RE = re.compile(r"[A-Za-z_][-A-Za-z0-9_:.]*")


@dataclass(frozen=True)
class _SimpleSelector:
    tag: str | None
    classes: frozenset[str]
    ids: frozenset[str]
    attrs: tuple[tuple[str, str | None], ...]


@dataclass(frozen=True)
class _SelectorChain:
    parts: tuple[tuple[_SimpleSelector, str], ...]


def _skip_ws(text: str, pos: int) -> int:
    n = len(text)
    while pos < n and text[pos].isspace():
        pos += 1
    return pos


def _read_attr_spec(text: str, start: int) -> tuple[tuple[str, str | None], int]:
    pos = _skip_ws(text, start)
    name_match = _ATTR_NAME_RE.match(text, pos)
    if name_match is None:
        raise ValueError(f"Unsupported attribute selector syntax: {text!r}")
    attr_name = name_match.group(0).lower()
    pos = _skip_ws(text, name_match.end())
    if pos >= len(text):
        raise ValueError(f"Unclosed attribute selector: {text!r}")
    if text[pos] == "]":
        return (attr_name, None), pos + 1
    if text[pos] != "=":
        raise ValueError(f"Unsupported attribute operator in selector: {text!r}")
    pos = _skip_ws(text, pos + 1)
    if pos >= len(text):
        raise ValueError(f"Unclosed attribute selector: {text!r}")
    quote = text[pos]
    if quote in ('"', "'"):
        pos += 1
        chars: list[str] = []
        escaped = False
        while pos < len(text):
            ch = text[pos]
            if escaped:
                chars.append(ch)
                escaped = False
                pos += 1
                continue
            if ch == "\\":
                escaped = True
                pos += 1
                continue
            if ch == quote:
                pos += 1
                break
            chars.append(ch)
            pos += 1
        else:
            raise ValueError(f"Unterminated string in selector: {text!r}")
        if escaped:
            raise ValueError(f"Unterminated string in selector: {text!r}")
        val = "".join(chars)
        pos = _skip_ws(text, pos)
        if pos >= len(text) or text[pos] != "]":
            raise ValueError(f"Expected ']' in attribute selector: {text!r}")
        return (attr_name, val), pos + 1

    val_start = pos
    while pos < len(text) and not text[pos].isspace() and text[pos] != "]":
        if text[pos] in ('"', "'"):
            raise ValueError(f"Unexpected quote in attribute selector: {text!r}")
        pos += 1
    val = text[val_start:pos]
    if not val:
        raise ValueError(f"Empty attribute value in selector: {text!r}")
    pos = _skip_ws(text, pos)
    if pos >= len(text) or text[pos] != "]":
        raise ValueError(f"Expected ']' in attribute selector: {text!r}")
    return (attr_name, val), pos + 1


def _parse_compound(text: str, start: int) -> tuple[_SimpleSelector, int]:
    tag: str | None = None
    classes: set[str] = set()
    ids: set[str] = set()
    attrs: list[tuple[str, str | None]] = []
    pos = start
    n = len(text)
    while pos < n:
        ch = text[pos]
        if ch.isspace() or ch in (",", ">"):
            break
        if ch == "*":
            if tag is not None or classes or ids or attrs:
                raise ValueError(f"Unexpected '*' in selector: {text!r}")
            tag = "*"
            pos += 1
        elif ch == ".":
            m = _TOKEN_RE.match(text, pos + 1)
            if m is None:
                raise ValueError(f"Invalid class selector: {text!r}")
            classes.add(m.group(0))
            pos = m.end()
        elif ch == "#":
            m = _TOKEN_RE.match(text, pos + 1)
            if m is None:
                raise ValueError(f"Invalid id selector: {text!r}")
            ids.add(m.group(0))
            pos = m.end()
        elif ch == "[":
            attr_spec, pos = _read_attr_spec(text, pos + 1)
            attrs.append(attr_spec)
        else:
            if tag is not None or classes or ids or attrs:
                raise ValueError(f"Unsupported selector syntax: {text!r}")
            if _TAG_START_RE.match(text, pos) is None:
                raise ValueError(f"Unsupported selector syntax: {text!r}")
            body = _TAG_BODY_RE.match(text, pos + 1)
            rest = body.group(0) if body is not None else ""
            tag = (ch + rest).lower()
            pos = pos + 1 + len(rest)
    if tag is None and not classes and not ids and not attrs:
        raise ValueError(f"Invalid selector syntax: {text!r}")
    return (
        _SimpleSelector(tag=tag, classes=frozenset(classes), ids=frozenset(ids), attrs=tuple(attrs)),
        pos,
    )


def _parse_chain(text: str, start: int) -> tuple[tuple[tuple[_SimpleSelector, str], ...], int]:
    parts: list[tuple[_SimpleSelector, str]] = []
    pos = _skip_ws(text, start)
    simple, pos = _parse_compound(text, pos)
    parts.append((simple, ""))
    while True:
        pos = _skip_ws(text, pos)
        if pos >= len(text) or text[pos] == ",":
            return tuple(parts), pos
        combinator = _DESCENDANT
        if text[pos] == ">":
            combinator = _CHILD
            pos = _skip_ws(text, pos + 1)
        following, pos = _parse_compound(text, pos)
        prev_simple = parts[-1][0]
        parts[-1] = (prev_simple, combinator)
        parts.append((following, ""))


def parse_selector(selector: str) -> list[_SelectorChain]:
    """Parse ``selector`` into structured comma-separated selector chains.

    Args:
        selector: CSS selector text supporting ``*``, tag names, ``#id``,
            ``.class``, ``[attr]``, ``[attr="val"]``, compounds, descendant
            (`` ``) and child (``>``) combinators, and ``,`` groups.

    Returns:
        List of parsed :class:`_SelectorChain` objects in source order.

    Raises:
        ValueError: If ``selector`` is empty or uses unsupported syntax.

    """
    text = selector.strip()
    if not text:
        raise ValueError(f"Empty selector: {selector!r}")
    chains: list[_SelectorChain] = []
    pos = 0
    while True:
        parts, pos = _parse_chain(text, pos)
        chains.append(_SelectorChain(parts))
        if pos >= len(text):
            return chains
        if text[pos] != ",":
            raise ValueError(f"Invalid selector syntax: {selector!r}")
        pos = _skip_ws(text, pos + 1)
        if pos >= len(text):
            raise ValueError(f"Trailing comma in selector: {selector!r}")


def _matches_simple(node: DOMNode, simple: _SimpleSelector) -> bool:
    if node.nodeType != 1:
        return False
    name = node.nodeName
    if not isinstance(name, str):
        return False
    if simple.tag is not None and simple.tag != "*" and name.lower() != simple.tag:
        return False
    if simple.ids:
        id_val = node.getAttribute("id")
        if id_val is None or id_val not in simple.ids:
            return False
    if simple.classes:
        cls_val = node.getAttribute("class")
        if not isinstance(cls_val, str) or not simple.classes <= set(cls_val.split()):
            return False
    for attr_name, expected in simple.attrs:
        if expected is None:
            if not node.hasAttribute(attr_name):
                return False
        else:
            if node.getAttribute(attr_name) != expected:
                return False
    return True


def _matches_chain(node: DOMNode, chain: _SelectorChain) -> bool:
    parts = chain.parts
    if not _matches_simple(node, parts[-1][0]):
        return False
    current: DOMNode = node
    for idx in range(len(parts) - 2, -1, -1):
        previous, combinator = parts[idx]
        if combinator == _CHILD:
            parent = current.parentNode
            if parent is None or not _matches_simple(parent, previous):
                return False
            current = parent
        else:
            ancestor = current.parentNode
            found = False
            while ancestor is not None:
                if _matches_simple(ancestor, previous):
                    found = True
                    current = ancestor
                    break
                ancestor = ancestor.parentNode
            if not found:
                return False
    return True


def resolve_first(root: DOMNode, selector: str, *, include_root: bool = False) -> DOMNode | None:
    """Return the first element matching ``selector`` in depth-first document order.

    Args:
        root: Document or subtree root node to search within.
        selector: CSS selector string from the supported core subset.
        include_root: When ``True``, allow ``root`` itself to match; otherwise
            search only descendants of ``root``.

    Returns:
        The first matching :class:`DOMNode`, or ``None`` if no node matches.

    """
    chains = parse_selector(selector)
    stack: list[DOMNode]
    if include_root:
        stack = [root]
    else:
        children = root.childNodes
        stack = [children[i] for i in range(children.length - 1, -1, -1)]
    while stack:
        node = stack.pop()
        if node.nodeType != 1:
            continue
        if any(_matches_chain(node, chain) for chain in chains):
            return node
        children = node.childNodes
        for idx in range(children.length - 1, -1, -1):
            stack.append(children[idx])
    return None


def resolve_all(root: DOMNode, selector: str, *, include_root: bool = False) -> list[DOMNode]:
    """Return all elements matching ``selector`` in depth-first document order.

    Args:
        root: Document or subtree root node to search within.
        selector: CSS selector string from the supported core subset.
        include_root: When ``True``, include ``root`` itself if it matches;
            otherwise search only descendants of ``root``.

    Returns:
        Ordered list of matching :class:`DOMNode` objects.

    """
    chains = parse_selector(selector)
    stack: list[DOMNode]
    if include_root:
        stack = [root]
    else:
        children = root.childNodes
        stack = [children[i] for i in range(children.length - 1, -1, -1)]
    matches: list[DOMNode] = []
    while stack:
        node = stack.pop()
        if node.nodeType != 1:
            continue
        if any(_matches_chain(node, chain) for chain in chains):
            matches.append(node)
        children = node.childNodes
        for idx in range(children.length - 1, -1, -1):
            stack.append(children[idx])
    return matches
