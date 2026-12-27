from webcompy.app import use_pre_paint_style
from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.router import RouterContext
from webcompy.storage import use_local_storage, use_session_storage

from ..keys import E2E_ACCENT_STYLE


@define_component()
def StoragePage(context: ComponentContext[RouterContext]):
    context.set_title("Storage - E2E")

    theme = use_local_storage("e2e-theme", lambda: "light")
    draft = use_session_storage("e2e-draft", lambda: "")
    accent = use_pre_paint_style(E2E_ACCENT_STYLE)

    def set_dark(_):
        theme.value = "dark"

    def set_draft(_):
        draft.value = "hello"

    return html.DIV(
        {"data-testid": "storage-page"},
        html.H2({}, "Storage Tests"),
        html.SPAN({"data-testid": "theme"}, theme),
        html.BUTTON({"data-testid": "theme-dark-btn", "@click": set_dark}, "Dark"),
        html.SPAN({"data-testid": "draft"}, draft),
        html.BUTTON({"data-testid": "draft-btn", "@click": set_draft}, "Set Draft"),
        html.SELECT(
            {"data-testid": "accent-select", ":bind": accent},
            html.OPTION({"value": "ocean"}, "Ocean"),
            html.OPTION({"value": "amber"}, "Amber"),
        ),
        html.SPAN({"data-testid": "accent-value"}, accent),
        html.DIV({"data-testid": "accent-box", "style": "color: var(--e2e-accent);"}, "Accent"),
    )
