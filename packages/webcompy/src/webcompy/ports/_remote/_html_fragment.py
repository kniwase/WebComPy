"""Worker-side HTML and SVG fragment parser for structured ``RemoteDOMNode.innerHTML``."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any

_HTML_VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

_SVG_CAMEL_TAGS = {
    name.lower(): name
    for name in (
        "clipPath",
        "feBlend",
        "feColorMatrix",
        "feComponentTransfer",
        "feComposite",
        "feConvolveMatrix",
        "feDiffuseLighting",
        "feDisplacementMap",
        "feDistantLight",
        "feDropShadow",
        "feFlood",
        "feFuncA",
        "feFuncB",
        "feFuncG",
        "feFuncR",
        "feGaussianBlur",
        "feImage",
        "feMerge",
        "feMergeNode",
        "feMorphology",
        "feOffset",
        "fePointLight",
        "feSpecularLighting",
        "feSpotLight",
        "feTile",
        "feTurbulence",
        "foreignObject",
        "linearGradient",
        "radialGradient",
        "textPath",
    )
}

_SVG_CAMEL_ATTRS = {
    name.lower(): name
    for name in (
        "attributeName",
        "attributeType",
        "baseFrequency",
        "calcMode",
        "clipPathUnits",
        "edgeMode",
        "filterUnits",
        "gradientTransform",
        "gradientUnits",
        "kernelMatrix",
        "keyPoints",
        "keySplines",
        "keyTimes",
        "lengthAdjust",
        "markerHeight",
        "markerUnits",
        "markerWidth",
        "maskContentUnits",
        "maskUnits",
        "numOctaves",
        "pathLength",
        "patternContentUnits",
        "patternTransform",
        "patternUnits",
        "preserveAspectRatio",
        "primitiveUnits",
        "refX",
        "refY",
        "repeatCount",
        "repeatDur",
        "requiredFeatures",
        "spreadMethod",
        "startOffset",
        "stdDeviation",
        "systemLanguage",
        "tableValues",
        "textLength",
        "viewBox",
        "xChannelSelector",
        "yChannelSelector",
        "zoomAndPan",
    )
}

_RAW_TEXT_TAGS = frozenset({"script", "style"})


@dataclass
class ParsedText:
    """Text segment parsed from an HTML fragment."""

    text: str


@dataclass
class ParsedComment:
    """Comment node parsed from an HTML fragment."""

    data: str


@dataclass
class ParsedElement:
    """Element node parsed from an HTML/SVG/MathML fragment."""

    tag: str
    namespace: str | None
    attrs: dict[str, str]
    children: list[ParsedNode] = field(default_factory=list)


ParsedNode = ParsedElement | ParsedText | ParsedComment


def _append_text(children: list[ParsedNode], text: str) -> None:
    if not text:
        return
    if children and isinstance(children[-1], ParsedText):
        children[-1].text += text
    else:
        children.append(ParsedText(text))


def _resolve_tag_and_ns(raw_tag: str, parent_ns: str | None) -> tuple[str, str | None, str | None]:
    tag_lower = raw_tag.lower()
    if tag_lower == "svg":
        return "svg", "svg", "svg"
    if tag_lower == "math":
        return "math", "math", "math"
    if parent_ns == "svg":
        tag = _SVG_CAMEL_TAGS.get(tag_lower, tag_lower)
        child_ns = None if tag_lower == "foreignobject" else "svg"
        return tag, "svg", child_ns
    if parent_ns == "math":
        return tag_lower, "math", "math"
    return tag_lower, None, None


def _convert_attrs(raw_attrs: list[tuple[str, str | None]], node_ns: str | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw_name, raw_val in raw_attrs:
        lower = raw_name.lower()
        name = _SVG_CAMEL_ATTRS.get(lower, lower) if node_ns == "svg" else lower
        out[name] = "" if raw_val is None else raw_val
    return out


class _FragmentHTMLParser(HTMLParser):
    def __init__(self, *, initial_ns: str | None = None) -> None:
        super().__init__(convert_charrefs=True)
        self.root: list[ParsedNode] = []
        self._stack: list[tuple[list[ParsedNode], str, str | None]] = [(self.root, "", initial_ns)]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        siblings, _, parent_ns = self._stack[-1]
        resolved_tag, node_ns, child_ns = _resolve_tag_and_ns(tag, parent_ns)
        elem = ParsedElement(
            tag=resolved_tag,
            namespace=node_ns,
            attrs=_convert_attrs(attrs, node_ns),
        )
        siblings.append(elem)
        if not (node_ns is None and resolved_tag in _HTML_VOID_TAGS):
            self._stack.append((elem.children, tag.lower(), child_ns))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        siblings, _, parent_ns = self._stack[-1]
        resolved_tag, node_ns, _ = _resolve_tag_and_ns(tag, parent_ns)
        siblings.append(
            ParsedElement(
                tag=resolved_tag,
                namespace=node_ns,
                attrs=_convert_attrs(attrs, node_ns),
            )
        )

    def handle_endtag(self, tag: str) -> None:
        target = tag.lower()
        for idx in range(len(self._stack) - 1, 0, -1):
            if self._stack[idx][1] == target:
                del self._stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        siblings = self._stack[-1][0]
        _append_text(siblings, data)

    def handle_comment(self, data: str) -> None:
        siblings = self._stack[-1][0]
        siblings.append(ParsedComment(data))


def parse_html_fragment(html: str, *, initial_ns: str | None = None) -> list[ParsedNode]:
    """Parse an HTML, SVG, or MathML fragment string into structured AST nodes.

    Args:
        html: Fragment markup string.
        initial_ns: Optional parent element namespace (``"svg"`` or ``"math"``).

    Returns:
        List of parsed top-level fragment nodes.

    """
    if not html:
        return []
    parser = _FragmentHTMLParser(initial_ns=initial_ns)
    parser.feed(html)
    parser.close()
    return parser.root


def _escape_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _escape_attr(value: str) -> str:
    return value.replace("&", "&amp;").replace('"', "&quot;")


def serialize_remote_children(children: Sequence[Any], *, parent_tag: str = "") -> str:
    """Serialize child ``RemoteDOMNode`` instances into an ``innerHTML`` string.

    Args:
        children: Sequence of child shadow DOM nodes.
        parent_tag: Lowercase parent tag name for raw-text elements.

    Returns:
        Deterministic HTML serialization of ``children``.

    """
    parts: list[str] = []
    raw_text = parent_tag in _RAW_TEXT_TAGS
    for child in children:
        nt = child._node_type
        if nt == 3:
            text = str(child._text)
            parts.append(text if raw_text else _escape_text(text))
        elif nt == 8:
            parts.append(f"<!--{child._text}-->")
        elif nt == 1:
            tag = str(child._tag)
            tag_lower = tag.lower()
            ns = getattr(child, "_namespace", None)
            attrs_str = "".join(f' {k}="{_escape_attr(str(v))}"' for k, v in child._attrs.items())
            if ns is None and tag_lower in _HTML_VOID_TAGS:
                parts.append(f"<{tag}{attrs_str}>")
            else:
                inner = serialize_remote_children(child._children, parent_tag=tag_lower)
                parts.append(f"<{tag}{attrs_str}>{inner}</{tag}>")
    return "".join(parts)


CanonicalItem = tuple[Any, ...]


def _append_canonical_text(out: list[CanonicalItem], text: str) -> None:
    if not text:
        return
    if out and out[-1][0] == 3:
        prev = out[-1][1]
        out[-1] = (3, prev + text)
    else:
        out.append((3, text))


def canonicalize_parsed_fragment(nodes: Sequence[ParsedNode]) -> tuple[CanonicalItem, ...]:
    """Convert parsed fragment nodes into a canonical comparable tuple."""
    out: list[CanonicalItem] = []
    for node in nodes:
        if isinstance(node, ParsedText):
            _append_canonical_text(out, node.text)
        elif isinstance(node, ParsedComment):
            out.append((8, node.data))
        else:
            attrs = tuple(sorted((k.lower(), v) for k, v in node.attrs.items()))
            out.append((1, node.tag.lower(), attrs, canonicalize_parsed_fragment(node.children)))
    return tuple(out)


def canonicalize_remote_children(children: Sequence[Any]) -> tuple[CanonicalItem, ...]:
    """Convert shadow ``RemoteDOMNode`` children into a canonical comparable tuple."""
    out: list[CanonicalItem] = []
    for child in children:
        nt = child._node_type
        if nt == 3:
            _append_canonical_text(out, str(child._text))
        elif nt == 8:
            out.append((8, str(child._text)))
        elif nt == 1:
            attrs = tuple(sorted((str(k).lower(), str(v)) for k, v in child._attrs.items()))
            out.append((1, str(child._tag).lower(), attrs, canonicalize_remote_children(child._children)))
    return tuple(out)


def matches_raw_html(children: Sequence[Any], html: str, *, initial_ns: str | None = None) -> bool:
    """Return whether existing shadow DOM children match a ``raw_html`` string.

    Args:
        children: Existing shadow child nodes of the wrapper element.
        html: Expected raw HTML string from ``RawHTMLElement``.
        initial_ns: Optional namespace of the wrapper element.

    Returns:
        ``True`` if the serialized SSR DOM subtree structurally matches ``html``.

    """
    parsed = parse_html_fragment(html, initial_ns=initial_ns)
    return canonicalize_remote_children(children) == canonicalize_parsed_fragment(parsed)
