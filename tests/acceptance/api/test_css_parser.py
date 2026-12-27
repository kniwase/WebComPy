from __future__ import annotations

import re
from typing import Any, ClassVar, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet, css
from webcompy.elements import div
from webcompy.exception import WebComPyException
from webcompy.signal import ReactiveDict, ReactiveList, Signal
from webcompy.template import Hole, render_template, split_text
from webcompy_testing import TestRenderer, create_test_app, render_app_html


def _render_template_html(source: str, context: dict[str, Any] | None = None) -> str:
    @define_component(custom_element_name="tmpl-host")
    def Host(_context: ComponentContext[None]):
        return render_template(source, {} if context is None else context)

    with TestRenderer.render(Host) as result:
        return result.to_html()


def _critical_css(html: str) -> str:
    match = re.search(r"<style data-webcompy-css(?:=\"\")?>(.*?)</style>", html, re.DOTALL)
    assert match is not None
    return match.group(1)


@pytest.mark.spec("TEST-TMPL-001")
def test_template_requires_single_root_and_skips_surrounding_whitespace() -> None:
    assert _render_template_html("<div><p>Hello</p></div>") == (
        '<tmpl-host webcompy-component="Host"><div><p>Hello</p></div></tmpl-host>'
    )
    assert _render_template_html("\n   <div>ok</div>\n  ") == (
        '<tmpl-host webcompy-component="Host"><div>ok</div></tmpl-host>'
    )
    with pytest.raises(WebComPyException):
        render_template("<div></div><span></span>", {})
    with pytest.raises(WebComPyException):
        render_template("stray<div></div>", {})


@pytest.mark.spec("TEST-TMPL-002")
def test_void_and_self_closing_tags_do_not_open_child_scope() -> None:
    assert _render_template_html("<p>a<br>b</p>") == ('<tmpl-host webcompy-component="Host"><p>a<br>b</p></tmpl-host>')
    assert _render_template_html("<div><input disabled><span>x</span><br/></div>") == (
        '<tmpl-host webcompy-component="Host"><div><input disabled=""><span>x</span><br></div></tmpl-host>'
    )


@pytest.mark.spec("TEST-TMPL-003")
def test_boolean_attributes_preserve_value_distinction() -> None:
    source = '<div><input disabled><input disabled="yes"><div data-empty=""></div></div>'
    assert _render_template_html(source) == (
        '<tmpl-host webcompy-component="Host">'
        '<div><input disabled=""><input disabled="yes"><div data-empty=""></div></div>'
        "</tmpl-host>"
    )


@pytest.mark.spec("TEST-TMPL-004")
def test_html_comments_produce_no_nodes() -> None:
    assert _render_template_html("<div>a<!-- c -->b</div>") == (
        '<tmpl-host webcompy-component="Host"><div>ab</div></tmpl-host>'
    )
    with_comment = _render_template_html("<div><span>x</span><!-- gap --><span>y</span></div>")
    without_comment = _render_template_html("<div><span>x</span><span>y</span></div>")
    assert with_comment == without_comment


@pytest.mark.spec("TEST-TMPL-006")
def test_text_interpolation_resolves_kinds_and_missing_variable_raises() -> None:
    sig = Signal("first")

    @define_component(custom_element_name="tmpl-text-host")
    def Host(_context: ComponentContext[None]):
        return render_template(
            '<div><p data-testid="sig">{{ sig }}</p>'
            '<p data-testid="static">{{ user.name }}</p>'
            '<p data-testid="elem">{{ el }}</p>'
            '<p data-testid="none">{{ missing_val }}</p></div>',
            {
                "sig": sig,
                "user": {"name": "Alice"},
                "el": div["x"],
                "missing_val": None,
            },
        )

    with TestRenderer.render(Host) as result:
        sig_el = result.find_by_attribute("data-testid", "sig")
        static_el = result.find_by_attribute("data-testid", "static")
        none_el = result.find_by_attribute("data-testid", "none")
        assert sig_el is not None and sig_el.textContent == "first"
        assert static_el is not None and static_el.textContent == "Alice"
        assert none_el is not None and none_el.textContent == ""
        assert '<p data-testid="elem"><div>x</div></p>' in result.to_html()
        sig.value = "second"
        assert sig_el.textContent == "second"

    with pytest.raises(KeyError) as exc_info:
        render_template("<p>{{ missing }}</p>", {"available": 1})
    message = str(exc_info.value)
    assert "missing" in message
    assert "available" in message


@pytest.mark.spec("TEST-TMPL-009")
def test_component_body_is_passed_as_default_slot() -> None:
    @define_component(custom_element_name="slot-card")
    def SlotCard(context: ComponentContext[Any]):
        return div(cls="slot")[context.slots("default")]

    @define_component(custom_element_name="slot-host")
    def SlotHost(_context: ComponentContext[None]):
        return render_template(
            "<div><slot-card>Hello</slot-card><slot-card>one <b>two</b></slot-card></div>",
            {},
        )

    with TestRenderer.render(SlotHost) as result:
        rendered = result.to_html()
        assert '<slot-card webcompy-component="SlotCard"><div class="slot">Hello</div></slot-card>' in rendered
        assert (
            '<slot-card webcompy-component="SlotCard"><div class="slot">one <b>two</b></div></slot-card>'
        ) in rendered


@pytest.mark.spec("TEST-TMPL-010")
def test_attribute_interpolation_is_reactive_only_with_signals() -> None:
    first = Signal("A")
    second = Signal("B")

    @define_component(custom_element_name="tmpl-attr-host")
    def Host(_context: ComponentContext[None]):
        return render_template(
            '<div><a data-testid="link" title="{{ first }}-{{ second }}" data-n="{{ 3 }}">x</a>'
            '<p data-testid="static" title="static {{ 4 }}">y</p></div>',
            {"first": first, "second": second},
        )

    with TestRenderer.render(Host) as result:
        link = result.find_by_attribute("data-testid", "link")
        static_el = result.find_by_attribute("data-testid", "static")
        assert link is not None and link.getAttribute("title") == "A-B"
        assert link.getAttribute("data-n") == "3"
        assert static_el is not None and static_el.getAttribute("title") == "static 4"
        first.value = "X"
        assert link.getAttribute("title") == "X-B"
        second.value = "Y"
        assert link.getAttribute("title") == "X-Y"


@pytest.mark.spec("TEST-TMPL-012")
def test_hole_boundaries_respect_nesting_and_string_literals() -> None:
    nested = split_text('{{ {"a": {"b": 2}}["a"]["b"] }}')
    assert len(nested) == 1
    assert isinstance(nested[0], Hole)
    assert nested[0].expr_source == '{"a": {"b": 2}}["a"]["b"]'
    literal_brace = split_text('{{ "a}b" }}')
    assert len(literal_brace) == 1
    assert isinstance(literal_brace[0], Hole)
    assert literal_brace[0].expr_source == '"a}b"'
    assert _render_template_html('<p>{{ {"a": {"b": 2}}["a"]["b"] }}</p>') == (
        '<tmpl-host webcompy-component="Host"><p>2</p></tmpl-host>'
    )


@pytest.mark.spec("TEST-TMPL-013")
def test_builtin_filters_chain_arguments_fallback_and_precedence() -> None:
    assert _render_template_html("<p>{{ name | trim | upper }}</p>", {"name": "  alice  "}) == (
        '<tmpl-host webcompy-component="Host"><p>ALICE</p></tmpl-host>'
    )
    assert _render_template_html('<p>{{ items | join(", ") }}</p>', {"items": ["a", "b"]}) == (
        '<tmpl-host webcompy-component="Host"><p>a, b</p></tmpl-host>'
    )
    assert _render_template_html('<p>{{ missing | default("fallback") }}</p>', {"missing": None}) == (
        '<tmpl-host webcompy-component="Host"><p>fallback</p></tmpl-host>'
    )
    assert _render_template_html("<p>{{ flags | mask }}</p>", {"flags": 0b1100, "mask": 0b1010}) == (
        '<tmpl-host webcompy-component="Host"><p>14</p></tmpl-host>'
    )
    assert (
        _render_template_html("<p>{{ name | upper }}</p>", {"name": "alice", "upper": lambda v: "WRONG"})
        == '<tmpl-host webcompy-component="Host"><p>ALICE</p></tmpl-host>'
    )


@pytest.mark.spec("TEST-TMPL-014")
def test_signal_expressions_reevaluate_reactively() -> None:
    count = Signal(5)
    score = Signal(10)

    @define_component(custom_element_name="tmpl-expr-host")
    def Host(_context: ComponentContext[None]):
        return render_template(
            '<div><p data-testid="arith">{{ count + 1 }}</p>'
            '<p data-testid="pass">{{ count }}</p>'
            '<p data-testid="static">{{ 2 * 3 }}</p>'
            '<p data-testid="dotted">{{ user.score + 1 }}</p></div>',
            {"count": count, "user": {"score": score}},
        )

    with TestRenderer.render(Host) as result:
        arith = result.find_by_attribute("data-testid", "arith")
        passthrough = result.find_by_attribute("data-testid", "pass")
        static_el = result.find_by_attribute("data-testid", "static")
        dotted = result.find_by_attribute("data-testid", "dotted")
        assert arith is not None and arith.textContent == "6"
        assert passthrough is not None and passthrough.textContent == "5"
        assert static_el is not None and static_el.textContent == "6"
        assert dotted is not None and dotted.textContent == "11"
        count.value = 10
        score.value = 20
        assert arith.textContent == "11"
        assert passthrough.textContent == "10"
        assert dotted.textContent == "21"


@pytest.mark.spec("TEST-TMPL-015")
def test_template_comments_are_stripped_before_parsing() -> None:
    assert _render_template_html("<p>Hello {# comment #} World</p>") == (
        '<tmpl-host webcompy-component="Host"><p>Hello  World</p></tmpl-host>'
    )
    assert _render_template_html("<p>{% raw %}{# kept #}{% endraw %}</p>") == (
        '<tmpl-host webcompy-component="Host"><p>{# kept #}</p></tmpl-host>'
    )


@pytest.mark.spec("TEST-TMPL-016")
def test_raw_blocks_emit_literal_template_syntax() -> None:
    assert _render_template_html("<div>{% raw %}{{ x }}{% endraw %}</div>") == (
        '<tmpl-host webcompy-component="Host"><div>{{ x }}</div></tmpl-host>'
    )
    assert _render_template_html("<div>{% raw %}<b>{{ x }}</b>{% endraw %}</div>", {"x": "no"}) == (
        '<tmpl-host webcompy-component="Host"><div><b>{{ x }}</b></div></tmpl-host>'
    )
    with pytest.raises(WebComPyException):
        render_template("<div>{% raw %}{{ x }}</div>", {})


@pytest.mark.spec("TEST-TMPL-019")
def test_template_context_accepts_locals_mapping() -> None:
    name = "Alice"
    age = 30
    assert _render_template_html("<p>{{ name }} is {{ age }}</p>", locals()) == (
        '<tmpl-host webcompy-component="Host"><p>Alice is 30</p></tmpl-host>'
    )


@pytest.mark.spec("TEST-TMPL-024")
def test_conditional_blocks_select_reactive_and_static_branches() -> None:
    flag = Signal(True)

    @define_component(custom_element_name="tmpl-if-host")
    def Host(_context: ComponentContext[None]):
        return render_template(
            '<p data-testid="branch">{% if flag %}A{% else %}B{% endif %}</p>',
            {"flag": flag},
        )

    with TestRenderer.render(Host) as result:
        branch = result.find_by_attribute("data-testid", "branch")
        assert branch is not None and branch.textContent == "A"
        flag.value = False
        assert branch.textContent == "B"

    template = "<p>{% if x == 1 %}one{% elif x == 2 %}two{% else %}other{% endif %}</p>"
    for value, expected in ((1, "one"), (2, "two"), (3, "other")):
        assert _render_template_html(template, {"x": value}) == (
            f'<tmpl-host webcompy-component="Host"><p>{expected}</p></tmpl-host>'
        )
    with pytest.raises(WebComPyException):
        render_template("<div>{% if flag %}A</div>", {"flag": True})


@pytest.mark.spec("TEST-TMPL-025")
def test_iteration_blocks_expand_reactive_static_dict_and_sliced_iterables() -> None:
    reactive_items = ReactiveList(["a", "b"])
    reactive_dict = ReactiveDict({"x": div["X"], "y": div["Y"]})

    @define_component(custom_element_name="tmpl-loop-host")
    def Host(_context: ComponentContext[None]):
        return render_template(
            '<div><ul data-testid="rx">{% for item in items %}<li>{{ loop.index }}:{{ item }}</li>{% endfor %}</ul>'
            '<ul data-testid="static">{% for n in nums %}<li>{{ n }}</li>{% endfor %}</ul>'
            '<ul data-testid="dict">{% for k, v in data %}<li>{{ k }}={{ v }}</li>{% endfor %}</ul>'
            '<ul data-testid="slice">{% for n in nums_sig[:3] %}<li>{{ n }}</li>{% endfor %}</ul></div>',
            {
                "items": reactive_items,
                "nums": [1, 2],
                "data": reactive_dict,
                "nums_sig": ReactiveList([10, 20, 30, 40]),
            },
        )

    with TestRenderer.render(Host) as result:
        initial_html = result.to_html()
        assert '<ul data-testid="rx"><li>1:a</li><li>2:b</li></ul>' in initial_html
        assert '<ul data-testid="static"><li>1</li><li>2</li></ul>' in initial_html
        assert '<ul data-testid="dict"><li>x=<div>X</div></li><li>y=<div>Y</div></li></ul>' in initial_html
        assert '<ul data-testid="slice"><li>10</li><li>20</li><li>30</li></ul>' in initial_html
        reactive_items.append("c")
        updated_html = result.to_html()
        assert '<ul data-testid="rx"><li>1:a</li><li>2:b</li><li>3:c</li></ul>' in updated_html


@pytest.mark.spec("TEST-TMPL-025")
def test_iteration_blocks_support_nested_conditionals_and_reject_missing_endfor() -> None:
    rendered = _render_template_html(
        "<div>{% for item in items %}{% if item > 1 %}<p>{{ item }}</p>{% endif %}{% endfor %}</div>",
        {"items": [1, 2, 3]},
    )
    assert rendered == ('<tmpl-host webcompy-component="Host"><div><p>2</p><p>3</p></div></tmpl-host>')
    with pytest.raises(WebComPyException):
        render_template("<div>{% for item in items %}<p>{{ item }}</p></div>", {"items": [1]})


@pytest.mark.spec("TEST-TMPL-027")
def test_inner_loop_metadata_shadows_outer_metadata() -> None:
    rendered = _render_template_html(
        '<div><span data-testid="x">{{ loop }}</span>'
        "{% for x in items %}<p>{{ loop.index }}</p>"
        "{% for y in inner %}<i>{{ loop.index }}/{{ loop.length }}</i>{% endfor %}{% endfor %}</div>",
        {"loop": "ctx", "items": ["a"], "inner": ["i", "j"]},
    )
    assert '<span data-testid="x">ctx</span>' in rendered
    assert "<p>1</p><i>1/2</i><i>2/2</i>" in rendered
    user_loop = _render_template_html(
        "<ul>{% for loop in items %}<li>{{ loop }}</li>{% endfor %}</ul>",
        {"items": ["a", "b"]},
    )
    assert "<li>a</li><li>b</li>" in user_loop


@pytest.mark.spec("TEST-TMPL-051")
def test_compiled_template_forms_do_not_collide_across_contexts() -> None:
    first = _render_template_html("<p>{{ value }}</p>", {"value": "one"})
    second = _render_template_html("<p>{{ value }}</p>", {"value": "two"})
    assert first.endswith("<p>one</p></tmpl-host>")
    assert second.endswith("<p>two</p></tmpl-host>")
    assert first != second


@pytest.mark.spec("TEST-TMPL-059")
def test_html_parsing_limitations_are_observable_in_rendered_output() -> None:
    svg_rendered = _render_template_html('<div><svg viewBox="0 0 10 10"></svg></div>')
    assert 'viewbox="0 0 10 10"' in svg_rendered
    assert "viewBox" not in svg_rendered

    @define_component(custom_element_name="tmpl-entity-host")
    def Host(_context: ComponentContext[None]):
        return render_template(
            '<div><p data-testid="entity">{{ "&amp;" }}</p>'
            '<p data-testid="raw">{% raw %}{{ "&amp;" }}{% endraw %}</p>'
            '<p data-testid="comment">{# stripped #}</p></div>',
            {},
        )

    with TestRenderer.render(Host) as result:
        entity_el = result.find_by_attribute("data-testid", "entity")
        raw_el = result.find_by_attribute("data-testid", "raw")
        comment_el = result.find_by_attribute("data-testid", "comment")
        assert entity_el is not None and entity_el.textContent == "&"
        assert raw_el is not None and raw_el.textContent == '{{ "&" }}'
        assert comment_el is not None and comment_el.textContent == ""


@pytest.mark.spec("TEST-CSSSTYLE-001")
def test_css_authoring_emits_deterministic_rules_into_app_layer() -> None:
    rule = css(display="flex", gap="8px")

    @define_component(custom_element_name="tmpl-css-host", cls=rule)
    def Host(_context: ComponentContext[None]):
        return div["styled"]

    app = create_test_app(root_component=Host, base_url="/")
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    critical = _critical_css(html_str)
    assert "@layer app" in critical
    assert f".{rule} {{ display: flex; gap: 8px; }}" in critical
    assert "webcompy-cid" not in html_str


@pytest.mark.spec("TEST-CSSSTYLE-003")
def test_stylesheet_compiles_multiple_nested_classes() -> None:
    class CardStyles(StyleSheet):
        card: ClassVar[dict[str, Any]] = {
            "color": "red",
            "&:hover": {"color": "blue"},
            "@media (max-width: 640px)": {"font-size": "12px"},
        }
        alt: ClassVar[dict[str, Any]] = {"color": "green"}

    @define_component(custom_element_name="tmpl-stylesheet-host", cls=CardStyles.card)
    def Host(_context: ComponentContext[None]):
        return div(cls="card")["card"]

    app = create_test_app(root_component=Host, base_url="/")
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    critical = _critical_css(html_str)
    assert f".{CardStyles.card}" in critical
    assert "@media (max-width: 640px)" in critical
    assert ":hover" in critical
    assert str(CardStyles.alt) not in critical


@pytest.mark.spec("TEST-CSSSTYLE-008")
def test_reactive_custom_property_removal_keeps_stylesheet_unchanged() -> None:
    accent: Signal[Any] = Signal("#111")

    @define_component(custom_element_name="tmpl-rxprop-host")
    def Host(_context: ComponentContext[None]):
        return div(attrs={"data-testid": "box"}, style={"--accent": accent})["box"]

    with TestRenderer.render(Host) as result:
        box = result.find_by_attribute("data-testid", "box")
        assert box is not None
        assert "--accent: #111;" in (box.getAttribute("style") or "")
        accent.value = "#222"
        assert "--accent: #222;" in (box.getAttribute("style") or "")
        accent.value = None
        assert "--accent:" not in (box.getAttribute("style") or "")


@pytest.mark.spec("TEST-CSSSTYLE-001")
def test_identical_declarations_share_deterministic_class_tokens() -> None:
    first = css({"display": "flex", "gap": "8px"})
    second = css(gap="8px", display="flex")
    assert first == second
    assert re.fullmatch(r"wc-[0-9a-f]{8}", str(first)) is not None


@pytest.mark.spec("TEST-CSSSTYLE-003")
def test_stylesheet_preserves_attribute_selectors_with_brackets() -> None:
    class FormStyles(StyleSheet):
        input: ClassVar[dict[str, Any]] = {"input[type='text']": {"color": "red"}}

    @define_component(custom_element_name="tmpl-attrsel-host", cls=FormStyles.input)
    def Host(_context: ComponentContext[None]):
        return div[cast("Any", "content")]

    app = create_test_app(root_component=Host, base_url="/")
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    critical = _critical_css(html_str)
    assert "input[type='text']" in critical
    assert "color: red;" in critical
