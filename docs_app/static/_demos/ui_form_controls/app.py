"""Standalone docs demo: a complete form built from ui form controls."""

from typing import Any
from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import button, div, h1, p
from webcompy.elements import form as form_el
from webcompy.forms import email, min_length, required, use_field, use_form
from webcompy.signal import use_computed, use_state
from webcompy.ui import Checkbox, FileDropzone, FormField, Input, RadioGroup, Select, Switch, Textarea


class UiFormControlsDemoStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".ufc-demo": {
            "font-family": "var(--font-sans)",
            "color": "var(--color-fg)",
            "padding": "var(--space-4)",
            "max-width": "28rem",
        },
        ".ufc-demo form": {"display": "flex", "flex-direction": "column", "gap": "0.75rem"},
        ".ufc-demo-toggles": {"display": "flex", "flex-wrap": "wrap", "gap": "1rem", "align-items": "center"},
        ".ufc-demo-actions": {"display": "flex", "gap": "0.5rem", "margin-top": "0.5rem"},
        ".ufc-demo-actions button": {
            "padding": "0.5rem 1rem",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "background": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
            "cursor": "pointer",
        },
        "#ufc-demo-submit": {
            "background": "var(--color-accent)",
            "border-color": "var(--color-accent)",
            "color": "var(--color-on-accent)",
        },
        "#ufc-demo-status": {"margin-top": "0.75rem", "font-weight": "600", "color": "var(--color-success)"},
    }


@define_component("ui-form-controls-demo-app", cls=UiFormControlsDemoStyles.root)
def UiFormControlsDemo(_: ComponentContext[None]) -> Any:
    name_field = use_field(
        use_state(lambda: ""), validators=[required(), min_length(3, "At least 3 characters")], name="name"
    )
    email_field = use_field(use_state(lambda: ""), validators=[required(), email()], name="email")
    country_field = use_field(use_state(lambda: ""), validators=[required()], name="country")
    notes_field = use_field(use_state(lambda: ""), name="notes")
    attachment_field = use_field(use_state(lambda: []), name="attachment")
    updates_field = use_field(use_state(lambda: True), name="updates")
    marketing_field = use_field(use_state(lambda: False), name="marketing")
    plan_field = use_field(use_state(lambda: "free"), validators=[required()], name="plan")
    agree_field = use_field(
        use_state(lambda: False), validators=[lambda v: None if v else "Please accept the terms"], name="agree"
    )

    form = use_form(
        name=name_field,
        email=email_field,
        country=country_field,
        attachment=attachment_field,
        plan=plan_field,
        agree=agree_field,
    )

    submitted = use_state(lambda: "")

    def _on_submit(values: dict[str, Any]) -> None:
        submitted.value = f"Welcome, {values['name']} ({values['plan']} plan)!"

    def _on_reset(_ev: Any) -> None:
        form.reset()
        submitted.value = ""

    return div(cls="ufc-demo")[
        h1["UI Form Controls Demo"],
        p["Themed form controls with Field binding, validation on blur, and accessible error wiring."],
        form_el(on_submit=form.submit(_on_submit))[
            FormField(field=name_field, label="Name")[Input(field=name_field, placeholder="Your name")],
            FormField(field=email_field, label="Email")[
                Input(field=email_field, input_type="email", placeholder="you@example.com")
            ],
            FormField(field=country_field, label="Country")[
                Select(
                    field=country_field,
                    options=[
                        {"value": "", "label": "Choose your country…"},
                        {"value": "jp", "label": "Japan"},
                        {"value": "us", "label": "United States"},
                        {"value": "de", "label": "Germany"},
                    ],
                )
            ],
            FormField(field=notes_field, label="Notes")[
                Textarea(field=notes_field, rows=3, placeholder="Anything else?")
            ],
            FormField(field=attachment_field, label="Attachment (optional)")[
                FileDropzone(
                    field=attachment_field,
                    accept=".csv,.txt",
                    hint="Drop a .csv or .txt file, or click to browse",
                )
            ],
            FormField(field=plan_field)[
                RadioGroup(
                    field=plan_field,
                    legend="Plan",
                    options=[
                        {"value": "free", "label": "Free"},
                        {"value": "pro", "label": "Pro"},
                        {"value": "team", "label": "Team"},
                    ],
                )
            ],
            div(cls="ufc-demo-toggles")[
                FormField(field=agree_field, label="I accept the terms")[Checkbox(field=agree_field)],
                Switch(field=updates_field, label="Product updates"),
                Switch(field=marketing_field, label="Marketing emails"),
            ],
            div(cls="ufc-demo-actions")[
                button(type="submit", id="ufc-demo-submit")["Submit"],
                button(type="button", id="ufc-demo-reset", on_click=_on_reset)["Reset"],
            ],
        ],
        p(id="ufc-demo-status")[use_computed(lambda: submitted.value)],
    ]


app = WebComPyApp(root_component=UiFormControlsDemo)
app.run()
