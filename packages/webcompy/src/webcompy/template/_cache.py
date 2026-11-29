"""LRU cache of parsed template sources and stateless Markdown HTML segments."""

from __future__ import annotations

import textwrap
from collections import OrderedDict
from collections.abc import Callable
from typing import TYPE_CHECKING

from webcompy.template._ast import TemplateNode
from webcompy.template._parser import parse_template

if TYPE_CHECKING:
    from webcompy.ports._markdown import MarkdownPort

_TEMPLATE_CACHE_MAX_SIZE: int = 128
_MARKDOWN_HTML_CACHE_MAX_SIZE: int = 128
_MARKDOWN_HTML_CACHE_MAX_SOURCE_CHARS: int = 512_000
_template_cache: OrderedDict[tuple[str, Callable[[str], list[TemplateNode]]], list[TemplateNode]] = OrderedDict()
_markdown_html_cache: OrderedDict[tuple[str, Callable[[str], str]], str] = OrderedDict()


def _normalize(source: str) -> str:
    dedented = textwrap.dedent(source)
    return dedented.strip()


def get_or_compile(
    source: str,
    parse_fn: Callable[[str], list[TemplateNode]] | None = None,
) -> list[TemplateNode]:
    """Return parsed nodes for ``source``, compiling on a cache miss.

    Sources are dedented and stripped before cache lookup, and entries are
    keyed by both the normalized source and the parse function. The cache
    holds at most ``_TEMPLATE_CACHE_MAX_SIZE`` entries, evicting the least
    recently used entry on overflow.

    Args:
        source: Template source text.
        parse_fn: Optional custom parser; defaults to ``parse_template``.

    Returns:
        Parsed template nodes for the source.

    """
    compile_fn: Callable[[str], list[TemplateNode]] = parse_fn or parse_template
    normalized = _normalize(source)
    key = (normalized, compile_fn)
    cached = _template_cache.get(key)
    if cached is not None:
        _template_cache.move_to_end(key)
        return cached
    roots = compile_fn(normalized)
    _template_cache[key] = roots
    if len(_template_cache) > _TEMPLATE_CACHE_MAX_SIZE:
        _template_cache.popitem(last=False)
    return roots


def _get_or_render_markdown_segment(
    segment_text: str,
    parser: MarkdownPort,
    transform_html: Callable[[str], str],
) -> str:
    """Return rendered HTML for ``segment_text``, caching stateless parser output.

    Only exact instances of ``DefaultMarkdownParser`` (excluding subclasses and
    custom ``MarkdownPort`` implementations) up to
    ``_MARKDOWN_HTML_CACHE_MAX_SOURCE_CHARS`` characters use the LRU cache.

    Args:
        segment_text: Markdown segment source text.
        parser: Markdown parser port used to convert Markdown to HTML.
        transform_html: Post-render HTML transform applied before caching.

    Returns:
        Rendered HTML string with ``transform_html`` applied.

    """
    from webcompy.template._markdown_default import DefaultMarkdownParser

    if type(parser) is not DefaultMarkdownParser or len(segment_text) > _MARKDOWN_HTML_CACHE_MAX_SOURCE_CHARS:
        return transform_html(parser.render(segment_text))
    key = (segment_text, transform_html)
    cached = _markdown_html_cache.get(key)
    if cached is not None:
        _markdown_html_cache.move_to_end(key)
        return cached
    html = transform_html(parser.render(segment_text))
    _markdown_html_cache[key] = html
    if len(_markdown_html_cache) > _MARKDOWN_HTML_CACHE_MAX_SIZE:
        _markdown_html_cache.popitem(last=False)
    return html


def clear_cache() -> None:
    _template_cache.clear()
    _markdown_html_cache.clear()
