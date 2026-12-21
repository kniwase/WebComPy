"""Parses HTML template source into template AST nodes."""

from __future__ import annotations

import html as html_module
import re
from collections.abc import Callable
from html.parser import HTMLParser
from typing import NamedTuple, cast

from webcompy.elements.typealias._element_property import AttrValue, ElementChildren
from webcompy.elements.typealias._html_tag_names import HtmlTags
from webcompy.elements.types._element import Element
from webcompy.elements.types._static import _StaticChildrenSpec, next_static_spec_id
from webcompy.elements.types._text import NewLine
from webcompy.exception import WebComPyException
from webcompy.template._ast import (
    AttrSpec,
    DirectiveToken,
    ElifDirective,
    ElseDirective,
    EndForDirective,
    EndIfDirective,
    ForDirective,
    ForNode,
    IfDirective,
    IfNode,
    TemplateElement,
    TemplateNode,
    TemplateText,
)
from webcompy.template._holes import Hole, LiteralText, protect_lbrace, restore_protected, split_text

_RAW_BLOCK_RE = re.compile(r"\{%\s*raw\s*%\}(.*?)\{%\s*endraw\s*%\}", re.DOTALL)
_RAW_OPEN_RE = re.compile(r"\{%\s*raw\s*%\}")
_COMMENT_RE = re.compile(r"\{#.*?#\}", re.DOTALL)


def _preprocess(source: str) -> str:
    def protect_raw(m: re.Match[str]) -> str:
        return protect_lbrace(m.group(1))

    out = _RAW_BLOCK_RE.sub(protect_raw, source)
    if _RAW_OPEN_RE.search(out):
        raise WebComPyException("Unclosed {% raw %} block in template")
    return _COMMENT_RE.sub("", out)


VOID_ELEMENTS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "keygen",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

REJECTED_TAGS = frozenset(
    {
        "script",
        "style",
        "iframe",
        "noembed",
        "noframes",
        "xmp",
    }
)


_DIRECTIVE_ARGS = r"(?P<args>(?:'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|%(?!\})|[^%])*)"

DIRECTIVE_PATTERN = re.compile(rf"\{{%\s*(?P<directive>if|elif|else|endif|for|endfor)\b{_DIRECTIVE_ARGS}%\}}")

_SUPPORTED_DIRECTIVES = frozenset({"if", "elif", "else", "endif", "for", "endfor"})

_KNOWN_UNSUPPORTED_DIRECTIVES = frozenset(
    {
        "extends",
        "block",
        "endblock",
        "macro",
        "endmacro",
        "call",
        "endcall",
        "include",
        "import",
        "from",
        "set",
        "with",
        "endwith",
        "filter",
        "endfilter",
        "do",
        "trans",
        "endtrans",
        "pluralize",
        "autoescape",
        "endautoescape",
        "debug",
    }
)

_GENERIC_DIRECTIVE_RE = re.compile(rf"\{{%\s*(?P<name>[a-zA-Z_][a-zA-Z0-9_]*)\b{_DIRECTIVE_ARGS}%\}}")


def _reject_tag(tag: str) -> None:
    raise WebComPyException(
        f"<{tag}> is not allowed in templates. Use scoped_style() for CSS or raw_html() for controlled HTML insertion."
    )


def _parse_for_args(args: str) -> tuple[list[str], str]:
    parts = args.split(" in ", 1)
    if len(parts) != 2:
        raise WebComPyException(f"Invalid {{% for %}} directive: missing ' in ' separator (got {args!r})")
    lhs, rhs = parts
    loop_vars = [v.strip() for v in lhs.split(",") if v.strip()]
    if not loop_vars:
        raise WebComPyException(f"Invalid {{% for %}} directive: missing loop variable (got {args!r})")
    iterable_path = rhs.strip()
    if not iterable_path:
        raise WebComPyException(f"Invalid {{% for %}} directive: missing iterable expression (got {args!r})")
    return loop_vars, iterable_path


def _make_directive(match: re.Match) -> DirectiveToken:
    name = match.group("name")
    args = match.group("args").strip()
    if name == "if":
        return IfDirective(condition=args)
    if name == "elif":
        return ElifDirective(condition=args)
    if name == "else":
        return ElseDirective()
    if name == "endif":
        return EndIfDirective()
    if name == "for":
        loop_vars, iterable_path = _parse_for_args(args)
        return ForDirective(loop_vars=loop_vars, iterable_path=iterable_path)
    return EndForDirective()


def _emit_text_segment(text: str) -> list[TemplateText]:
    sub_parts = split_text(text)
    if not sub_parts:
        return []
    return [TemplateText(parts=sub_parts)]


def _scan_text_for_directives(text_node: TemplateText) -> list[TemplateText | DirectiveToken]:
    mask_to_source: dict[str, str] = {}
    buf: list[str] = []
    for idx, part in enumerate(text_node.parts):
        if isinstance(part, LiteralText):
            buf.append(part.text)
        else:
            mask = f"\x00h{idx}\x00"
            mask_to_source[mask] = part.expr_source
            buf.append(mask)
    masked = "".join(buf)
    pieces: list[TemplateText | DirectiveToken] = []
    pos = 0
    for match in _GENERIC_DIRECTIVE_RE.finditer(masked):
        name = match.group("name")
        if match.start() > pos:
            segment = masked[pos : match.start()]
            for mask, source in mask_to_source.items():
                segment = segment.replace(mask, "{{ " + source + " }}")
            pieces.extend(_emit_text_segment(segment))
        if name in _SUPPORTED_DIRECTIVES:
            pieces.append(_make_directive(match))
        elif name in _KNOWN_UNSUPPORTED_DIRECTIVES:
            raise WebComPyException(f"{{% {name} %}} is not supported in WebComPy templates")
        else:
            raise WebComPyException(f"Unknown template directive: {{% {name} %}}")
        pos = match.end()
    if pos < len(masked):
        segment = masked[pos:]
        for mask, source in mask_to_source.items():
            segment = segment.replace(mask, "{{ " + source + " }}")
        pieces.extend(_emit_text_segment(segment))
    return pieces


_IntermediateChild = TemplateText | TemplateElement | DirectiveToken
_IntermediateChildren = list[_IntermediateChild]


def _split_directives_in_children(
    children: list[TemplateNode],
) -> _IntermediateChildren:
    result: _IntermediateChildren = []
    for child in children:
        if isinstance(child, TemplateText):
            result.extend(_scan_text_for_directives(child))
        elif isinstance(child, TemplateElement):
            new_children = _split_directives_in_children(child.children)
            result.append(
                TemplateElement(
                    tag_name=child.tag_name,
                    attrs=child.attrs,
                    children=cast("list[TemplateNode]", new_children),
                )
            )
        else:
            raise WebComPyException(f"Unexpected node in template children (post-restructure): {type(child).__name__}")
    return result


def _restructure_directives(
    children: _IntermediateChildren,
) -> list[TemplateNode]:
    result: list[TemplateNode] = []
    append_stack: list[list[TemplateNode]] = [result]
    context_stack: list[tuple[str, IfNode | ForNode]] = []

    def cur_target() -> list[TemplateNode]:
        return append_stack[-1]

    for child in children:
        if isinstance(child, TemplateText):
            if child.parts:
                cur_target().append(child)
        elif isinstance(child, TemplateElement):
            element_children = cast("_IntermediateChildren", child.children)
            new_children = _restructure_directives(element_children)
            cur_target().append(TemplateElement(tag_name=child.tag_name, attrs=child.attrs, children=new_children))
        elif isinstance(child, IfDirective):
            if_node = IfNode(branches=[(child.condition, [])])
            cur_target().append(if_node)
            context_stack.append(("if", if_node))
            append_stack.append(if_node.branches[0][1])
        elif isinstance(child, ElifDirective):
            if not context_stack or context_stack[-1][0] != "if":
                raise WebComPyException("{% elif %} outside of {% if %} block")
            if_node = context_stack[-1][1]
            assert isinstance(if_node, IfNode)
            new_branch_body: list[TemplateNode] = []
            if_node.branches.append((child.condition, new_branch_body))
            append_stack.pop()
            append_stack.append(new_branch_body)
        elif isinstance(child, ElseDirective):
            if not context_stack or context_stack[-1][0] != "if":
                raise WebComPyException("{% else %} outside of {% if %} block")
            if_node = context_stack[-1][1]
            assert isinstance(if_node, IfNode)
            new_branch_body: list[TemplateNode] = []
            if_node.branches.append((None, new_branch_body))
            append_stack.pop()
            append_stack.append(new_branch_body)
        elif isinstance(child, EndIfDirective):
            if not context_stack or context_stack[-1][0] != "if":
                raise WebComPyException("{% endif %} without matching {% if %}")
            context_stack.pop()
            append_stack.pop()
        elif isinstance(child, ForDirective):
            for_node = ForNode(loop_vars=child.loop_vars, iterable_path=child.iterable_path, body=[])
            cur_target().append(for_node)
            context_stack.append(("for", for_node))
            append_stack.append(for_node.body)
        elif isinstance(child, EndForDirective):
            if not context_stack or context_stack[-1][0] != "for":
                raise WebComPyException("{% endfor %} without matching {% for %}")
            context_stack.pop()
            append_stack.pop()

    if context_stack:
        unclosed = "{% if %}" if context_stack[-1][0] == "if" else "{% for %}"
        raise WebComPyException(f"Unclosed template directive: {unclosed}")

    return result


RCDATA_ELEMENTS = frozenset({"textarea", "title"})


class TemplateTreeBuilder(HTMLParser):
    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=True)
        self._source = source
        self._stack: list[TemplateElement] = []
        self._roots: list[TemplateNode] = []
        self.has_directive_syntax: bool = False

    @property
    def roots(self) -> list[TemplateNode]:
        return self._roots

    def error(self, message: str) -> None:
        raise WebComPyException(f"Template parse error: {message} (source: {self._source!r})")

    def _current(self) -> TemplateElement | None:
        return self._stack[-1] if self._stack else None

    def _make_attr_spec(self, name: str, value: str | None) -> AttrSpec:
        if value is None:
            return AttrSpec(name=name, value=[], is_boolean=True)
        return AttrSpec(name=name, value=split_text(value), is_boolean=False)

    def _push_element(self, tag_name: str, attrs: list[AttrSpec]) -> TemplateElement:
        element = TemplateElement(tag_name=tag_name, attrs=attrs, children=[])
        if self._stack:
            self._stack[-1].children.append(element)
        else:
            self._roots.append(element)
        return element

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in REJECTED_TAGS:
            _reject_tag(tag_lower)
        attr_specs = [self._make_attr_spec(n, v) for n, v in attrs]
        if tag_lower in VOID_ELEMENTS:
            self._push_element(tag_lower, attr_specs)
        else:
            element = self._push_element(tag_lower, attr_specs)
            self._stack.append(element)
        if tag_lower in RCDATA_ELEMENTS:
            self.set_cdata_mode(tag_lower)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in REJECTED_TAGS:
            _reject_tag(tag_lower)
        attr_specs = [self._make_attr_spec(n, v) for n, v in attrs]
        self._push_element(tag_lower, attr_specs)

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if not self._stack:
            raise WebComPyException(f"Stray closing tag </{tag_lower}> with no matching open element")
        if self._stack[-1].tag_name != tag_lower:
            raise WebComPyException(
                f"Mismatched closing tag </{tag_lower}>: expected </{self._stack[-1].tag_name}> (check element nesting)"
            )
        self._stack.pop()

    def handle_data(self, data: str) -> None:
        if "{%" in data:
            self.has_directive_syntax = True
        parts = split_text(data, strict=True)
        if not parts:
            return
        text_node = TemplateText(parts=parts)
        if self._stack:
            self._stack[-1].children.append(text_node)
        else:
            self._roots.append(text_node)

    @property
    def open_tags(self) -> list[str]:
        return [el.tag_name for el in self._stack]

    def handle_comment(self, data: str) -> None:
        return


_HTML5_VOID_ELEMENTS = frozenset(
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

_STATIC_EXCLUDED_TAGS = frozenset({"svg", "math", "template", "noscript", "textarea", "keygen"})


def _literal_text_str(node: TemplateText) -> str:
    return "".join(restore_protected(part.text) for part in node.parts if isinstance(part, LiteralText))


def _has_bare_tr_children(node: TemplateElement) -> bool:
    return node.tag_name == "table" and any(
        isinstance(child, TemplateElement) and child.tag_name == "tr" for child in node.children
    )


def _has_leading_pre_newline(node: TemplateElement) -> bool:
    if node.tag_name not in ("pre", "listing") or not node.children:
        return False
    first = node.children[0]
    if not isinstance(first, TemplateText):
        return False
    text = _literal_text_str(first)
    return text.startswith(("\n", "\r"))


def _has_boundary_issue(node: TemplateElement) -> bool:
    return (
        node.tag_name in _STATIC_EXCLUDED_TAGS
        or "-" in node.tag_name
        or _has_bare_tr_children(node)
        or _has_leading_pre_newline(node)
    )


def _static_attrs_only(attrs: list[AttrSpec]) -> dict[str, str] | None:
    resolved: dict[str, str] = {}
    for attr in attrs:
        if attr.name.startswith((":", "@")):
            return None
        parts: list[str] = []
        for part in attr.value:
            if isinstance(part, Hole):
                return None
            parts.append(restore_protected(part.text))
        resolved[attr.name] = "" if attr.is_boolean else "".join(parts)
    return resolved


_FENCED_LANGUAGE_RE = re.compile(r"(?:^|\s)language-([^\s]+)")


class _SerializedNode(NamedTuple):
    chunks: tuple[str, ...]
    plain_text: str
    tags: frozenset[str]
    is_heading_anchor: bool


def _is_heading_anchor_ast(node: TemplateElement, attrs: dict[str, str]) -> bool:
    if node.tag_name != "a":
        return False
    cls = attrs.get("class")
    return cls is not None and "heading-anchor" in cls.split()


def _extract_fenced_code(children: list[TemplateNode]) -> tuple[str, str] | None:
    significant = [c for c in children if not (isinstance(c, TemplateText) and not _literal_text_str(c).strip())]
    if len(significant) != 1:
        return None
    code = significant[0]
    if not isinstance(code, TemplateElement) or code.tag_name != "code":
        return None
    class_attr: str | None = None
    for attr in code.attrs:
        if attr.name == "class":
            class_attr = (
                "" if attr.is_boolean else "".join(restore_protected(cast("LiteralText", p).text) for p in attr.value)
            )
    if not class_attr:
        return None
    match = _FENCED_LANGUAGE_RE.search(class_attr)
    if match is None:
        return None
    if not all(isinstance(c, TemplateText) for c in code.children):
        return None
    code_text = "".join(_literal_text_str(cast("TemplateText", c)) for c in code.children)
    return match.group(1), code_text


def _combine_serialized(items: list[_SerializedNode]) -> tuple[tuple[str, ...], str, frozenset[str]]:
    acc: list[str] = [""]
    plain_parts: list[str] = []
    tags_acc: set[str] = set()
    for item in items:
        acc[-1] += item.chunks[0]
        if len(item.chunks) > 1:
            acc.extend(item.chunks[1:])
        if not item.is_heading_anchor and item.plain_text:
            plain_parts.append(item.plain_text)
        if item.tags:
            tags_acc.update(item.tags)
    return tuple(acc), "".join(plain_parts), frozenset(tags_acc)


def _materialize_ast_children(nodes: tuple[TemplateNode, ...]) -> list[ElementChildren]:
    result: list[ElementChildren] = []
    for child in nodes:
        if isinstance(child, TemplateText):
            text = _literal_text_str(child)
            if result and isinstance(result[-1], str):
                result[-1] += text
            else:
                result.append(text)
        elif isinstance(child, TemplateElement):
            if child.tag_name == "br":
                result.append(NewLine())
                continue
            attrs: dict[str, AttrValue] = {}
            for attr in child.attrs:
                if attr.is_boolean:
                    attrs[attr.name] = True
                else:
                    attrs[attr.name] = "".join(restore_protected(cast("LiteralText", p).text) for p in attr.value)
            mat_children = _materialize_ast_children(tuple(child.children))
            result.append(
                Element(
                    tag_name=cast("HtmlTags", child.tag_name),
                    attrs=attrs,
                    children=mat_children,
                )
            )
    return result


def _make_materializer(children: tuple[TemplateNode, ...]) -> Callable[[], list[ElementChildren]]:
    def _materialize() -> list[ElementChildren]:
        return _materialize_ast_children(children)

    return _materialize


def _build_static_spec(
    node: TemplateElement,
    inner_chunks: tuple[str, ...],
    inner_plain: str,
    inner_tags: frozenset[str],
) -> _StaticChildrenSpec:
    children_tuple = tuple(node.children)
    if len(children_tuple) == 1 and isinstance(children_tuple[0], TemplateText):
        text = _literal_text_str(children_tuple[0])
        return _StaticChildrenSpec(
            spec_id=next_static_spec_id(),
            html_unscoped=inner_chunks[0] if inner_chunks else "",
            html_scoped_factory=None,
            single_text=text,
            plain_text=text,
            subtree_tags=frozenset(),
            materialize_children=_make_materializer(children_tuple),
            fenced_code=None,
        )
    if len(inner_chunks) <= 1:
        html_unscoped = inner_chunks[0] if inner_chunks else ""
        scoped_factory = None
    else:
        html_unscoped = "".join(inner_chunks)

        def _scoped_factory(cid: str, pieces: tuple[str, ...] = inner_chunks) -> str:
            return f' webcompy-cid-{cid}=""'.join(pieces)

        scoped_factory = _scoped_factory

    fenced_code = _extract_fenced_code(node.children) if node.tag_name == "pre" else None
    return _StaticChildrenSpec(
        spec_id=next_static_spec_id(),
        html_unscoped=html_unscoped,
        html_scoped_factory=scoped_factory,
        single_text=None,
        plain_text=inner_plain,
        subtree_tags=inner_tags,
        materialize_children=_make_materializer(children_tuple),
        fenced_code=fenced_code,
    )


def _analyze_static_subtree(
    node: TemplateNode,
    foreign_ns: str | None = None,
) -> _SerializedNode | None:
    """Annotate static subtrees bottom-up and return serialized metadata when eligible."""
    if isinstance(node, TemplateText):
        if all(isinstance(part, LiteralText) for part in node.parts):
            raw = _literal_text_str(node)
            return _SerializedNode((html_module.escape(raw),), raw, frozenset(), False)
        return None
    if not isinstance(node, TemplateElement):
        return None

    tag_lower = node.tag_name.lower()
    if tag_lower == "svg":
        child_ns: str | None = "svg"
    elif tag_lower == "math":
        child_ns = "math"
    elif foreign_ns == "svg" and tag_lower == "foreignobject":
        child_ns = None
    else:
        child_ns = foreign_ns

    child_serialized: list[_SerializedNode] = []
    children_are_static = True
    for child in node.children:
        child_res = _analyze_static_subtree(child, child_ns)
        if child_res is None:
            children_are_static = False
        elif children_are_static:
            child_serialized.append(child_res)

    if foreign_ns is not None:
        return None

    has_boundary = _has_boundary_issue(node)
    static_attrs = _static_attrs_only(node.attrs)
    has_bind = any(attr.name == ":bind" for attr in node.attrs)

    if node.tag_name == "br":
        if not has_boundary and static_attrs is not None and children_are_static:
            return _SerializedNode(("<br>",), "", frozenset(), False)
        return None

    inner_chunks: tuple[str, ...] = ()
    inner_plain = ""
    inner_tags: frozenset[str] = frozenset()
    if children_are_static and node.children:
        inner_chunks, inner_plain, inner_tags = _combine_serialized(child_serialized)
        if not has_boundary and not has_bind:
            node._static_children = _build_static_spec(node, inner_chunks, inner_plain, inner_tags)

    if has_boundary or static_attrs is None or not children_are_static:
        return None

    open_parts = [f"<{node.tag_name}"]
    for name, value in static_attrs.items():
        open_parts.append(f' {name}="{html_module.escape(value, quote=True)}"')
    open_prefix = "".join(open_parts)
    has_cid_barrier = "webcompy-component" in static_attrs

    if node.tag_name in _HTML5_VOID_ELEMENTS:
        outer_chunks = (f"{open_prefix}>",) if has_cid_barrier else (open_prefix, ">")
    else:
        outer_acc = [f"{open_prefix}>"] if has_cid_barrier else [open_prefix, ">"]
        if inner_chunks:
            outer_acc[-1] += inner_chunks[0]
            if len(inner_chunks) > 1:
                outer_acc.extend(inner_chunks[1:])
        outer_acc[-1] += f"</{node.tag_name}>"
        outer_chunks = tuple(outer_acc)

    return _SerializedNode(
        outer_chunks,
        inner_plain,
        inner_tags | {node.tag_name},
        _is_heading_anchor_ast(node, static_attrs),
    )


def parse_template(source: str) -> list[TemplateNode]:
    source = _preprocess(source)
    builder = TemplateTreeBuilder(source)
    builder.feed(source)
    builder.close()
    if builder.open_tags:
        names = ", ".join(f"<{t}>" for t in builder.open_tags)
        raise WebComPyException(f"Unclosed element(s) at end of template: {names}")
    roots = builder.roots
    if builder.has_directive_syntax:
        split_roots = _split_directives_in_children(roots)
        final_roots = _restructure_directives(split_roots)
    else:
        final_roots = roots
    for root in final_roots:
        _analyze_static_subtree(root)
    return final_roots
