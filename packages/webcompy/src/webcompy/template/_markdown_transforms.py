"""Post-render transforms applied to Markdown element trees."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, TypeAlias, cast

from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._element import Element
from webcompy.elements.types._static import has_unmaterialized_static_children
from webcompy.elements.types._text import TextElement
from webcompy.template._markdown_document import HeadingInfo
from webcompy.ui.code_block import CodeBlock

if TYPE_CHECKING:
    from webcompy.ui.code_block._component import CodeBlockProps

_HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
_ANCHOR_HEADING_TAGS = frozenset({"h2", "h3", "h4", "h5", "h6"})
_CODE_BLOCK_CLASS_TAGS = frozenset({"div", "button", "pre", "code", "span"})
_WHITESPACE_RUN_RE = re.compile(r"\s+")
_LANGUAGE_CLASS_RE = re.compile(r"(?:^|\s)language-([^\s]+)")

Visitor: TypeAlias = Callable[[Any, list[Any], int], Any | None]


def _child_lists(element: Any) -> list[list[Any]]:
    lists: list[list[Any]] = []
    children = getattr(element, "_children", None)
    if isinstance(children, list):
        lists.append(children)
    pending = getattr(element, "_pending_children", None)
    if isinstance(pending, list):
        lists.append(pending)
    return lists


def _should_descend(element: Any, target_tags: frozenset[str] | set[str] | None) -> bool:
    if target_tags is None or not isinstance(element, Element):
        return True
    spec = element._static_children
    if spec is None:
        return True
    return not spec.subtree_tags.isdisjoint(target_tags)


def _walk_elements(
    roots: list[Any],
    visit: Visitor,
    *,
    target_tags: frozenset[str] | set[str] | None = None,
) -> None:
    for i in range(len(roots)):
        child = roots[i]
        orig_parent = getattr(child, "_parent", None)
        orig_node_idx = getattr(child, "_node_idx", None)
        replacement = visit(child, roots, i)
        if replacement is not None:
            if orig_parent is not None:
                replacement._parent = orig_parent
            if orig_node_idx is not None:
                replacement._node_idx = orig_node_idx
            roots[i] = replacement
            continue
        if _should_descend(child, target_tags):
            for lst in _child_lists(child):
                _walk_elements(lst, visit, target_tags=target_tags)


def _is_heading_anchor(element: Any) -> bool:
    if not isinstance(element, Element) or element._tag_name != "a":
        return False
    raw_class = element._attrs.get("class")
    return isinstance(raw_class, str) and "heading-anchor" in raw_class.split()


def _resolve_text(element: Any) -> str:
    if isinstance(element, TextElement):
        return element._get_text()
    if _is_heading_anchor(element):
        return ""
    if isinstance(element, Element) and has_unmaterialized_static_children(element):
        assert element._static_children is not None
        return element._static_children.plain_text
    parts: list[str] = []
    for lst in _child_lists(element):
        for child in lst:
            parts.append(_resolve_text(child))
    return "".join(parts)


def slugify(text: str) -> str:
    slug = _WHITESPACE_RUN_RE.sub("-", text.lower())
    return "".join(ch for ch in slug if ch.isalnum() or ch == "-")


class _SlugDeduplicator:
    def __init__(self) -> None:
        self._taken: set[str] = set()
        self._next: dict[str, int] = {}

    def assign(self, base: str) -> str:
        candidate = base
        n = self._next.get(base, 1)
        while candidate in self._taken:
            n += 1
            candidate = f"{base}-{n}"
        self._next[base] = n
        self._taken.add(candidate)
        return candidate

    def reserve(self, slug: str) -> None:
        self._taken.add(slug)


def _heading_id_visit_factory(dedupe: _SlugDeduplicator) -> Visitor:
    def visit(child: Any, lst: list[Any], i: int) -> Any | None:
        if isinstance(child, Element) and child._tag_name in _HEADING_TAGS:
            existing = child._attrs.get("id")
            if isinstance(existing, str):
                dedupe.reserve(existing)
            else:
                child._attrs["id"] = dedupe.assign(slugify(_resolve_text(child)))
        return None

    return visit


def _collect_headings_visit_factory(
    dedupe: _SlugDeduplicator,
    result: list[HeadingInfo],
    *,
    heading_ids: bool = True,
) -> Visitor:
    def visit(child: Any, lst: list[Any], i: int) -> Any | None:
        if isinstance(child, Element) and child._tag_name in _HEADING_TAGS:
            text = _resolve_text(child)
            existing = child._attrs.get("id")
            if isinstance(existing, str):
                dedupe.reserve(existing)
                heading_id = existing
            elif heading_ids:
                heading_id = dedupe.assign(slugify(text))
                child._attrs["id"] = heading_id
            else:
                heading_id = ""
            result.append(HeadingInfo(level=int(child._tag_name[1]), text=text, id=heading_id))
        return None

    return visit


def _maybe_replace_code_block(child: Element, *, copyable: bool = False) -> Any | None:
    if child._tag_name != "pre":
        return None
    if has_unmaterialized_static_children(child):
        spec = child._static_children
        assert spec is not None
        if spec.fenced_code is not None:
            lang, code_text = spec.fenced_code
            props: dict[str, Any] = {"code": code_text, "lang": lang}
            if copyable:
                props["copyable"] = True
            return CodeBlock(cast("CodeBlockProps", props))
        if "code" not in spec.subtree_tags:
            return None
    significant = [c for c in child._children if not (isinstance(c, TextElement) and not c._get_text().strip())]
    if len(significant) != 1:
        return None
    code = significant[0]
    if not isinstance(code, Element) or code._tag_name != "code":
        return None
    class_attr = code._attrs.get("class")
    if not isinstance(class_attr, str):
        return None
    m = _LANGUAGE_CLASS_RE.search(class_attr)
    if m is None:
        return None
    props: dict[str, Any] = {"code": _resolve_text(code), "lang": m.group(1)}
    if copyable:
        props["copyable"] = True
    return CodeBlock(cast("CodeBlockProps", props))


def _code_block_visit(*, copyable: bool = False) -> Visitor:
    def visit(child: Any, lst: list[Any], i: int) -> Any | None:
        if not isinstance(child, Element):
            return None
        return _maybe_replace_code_block(child, copyable=copyable)

    return visit


def _heading_anchor_visit() -> Visitor:
    def visit(child: Any, lst: list[Any], i: int) -> Any | None:
        if isinstance(child, Element) and child._tag_name in _ANCHOR_HEADING_TAGS:
            heading_id = child._attrs.get("id")
            if not isinstance(heading_id, str) or not heading_id:
                return None
            if any(_is_heading_anchor(existing) for existing in child._children):
                return None
            heading_text = _resolve_text(child).strip()
            label = f"Permalink to {heading_text}" if heading_text else "Permalink"
            anchor = Element(
                "a",
                {"class": "heading-anchor", "href": f"#{heading_id}", "aria-label": label},
                {},
                None,
                ["#"],
            )
            child._append_child(anchor)
        return None

    return visit


def _class_map_visit_factory(classes: Mapping[str, str]) -> Visitor:
    normalized = {tag.lower(): cls for tag, cls in classes.items()}

    def visit(child: Any, lst: list[Any], i: int) -> Any | None:
        if isinstance(child, Element) and child._tag_name in normalized:
            mapped = normalized[child._tag_name]
            existing = child._attrs.get("class")
            if existing is None:
                child._attrs["class"] = mapped
            elif isinstance(existing, str):
                child._attrs["class"] = f"{existing} {mapped}"
        return None

    return visit


def apply_heading_ids(root: ElementAbstract) -> None:
    """Inject slug ids into every heading element in the tree.

    Existing ``id`` attributes are reserved for deduplication and left
    unchanged.
    """
    _walk_elements([root], _heading_id_visit_factory(_SlugDeduplicator()), target_tags=_HEADING_TAGS)


def collect_headings(root: ElementAbstract, *, heading_ids: bool = True) -> tuple[HeadingInfo, ...]:
    """Collect headings in document order, injecting missing ids.

    When ``heading_ids`` is ``True`` (default), ids are guaranteed to match
    the ``id`` attributes present in the tree: headings lacking an id receive
    the same slug the id transform would assign. When ``False``, no ids are
    injected and headings without an existing ``id`` attribute yield an empty
    ``id`` in the resulting ``HeadingInfo``.
    """
    dedupe = _SlugDeduplicator()
    result: list[HeadingInfo] = []
    _walk_elements(
        [root],
        _collect_headings_visit_factory(dedupe, result, heading_ids=heading_ids),
        target_tags=_HEADING_TAGS,
    )
    return tuple(result)


def replace_code_blocks(root: ElementAbstract, *, copyable: bool = False) -> None:
    """Replace ``<pre><code class="language-*">`` subtrees with CodeBlock.

    The root element itself is not replaced; use ``render_markdown`` with
    ``code_blocks=True`` for full coverage of root-level fenced blocks.

    Args:
        root: Root element tree to transform in-place.
        copyable: When ``True``, pass ``copyable=True`` to replaced
            ``CodeBlock`` components.

    """
    _walk_elements([root], _code_block_visit(copyable=copyable), target_tags=frozenset({"pre"}))


def apply_heading_anchors(root: ElementAbstract) -> None:
    """Append clickable permalink anchors to ``<h2>``-``<h6>`` headings carrying an ``id``.

    Args:
        root: Root element tree to transform in-place.

    """
    _walk_elements([root], _heading_anchor_visit(), target_tags=_ANCHOR_HEADING_TAGS)


def apply_class_map(root: ElementAbstract, classes: Mapping[str, str]) -> None:
    """Merge tag -> CSS class mappings into matching elements additively."""
    target = frozenset(tag.lower() for tag in classes)
    _walk_elements([root], _class_map_visit_factory(classes), target_tags=target)


def apply_heading_ids_to_roots(roots: list[ElementAbstract]) -> None:
    _walk_elements(roots, _heading_id_visit_factory(_SlugDeduplicator()), target_tags=_HEADING_TAGS)


def replace_code_blocks_in_roots(roots: list[ElementAbstract], *, copyable: bool = False) -> None:
    _walk_elements(roots, _code_block_visit(copyable=copyable), target_tags=frozenset({"pre"}))


def apply_class_map_to_roots(roots: list[ElementAbstract], classes: Mapping[str, str]) -> None:
    target = frozenset(tag.lower() for tag in classes)
    _walk_elements(roots, _class_map_visit_factory(classes), target_tags=target)


def _wrap_table_visit() -> Visitor:
    def visit(child: Any, lst: list[Any], i: int) -> Any | None:
        if isinstance(child, Element) and child._tag_name == "div":
            existing = child._attrs.get("class")
            if isinstance(existing, str) and "prose-table-wrapper" in existing.split():
                return child
        if isinstance(child, Element) and child._tag_name == "table":
            return Element("div", {"class": "prose-table-wrapper"}, {}, None, [child])
        return None

    return visit


def wrap_tables(root: ElementAbstract) -> ElementAbstract:
    """Wrap ``<table>`` elements in ``<div class="prose-table-wrapper">``."""
    roots: list[Any] = [root]
    _walk_elements(roots, _wrap_table_visit(), target_tags=frozenset({"table", "div"}))
    return roots[0]


def _apply_class_to_element(element: Element, normalized_classes: dict[str, str]) -> None:
    mapped = normalized_classes.get(element._tag_name)
    if mapped is None:
        return
    existing = element._attrs.get("class")
    if existing is None:
        element._attrs["class"] = mapped
    elif isinstance(existing, str):
        element._attrs["class"] = f"{existing} {mapped}"


def _apply_document_transforms(
    roots: list[Any],
    *,
    heading_ids: bool = False,
    heading_anchors: bool = False,
    code_blocks: bool = False,
    copyable_code_blocks: bool = False,
    classes: Mapping[str, str] | None = None,
    wrap_tables: bool = False,
    collect_toc: bool = False,
) -> tuple[HeadingInfo, ...]:
    """Run requested Markdown element-tree transforms in a single pass.

    Preserves the sequential transform ordering:
    heading IDs -> CodeBlock replacement -> class-map injection ->
    table wrapping -> TOC collection -> heading permalink anchors.
    """
    normalized_classes = {tag.lower(): cls for tag, cls in classes.items()} if classes else None
    check_code_block_classes = bool(normalized_classes and (_CODE_BLOCK_CLASS_TAGS & normalized_classes.keys()))
    dedupe = _SlugDeduplicator()
    toc: list[HeadingInfo] | None = [] if collect_toc else None

    target_tags_no_table: set[str] = set()
    if code_blocks:
        target_tags_no_table.add("pre")
    if heading_ids or heading_anchors or collect_toc:
        target_tags_no_table.update(_HEADING_TAGS)
    if normalized_classes:
        target_tags_no_table.update(normalized_classes.keys())
    target_tags_with_table = target_tags_no_table | ({"table", "div"} if wrap_tables else set())

    def _walk(nodes: list[Any], *, allow_table_wrap: bool) -> None:
        descend_targets = target_tags_with_table if allow_table_wrap else target_tags_no_table
        for i in range(len(nodes)):
            child = nodes[i]
            if isinstance(child, TextElement):
                continue

            if isinstance(child, Element):
                if code_blocks:
                    replacement = _maybe_replace_code_block(child, copyable=copyable_code_blocks)
                    if replacement is not None:
                        orig_parent = getattr(child, "_parent", None)
                        orig_node_idx = getattr(child, "_node_idx", None)
                        if orig_parent is not None:
                            replacement._parent = orig_parent
                        if orig_node_idx is not None:
                            replacement._node_idx = orig_node_idx
                        nodes[i] = replacement
                        if check_code_block_classes and normalized_classes is not None:
                            _walk_elements(
                                [replacement],
                                _class_map_visit_factory(normalized_classes),
                                target_tags=frozenset(normalized_classes.keys()),
                            )
                        continue

                if allow_table_wrap and child._tag_name == "div":
                    existing_cls = child._attrs.get("class")
                    if isinstance(existing_cls, str) and "prose-table-wrapper" in existing_cls.split():
                        if normalized_classes is not None:
                            _apply_class_to_element(child, normalized_classes)
                        if _should_descend(child, target_tags_no_table):
                            for lst in _child_lists(child):
                                _walk(lst, allow_table_wrap=False)
                        continue

                if child._tag_name in _HEADING_TAGS:
                    existing_id = child._attrs.get("id")
                    heading_text: str | None = None
                    if isinstance(existing_id, str):
                        dedupe.reserve(existing_id)
                        heading_id = existing_id
                    elif heading_ids:
                        heading_text = _resolve_text(child)
                        heading_id = dedupe.assign(slugify(heading_text))
                        child._attrs["id"] = heading_id
                    else:
                        heading_id = ""
                    if normalized_classes is not None:
                        _apply_class_to_element(child, normalized_classes)
                    if toc is not None:
                        if heading_text is None:
                            heading_text = _resolve_text(child)
                        toc.append(HeadingInfo(level=int(child._tag_name[1]), text=heading_text, id=heading_id))
                    if _should_descend(child, descend_targets):
                        for lst in _child_lists(child):
                            _walk(lst, allow_table_wrap=allow_table_wrap)
                    if (
                        heading_anchors
                        and child._tag_name in _ANCHOR_HEADING_TAGS
                        and heading_id
                        and not any(_is_heading_anchor(existing) for existing in child._children)
                    ):
                        if heading_text is None:
                            heading_text = _resolve_text(child)
                        trimmed = heading_text.strip()
                        label = f"Permalink to {trimmed}" if trimmed else "Permalink"
                        anchor = Element(
                            "a",
                            {"class": "heading-anchor", "href": f"#{heading_id}", "aria-label": label},
                            {},
                            None,
                            ["#"],
                        )
                        child._append_child(anchor)
                    continue

                if normalized_classes is not None:
                    _apply_class_to_element(child, normalized_classes)

                if allow_table_wrap and child._tag_name == "table":
                    orig_parent = getattr(child, "_parent", None)
                    orig_node_idx = getattr(child, "_node_idx", None)
                    if _should_descend(child, target_tags_no_table):
                        for lst in _child_lists(child):
                            _walk(lst, allow_table_wrap=False)
                    wrapper = Element("div", {"class": "prose-table-wrapper"}, {}, None, [child])
                    if orig_parent is not None:
                        wrapper._parent = orig_parent
                    if orig_node_idx is not None:
                        wrapper._node_idx = orig_node_idx
                    nodes[i] = wrapper
                    continue

            if _should_descend(child, descend_targets):
                for lst in _child_lists(child):
                    _walk(lst, allow_table_wrap=allow_table_wrap)

    _walk(roots, allow_table_wrap=wrap_tables)
    return tuple(toc) if toc is not None else ()
