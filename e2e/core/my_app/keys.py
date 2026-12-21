from webcompy.app import pre_paint_vars
from webcompy.di import InjectKey

AppThemeKey = InjectKey[str]("e2e-app-theme")
E2E_ACCENT_STYLE = pre_paint_vars(
    "e2e-accent",
    {
        "ocean": {"--e2e-accent": "rgb(14, 165, 233)"},
        "amber": {"--e2e-accent": "rgb(245, 158, 11)"},
    },
    default="ocean",
    storage="local_storage",
)
