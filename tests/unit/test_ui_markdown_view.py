"""Unit tests for reactive pre-sanitized ui.Markdown rendering."""

from __future__ import annotations

import html as html_module
import re
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Computed, Signal
from webcompy.template._parser import REJECTED_TAGS
from webcompy_testing import TestRenderer, run_sync

_DANGEROUS_SCHEMES = ("javascript:", "data:", "vbscript:")

_page_counter = 0


def _next_page_name(prefix: str) -> str:
    global _page_counter
    _page_counter += 1
    return f"{prefix}-{_page_counter}"


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                stack.append(children[i])
    return found


def _attr(node: Any, name: str) -> Any:
    getter = getattr(node, "getAttribute", None)
    if not callable(getter):
        return None
    return getter(name)


def _classes(node: Any) -> list[str]:
    return cast("list[str]", (_attr(node, "class") or "").split())


def _search_root(result: Any) -> Any:
    body = result.body_node
    if body is not None:
        return body
    return result._root_node


def _find_by_class_fragment(root: Any, fragment: str) -> Any:
    matches = _find_all(root, lambda n: fragment in (_attr(n, "class") or ""))
    assert matches, f"no element carries class fragment {fragment!r}"
    return matches[0]


def _markdown_components() -> list[tuple[str, Any]]:
    import webcompy.ui as ui_ns
    import webcompy.ui.headless as headless_ns

    return [("headless", headless_ns.Markdown), ("themed", ui_ns.Markdown)]


def _render_value(component: Any, value: Any) -> Any:
    @define_component(custom_element_name=_next_page_name("test-ui-markdown-page"))
    def Page(ctx: ComponentContext[Any], _component: Any = component, _value: Any = value) -> Any:
        return _component(_value)

    return TestRenderer.render(Page)


def _render_props(component: Any, props: dict[str, Any]) -> Any:
    @define_component(custom_element_name=_next_page_name("test-ui-markdown-page"))
    def Page(ctx: ComponentContext[Any], _component: Any = component, _props: Any = props) -> Any:
        return _component(dict(_props))

    return TestRenderer.render(Page)


def _drain(result: Any) -> None:
    scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    if scheduler is not None:
        run_sync(scheduler.drain())


def _normalize_url_value(value: str) -> str:
    decoded = value
    for _ in range(3):
        unescaped = html_module.unescape(decoded)
        if unescaped == decoded:
            break
        decoded = unescaped
    return re.sub(r"[\x00-\x20\x7f]+", "", decoded).lower()


def _assert_no_dangerous_attributes(result: Any) -> None:
    root = _search_root(result)
    for node in _find_all(root, lambda n: True):
        names_fn = getattr(node, "getAttributeNames", None)
        if not callable(names_fn):
            continue
        for name in list(names_fn()):
            attr_name = str(name).lower()
            assert not attr_name.startswith("on"), f"event-handler attribute {name!r} emitted"
            assert not attr_name.startswith("@"), f"@event attribute {name!r} emitted"
            assert not attr_name.startswith(":"), f"directive attribute {name!r} emitted"
            if attr_name in ("href", "src"):
                normalized = _normalize_url_value(node.getAttribute(name) or "")
                for scheme in _DANGEROUS_SCHEMES:
                    assert not normalized.startswith(scheme), (
                        f"dangerous scheme in attribute {name}={(node.getAttribute(name) or '')!r}"
                    )


def _assert_no_rejected_elements(result: Any, html_text: str) -> None:
    lowered = html_text.lower()
    for tag in sorted(REJECTED_TAGS):
        assert result.query_selector(tag) is None, f"rejected <{tag}> element emitted"
        assert f"<{tag}" not in lowered, f"rejected <{tag}> markup emitted"


def _mixed_case(tag: str) -> str:
    return "".join(ch.upper() if index % 2 else ch for index, ch in enumerate(tag))


@pytest.mark.spec("TEST-UISCI-004")
class TestMarkdownReactiveRendering:
    """ui.Markdown accepts TypedDict, direct, Signal, and Computed content."""

    def test_typeddict_content_renders_headings(self) -> None:
        for _name, component in _markdown_components():
            with _render_props(component, {"content": "# Hello\n\n## Two"}) as result:
                _drain(result)
                html_text = result.to_html()
                heading1 = result.query_selector("h1")
                heading2 = result.query_selector("h2")
                assert heading1 is not None
                assert (heading1.textContent or "").strip() == "Hello"
                assert heading2 is not None
                assert (heading2.textContent or "").strip() == "Two"
                assert "<h1>Hello</h1>" in html_text or ">Hello<" in html_text
                assert "<h2>Two</h2>" in html_text or ">Two<" in html_text

    def test_direct_string_content_renders_heading(self) -> None:
        for _name, component in _markdown_components():
            with _render_value(component, "# Hello") as result:
                _drain(result)
                heading = result.query_selector("h1")
                assert heading is not None
                assert (heading.textContent or "").strip() == "Hello"

    def test_direct_none_and_empty_content_render_without_raising(self) -> None:
        for _name, component in _markdown_components():
            with _render_value(component, None) as result:
                _drain(result)
                assert result.query_selector("h1") is None
            with _render_value(component, "") as result:
                _drain(result)
                assert result.query_selector("h1") is None

    def test_direct_signal_updates_heading_reactively(self) -> None:
        for _name, component in _markdown_components():
            content_sig: Signal[str] = Signal("# One")
            with _render_value(component, content_sig) as result:
                _drain(result)
                heading1 = result.query_selector("h1")
                assert heading1 is not None
                assert (heading1.textContent or "").strip() == "One"

                content_sig.value = "## Two"
                _drain(result)

                heading2 = result.query_selector("h2")
                assert heading2 is not None
                assert (heading2.textContent or "").strip() == "Two"
                assert result.query_selector("h1") is None
                assert "<h2>Two</h2>" in result.to_html() or ">Two<" in result.to_html()

    def test_typeddict_signal_updates_heading_reactively(self) -> None:
        for _name, component in _markdown_components():
            content_sig: Signal[str] = Signal("# Alpha")
            with _render_props(component, {"content": content_sig}) as result:
                _drain(result)
                assert result.query_selector("h1") is not None
                content_sig.value = "## Beta"
                _drain(result)
                heading2 = result.query_selector("h2")
                assert heading2 is not None
                assert (heading2.textContent or "").strip() == "Beta"

    def test_computed_content_updates_heading_reactively(self) -> None:
        for _name, component in _markdown_components():
            base_sig: Signal[str] = Signal("One")
            derived = Computed(lambda _sig=base_sig: f"## {_sig.value}")
            with _render_value(component, derived) as result:
                _drain(result)
                heading = result.query_selector("h2")
                assert heading is not None
                assert (heading.textContent or "").strip() == "One"

                base_sig.value = "Two"
                _drain(result)

                updated = result.query_selector("h2")
                assert updated is not None
                assert (updated.textContent or "").strip() == "Two"

    def test_heading_ids_and_code_blocks_options_are_forwarded(self) -> None:
        for _name, component in _markdown_components():
            with _render_props(
                component,
                {
                    "content": "## Two\n\n```python\nx = 1\n```",
                    "heading_ids": True,
                    "code_blocks": True,
                },
            ) as result:
                _drain(result)
                heading = result.query_selector("h2")
                assert heading is not None
                assert heading.getAttribute("id")
                code_node = result.query_selector("code")
                assert code_node is not None
                assert "x = 1" in (code_node.textContent or "")
                pre_node = result.query_selector("pre")
                assert pre_node is not None
                assert "code-block" in _classes(pre_node)


@pytest.mark.spec("TEST-UISCI-004")
class TestMarkdownPreSanitization:
    """ui.Markdown pre-sanitizes XSS, schemes, templates, and malformed HTML."""

    def test_spec_scenario_combined_payload_updates_reactively(self) -> None:
        for _name, component in _markdown_components():
            content_sig: Signal[str] = Signal("# One")
            with _render_value(component, content_sig) as result:
                _drain(result)
                assert result.query_selector("h1") is not None

                content_sig.value = (
                    "## Two\n\n"
                    "<script>alert(1)</script>\n\n"
                    '<img src="java\tscript:alert(1)" onerror="x" alt="evilpic">\n\n'
                    "[x](JaVaScRiPt:alert(1))\n\n"
                    "{{ expr }}\n\n"
                    "<unknown-el>inside</unknown-el>\n\n"
                    "`<script>`"
                )
                _drain(result)

                html_text = result.to_html()
                heading2 = result.query_selector("h2")
                assert heading2 is not None
                assert (heading2.textContent or "").strip() == "Two"
                assert result.query_selector("script") is None
                assert result.query_selector("unknown-el") is None
                assert "<unknown-el" not in html_text.lower()
                assert "{{" not in html_text
                _assert_no_dangerous_attributes(result)
                _assert_no_rejected_elements(result, html_text)
                code_nodes = result.query_selector_all("code")
                assert any("<script>" in (node.textContent or "") for node in code_nodes)

    def test_all_rejected_tags_stripped_mixed_case_and_unclosed_without_raising(self) -> None:
        assert set(REJECTED_TAGS) == {"script", "style", "iframe", "noembed", "noframes", "xmp"}
        for tag in sorted(REJECTED_TAGS):
            mixed = _mixed_case(tag)
            payloads = [
                f"<{tag}>alert(1)</{tag}>",
                f"<{mixed}>alert(1)</{mixed}>",
                f"<{tag}>alert(1)",
                f"<{mixed.upper()}>alert(1)",
            ]
            for payload in payloads:
                for _name, component in _markdown_components():
                    with _render_value(component, payload) as result:
                        _drain(result)
                        html_text = result.to_html()
                        assert result.query_selector(tag) is None, payload
                        assert f"<{tag}" not in html_text.lower(), payload
                        _assert_no_dangerous_attributes(result)

    def test_raw_event_and_directive_attributes_stripped(self) -> None:
        payloads = [
            ('<img src="x" onerror="alert(1)" alt="pic">', "pic"),
            ('<p onclick="alert(1)">HelloText</p>', "HelloText"),
            (
                '<button @click="evil()" :bind="data" :ref="targetEl" onclick="evil()">PressText</button>',
                "PressText",
            ),
            ('<div @mouseover="evil()" :bind="data" :ref="elRef">HoverText</div>', "HoverText"),
        ]
        for payload, preserved in payloads:
            for _name, component in _markdown_components():
                with _render_value(component, payload) as result:
                    _drain(result)
                    html_text = result.to_html()
                    assert preserved in html_text, payload
                    _assert_no_dangerous_attributes(result)
                    root = _search_root(result)
                    for node in _find_all(root, lambda n: True):
                        names_fn = getattr(node, "getAttributeNames", None)
                        if not callable(names_fn):
                            continue
                        for name in list(names_fn()):
                            value = node.getAttribute(name) or ""
                            assert "evil()" not in value, payload

    @pytest.mark.parametrize(
        "payload,preserved_text",
        [
            ('<a href="javascript:alert(1)">jslink</a>', "jslink"),
            ('<a href="JaVaScRiPt:alert(1)">mixedlink</a>', "mixedlink"),
            ('<a href="  javascript:alert(1)">spacejs</a>', "spacejs"),
            ('<a href="java\tscript:alert(1)">tabjs</a>', "tabjs"),
            ('<a href="\x01javascript:alert(1)">ctrljs</a>', "ctrljs"),
            ('<a href="&#106;avascript:alert(1)">entityjs</a>', "entityjs"),
            ('<a href="javascript&#58;alert(1)">entitycolon</a>', "entitycolon"),
            ('<a href="&#x6A;avascript:alert(1)">hexentity</a>', "hexentity"),
            (
                '<a href="data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==">datalink</a>',
                "datalink",
            ),
            ('<a href="vbscript:msgbox(1)">vbslink</a>', "vbslink"),
            ('<a href="VbScRiPt:msgbox(1)">vbsmixed</a>', "vbsmixed"),
            ('<img src="JaVaScRiPt:alert(1)" alt="evilimg">', "evilimg"),
            ('<img src="java\tscript:alert(1)" alt="tabimg">', "tabimg"),
            ('<img src="data:image/svg+xml,<script>alert(1)</script>" alt="dataimg">', "dataimg"),
            ('<img src="vbscript:msgbox(1)" alt="vbsimg">', "vbsimg"),
        ],
    )
    def test_html_href_src_dangerous_schemes_neutralized(self, payload: str, preserved_text: str) -> None:
        for _name, component in _markdown_components():
            with _render_value(component, payload) as result:
                _drain(result)
                html_text = result.to_html()
                _assert_no_dangerous_attributes(result)
                _assert_no_rejected_elements(result, html_text)
                assert preserved_text in html_text, payload

    @pytest.mark.parametrize(
        "payload,preserved_text",
        [
            ("[jslinkmd](javascript:alert(1))", "jslinkmd"),
            ("[mixedmd](JaVaScRiPt:alert(1))", "mixedmd"),
            ("[tabmd](java\tscript:alert(1))", "tabmd"),
            ("[datalinkmd](data:text/html;base64,AAAA)", "datalinkmd"),
            ("[vbsmd](vbscript:msgbox(1))", "vbsmd"),
            ("[ctrlmd](\x01javascript:alert(1))", "ctrlmd"),
            ("![evilalt](javascript:alert(1))", "evilalt"),
            ("![dataalt](data:text/html;base64,AAAA)", "dataalt"),
            ("![vbsalt](VbScRiPt:msgbox(1))", "vbsalt"),
            ("<JaVaScRiPt:alert(1)>", ""),
            ("<javascript:alert(1)>", ""),
        ],
    )
    def test_markdown_links_images_autolinks_dangerous_schemes_neutralized(
        self, payload: str, preserved_text: str
    ) -> None:
        for _name, component in _markdown_components():
            with _render_value(component, payload) as result:
                _drain(result)
                html_text = result.to_html()
                _assert_no_dangerous_attributes(result)
                if preserved_text:
                    assert preserved_text in html_text, payload

    def test_safe_links_and_images_preserved(self) -> None:
        for _name, component in _markdown_components():
            with _render_value(
                component,
                "[oklink](https://example.com/page) ![altok](https://example.com/img.png)",
            ) as result:
                _drain(result)
                link = result.query_selector("a")
                assert link is not None
                assert link.getAttribute("href") == "https://example.com/page"
                img = result.query_selector("img")
                assert img is not None
                assert img.getAttribute("src") == "https://example.com/img.png"
                assert img.getAttribute("alt") == "altok"
                _assert_no_dangerous_attributes(result)

    def test_template_syntax_neutralized_without_evaluation(self) -> None:
        payload = (
            "# Title\n\n{{ 'pwned-marker' }}\n\n{% if True %}if-marker{% endif %}\n\n{# comment-marker #}\n\n{{ expr }}"
        )
        for _name, component in _markdown_components():
            with _render_value(component, payload) as result:
                _drain(result)
                html_text = result.to_html()
                heading = result.query_selector("h1")
                assert heading is not None
                assert (heading.textContent or "").strip() == "Title"
                assert "pwned-marker" not in html_text
                assert "{{" not in html_text
                assert "{%" not in html_text
                assert "{#" not in html_text

    def test_unknown_hyphenated_tags_neutralized(self) -> None:
        payload = "<unknown-el>inside</unknown-el>\n\n<evil-widget>widget</evil-widget>"
        for _name, component in _markdown_components():
            with _render_value(component, payload) as result:
                _drain(result)
                html_text = result.to_html()
                assert result.query_selector("unknown-el") is None
                assert result.query_selector("evil-widget") is None
                assert "<unknown-el" not in html_text.lower()
                assert "<evil-widget" not in html_text.lower()
                assert "inside" in html_text

    @pytest.mark.parametrize(
        "payload,forbidden_fragment",
        [
            ("<div>unclosed", "<div>unclosed"),
            ("<b><i></b></i>", "<b><i></b></i>"),
            ("</div>", None),
            ("<div", None),
        ],
    )
    def test_malformed_raw_html_does_not_raise(self, payload: str, forbidden_fragment: Any) -> None:
        content = f"Before\n\n{payload}\n\nAfter"
        for _name, component in _markdown_components():
            with _render_value(component, content) as result:
                _drain(result)
                html_text = result.to_html()
                assert "Before" in html_text
                assert "After" in html_text
                if forbidden_fragment is not None:
                    assert forbidden_fragment not in html_text

    def test_script_literal_preserved_in_code_spans_and_fenced_blocks(self) -> None:
        inline_payload = "Inline `<script>alert(1)</script>` code."
        fenced_payload = "```html\n<script>alert(1)</script>\n```"
        for _name, component in _markdown_components():
            with _render_value(component, inline_payload) as result:
                _drain(result)
                html_text = result.to_html()
                assert result.query_selector("script") is None
                assert "&lt;script&gt;" in html_text
                code_nodes = result.query_selector_all("code")
                assert any("<script>alert(1)</script>" in (node.textContent or "") for node in code_nodes)
            with _render_value(component, fenced_payload) as result:
                _drain(result)
                html_text = result.to_html()
                assert result.query_selector("script") is None
                assert "&lt;script&gt;" in html_text
                code_nodes = result.query_selector_all("code")
                pre_nodes = result.query_selector_all("pre")
                assert code_nodes or pre_nodes
                assert any(
                    "<script>alert(1)</script>" in (node.textContent or "") for node in [*code_nodes, *pre_nodes]
                )


@pytest.mark.spec("TEST-UISCI-004")
class TestMarkdownStylingAndParity:
    """Themed prose class, cls ordering, legacy rejection, and parity."""

    def test_themed_markdown_carries_prose_without_prose_stylesheet_link(self) -> None:
        import webcompy.ui as ui_ns

        with _render_value(ui_ns.Markdown, "## Two") as result:
            _drain(result)
            html_text = result.to_html()
            root = _search_root(result)
            prose_nodes = _find_all(root, lambda n: "prose" in _classes(n))
            assert prose_nodes, "expected themed Markdown root to carry the prose class"
            assert "/_webcompy-ui/prose.css" not in html_text
            assert "prose.css" not in html_text.lower()

    def test_cls_appends_after_framework_and_prose_defaults(self) -> None:
        for name, component in _markdown_components():
            with _render_props(component, {"content": "## Two", "cls": "user-md-cls"}) as result:
                _drain(result)
                root = _search_root(result)
                node = _find_by_class_fragment(root, "user-md-cls")
                classes = _classes(node)
                assert classes[-1] == "user-md-cls"
                assert classes[0].startswith("webcompy-")
                assert classes.index(classes[0]) < classes.index("user-md-cls")
                if name == "themed":
                    assert "prose" in classes
                    assert classes.index("prose") < classes.index("user-md-cls")
            with _render_props(
                component,
                {"content": "## Two", "cls": ["user-a", {"user-b": True, "user-c": False}]},
            ) as result:
                _drain(result)
                root = _search_root(result)
                node = _find_by_class_fragment(root, "user-a")
                classes = _classes(node)
                assert classes[-2:] == ["user-a", "user-b"]

    @pytest.mark.parametrize("legacy_key", ["class_name", "class_root"])
    def test_legacy_class_props_raise_type_error(self, legacy_key: str) -> None:
        for _name, component in _markdown_components():
            props = {"content": "# Hi", legacy_key: "legacy"}
            with pytest.raises(TypeError, match=re.escape(legacy_key)), _render_props(component, props):
                pass

    def test_three_namespace_identity_and_custom_element_names(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        assert ui_ns.Markdown is components_ns.Markdown
        assert ui_ns.Markdown is not headless_ns.Markdown
        assert headless_ns.Markdown.custom_element_name == "headless-markdown"
        assert components_ns.Markdown.custom_element_name == "webcompy-markdown"
        assert ui_ns.Markdown.custom_element_name == "webcompy-markdown"
        assert ui_ns.MarkdownProps is components_ns.MarkdownProps
        assert ui_ns.MarkdownProps is not headless_ns.MarkdownProps
        for namespace in (ui_ns, components_ns, headless_ns):
            assert "Markdown" in namespace.__all__
            assert "MarkdownProps" in namespace.__all__

        from webcompy.ui.components._markdown import ThemedMarkdownProps

        assert ui_ns.MarkdownProps is ThemedMarkdownProps
        assert components_ns.MarkdownProps is ThemedMarkdownProps

    def test_markdown_does_not_mutate_caller_di_scope_and_hardens_style_tags_srcset(self) -> None:
        from webcompy.ports._keys import MARKDOWN_PORT_KEY
        from webcompy.ui import Markdown

        content_sig: Signal[str] = Signal(
            '<div style="background:url(data:text/html,x)">styled</div>\n\n'
            '<img srcset="javascript:alert(1) 1x, https://example.com/ok.png 2x" alt="sr">\n\n'
            "<form><input><button>click</button></form>"
        )
        with _render_props(Markdown, {"content": content_sig}) as result:
            _drain(result)
            html_text = result.to_html()
            assert "data:text/html" not in html_text.lower()
            assert "srcset=" not in html_text.lower()
            assert result.query_selector("form") is None
            assert result.query_selector("input") is None
            assert result.query_selector("button") is None
            assert result._scope.inject(MARKDOWN_PORT_KEY, default=None) is None
            content_sig.value = "## After mutation"
            _drain(result)
            assert result._scope.inject(MARKDOWN_PORT_KEY, default=None) is None
            assert result.query_selector("h2") is not None

    def test_backslash_and_raw_html_template_bypasses_blocked_and_entities_preserved(self) -> None:
        from webcompy.ui import Markdown

        cases = [
            (r"\{{ 1 + 1 }}", "2"),
            (r'\{{ "PWNED" }}', "PWNED"),
            (r"\\\{{ 1 + 1 }}", "2"),
            (r"![\{{ 1 + 1 }}](https://ok.com/a.png)", 'alt="2"'),
            ('<unknown-el data="{{ 1 + 1 }}">x</unknown-el>', "data=&quot;2&quot;"),
            ("<!-- {{ 1 + 1 }} -->", "2"),
            ("<![CDATA[{{ 1 + 1 }}]]>", "2"),
            ("<?xml {{ 1 + 1 }}?>", "2"),
            ("<!DOCTYPE {{ 1 + 1 }}>", "2"),
        ]
        for payload, forbidden in cases:
            with _render_value(Markdown, payload) as result:
                _drain(result)
                md_node = result.query_selector("div")
                assert md_node is not None
                md_text = md_node.textContent or ""
                html_text = result.to_html()
                if forbidden.startswith(("alt=", "data=")):
                    assert forbidden not in html_text, f"{payload!r} leaked {forbidden!r} in {html_text!r}"
                else:
                    assert forbidden not in md_text, f"{payload!r} leaked {forbidden!r} in {md_text!r}"
                assert "{{" not in html_text, payload

        with _render_value(Markdown, '<div title="a &quot; b">ok<br>line</div>') as result:
            _drain(result)
            html_text = result.to_html()
            assert "&amp;quot;" not in html_text
            assert result.query_selector("br") is not None

    def test_html_entity_encoded_template_syntax_blocked_and_srcdoc_stripped(self) -> None:
        from webcompy.ui import Markdown

        cases = [
            ("&#123;&#123; 1 + 1 &#125;&#125;", "2"),
            ("&#x7b;&#x7b; 1 + 1 &#x7d;&#x7d;", "2"),
            ("&lbrace;&lbrace; 1 + 1 &rbrace;&rbrace;", "2"),
            ("&lcub;&lcub; 1 + 1 &rcub;&rcub;", "2"),
            ("&#0000123;&#0000123; 1 + 1 &#0000125;&#0000125;", "2"),
            ("{&#123; 1 + 1 &#125;}", "2"),
            ("{&#37; if True &#37;}{{ 1 + 1 }}{&#37; endif &#37;}", "2"),
            ("&lbrace;% if True %&rbrace;{{ 1 + 1 }}&lbrace;% endif %&rbrace;", "2"),
            ("{&num; secret &num;}", "secret"),
            ('<div title="&#123;&#123; 1 + 1 &#125;&#125;">ok</div>', "2"),
            ("<div title=&#123;&#123;1+1&#125;&#125;>x</div>", "2"),
            ('<div title="&#123;&#123; 1 + 1 &#125;&#125;">ok', "2"),
            ("[&#123;&#123; 1 + 1 &#125;&#125;](https://ok.com)", "2"),
            ('[x](https://ok.com "&#123;&#123; 1 + 1 &#125;&#125;")', "2"),
            ('[x][r]\n\n[r]: https://ok.com "&#123;&#123; 1+1 &#125;&#125;"', "2"),
            ("![&#123;&#123; 1+1 &#125;&#125;](https://ok.com/a.png)", 'alt="2"'),
            ("| a |\n|---|\n| &#123;&#123; 1+1 &#125;&#125; |", "2"),
        ]
        for payload, forbidden in cases:
            with _render_value(Markdown, payload) as result:
                _drain(result)
                md_node = result.query_selector("div")
                assert md_node is not None
                md_text = md_node.textContent or ""
                html_text = result.to_html()
                if forbidden.startswith("alt="):
                    assert forbidden not in html_text, f"{payload!r} leaked {forbidden!r}"
                else:
                    assert forbidden not in md_text, f"{payload!r} leaked {forbidden!r} in {md_text!r}"
                    assert 'title="2"' not in html_text, payload

        with _render_value(Markdown, '<div srcdoc="<script>alert(1)</script>">safe</div>') as result:
            _drain(result)
            assert "srcdoc=" not in result.to_html().lower()

    def test_token_coalescing_backtick_dest_and_srcset_whitespace_bypasses_blocked(self) -> None:
        from webcompy.ui import Markdown

        coalescing_cases = [
            ("{<script></script>{ 1 + 1 }}", "2"),
            ("{</script>{ 1 + 1 }}", "2"),
            ("{[](javascript:alert(1)){ 1 + 1 }}", "2"),
            ("{<xmp></xmp>{ 1 + 1 }}", "2"),
            ("{<script></script>% if True %}{{ 1 + 1 }}{<script></script>% endif %}", "2"),
            ("[x](https://a.com/`){{ 1+1 }}`", "2"),
            ("[x](https://a.com/`){% if True %}{{ 1+1 }}{% endif %}`", "2"),
            ("![x](https://a.com/`){{ 1+1 }}`", "2"),
        ]
        for payload, forbidden in coalescing_cases:
            with _render_value(Markdown, payload) as result:
                _drain(result)
                md_node = result.query_selector("div")
                assert md_node is not None
                assert forbidden not in (md_node.textContent or ""), payload
                assert "{{" not in result.to_html(), payload
                assert "{%" not in result.to_html(), payload

        srcset_payloads = [
            '<img srcset="java\tscript:alert(1) 1x" alt="x">',
            '<img srcset="java\nscript:alert(1) 1x" alt="x">',
            '<img srcset="java\rscript:alert(1) 1x" alt="x">',
            '<img srcset="java\x0cscript:alert(1) 1x" alt="x">',
            '<img srcset="data\t:text/html,x 1x" alt="x">',
            '<img srcset="vb\tscript:alert(1) 1x" alt="x">',
        ]
        for payload in srcset_payloads:
            with _render_value(Markdown, payload) as result:
                _drain(result)
                assert "srcset=" not in result.to_html().lower(), payload

    def test_typeddict_signal_with_options_updates_headings_lists_and_code(self) -> None:
        from webcompy.ui import Markdown

        content_sig: Signal[str] = Signal("# First Heading\n\n- item one")
        with _render_props(
            Markdown,
            {
                "content": content_sig,
                "heading_ids": True,
                "code_blocks": True,
                "copyable_code_blocks": True,
            },
        ) as result:
            _drain(result)
            h1 = result.query_selector("h1")
            assert h1 is not None
            assert h1.getAttribute("id")
            assert "item one" in (result.body_node.textContent or "")

            content_sig.value = "## Updated Heading\n\n- updated item\n\n```python\nprint(42)\n```"
            _drain(result)
            h2 = result.query_selector("h2")
            assert h2 is not None
            assert (h2.textContent or "").strip() == "Updated Heading"
            assert h2.getAttribute("id")
            assert "updated item" in (result.body_node.textContent or "")
            assert "print(42)" in (result.body_node.textContent or "")
