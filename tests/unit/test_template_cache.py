from __future__ import annotations

from typing import TYPE_CHECKING

from webcompy.template._cache import clear_cache, get_or_compile

if TYPE_CHECKING:
    import pytest
from webcompy.template._parser import parse_template


class TestParseFnCacheIsolation:
    def setup_method(self) -> None:
        clear_cache()

    def test_default_and_custom_parser_do_not_collide(self) -> None:
        tagged: list = []

        def tag_parser(source: str) -> list:
            roots = parse_template(source)
            tagged.append(roots)
            return roots

        src = "<div>hello</div>"
        get_or_compile(src, parse_fn=tag_parser)
        get_or_compile(src)
        assert len(tagged) == 1

    def test_same_custom_parser_uses_cache(self) -> None:
        call_count = {"n": 0}

        def counting_parser(source: str) -> list:
            call_count["n"] += 1
            return parse_template(source)

        src = "<p>x</p>"
        get_or_compile(src, parse_fn=counting_parser)
        get_or_compile(src, parse_fn=counting_parser)
        get_or_compile(src, parse_fn=counting_parser)
        assert call_count["n"] == 1

    def test_two_different_custom_parsers_each_called(self) -> None:
        count_a = {"n": 0}
        count_b = {"n": 0}

        def parser_a(source: str) -> list:
            count_a["n"] += 1
            return parse_template(source)

        def parser_b(source: str) -> list:
            count_b["n"] += 1
            return parse_template(source)

        src = "<p>x</p>"
        get_or_compile(src, parse_fn=parser_a)
        get_or_compile(src, parse_fn=parser_b)
        get_or_compile(src, parse_fn=parser_a)
        get_or_compile(src, parse_fn=parser_b)
        assert count_a["n"] == 1
        assert count_b["n"] == 1


class TestMarkdownHtmlSegmentCache:
    def setup_method(self) -> None:
        clear_cache()

    def teardown_method(self) -> None:
        clear_cache()

    def test_default_markdown_parser_caches_and_clear_cache_evicts(self, monkeypatch) -> None:
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.ports._keys import MARKDOWN_PORT_KEY
        from webcompy.template import render_markdown
        from webcompy.template._markdown_default import DefaultMarkdownParser

        render_calls = {"n": 0}
        orig_render = DefaultMarkdownParser.render

        def _counting_render(self, source: str) -> str:
            render_calls["n"] += 1
            return orig_render(self, source)

        monkeypatch.setattr(DefaultMarkdownParser, "render", _counting_render)

        scope = DIScope()
        scope.provide(MARKDOWN_PORT_KEY, DefaultMarkdownParser())
        token = _active_di_scope.set(scope)
        try:
            first = render_markdown("# Cached\n\nBody text.", {})
            second = render_markdown("# Cached\n\nBody text.", {})
            assert render_calls["n"] == 1
            assert len(first._pending_children) == len(second._pending_children) == 2

            clear_cache()
            render_markdown("# Cached\n\nBody text.", {})
            assert render_calls["n"] == 2
        finally:
            _active_di_scope.reset(token)
            scope.dispose()

    def test_markdown_cache_lru_eviction(self, monkeypatch) -> None:
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.ports._keys import MARKDOWN_PORT_KEY
        from webcompy.template import render_markdown
        from webcompy.template._cache import _MARKDOWN_HTML_CACHE_MAX_SIZE
        from webcompy.template._markdown_default import DefaultMarkdownParser

        render_calls = {"n": 0}
        orig_render = DefaultMarkdownParser.render

        def _counting_render(self, source: str) -> str:
            render_calls["n"] += 1
            return orig_render(self, source)

        monkeypatch.setattr(DefaultMarkdownParser, "render", _counting_render)

        scope = DIScope()
        scope.provide(MARKDOWN_PORT_KEY, DefaultMarkdownParser())
        token = _active_di_scope.set(scope)
        try:
            for idx in range(_MARKDOWN_HTML_CACHE_MAX_SIZE + 1):
                render_markdown(f"Paragraph {idx}", {})
            calls_after_fill = render_calls["n"]
            assert calls_after_fill == _MARKDOWN_HTML_CACHE_MAX_SIZE + 1

            render_markdown(f"Paragraph {_MARKDOWN_HTML_CACHE_MAX_SIZE}", {})
            assert render_calls["n"] == calls_after_fill

            render_markdown("Paragraph 0", {})
            assert render_calls["n"] == calls_after_fill + 1
        finally:
            _active_di_scope.reset(token)
            scope.dispose()

    def test_custom_and_subclass_markdown_ports_bypass_cache(self) -> None:
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.ports._keys import MARKDOWN_PORT_KEY
        from webcompy.template import render_markdown
        from webcompy.template._markdown_default import DefaultMarkdownParser

        class _SpySubclassParser(DefaultMarkdownParser):
            def __init__(self) -> None:
                self.calls = 0

            def render(self, source: str) -> str:
                self.calls += 1
                return super().render(source)

        class _SpyCustomParser:
            def __init__(self) -> None:
                self.calls = 0

            def render(self, source: str) -> str:
                self.calls += 1
                return f"<p>{source}</p>"

        for parser in (_SpySubclassParser(), _SpyCustomParser()):
            scope = DIScope()
            scope.provide(MARKDOWN_PORT_KEY, parser)
            token = _active_di_scope.set(scope)
            try:
                render_markdown("Same input", {})
                render_markdown("Same input", {})
                assert parser.calls == 2
            finally:
                _active_di_scope.reset(token)
                scope.dispose()

    def test_leading_indentation_and_trailing_breaks_not_conflated(self) -> None:
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements.types._element import Element
        from webcompy.ports._keys import MARKDOWN_PORT_KEY
        from webcompy.template import render_markdown
        from webcompy.template._markdown_default import DefaultMarkdownParser

        scope = DIScope()
        scope.provide(MARKDOWN_PORT_KEY, DefaultMarkdownParser())
        token = _active_di_scope.set(scope)
        try:
            indented = render_markdown("    code()", {})
            plain = render_markdown("code()", {})
            assert isinstance(indented, Element) and indented._tag_name == "pre"
            assert isinstance(plain, Element) and plain._tag_name == "p"
        finally:
            _active_di_scope.reset(token)
            scope.dispose()

    def test_source_char_limit_bypasses_markdown_segment_cache(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import webcompy.template._cache as cache_mod
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.ports._keys import MARKDOWN_PORT_KEY
        from webcompy.template import render_markdown
        from webcompy.template._markdown_default import DefaultMarkdownParser

        monkeypatch.setattr(cache_mod, "_MARKDOWN_HTML_CACHE_MAX_SOURCE_CHARS", 12)
        calls = {"n": 0}
        orig_render = DefaultMarkdownParser.render

        def counting_render(self_parser: DefaultMarkdownParser, source: str) -> str:
            calls["n"] += 1
            return orig_render(self_parser, source)

        monkeypatch.setattr(DefaultMarkdownParser, "render", counting_render)
        scope = DIScope()
        scope.provide(MARKDOWN_PORT_KEY, DefaultMarkdownParser())
        token = _active_di_scope.set(scope)
        try:
            render_markdown("Short text", {})
            render_markdown("Short text", {})
            assert calls["n"] == 1

            long_md = "This sentence exceeds twelve chars."
            render_markdown(long_md, {})
            render_markdown(long_md, {})
            assert calls["n"] == 3
        finally:
            _active_di_scope.reset(token)
            scope.dispose()

    def test_markdown_for_uses_markdown_segment_cache(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements.types._element import Element
        from webcompy.ports._keys import MARKDOWN_PORT_KEY
        from webcompy.template import render_markdown
        from webcompy.template._markdown_default import DefaultMarkdownParser

        calls = {"n": 0}
        orig_render = DefaultMarkdownParser.render

        def counting_render(self_parser: DefaultMarkdownParser, source: str) -> str:
            calls["n"] += 1
            return orig_render(self_parser, source)

        monkeypatch.setattr(DefaultMarkdownParser, "render", counting_render)
        scope = DIScope()
        scope.provide(MARKDOWN_PORT_KEY, DefaultMarkdownParser())
        token = _active_di_scope.set(scope)
        try:
            md_src = "{% for x in items %}- {{ x }}\n{% endfor %}"
            mfe1 = render_markdown(md_src, {"items": ["a", "b"]})
            Element("div", {}, {}, None, [mfe1])
            first_calls = calls["n"]
            mfe2 = render_markdown(md_src, {"items": ["a", "b"]})
            Element("div", {}, {}, None, [mfe2])
            assert first_calls == 1
            assert calls["n"] == 1
        finally:
            _active_di_scope.reset(token)
            scope.dispose()
