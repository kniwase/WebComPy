"""Inputs & Controls documentation page."""

import json
from typing import Any, ClassVar

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import div, h3, label, p, pre, slot, span
from webcompy.forms import min_length, required, use_field
from webcompy.reactive_view import reactive_view
from webcompy.router import RouterContext
from webcompy.signal import use_computed, use_state
from webcompy.template import load_markdown_document
from webcompy.ui import (
    Checkbox,
    CodeInput,
    ColorInput,
    Combobox,
    DateInput,
    DateRangeInput,
    DateTimeInput,
    FileDropzone,
    FileInput,
    FormField,
    Input,
    NumberInput,
    ParameterForm,
    Pills,
    Radio,
    RadioGroup,
    RangeSlider,
    SegmentedControl,
    Select,
    SelectSlider,
    Slider,
    Switch,
    Textarea,
    TimeInput,
)

from ...components.docs_page import docs_page_template


class InputsDemoStyles(StyleSheet):
    root: ClassVar[Any] = {
        ".inputs-demo": {"display": "grid", "gap": "var(--space-4)", "margin": "var(--space-4) 0"},
        ".inputs-demo h3": {"margin": "0"},
        ".inputs-demo-grid": {"display": "grid", "gap": "var(--space-3)", "max-width": "32rem"},
        ".inputs-demo-grid > *": {"min-width": "0"},
        ".inputs-demo-row": {
            "display": "flex",
            "flex-wrap": "wrap",
            "gap": "var(--space-2)",
            "align-items": "center",
        },
        ".inputs-demo-readout": {
            "font-size": "var(--font-size-sm)",
            "color": "var(--color-fg-muted)",
            "margin": "0",
        },
        ".inputs-demo-json": {
            "font-family": "var(--font-mono)",
            "font-size": "var(--font-size-sm)",
            "background-color": "var(--color-bg-card)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "padding": "var(--space-3)",
            "margin": "0",
            "max-width": "100%",
            "white-space": "pre-wrap",
            "overflow-wrap": "anywhere",
            "overflow-x": "auto",
        },
    }


@define_component(custom_element_name="inputs-parameter-dirty")
def ParameterDirtyIndicator(context: ComponentContext[Any]):
    controller = context.props["controller"]
    with reactive_view:
        return p(cls="inputs-demo-readout")[
            "Unsaved changes — press Apply to commit or Reset to discard."
            if controller.dirty.value
            else "No unsaved changes."
        ]


@define_component(cls=InputsDemoStyles.root)
def InputsDemo(context: ComponentContext[None]):
    name_field = use_field(use_state(lambda: "Ada"), name="name")
    username_field = use_field(
        use_state(lambda: ""),
        validators=[required(), min_length(3, "Use at least 3 characters")],
        name="username",
    )
    disabled_field = use_field(use_state(lambda: "Locked"), name="disabled")
    notes_field = use_field(use_state(lambda: "Draft release notes"), name="notes")
    country_field = use_field(use_state(lambda: "jp"), name="country")
    agree_field = use_field(use_state(lambda: False), name="agree")
    notifications = use_state(lambda: True)
    plan = use_state(lambda: "pro")
    contact_method = use_state(lambda: "email")

    amount_field = use_field(use_state(lambda: 40), name="amount")
    volume_field = use_field(use_state(lambda: 60), name="volume")
    price_range = use_state(lambda: (20, 80))
    size = use_state(lambda: "M")

    combo_single = use_state(lambda: "tokyo")
    combo_multi = use_state(lambda: ["kyoto"])
    pill_single = use_state(lambda: "sales")
    pill_multi = use_state(lambda: ["sales"])
    segment = use_state(lambda: "week")

    color = use_state(lambda: "#3366ff")
    date_value = use_state(lambda: "2026-01-15")
    time_value = use_state(lambda: "09:30")
    datetime_value = use_state(lambda: "2026-01-15T09:30")
    date_range = use_state(lambda: ("2026-01-01", "2026-01-31"))
    file_values = use_state(lambda: [])
    dropzone_files = use_state(lambda: [])
    code_text = use_state(lambda: "def greet(name):\n    return f'Hello, {name}!'\n")

    param_threshold_field = use_field(use_state(lambda: 40), name="threshold")
    param_category_field = use_field(use_state(lambda: "sales"), name="category")
    param_query_field = use_field(use_state(lambda: ""), name="query")
    param_json = use_computed(
        lambda: json.dumps(
            {
                "threshold": param_threshold_field.value.value,
                "category": param_category_field.value.value,
                "query": param_query_field.value.value,
            },
            sort_keys=True,
        )
    )

    def _format_percent(value: Any) -> str:
        return f"{value}%"

    combo_options = [
        {"value": "tokyo", "label": "Tokyo"},
        {"value": "kyoto", "label": "Kyoto"},
        {"value": "osaka", "label": "Osaka"},
    ]
    pill_options = [
        {"value": "sales", "label": "Sales"},
        {"value": "support", "label": "Support"},
        {"value": "archived", "label": "Archived", "disabled": True},
    ]

    with reactive_view:
        return div(cls="inputs-demo")[
            h3["Basic Controls"],
            div(cls="inputs-demo-grid")[
                FormField(field=name_field, label="Name")[
                    slot(lambda: Input(field=name_field, placeholder="Your name"))
                ],
                FormField(field=username_field, label="Username")[
                    slot(lambda: Input(field=username_field, placeholder="Pick a username"))
                ],
                p(cls="inputs-demo-readout")[
                    "Validation demo: clear the username (or use fewer than 3 characters) and blur to see the error."
                ],
                FormField(field=disabled_field, label="Disabled input")[
                    slot(lambda: Input(field=disabled_field, disabled=True, placeholder="Unavailable"))
                ],
                FormField(field=notes_field, label="Notes")[
                    slot(lambda: Textarea(field=notes_field, rows=3, placeholder="Write notes"))
                ],
                FormField(field=country_field, label="Country")[
                    slot(
                        lambda: Select(
                            field=country_field,
                            options=[
                                {"value": "jp", "label": "Japan"},
                                {"value": "us", "label": "United States"},
                                {"value": "de", "label": "Germany"},
                            ],
                        )
                    )
                ],
                FormField(field=agree_field, label="I agree to the terms")[slot(lambda: Checkbox(field=agree_field))],
                Switch(value=notifications, label="Email notifications"),
                RadioGroup(
                    value=plan,
                    legend="Plan",
                    options=[
                        {"value": "free", "label": "Free"},
                        {"value": "pro", "label": "Pro"},
                        {"value": "team", "label": "Team"},
                    ],
                ),
                div(cls="inputs-demo-row")[
                    span["Contact method:"],
                    label(cls="inputs-demo-row")[
                        Radio(value=contact_method, option_value="email", name="contact-method", aria_label="Email"),
                        span["Email"],
                    ],
                    label(cls="inputs-demo-row")[
                        Radio(value=contact_method, option_value="sms", name="contact-method", aria_label="SMS"),
                        span["SMS"],
                    ],
                ],
                p(cls="inputs-demo-readout")[f"Contact method: {contact_method.value}"],
            ],
            h3["Numeric & Sliders"],
            div(cls="inputs-demo-grid")[
                FormField(field=amount_field, label="Amount")[
                    slot(lambda: NumberInput(field=amount_field, min=0, max=100, step=5))
                ],
                p(cls="inputs-demo-readout")[f"Amount: {amount_field.value.value}"],
                FormField(field=volume_field, label="Volume")[
                    slot(
                        lambda: Slider(
                            field=volume_field,
                            min=0,
                            max=100,
                            step=5,
                            marks={0: "0", 50: "50", 100: "100"},
                            format_value=_format_percent,
                        )
                    )
                ],
                p(cls="inputs-demo-readout")[f"Volume: {volume_field.value.value}%"],
                RangeSlider(
                    value=price_range,
                    min=0,
                    max=100,
                    step=5,
                    aria_label_low="Low",
                    aria_label_high="High",
                ),
                p(cls="inputs-demo-readout")[f"Range: low={price_range.value[0]}, high={price_range.value[1]}"],
                SelectSlider(
                    value=size,
                    options=["XS", "S", "M", "L", "XL"],
                    aria_label="Size",
                ),
                p(cls="inputs-demo-readout")[f"Size: {size.value}"],
            ],
            h3["Selection Controls"],
            div(cls="inputs-demo-grid")[
                Combobox(
                    value=combo_single,
                    options=combo_options,
                    placeholder="Search cities",
                    empty_text="No cities match your search",
                    aria_label="Single city",
                ),
                p(cls="inputs-demo-readout")[f"Single city: {combo_single.value}"],
                Combobox(
                    value=combo_multi,
                    options=combo_options,
                    multiple=True,
                    placeholder="Search cities to add",
                    empty_text="No cities match your search",
                    aria_label="Multiple cities",
                ),
                p(cls="inputs-demo-readout")[f"Selected cities: {combo_multi.value}"],
                Pills(
                    value=pill_single,
                    options=pill_options,
                    selection_mode="single",
                    clearable=True,
                    aria_label="Single pill",
                ),
                Pills(
                    value=pill_multi,
                    options=pill_options,
                    selection_mode="multi",
                    clearable=True,
                    aria_label="Multiple pills",
                ),
                p(cls="inputs-demo-readout")[f"Pills — single: {pill_single.value}, multi: {pill_multi.value}"],
                SegmentedControl(
                    value=segment,
                    options=[
                        {"value": "day", "label": "Day"},
                        {"value": "week", "label": "Week"},
                        {"value": "month", "label": "Month"},
                    ],
                    aria_label="View",
                ),
                p(cls="inputs-demo-readout")[f"Segmented view: {segment.value}"],
            ],
            h3["Specialized, Date/Time, Files & Code"],
            div(cls="inputs-demo-grid")[
                ColorInput(value=color, aria_label="Accent color"),
                p(cls="inputs-demo-readout")[f"Color: {color.value}"],
                DateInput(value=date_value, aria_label="Date"),
                p(cls="inputs-demo-readout")[f"Date: {date_value.value}"],
                TimeInput(value=time_value, aria_label="Time"),
                p(cls="inputs-demo-readout")[f"Time: {time_value.value}"],
                DateTimeInput(value=datetime_value, aria_label="Date and time"),
                p(cls="inputs-demo-readout")[f"Date and time: {datetime_value.value}"],
                DateRangeInput(value=date_range, aria_label="Date range"),
                p(cls="inputs-demo-readout")[f"Dates: {date_range.value[0]} to {date_range.value[1]}"],
                FileInput(
                    value=file_values,
                    accept=".txt,.csv",
                    multiple=True,
                    clearable=True,
                    aria_label="Attach text or CSV files",
                ),
                p(cls="inputs-demo-readout")[f"Files selected: {len(file_values.value)}"],
                FileDropzone(
                    value=dropzone_files,
                    accept=".csv,.json",
                    multiple=True,
                    clearable=True,
                    hint="Drop .csv or .json files, or click to browse",
                    aria_label="Drop CSV or JSON files",
                ),
                p(cls="inputs-demo-readout")[f"Dropzone files: {len(dropzone_files.value)}"],
                CodeInput(
                    value=code_text,
                    language="python",
                    line_numbers=True,
                    rows=4,
                    aria_label="Editable Python code",
                ),
                CodeInput(
                    value="x = 40 + 2\nprint(x)",
                    language="python",
                    line_numbers=True,
                    readonly=True,
                    rows=3,
                    aria_label="Read-only Python code",
                ),
            ],
            h3["ParameterForm (staged Apply/Reset)"],
            div(cls="inputs-demo-grid")[
                ParameterForm(
                    fields={
                        "threshold": param_threshold_field,
                        "category": param_category_field,
                        "query": param_query_field,
                    },
                    builder=lambda controller: div(cls="inputs-demo-grid")[
                        FormField(field=controller.drafts["threshold"], label="Threshold")[
                            slot(
                                lambda: Slider(
                                    field=controller.drafts["threshold"],
                                    min=0,
                                    max=100,
                                    step=5,
                                )
                            )
                        ],
                        FormField(field=controller.drafts["category"], label="Category")[
                            slot(
                                lambda: Select(
                                    field=controller.drafts["category"],
                                    options=[
                                        {"value": "sales", "label": "Sales"},
                                        {"value": "support", "label": "Support"},
                                    ],
                                )
                            )
                        ],
                        FormField(field=controller.drafts["query"], label="Query")[
                            slot(lambda: Input(field=controller.drafts["query"], placeholder="Search runs"))
                        ],
                        ParameterDirtyIndicator(controller=controller),
                    ],
                    apply_label="Apply",
                    reset_label="Reset",
                ),
                pre(cls="inputs-demo-json")[f"Committed: {param_json.value}"],
            ],
        ]


@define_component()
async def UiInputsPage(context: ComponentContext[RouterContext]):
    doc = await load_markdown_document(
        "documents/ui_inputs.md",
        copyable_code_blocks=True,
        heading_anchors=True,
    )
    context.set_title(f"{doc.metadata['title']} - WebComPy Docs")
    return docs_page_template(
        doc,
        context.props.path,
        extra_content=InputsDemo(),
        before_heading_id="notes--caveats",
    )
