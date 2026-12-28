"""Acceptance tests for rich static and reactive cls and style bindings."""

from __future__ import annotations

import re
from typing import Any

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.elements import div
from webcompy.signal import Signal
from webcompy_testing import TestRenderer


def _render_inner(factory_fn: Any) -> str:
    @define_component()
    def WrapperComp(context: ComponentContext[None]):
        return factory_fn()

    with TestRenderer.render(WrapperComp) as result:
        rendered = result.to_html()
    inner = re.sub(r"^<wrapper-comp[^>]*>", "", rendered)
    inner = re.sub(r"</wrapper-comp>$", "", inner)
    return re.sub(r'\s*webcompy-cid-[a-f0-9]+(?:="[^"]*")?', "", inner)


@pytest.mark.spec("TEST-HTMLDSL-005")
def test_static_class_list_and_dict_fold_and_deduplicate() -> None:
    assert (
        _render_inner(lambda: div(cls=["card primary", None, False, "", "   ", "card"]))
        == '<div class="card primary"></div>'
    )
    assert _render_inner(lambda: div(cls=(None, False, "", "   "))) == "<div></div>"
    assert _render_inner(lambda: div(cls={"btn": True, "hidden": False})) == '<div class="btn"></div>'
    assert _render_inner(lambda: div(cls={"hidden": False})) == "<div></div>"
    assert _render_inner(lambda: div(cls="plain")) == '<div class="plain"></div>'


@pytest.mark.spec("TEST-HTMLDSL-005")
def test_reactive_class_list_and_dict_update_dom_and_omit_when_empty() -> None:
    active = Signal(False)
    extra = Signal("tone-a")

    @define_component()
    def ClassComp(context: ComponentContext[None]):
        return div[
            div(id="d", cls={"btn": True, "is-active": active}),
            div(id="l", cls=["base", extra, None, False]),
            div(id="e", cls={"only": active}),
        ]

    with TestRenderer.render(ClassComp) as result:
        d_el = result.find_by_attribute("id", "d")
        l_el = result.find_by_attribute("id", "l")
        e_el = result.find_by_attribute("id", "e")
        assert d_el is not None and l_el is not None and e_el is not None
        assert d_el.getAttribute("class") == "btn"
        assert l_el.getAttribute("class") == "base tone-a"
        assert e_el.getAttribute("class") is None

        active.value = True
        extra.value = "base tone-b"
        assert d_el.getAttribute("class") == "btn is-active"
        assert l_el.getAttribute("class") == "base tone-b"
        assert e_el.getAttribute("class") == "only"

        active.value = False
        assert d_el.getAttribute("class") == "btn"
        assert e_el.getAttribute("class") is None


@pytest.mark.spec("TEST-HTMLDSL-005")
def test_signal_string_class_and_invalid_class_values() -> None:
    cls_sig = Signal("alpha")

    @define_component()
    def SigClsComp(context: ComponentContext[None]):
        return div(id="s", cls=cls_sig)

    with TestRenderer.render(SigClsComp) as result:
        el = result.find_by_attribute("id", "s")
        assert el is not None
        assert el.getAttribute("class") == "alpha"
        cls_sig.value = "beta"
        assert el.getAttribute("class") == "beta"

    bad_cls_list: Any = [True]
    with pytest.raises(TypeError):
        _ = div(cls=bad_cls_list)
    bad_cls: Any = {123: True}
    with pytest.raises(TypeError):
        _ = div(cls=bad_cls)

    bad_bool_sig: Any = Signal("yes")

    @define_component()
    def BadDictClsComp(context: ComponentContext[None]):
        return div(id="bad", cls={"active": bad_bool_sig})

    with pytest.raises(TypeError), TestRenderer.render(BadDictClsComp):
        pass


@pytest.mark.spec("TEST-HTMLDSL-005")
def test_recursive_class_value_composition_and_empty_class_omission() -> None:
    from typing import ClassVar, cast

    from webcompy.css import StyleSheet, css
    from webcompy.elements import ClassValue

    class CardStyles(StyleSheet):
        accent: ClassVar[dict[str, str]] = {"color": "teal"}

    accent_rule = cast("ClassValue", CardStyles.accent)
    plain_rule = css(display="block", gap="8px")

    assert (
        _render_inner(
            lambda: div(
                cls=[
                    "card primary",
                    [accent_rule, None, False, ""],
                    ("primary", {"hidden": False, "shown": True}),
                    "card",
                ]
            )
        )
        == f'<div class="card primary {accent_rule} shown"></div>'
    )
    assert _render_inner(lambda: div(cls=[None, False, "", "   "])) == "<div></div>"
    assert _render_inner(lambda: div(cls=[plain_rule, [None, ("extra",)]])) == (
        f'<div class="{plain_rule} extra"></div>'
    )


@pytest.mark.spec("TEST-HTMLDSL-005")
def test_recursive_reactive_class_value_updates_dom() -> None:
    from typing import ClassVar, cast

    from webcompy.css import StyleSheet
    from webcompy.elements import ClassValue

    class CardStyles(StyleSheet):
        accent: ClassVar[dict[str, str]] = {"color": "teal"}

    accent_rule = cast("ClassValue", CardStyles.accent)
    active = Signal(False)
    extra = Signal("tone-a")

    @define_component()
    def NestedClsComp(context: ComponentContext[None]):
        return div(
            id="nested",
            cls=[accent_rule, [None, {"is-active": active}, (extra, False)], "base"],
        )

    with TestRenderer.render(NestedClsComp) as result:
        el = result.find_by_attribute("id", "nested")
        assert el is not None
        assert el.getAttribute("class") == f"{accent_rule} tone-a base"
        active.value = True
        extra.value = "tone-b"
        assert el.getAttribute("class") == f"{accent_rule} is-active tone-b base"


@pytest.mark.spec("TEST-HTMLDSL-006")
def test_static_style_dict_normalization_and_validation() -> None:
    rendered = _render_inner(
        lambda: div(
            style={
                "margin_top": 0,
                "opacity": 0.0,
                "--accent-fg": "red",
                "display": "",
                "color": None,
                "visibility": False,
            }
        )
    )
    assert rendered == '<div style="margin-top: 0; opacity: 0.0; --accent-fg: red;"></div>'
    assert _render_inner(lambda: div(style={"color": None, "display": ""})) == "<div></div>"
    assert _render_inner(lambda: div(style="color: blue;")) == '<div style="color: blue;"></div>'

    with pytest.raises(TypeError):
        _ = div(style={"display": True})


@pytest.mark.spec("TEST-HTMLDSL-006")
def test_reactive_style_dict_updates_dom_in_place() -> None:
    color = Signal("red")
    display_mode: Signal[str | None] = Signal("flex")

    @define_component()
    def StyleComp(context: ComponentContext[None]):
        return div(
            id="st",
            style={"margin_top": 0, "--accent-fg": color, "display": display_mode},
        )

    with TestRenderer.render(StyleComp) as result:
        el = result.find_by_attribute("id", "st")
        assert el is not None
        assert el.getAttribute("style") == "margin-top: 0; --accent-fg: red; display: flex;"

        color.value = "blue"
        display_mode.value = None
        assert el.getAttribute("style") == "margin-top: 0; --accent-fg: blue;"

        display_mode.value = ""
        assert el.getAttribute("style") == "margin-top: 0; --accent-fg: blue;"
