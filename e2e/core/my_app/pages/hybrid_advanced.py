from typing import Any

from webcompy.app import use_pre_paint_style
from webcompy.components import ComponentContext, define_component, on_mounted, on_unmounted
from webcompy.di import inject
from webcompy.elements import DomNodeRef, html, switch
from webcompy.i18n import use_i18n
from webcompy.ports import HOST_PORT_KEY
from webcompy.signal import use_computed, use_state
from webcompy.ui.code_block import CodeBlock
from webcompy.ui.theme import Theme, use_theme

from ..keys import E2E_ACCENT_STYLE, E2E_COOKIE_STYLE


@define_component("adv-badge", observed_attributes=("tone",))
def AdvBadge(context: ComponentContext[dict]):
    tone = use_computed(lambda: context.props.get("tone") or "default")

    @on_mounted
    def _mounted():
        context.props["mounted"].value += 1

    @on_unmounted
    def _unmounted():
        context.props["unmounted"].value += 1

    return html.SPAN({"data-testid": "adv-badge-tone"}, tone)


@define_component()
def HybridAdvancedPage(context: ComponentContext[None]):
    context.set_title("Hybrid Advanced Ports - E2E")

    theme_sig, theme_ctrl = use_theme()
    locale_sig, t, i18n_ctrl = use_i18n()
    accent = use_pre_paint_style(E2E_ACCENT_STYLE)
    density = use_pre_paint_style(E2E_COOKIE_STYLE)

    box_ref = DomNodeRef()
    rect_text = use_state(lambda: "")
    file_text = use_state(lambda: "")
    show_badge = use_state(lambda: True)
    badge_mounted = use_state(lambda: 0)
    badge_unmounted = use_state(lambda: 0)

    def _set_dark(_ev: Any) -> None:
        theme_ctrl.set(Theme.DARK)

    def _set_light(_ev: Any) -> None:
        theme_ctrl.set(Theme.LIGHT)

    def _set_ja(_ev: Any) -> None:
        i18n_ctrl.set("ja")

    def _set_en(_ev: Any) -> None:
        i18n_ctrl.set("en")

    def _set_amber(_ev: Any) -> None:
        accent.value = "amber"

    def _set_spacious(_ev: Any) -> None:
        density.value = "spacious"

    async def _measure_rect(_ev: Any) -> None:
        rect = await box_ref.get_bounding_client_rect()
        rect_text.value = f"{round(rect['width'])}x{round(rect['height'])}"

    def _on_file_change(ev: Any) -> None:
        files = getattr(ev, "files", None)
        if not files and getattr(ev, "target", None) is not None:
            files = getattr(ev.target, "files", None)
        if files and len(files) > 0:
            first = files[0]
            file_text.value = f"{first.name}:{first.size}"

    def _trigger_download(_ev: Any) -> None:
        host = inject(HOST_PORT_KEY)
        host.trigger_download(b"hybrid-download-payload", "hybrid-report.txt", "text/plain")

    def _toggle_badge(_ev: Any) -> None:
        show_badge.value = not show_badge.value

    return html.DIV(
        {"data-testid": "hybrid-advanced-page"},
        html.H2({}, "Hybrid Advanced Ports E2E"),
        html.DIV(
            {"data-testid": "adv-theme-box"},
            html.SPAN({"data-testid": "adv-theme-val"}, use_computed(lambda: theme_sig.value.value)),
            html.BUTTON({"data-testid": "adv-theme-dark", "@click": _set_dark}, "Dark"),
            html.BUTTON({"data-testid": "adv-theme-light", "@click": _set_light}, "Light"),
        ),
        html.DIV(
            {"data-testid": "adv-i18n-box"},
            html.SPAN({"data-testid": "adv-i18n-locale"}, locale_sig),
            html.SPAN({"data-testid": "adv-i18n-text"}, use_computed(lambda: t("adv.greeting"))),
            html.BUTTON({"data-testid": "adv-i18n-ja", "@click": _set_ja}, "JA"),
            html.BUTTON({"data-testid": "adv-i18n-en", "@click": _set_en}, "EN"),
        ),
        html.DIV(
            {
                "data-testid": "adv-prepaint-box",
                "style": "color: var(--e2e-accent); padding: var(--e2e-pad);",
            },
            html.SPAN({"data-testid": "adv-accent-val"}, accent),
            html.SPAN({"data-testid": "adv-density-val"}, density),
            html.BUTTON({"data-testid": "adv-accent-amber", "@click": _set_amber}, "Amber"),
            html.BUTTON({"data-testid": "adv-density-spacious", "@click": _set_spacious}, "Spacious"),
        ),
        html.DIV(
            {"data-testid": "adv-codeblock-box"},
            CodeBlock({"code": "print('hybrid-copy')", "lang": "python", "copyable": True}),
        ),
        html.DIV(
            {"data-testid": "adv-rect-section"},
            html.DIV(
                {
                    "id": "adv-rect-box",
                    "data-testid": "adv-rect-box",
                    "style": "width: 180px; height: 64px;",
                    ":ref": box_ref,
                },
                "Measure Box",
            ),
            html.BUTTON({"data-testid": "adv-measure-btn", "@click": _measure_rect}, "Measure"),
            html.SPAN({"data-testid": "adv-rect-val"}, rect_text),
        ),
        html.DIV(
            {"data-testid": "adv-file-section"},
            html.INPUT({"type": "file", "data-testid": "adv-file-input", "@change": _on_file_change}),
            html.SPAN({"data-testid": "adv-file-val"}, file_text),
            html.BUTTON({"data-testid": "adv-download-btn", "@click": _trigger_download}, "Download"),
        ),
        html.DIV(
            {"data-testid": "adv-ce-section"},
            html.SPAN({"data-testid": "adv-ce-mounted"}, badge_mounted),
            html.SPAN({"data-testid": "adv-ce-unmounted"}, badge_unmounted),
            html.BUTTON({"data-testid": "adv-ce-toggle", "@click": _toggle_badge}, "Toggle Badge"),
            switch(
                {
                    "case": show_badge,
                    "generator": lambda: AdvBadge({"mounted": badge_mounted, "unmounted": badge_unmounted}),
                },
                default=None,
            ),
        ),
    )
