from __future__ import annotations

import re
from typing import Any, ClassVar, cast

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import (
    ComponentContext,
    WebComPyComponentException,
    define_component,
)
from webcompy.css import CssClass, GlobalStyleSheet, StyleSheet, css, keyframes
from webcompy.elements import ClassValue, Teleport, div
from webcompy.router import Router, RouterLink
from webcompy.signal import Signal
from webcompy.ui.code_block import CodeBlock
from webcompy_testing import FakeHistoryPort, TestRenderer, create_test_app, render_app_html


def _render(root: Any, path: str = "/") -> str:
    app = create_test_app(root_component=root, base_url="/")
    return render_app_html(
        app,
        path,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )


def _critical_css(html: str) -> str:
    match = re.search(r"<style data-webcompy-css(?:=\"\")?>(.*?)</style>", html, re.DOTALL)
    assert match is not None
    return match.group(1)


@pytest.mark.spec("TEST-CSSSTYLE-001")
def test_css_hashes_declarations_and_emits_in_app_layer() -> None:
    from webcompy import elements

    assert "ClassValue" in elements.__all__
    first = css({"display": "flex", "gap": "8px"})
    second = css(gap="8px", display="flex")
    assert isinstance(first, CssClass)
    assert first == second
    assert re.fullmatch(r"wc-[0-9a-f]{8}", str(first)) is not None
    assert css() == ""
    assert isinstance(css(), CssClass)
    overridden = css({"display": "flex"}, display="grid")
    assert overridden == css(display="grid")
    assert overridden != css(display="flex")
    custom = css({"--my_var": "1"}, display="block")
    assert re.fullmatch(r"wc-[0-9a-f]{8}", str(custom)) is not None
    with pytest.raises(TypeError):
        css(cast("Any", 123))
    with pytest.raises(TypeError):
        css(cast("Any", {1: "flex"}))

    @define_component(custom_element_name="css-hash-root")
    def Root(_context: ComponentContext[None]) -> Any:
        return div[div(id="a", cls=first), div(id="b", cls=second), div(id="c", cls=custom)]

    html_str = _render(Root)
    style_text = _critical_css(html_str)
    assert "@layer app" in style_text
    assert style_text.count(f".{first}") == 1
    assert f".{first} {{ display: flex; gap: 8px; }}" in style_text
    assert f".{custom} {{ --my_var: 1; display: block; }}" in style_text
    assert "webcompy-cid" not in html_str


@pytest.mark.spec("TEST-CSSSTYLE-002")
def test_css_raw_registers_layer_wrapped_deduplicated_and_escaped() -> None:
    css.raw(".outside-context { color: red; }")

    @define_component(custom_element_name="css-raw-root")
    def Root(_context: ComponentContext[None]) -> Any:
        css.raw(".custom-grid > :nth-child(2n) { opacity: 0.9; }")
        css.raw(".custom-grid > :nth-child(2n) { opacity: 0.9; }")
        css.raw("   \n\t  ")
        css.raw(".raw-end { content: '</style>'; }")
        return div(cls="custom-grid", id="grid")

    html_str = _render(Root)
    style_text = _critical_css(html_str)
    assert "@layer app" in style_text
    assert style_text.count(".custom-grid > :nth-child(2n) { opacity: 0.9; }") == 1
    assert ".outside-context" not in style_text
    assert "</style>" not in style_text
    assert "<\\/style>" in style_text
    with pytest.raises(TypeError):
        css.raw(cast("Any", 123))


@pytest.mark.spec("TEST-CSSSTYLE-003")
def test_stylesheet_compiles_inherited_nested_selectors_and_at_rules() -> None:
    class BaseStyles(StyleSheet):
        base: ClassVar[dict[str, str]] = {"margin": "0"}

        def helper(self) -> str:
            return "ignored"

    class Styles(BaseStyles):
        _ignored: ClassVar[dict[str, dict[str, str]]] = {"bad": {"color": "red"}}
        card: ClassVar[dict[str, Any]] = {
            "padding": "var(--space-4)",
            "&:hover": {"color": "blue"},
            ":focus-visible": {"outline": "2px solid black"},
            "@media (max-width: 640px)": {"padding": "var(--space-2)"},
            "@container (min-width: 400px)": {"gap": "var(--space-2)"},
            "@supports (display: grid)": {"display": "grid"},
        }

    class EmptyStyles(StyleSheet):
        pass

    assert issubclass(EmptyStyles, StyleSheet)
    card = cast("ClassValue", Styles.card)
    base = cast("ClassValue", Styles.base)

    @define_component(custom_element_name="stylesheet-root", cls=card)
    def Root(_context: ComponentContext[None]) -> Any:
        return div(cls=base)["card"]

    html_str = _render(Root)
    style_text = _critical_css(html_str)
    assert f".{card}" in style_text
    assert f".{card}:hover {{ color: blue; }}" in style_text
    assert f".{card}:focus-visible {{ outline: 2px solid black; }}" in style_text
    assert "@media (max-width: 640px)" in style_text
    assert "@container (min-width: 400px)" in style_text
    assert "@supports (display: grid)" in style_text
    assert str(Styles.base) in html_str
    assert ".bad" not in style_text


@pytest.mark.spec("TEST-CSSSTYLE-004")
def test_global_stylesheet_preserves_global_selectors_and_at_rules() -> None:
    class AppGlobalStyles(GlobalStyleSheet):
        styles: ClassVar[dict[str, Any]] = {
            "body": {"margin": "0"},
            "a:focus-visible": {"outline": "2px solid var(--color-accent)"},
            "@font-face": {
                "font-family": "BrandFace",
                "src": 'url("/fonts/brand.woff2") format("woff2")',
            },
            "@page": {"margin": "1cm"},
        }

    @define_component(custom_element_name="global-style-root")
    def Root(_context: ComponentContext[None]) -> Any:
        return div["styled"]

    app = create_test_app(root_component=Root, base_url="/")
    app.append_style(AppGlobalStyles)
    app.append_style(AppGlobalStyles())
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    style_text = _critical_css(html_str)
    assert "@layer app" in style_text
    assert style_text.count("body { margin: 0; }") == 1
    assert "a:focus-visible { outline: 2px solid var(--color-accent); }" in style_text
    assert '@font-face { font-family: BrandFace; src: url("/fonts/brand.woff2") format("woff2"); }' in style_text
    assert "@page { margin: 1cm; }" in style_text
    assert ".wc-" not in style_text


@pytest.mark.spec("TEST-CSSSTYLE-005")
def test_keyframes_are_deterministic_and_collected_when_referenced() -> None:
    animation = keyframes({"from": {"opacity": "0"}, "to": {"opacity": "1"}})
    assert re.fullmatch(r"wc-kf-[0-9a-f]{8}", animation) is not None
    rule = css(animation=f"{animation} 200ms ease-out")

    @define_component(custom_element_name="keyframes-root", cls=rule)
    def Root(_context: ComponentContext[None]) -> Any:
        return div["animated"]

    html_str = _render(Root)
    style_text = _critical_css(html_str)
    assert f"@keyframes {animation}" in style_text
    assert "from { opacity: 0; }" in style_text
    assert "to { opacity: 1; }" in style_text
    with pytest.raises(ValueError):
        keyframes({})


@pytest.mark.spec("TEST-CSSSTYLE-006")
def test_define_component_cls_applies_to_host_wrapper_across_roots_without_cid() -> None:
    class CardStyles(StyleSheet):
        root: ClassVar[dict[str, str]] = {"color": "var(--color-accent)"}

    root_cls = cast("ClassValue", CardStyles.root)
    flex_cls = css(display="flex")

    @define_component(custom_element_name="card-host", display="block", cls=flex_cls)
    def CardHost(_context: ComponentContext[None]) -> Any:
        return div(cls="inner")["card"]

    @define_component(custom_element_name="fragment-host", display="inline-flex", cls=root_cls)
    def FragmentHost(_context: ComponentContext[None]) -> Any:
        return [div["a"], div["b"]]

    @define_component(custom_element_name="text-host", display="grid", cls=root_cls)
    def TextHost(_context: ComponentContext[None]) -> Any:
        return "text-root"

    @define_component(custom_element_name="teleport-host", display="flex", cls=root_cls)
    def TeleportHost(_context: ComponentContext[None]) -> Any:
        return Teleport({"to": "body"}, div(id="teleported")["teleported"])

    @define_component(custom_element_name="styling-shell")
    def Shell(_context: ComponentContext[None]) -> Any:
        return div[CardHost()]

    html_str = _render(Shell)
    style_text = _critical_css(html_str)
    assert f".{flex_cls} {{ display: flex; }}" in style_text
    assert re.search(r":where\(\.wc-[0-9a-f]{8}\) \{ display: block; \}", style_text) is not None
    assert "webcompy-cid" not in html_str
    assert str(flex_cls) in html_str

    for component, tag in ((FragmentHost, "fragment-host"), (TextHost, "text-host"), (TeleportHost, "teleport-host")):
        with TestRenderer.render(component) as result:
            host = result.query_selector(tag)
            assert host is not None
            classes = (host.getAttribute("class") or "").split()
            assert str(root_cls) in classes
            assert all(not name.startswith("webcompy-cid-") for name in host.getAttributeNames())

    with pytest.raises(TypeError):
        define_component(cls=Signal("bad"))
    with pytest.raises(TypeError):
        define_component(cls=[root_cls, Signal(False)])


@pytest.mark.spec("TEST-CSSSTYLE-007")
def test_critical_css_is_isolated_ordered_escaped_and_omitted_when_empty() -> None:
    class RuleA(StyleSheet):
        a: ClassVar[dict[str, str]] = {"color": "red"}

    class RuleB(StyleSheet):
        b: ClassVar[dict[str, str]] = {"color": "blue"}

    class RuleC(StyleSheet):
        c: ClassVar[dict[str, str]] = {"color": "green"}

    a_cls = cast("ClassValue", RuleA.a)
    b_cls = cast("ClassValue", RuleB.b)
    c_cls = cast("ClassValue", RuleC.c)

    @define_component(custom_element_name="isolated-a-root")
    def IsolatedA(_context: ComponentContext[None]) -> Any:
        return div[div(cls=[a_cls, b_cls]), div(cls=c_cls)]

    @define_component(custom_element_name="isolated-b-root")
    def IsolatedB(_context: ComponentContext[None]) -> Any:
        return div[div(cls=[c_cls, a_cls]), div(cls=b_cls)]

    @define_component(custom_element_name="isolated-empty-root")
    def IsolatedEmpty(_context: ComponentContext[None]) -> Any:
        return div(cls="plain")["empty"]

    html_a = _render(IsolatedA)
    html_b = _render(IsolatedB)
    html_empty = _render(IsolatedEmpty)
    style_a = _critical_css(html_a)
    style_b = _critical_css(html_b)
    assert style_a.count(".wc-") == 3
    assert str(a_cls) in style_a and str(b_cls) in style_a and str(c_cls) in style_a
    assert style_a.index(f".{a_cls}") < style_a.index(f".{b_cls}") < style_a.index(f".{c_cls}")
    assert style_b.index(f".{c_cls}") < style_b.index(f".{a_cls}") < style_b.index(f".{b_cls}")
    assert "<style data-webcompy-css" not in html_empty

    escaped_cls = css(content="'</style>'")

    @define_component(custom_element_name="escaped-style-root")
    def EscapedRoot(_context: ComponentContext[None]) -> Any:
        return div(cls=escaped_cls)

    escaped_html = _render(EscapedRoot)
    escaped_style = _critical_css(escaped_html)
    assert "</style>" not in escaped_style
    assert "<\\/style>" in escaped_style


@pytest.mark.spec("TEST-CSSSTYLE-008")
def test_reactive_custom_properties_update_inline_style_without_touching_stylesheet() -> None:
    class BoxStyles(StyleSheet):
        box: ClassVar[dict[str, str]] = {"width": "var(--accent-width)"}

    box_cls = cast("ClassValue", BoxStyles.box)
    accent: Signal[Any] = Signal("#111")
    width = Signal("10px")

    @define_component(custom_element_name="custom-prop-root", cls=box_cls)
    def Root(_context: ComponentContext[None]) -> Any:
        return div(attrs={"data-testid": "box"}, style={"--accent": accent, "--accent-width": width})["box"]

    app = create_test_app(root_component=Root, base_url="/")
    render_kwargs: dict[str, Any] = {
        "app_package_name": "test_pkg",
        "dev_mode": False,
        "prerender": True,
        "wheel_filename": "test_pkg-0.0.0-py3-none-any.whl",
    }
    html_before = render_app_html(app, "/", **render_kwargs)
    css_before = _critical_css(html_before)
    assert str(box_cls) in css_before
    assert "--accent: #111;" in html_before
    assert "--accent-width: 10px;" in html_before

    accent.value = "#222"
    html_after = render_app_html(app, "/", **render_kwargs)
    assert _critical_css(html_after) == css_before
    assert "--accent: #222;" in html_after

    with TestRenderer.render(Root) as result:
        box = result.find_by_attribute("data-testid", "box")
        assert box is not None
        assert "--accent: #222;" in (box.getAttribute("style") or "")
        accent.value = "#333"
        assert "--accent: #333;" in (box.getAttribute("style") or "")
        accent.value = None
        assert "--accent:" not in (box.getAttribute("style") or "")
        assert "--accent-width: 10px;" in (box.getAttribute("style") or "")
        accent.value = "#444"
        accent.value = False
        assert "--accent:" not in (box.getAttribute("style") or "")
        accent.value = "#555"
        accent.value = ""
        assert "--accent:" not in (box.getAttribute("style") or "")


@pytest.mark.spec("TEST-COMP-038")
def test_display_emits_where_rule_rejects_invalid_and_author_cls_overrides() -> None:
    class AuthorStyles(StyleSheet):
        flex: ClassVar[dict[str, str]] = {"display": "flex"}

    author_cls = cast("ClassValue", AuthorStyles.flex)

    @define_component(custom_element_name="display-flex-card", display="block", cls=author_cls)
    def FlexCard(_context: ComponentContext[None]) -> Any:
        return div["flex"]

    @define_component(custom_element_name="display-plain-card", display="block")
    def PlainCard(_context: ComponentContext[None]) -> Any:
        return div["plain"]

    @define_component(custom_element_name="display-shell")
    def Shell(_context: ComponentContext[None]) -> Any:
        return div[FlexCard(), PlainCard()]

    html_str = _render(Shell)
    style_text = _critical_css(html_str)
    assert re.search(r":where\(\.wc-[0-9a-f]{8}\) \{ display: block; \}", style_text) is not None
    assert f".{author_cls} {{ display: flex; }}" in style_text
    assert "webcompy-cid" not in html_str

    with pytest.raises(WebComPyComponentException) as exc_info:
        define_component("bad-display-card", display=cast("Any", "bolck"))
    message = str(exc_info.value)
    for valid in (
        "contents",
        "block",
        "inline",
        "inline-block",
        "flex",
        "inline-flex",
        "grid",
        "inline-grid",
        "flow-root",
    ):
        assert valid in message


@pytest.mark.spec("TEST-CODEBLK-011")
def test_codeblock_cls_hooks_and_legacy_prop_rejection() -> None:
    class CodeStyles(StyleSheet):
        root: ClassVar[dict[str, str]] = {"margin": "0"}
        pre: ClassVar[dict[str, str]] = {"padding": "4px"}
        copy: ClassVar[dict[str, str]] = {"cursor": "pointer"}

    root_cls = cast("ClassValue", CodeStyles.root)
    pre_cls = cast("ClassValue", CodeStyles.pre)
    copy_cls = cast("ClassValue", CodeStyles.copy)
    compact = Signal(False)

    @define_component(custom_element_name="codeblock-acceptance-page")
    def Page(_context: ComponentContext[None]) -> Any:
        return div[
            CodeBlock({"code": "x = 1", "lang": "python", "cls": root_cls, "cls_pre": pre_cls}),
            CodeBlock(
                {
                    "code": "y = 2",
                    "lang": "python",
                    "copyable": True,
                    "cls": root_cls,
                    "cls_pre": {"is-compact": compact},
                    "cls_copy": copy_cls,
                }
            ),
        ]

    with TestRenderer.render(Page) as result:
        html_str = result.to_html()
        assert f"code-block {CodeStyles.pre} {CodeStyles.root}" in html_str
        assert f"code-block-container {CodeStyles.root}" in html_str
        assert f"code-block-copy {CodeStyles.copy}" in html_str
        assert 'class="code-block-container' in html_str
        compact.value = True
        assert "is-compact" in result.to_html()

    @define_component(custom_element_name="codeblock-legacy-page")
    def LegacyPage(_context: ComponentContext[None]) -> Any:
        return CodeBlock(cast("Any", {"code": "x = 1", "lang": "python", "class_name": "old"}))

    with pytest.raises(TypeError), TestRenderer.render(LegacyPage):
        pass


@pytest.mark.spec("TEST-ROUTER-040")
def test_router_link_cls_precedes_active_class_collects_rules_and_rejects_attrs_class() -> None:
    class LinkStyles(StyleSheet):
        base: ClassVar[dict[str, str]] = {"text-decoration": "none"}

    base_cls = cast("ClassValue", LinkStyles.base)
    pin = Signal(False)
    router = Router(history=FakeHistoryPort(mode="history"))
    router.add_page("/docs", lambda _context: div["docs"])

    @define_component(custom_element_name="router-link-styling-root")
    def Root(_context: ComponentContext[None]) -> Any:
        return div[RouterLink(to="/docs", cls=[base_cls, {"pinned": pin}], active_class="is-active")["Docs"]]

    app = WebComPyApp(root_component=Root, router=router, config=WebComPyAppConfig(base_url="/"))
    html_str = render_app_html(
        app,
        "/docs",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    style_text = _critical_css(html_str)
    assert f".{base_cls} {{ text-decoration: none; }}" in style_text
    assert f'class="{base_cls} is-active"' in html_str or f'class="{base_cls} is-active"' in html_str

    ctx = app.create_render_context("/docs")
    try:
        with TestRenderer.render(Root, parent_scope=ctx.di_scope) as result:
            link = result.query_selector("a")
            assert link is not None
            assert (link.getAttribute("class") or "").split() == [str(base_cls), "is-active"]
            pin.value = True
            assert (link.getAttribute("class") or "").split() == [str(base_cls), "pinned", "is-active"]
    finally:
        ctx.dispose()

    with pytest.raises(TypeError):
        RouterLink(to="/docs", cls="a", attrs={"class": "b"})
