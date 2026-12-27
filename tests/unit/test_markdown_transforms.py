from __future__ import annotations

from contextlib import contextmanager
from typing import Any, cast

import pytest

from webcompy.components._component import Component, HeadPropsStore
from webcompy.components._generator import ComponentStore
from webcompy.di._keys import _COMPONENT_STORE_KEY, _HEAD_PROPS_KEY
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.elements.types._element import Element
from webcompy.elements.types._fragment import FragmentElement
from webcompy.elements.types._text import TextElement
from webcompy.ports._keys import MARKDOWN_PORT_KEY
from webcompy.signal import Signal
from webcompy.template import render_markdown
from webcompy.template._cache import clear_cache
from webcompy.template._markdown_default import DefaultMarkdownParser
from webcompy.template._markdown_transforms import (
    apply_class_map,
    apply_heading_anchors,
    apply_heading_ids,
    collect_headings,
    replace_code_blocks,
    slugify,
    wrap_tables,
)


@pytest.fixture(autouse=True)
def _reset_template_cache():
    clear_cache()
    yield
    clear_cache()


@contextmanager
def _markdown_di_scope():
    scope = DIScope()
    scope.provide(MARKDOWN_PORT_KEY, DefaultMarkdownParser())
    token = _active_di_scope.set(scope)
    try:
        yield scope
    finally:
        _active_di_scope.reset(token)
        scope.dispose()


@contextmanager
def _markdown_component_di_scope():
    store = ComponentStore()
    head_props = HeadPropsStore()
    scope = DIScope()
    scope.provide(MARKDOWN_PORT_KEY, DefaultMarkdownParser())
    scope.provide(_COMPONENT_STORE_KEY, store)
    scope.provide(_HEAD_PROPS_KEY, head_props)
    token = _active_di_scope.set(scope)
    try:
        yield scope
    finally:
        _active_di_scope.reset(token)
        scope.dispose()


def _children_lists(node: Any) -> list[list[Any]]:
    lists: list[list[Any]] = []
    children = getattr(node, "_children", None)
    if isinstance(children, list):
        lists.append(children)
    pending = getattr(node, "_pending_children", None)
    if isinstance(pending, list):
        lists.append(pending)
    return lists


def _find_all(node: Any, predicate) -> list[Any]:
    results: list[Any] = []
    if predicate(node):
        results.append(node)
    for lst in _children_lists(node):
        for child in lst:
            results.extend(_find_all(child, predicate))
    return results


def _heading_elements(node: Any) -> list[Element]:
    return [
        e
        for e in _find_all(
            node, lambda n: isinstance(n, Element) and n._tag_name in {"h1", "h2", "h3", "h4", "h5", "h6"}
        )
    ]


def _extract_text(node: Any) -> str:
    if isinstance(node, TextElement):
        text = node._text
        if isinstance(text, str):
            return text
        return text.value if hasattr(text, "value") else str(text)
    if isinstance(node, str):
        return node
    parts: list[str] = []
    for lst in _children_lists(node):
        for child in lst:
            parts.append(_extract_text(child))
    return "".join(parts)


class TestSlugify:
    def test_ascii_lowercase_and_dashes(self) -> None:
        assert slugify("Getting Started") == "getting-started"

    def test_punctuation_removed(self) -> None:
        assert slugify("Hello, World!") == "hello-world"

    def test_whitespace_runs_single_dash(self) -> None:
        assert slugify("a   b\t c") == "a-b-c"

    def test_cjk_retained(self) -> None:
        assert slugify("日本語 の 見出し") == "日本語-の-見出し"

    def test_underscores_removed(self) -> None:
        assert slugify("a_b") == "ab"


class TestApplyHeadingIds:
    def test_ids_injected(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Getting Started\n\n## Next")
        apply_heading_ids(result)
        headings = _heading_elements(result)
        assert [h._attrs.get("id") for h in headings] == ["getting-started", "next"]

    def test_duplicates_deduplicated(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Same\n\n## Same\n\n### Same")
        apply_heading_ids(result)
        headings = _heading_elements(result)
        assert [h._attrs.get("id") for h in headings] == ["same", "same-2", "same-3"]

    def test_existing_id_reserved(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Dupe\n\n## Dupe")
        headings = _heading_elements(result)
        headings[0]._attrs["id"] = "dupe"
        apply_heading_ids(result)
        assert [h._attrs.get("id") for h in _heading_elements(result)] == ["dupe", "dupe-2"]

    def test_interpolated_heading_slug(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Hello {{ who }}", {"who": "World"})
        apply_heading_ids(result)
        heading = _heading_elements(result)[0]
        assert heading._attrs.get("id") == "hello-world"


class TestCollectHeadings:
    def test_document_order_and_levels(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# H1\n\n## H2a\n\n## H2b\n\n### H3")
        toc = collect_headings(result)
        assert [(h.level, h.text) for h in toc] == [(1, "H1"), (2, "H2a"), (2, "H2b"), (3, "H3")]

    def test_toc_ids_match_content_ids(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Alpha\n\n## Beta\n\n## Beta")
        toc = collect_headings(result)
        content_ids = [h._attrs.get("id") for h in _heading_elements(result)]
        assert [h.id for h in toc] == content_ids

    def test_injects_missing_ids(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# No Id")
        toc = collect_headings(result)
        assert toc[0].id == "no-id"
        assert _heading_elements(result)[0]._attrs.get("id") == "no-id"

    def test_heading_ids_disabled_does_not_inject(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# No Id")
        toc = collect_headings(result, heading_ids=False)
        assert toc[0].id == ""
        assert _heading_elements(result)[0]._attrs.get("id") is None

    def test_heading_ids_disabled_keeps_existing_id(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# No Id")
        _heading_elements(result)[0]._attrs["id"] = "custom"
        toc = collect_headings(result, heading_ids=False)
        assert toc[0].id == "custom"
        assert _heading_elements(result)[0]._attrs.get("id") == "custom"

    def test_interpolated_text_resolved(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# {{ title }}", {"title": "Intro"})
        toc = collect_headings(result)
        assert toc[0].text == "Intro"
        assert toc[0].id == "intro"

    def test_signal_text_resolved(self) -> None:
        sig = Signal("Dynamic")
        with _markdown_di_scope():
            result = render_markdown("# {{ title }}", {"title": sig})
        toc = collect_headings(result)
        assert toc[0].text == "Dynamic"

    def test_heading_inside_static_if(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Outer\n\n{% if show %}\n## Inner\n{% endif %}", {"show": True})
        toc = collect_headings(result)
        assert [(h.level, h.text) for h in toc] == [(1, "Outer"), (2, "Inner")]

    def test_heading_inside_signal_if_skipped(self) -> None:
        sig = Signal(True)
        with _markdown_di_scope():
            result = render_markdown("# Outer\n\n{% if show %}\n## Inner\n{% endif %}", {"show": sig})
        toc = collect_headings(result)
        assert [(h.level, h.text) for h in toc] == [(1, "Outer")]

    def test_heading_inside_for_resolved(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Outer\n\n{% for x in xs %}\n## {{ x }}\n{% endfor %}", {"xs": ["a", "b"]})
        toc = collect_headings(result)
        assert [(h.level, h.text) for h in toc] == [(1, "Outer"), (2, "a"), (2, "b")]

    def test_heading_inside_list_body_for_skipped(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Outer\n\n{% for x in xs %}\n- {{ x }}\n{% endfor %}", {"xs": ["a", "b"]})
        toc = collect_headings(result)
        assert [(h.level, h.text) for h in toc] == [(1, "Outer")]


class TestReplaceCodeBlocks:
    def test_fenced_code_replaced(self) -> None:
        with _markdown_component_di_scope():
            result = render_markdown("Intro.\n\n```python\nprint('hi')\n```")
            replace_code_blocks(result)
            for n in _find_all(result, lambda x: isinstance(x, Component)):
                n._ensure_setup()
        components = _find_all(
            result, lambda n: isinstance(n, Component) and cast("Any", n)._property.get("component_name") == "CodeBlock"
        )
        assert len(components) == 1
        assert components[0]._render_state.context.props["lang"] == "python"

    def test_fenced_code_replaced_with_python(self) -> None:
        with _markdown_component_di_scope():
            result = render_markdown("Intro.\n\n```python\nx = 1\n```")
            replace_code_blocks(result)
            for n in _find_all(result, lambda x: isinstance(x, Component)):
                n._ensure_setup()
        components = _find_all(
            result, lambda n: isinstance(n, Component) and cast("Any", n)._property.get("component_name") == "CodeBlock"
        )
        assert len(components) == 1
        assert components[0]._render_state.context.props["code"] == "x = 1\n"

    def test_code_content_stays_literal(self) -> None:
        with _markdown_component_di_scope():
            result = render_markdown(
                "Intro.\n\n```text\n{{ name }} {{ other }}\n```",
                {"name": "X", "other": "Y"},
            )
            replace_code_blocks(result)
            for n in _find_all(result, lambda x: isinstance(x, Component)):
                n._ensure_setup()
        components = _find_all(
            result, lambda n: isinstance(n, Component) and cast("Any", n)._property.get("component_name") == "CodeBlock"
        )
        assert len(components) == 1
        assert components[0]._render_state.context.props["code"] == "{{ name }} {{ other }}\n"

    def test_no_language_class_not_replaced(self) -> None:
        with _markdown_component_di_scope():
            result = render_markdown("Intro.\n\n    indented code")
            replace_code_blocks(result)
        pres = _find_all(result, lambda n: isinstance(n, Element) and n._tag_name == "pre")
        assert len(pres) == 1
        assert not _find_all(result, lambda n: isinstance(n, Component))

    def test_standalone_replaces_descendants_not_root(self) -> None:
        with _markdown_component_di_scope():
            result = render_markdown("```text\nx\n```")
            assert isinstance(result, Element) and result._tag_name == "pre"
            replace_code_blocks(result)
            assert isinstance(result, Element) and result._tag_name == "pre"

    def test_copyable_option_forwarded_when_enabled(self) -> None:
        with _markdown_component_di_scope():
            plain = render_markdown("Intro.\n\n```python\nx = 1\n```")
            replace_code_blocks(plain)
            for n in _find_all(plain, lambda x: isinstance(x, Component)):
                n._ensure_setup()
            plain_comp = _find_all(
                plain,
                lambda n: isinstance(n, Component) and cast("Any", n)._property.get("component_name") == "CodeBlock",
            )[0]
            assert "copyable" not in plain_comp._render_state.context.props

            copyable = render_markdown("Intro.\n\n```python\nx = 1\n```")
            replace_code_blocks(copyable, copyable=True)
            for n in _find_all(copyable, lambda x: isinstance(x, Component)):
                n._ensure_setup()
            copyable_comp = _find_all(
                copyable,
                lambda n: isinstance(n, Component) and cast("Any", n)._property.get("component_name") == "CodeBlock",
            )[0]
            assert copyable_comp._render_state.context.props.get("copyable") is True


class TestApplyHeadingAnchors:
    def test_adds_anchors_to_h2_through_h6_and_skips_h1(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Top\n\n## Section\n\n### Subsection", heading_ids=True)
        apply_heading_anchors(result)
        headings = _heading_elements(result)
        assert _find_all(headings[0], lambda n: isinstance(n, Element) and n._tag_name == "a") == []
        for heading, expected_href in ((headings[1], "#section"), (headings[2], "#subsection")):
            anchors = [
                c
                for c in heading._children
                if isinstance(c, Element)
                and c._tag_name == "a"
                and "heading-anchor" in str(c._attrs.get("class", "")).split()
            ]
            assert len(anchors) == 1
            assert anchors[0]._attrs.get("href") == expected_href
            assert _extract_text(anchors[0]) == "#"

    def test_idempotent_and_excluded_from_collect_headings(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Top\n\n## Reactive Signals", heading_ids=True)
        apply_heading_anchors(result)
        apply_heading_anchors(result)
        h2 = _heading_elements(result)[1]
        anchors = [
            c
            for c in h2._children
            if isinstance(c, Element)
            and c._tag_name == "a"
            and "heading-anchor" in str(c._attrs.get("class", "")).split()
        ]
        assert len(anchors) == 1
        toc = collect_headings(result, heading_ids=True)
        assert [(h.level, h.text, h.id) for h in toc] == [
            (1, "Top", "top"),
            (2, "Reactive Signals", "reactive-signals"),
        ]


class TestApplyClassMap:
    def test_classes_injected(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("| a | b |\n|---|---|", {})
        tables = _find_all(result, lambda n: isinstance(n, Element) and n._tag_name == "table")
        assert len(tables) == 1
        apply_class_map(result, {"table": "doc-table"})
        assert tables[0]._attrs["class"] == "doc-table"

    def test_merge_with_existing_classes(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("```python\nx\n```")
        codes = _find_all(result, lambda n: isinstance(n, Element) and n._tag_name == "code")
        assert codes[0]._attrs["class"] == "language-python"
        apply_class_map(result, {"code": "doc-code"})
        assert codes[0]._attrs["class"] == "language-python doc-code"

    def test_unmapped_tags_untouched(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Title\n\nText.")
        apply_class_map(result, {"table": "doc-table"})
        assert all("class" not in h._attrs for h in _heading_elements(result))


class TestRenderMarkdownOptions:
    def test_heading_ids_option(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Getting Started", heading_ids=True)
        assert _heading_elements(result)[0]._attrs.get("id") == "getting-started"

    def test_heading_ids_default_off(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Getting Started")
        assert _heading_elements(result)[0]._attrs.get("id") is None

    def test_code_blocks_option(self) -> None:
        with _markdown_component_di_scope():
            result = render_markdown("Intro.\n\n```python\nx = 1\n```", code_blocks=True)
            for n in _find_all(result, lambda x: isinstance(x, Component)):
                n._ensure_setup()
        components = _find_all(
            result, lambda n: isinstance(n, Component) and cast("Any", n)._property.get("component_name") == "CodeBlock"
        )
        assert len(components) == 1

    def test_code_blocks_default_off(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("Intro.\n\n```python\nx = 1\n```")
        pres = _find_all(result, lambda n: isinstance(n, Element) and n._tag_name == "pre")
        assert len(pres) == 1
        assert not _find_all(result, lambda n: isinstance(n, Component))

    def test_classes_option(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("| a | b |\n|---|---|", classes={"table": "doc-table"})
        tables = _find_all(result, lambda n: isinstance(n, Element) and n._tag_name == "table")
        assert tables[0]._attrs["class"] == "doc-table"

    def test_classes_default_off(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("| a | b |\n|---|---|")
        tables = _find_all(result, lambda n: isinstance(n, Element) and n._tag_name == "table")
        assert "class" not in tables[0]._attrs

    def test_empty_classes_mapping_noop(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("| a | b |\n|---|---|", classes={})
        tables = _find_all(result, lambda n: isinstance(n, Element) and n._tag_name == "table")
        assert "class" not in tables[0]._attrs

    def test_all_options_combined(self) -> None:
        with _markdown_component_di_scope():
            result = render_markdown(
                "# Title\n\n```python\nx = 1\n```",
                heading_ids=True,
                code_blocks=True,
                classes={"pre": "doc-pre"},
            )
            for n in _find_all(result, lambda x: isinstance(x, Component)):
                n._ensure_setup()
        assert _heading_elements(result)[0]._attrs.get("id") == "title"
        assert any(
            isinstance(n, Component) and cast("Any", n)._property.get("component_name") == "CodeBlock"
            for n in _find_all(result, lambda n: True)
        )


class TestTransformsOnFragment:
    def test_pending_children_walked(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Alpha\n\n# Beta")
        assert isinstance(result, FragmentElement)
        apply_heading_ids(result)
        assert [_extract_text(h) for h in _heading_elements(result)] == ["Alpha", "Beta"]
        assert [_h._attrs.get("id") for _h in _heading_elements(result)] == ["alpha", "beta"]


class TestWrapTables:
    def test_wraps_nested_table_and_preserves_classes(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("# Heading\n\n| A | B |\n|---|---|\n| 1 | 2 |\n", classes={"table": "doc-table"})
        wrapped = wrap_tables(result)
        wrappers = _find_all(
            wrapped,
            lambda n: (
                isinstance(n, Element)
                and n._tag_name == "div"
                and "prose-table-wrapper" in str(n._attrs.get("class", "")).split()
            ),
        )
        assert len(wrappers) == 1
        inner_tables = _find_all(wrappers[0], lambda n: isinstance(n, Element) and n._tag_name == "table")
        assert len(inner_tables) == 1
        assert inner_tables[0]._attrs.get("class") == "doc-table"

    def test_wraps_standalone_root_table(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("| A | B |\n|---|---|\n| 1 | 2 |\n")
        assert isinstance(result, Element) and result._tag_name == "table"
        wrapped = wrap_tables(result)
        assert isinstance(wrapped, Element)
        assert wrapped._tag_name == "div"
        assert wrapped._attrs.get("class") == "prose-table-wrapper"
        assert getattr(wrapped, "_parent", None) is None
        assert wrapped._children[0] is result
        assert result._parent is wrapped

    def test_idempotent_on_already_wrapped_table(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("| A | B |\n|---|---|\n| 1 | 2 |\n")
        first = wrap_tables(result)
        second = wrap_tables(first)
        wrappers = _find_all(
            second,
            lambda n: (
                isinstance(n, Element)
                and n._tag_name == "div"
                and "prose-table-wrapper" in str(n._attrs.get("class", "")).split()
            ),
        )
        assert len(wrappers) == 1

    def test_render_markdown_directly_does_not_wrap_tables(self) -> None:
        with _markdown_di_scope():
            result = render_markdown("Intro\n\n| A | B |\n|---|---|\n| 1 | 2 |\n")
        wrappers = _find_all(
            result,
            lambda n: (
                isinstance(n, Element)
                and n._tag_name == "div"
                and "prose-table-wrapper" in str(n._attrs.get("class", "")).split()
            ),
        )
        assert wrappers == []


class TestConsolidatedSinglePassEquivalence:
    def _render_tree_html(self, node: Any) -> str:
        from webcompy.components import define_component
        from webcompy.elements.raw import create_element
        from webcompy_testing import TestRenderer

        @define_component()
        def ArticleHost(_context):
            return create_element("article", {}, node)

        with TestRenderer.render(ArticleHost) as result:
            return result.to_html()

    def test_single_pass_matches_sequential_transforms_across_complex_document(self) -> None:
        from webcompy.template import _render_markdown_elements
        from webcompy.template._markdown_transforms import (
            _apply_document_transforms,
            apply_class_map_to_roots,
            apply_heading_ids_to_roots,
            replace_code_blocks_in_roots,
        )

        md = """
# Top Title

## Overview

See [Guide](/guide) in `intro`.

## Overview

### {{ dynamic_sub }}

```python
def greet():
    return "hi"
```

```bash
echo $HOME
```

```unknownlang
raw code
```

| Col A | Col B |
|---|---|
| [cell link](/c) | value |

<div class="prose-table-wrapper"><table><tr><td>prewrapped</td></tr></table></div>
"""
        ctx = {"dynamic_sub": Signal("Reactive Heading")}
        class_map = {"table": "doc-table", "div": "doc-div", "a": "doc-link", "h2": "doc-h2", "pre": "doc-pre"}

        with _markdown_component_di_scope():
            seq_elements = _render_markdown_elements(md, ctx)
            apply_heading_ids_to_roots(seq_elements)
            replace_code_blocks_in_roots(seq_elements, copyable=True)
            apply_class_map_to_roots(seq_elements, class_map)
            seq_root = seq_elements[0] if len(seq_elements) == 1 else FragmentElement(seq_elements)
            seq_root = wrap_tables(seq_root)
            seq_toc = collect_headings(seq_root, heading_ids=True)
            apply_heading_anchors(seq_root)

            fused_elements = _render_markdown_elements(md, ctx)
            fused_toc = _apply_document_transforms(
                fused_elements,
                heading_ids=True,
                heading_anchors=True,
                code_blocks=True,
                copyable_code_blocks=True,
                classes=class_map,
                wrap_tables=True,
                collect_toc=True,
            )
            fused_root = fused_elements[0] if len(fused_elements) == 1 else FragmentElement(fused_elements)

        assert fused_toc == seq_toc
        assert self._render_tree_html(fused_root) == self._render_tree_html(seq_root)

    def test_single_pass_with_heading_ids_false_and_no_code_blocks_classes(self) -> None:
        from webcompy.template import _render_markdown_elements
        from webcompy.template._markdown_transforms import _apply_document_transforms

        md = '# Title\n\n## Sec\n\n<h2 id="manual">Manual</h2>\n\n| A |\n|---|\n| 1 |\n'
        with _markdown_component_di_scope():
            seq_elements = _render_markdown_elements(md, {})
            seq_root = FragmentElement(seq_elements)
            seq_root = wrap_tables(seq_root)
            seq_toc = collect_headings(seq_root, heading_ids=False)
            apply_heading_anchors(seq_root)

            fused_elements = _render_markdown_elements(md, {})
            fused_toc = _apply_document_transforms(
                fused_elements,
                heading_ids=False,
                heading_anchors=True,
                code_blocks=False,
                wrap_tables=True,
                collect_toc=True,
            )
            fused_root = FragmentElement(fused_elements)

        assert fused_toc == seq_toc
        assert self._render_tree_html(fused_root) == self._render_tree_html(seq_root)

    def test_classes_only_pass_skips_heading_text_resolution(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import webcompy.template._markdown_transforms as transforms_mod

        calls = {"n": 0}
        orig_resolve = transforms_mod._resolve_text

        def spy_resolve(node: Any) -> str:
            calls["n"] += 1
            return orig_resolve(node)

        monkeypatch.setattr(transforms_mod, "_resolve_text", spy_resolve)
        with _markdown_di_scope():
            result = render_markdown("# Title\n\n## Subtitle\n", {}, classes={"h2": "sub-heading"})
        assert calls["n"] == 0
        h2_matches = _find_all(result, lambda n: isinstance(n, Element) and n._tag_name == "h2")
        assert len(h2_matches) == 1
        assert h2_matches[0]._attrs.get("class") == "sub-heading"


class TestMarkdownTransformsStaticSubtreePreservation:
    def test_document_transforms_preserve_unmaterialized_tables_and_paragraphs(self) -> None:
        md = (
            "# Title\n\n"
            "Paragraph with **bold** and `inline`.\n\n"
            "| Key | Type |\n|---|---|\n| `a` | `str` |\n\n"
            "```python\nx = 1\n```\n"
        )
        with _markdown_component_di_scope():
            from webcompy.template import _render_markdown_elements
            from webcompy.template._markdown_transforms import _apply_document_transforms

            roots = _render_markdown_elements(md, {})
            toc = _apply_document_transforms(
                roots,
                heading_ids=True,
                heading_anchors=True,
                code_blocks=True,
                copyable_code_blocks=True,
                wrap_tables=True,
                collect_toc=True,
            )
            cast("Any", roots[3])._ensure_setup()
        assert [(h.level, h.text, h.id) for h in toc] == [(1, "Title", "title")]
        paragraph = roots[1]
        assert isinstance(paragraph, Element)
        assert paragraph._tag_name == "p"
        assert paragraph._static_children is not None
        assert paragraph._children_list == []

        table_wrapper = roots[2]
        assert isinstance(table_wrapper, Element)
        assert table_wrapper._tag_name == "div"
        table = table_wrapper._children[0]
        assert isinstance(table, Element)
        assert table._tag_name == "table"
        assert table._static_children is not None
        assert table._children_list == []

        assert cast("Any", roots[3])._property["component_name"] == "CodeBlock"

    def test_document_transforms_descend_into_static_subtree_when_classes_target_descendants(self) -> None:
        md = "| H |\n|---|\n| `cell` |\n\nParagraph with `code`.\n"
        with _markdown_component_di_scope():
            result = render_markdown(md, {}, classes={"code": "inline-code"})
        codes = _find_all(result, lambda n: isinstance(n, Element) and n._tag_name == "code")
        assert len(codes) == 2
        for code_el in codes:
            assert code_el._attrs.get("class") == "inline-code"
