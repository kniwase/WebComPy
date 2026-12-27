from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import Teleport, Transition, div
from webcompy.elements import raw as html
from webcompy.router import RouterContext
from webcompy.signal import use_state


def _fade_box():
    return div(data_testid="fade-box", cls=["e2e-fade-box", FadeBoxStyles.root])["fade content"]


def _slide_box():
    return div(data_testid="slide-box", cls=["e2e-slide-box", SlideBoxStyles.root])["slide content"]


class CompBoxStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        "transition": "opacity 500ms ease",
        "&.fade-enter-from": {"opacity": "0"},
        "&.fade-enter-active": {"opacity": "1"},
        "&.fade-leave-from": {"opacity": "1"},
        "&.fade-leave-active": {"opacity": "0"},
    }


@define_component(cls=CompBoxStyles.root)
def CompBox(context):
    return html.SPAN({"data-testid": "comp-box"}, "comp content")


class BlockBoxStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        "transition": "opacity 500ms ease",
        "&.fade-enter-from": {"opacity": "0"},
        "&.fade-enter-active": {"opacity": "1"},
        "&.fade-leave-from": {"opacity": "1"},
        "&.fade-leave-active": {"opacity": "0"},
    }


@define_component(display="block", cls=BlockBoxStyles.root)
def BlockBox(context):
    return html.SPAN({"data-testid": "block-box"}, "block content")


class FadeBoxStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        "transition": "opacity 500ms ease",
        "&.fade-enter-from": {"opacity": "0"},
        "&.fade-enter-active": {"transition": "opacity 500ms ease"},
        "&.fade-enter-to": {"opacity": "1"},
        "&.fade-leave-from": {"opacity": "1"},
        "&.fade-leave-active": {"transition": "opacity 500ms ease"},
        "&.fade-leave-to": {"opacity": "0"},
    }


class SlideBoxStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        "transform": "translateX(0)",
        "&.slide-enter-from": {"transform": "translateX(100%)"},
        "&.slide-enter-active": {"transition": "transform 500ms ease"},
        "&.slide-enter-to": {"transform": "translateX(0)"},
        "&.slide-leave-from": {"transform": "translateX(0)"},
        "&.slide-leave-active": {"transition": "transform 500ms ease"},
        "&.slide-leave-to": {"transform": "translateX(-100%)"},
    }


@define_component()
def TransitionPage(context: ComponentContext[RouterContext]):
    context.set_title("Transition - E2E")
    fade_visible = use_state(lambda: False)
    slide_visible = use_state(lambda: False)
    comp_visible = use_state(lambda: False)
    block_visible = use_state(lambda: False)

    def _toggle_fade(_ev):
        fade_visible.value = not fade_visible.value

    def _toggle_slide(_ev):
        slide_visible.value = not slide_visible.value

    def _toggle_comp(_ev):
        comp_visible.value = not comp_visible.value

    def _toggle_block(_ev):
        block_visible.value = not block_visible.value

    return html.DIV(
        {"data-testid": "transition-page"},
        html.H2({}, "Transition Tests"),
        html.BUTTON({"data-testid": "toggle-fade", "@click": _toggle_fade}, "Toggle Fade"),
        html.BUTTON({"data-testid": "toggle-slide", "@click": _toggle_slide}, "Toggle Slide"),
        html.BUTTON({"data-testid": "toggle-comp", "@click": _toggle_comp}, "Toggle Comp"),
        html.BUTTON({"data-testid": "toggle-block", "@click": _toggle_block}, "Toggle Block"),
        Transition({"name": "fade"}, lambda: _fade_box() if fade_visible.value else None),
        Teleport(
            {"to": "body"},
            Transition({"name": "slide"}, lambda: _slide_box() if slide_visible.value else None),
        ),
        Transition({"name": "fade"}, lambda: CompBox(None) if comp_visible.value else None),
        Transition({"name": "fade"}, lambda: BlockBox(None) if block_visible.value else None),
    )
