"""UI file controls E2E page."""

from __future__ import annotations

from typing import Any

from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.files import LocalFile
from webcompy.forms import min_length, use_field, use_form
from webcompy.router import RouterContext
from webcompy.signal import use_computed, use_state
from webcompy.ui import FileDropzone, FileInput, FormField
from webcompy.ui.theme import use_theme


@define_component()
def UiFileControlsPage(context: ComponentContext[RouterContext]) -> Any:
    """E2E page for FileInput and FileDropzone."""

    context.set_title("UI File Controls - E2E")
    theme_signal, theme_controller = use_theme()

    input_field = use_field(
        use_state(lambda: []),
        validators=[min_length(1, "Please select a CSV file")],
        name="csv_input",
    )
    drop_field = use_field(
        use_state(lambda: []),
        validators=[min_length(1, "Please drop at least one CSV file")],
        name="csv_drop",
    )
    form = use_form(csv_input=input_field, csv_drop=drop_field)

    rejected_names = use_state(lambda: "")
    status = use_state(lambda: "idle")

    def _on_reject(files: list[LocalFile]) -> None:
        rejected_names.value = ",".join(file.name for file in files)

    def _on_submit(values: dict[str, Any]) -> None:
        in_names = ",".join(f.name for f in values["csv_input"])
        drop_names = ",".join(f.name for f in values["csv_drop"])
        status.value = f"submitted:{in_names}|{drop_names}"

    def _on_reset(_ev: Any) -> None:
        form.reset()
        rejected_names.value = ""
        status.value = "idle"

    def _toggle_theme(_ev: Any) -> None:
        theme_controller.toggle()

    return html.DIV(
        {"data-testid": "ui-file-controls-page"},
        html.H2({}, "UI File Controls Tests"),
        html.BUTTON(
            {"type": "button", "data-testid": "ufc-theme-toggle", "@click": _toggle_theme},
            use_computed(lambda: f"Theme: {theme_signal.value.value}"),
        ),
        html.FORM(
            {"@submit": form.submit(_on_submit), "data-testid": "ufc-file-form"},
            FormField(
                {"field": input_field, "label": "Single CSV", "class_name": "ufc-file-input-field"},
                slots={  # type: ignore[arg-type]
                    "default": lambda: FileInput(
                        {
                            "field": input_field,
                            "accept": ".csv",
                            "on_reject": _on_reject,
                        }
                    )
                },
            ),
            FormField(
                {"field": drop_field, "label": "Dataset Dropzone", "class_name": "ufc-file-dropzone-field"},
                slots={  # type: ignore[arg-type]
                    "default": lambda: FileDropzone(
                        {
                            "field": drop_field,
                            "accept": ".csv",
                            "multiple": True,
                            "hint": "CSV files only",
                            "on_reject": _on_reject,
                        }
                    )
                },
            ),
            html.DIV(
                {"class": "ufc-actions"},
                html.BUTTON(
                    {"type": "button", "data-testid": "ufc-file-submit", "@click": form.submit(_on_submit)},
                    "Submit",
                ),
                html.BUTTON({"type": "button", "data-testid": "ufc-file-reset", "@click": _on_reset}, "Reset"),
            ),
        ),
        html.P({"data-testid": "ufc-file-rejected"}, use_computed(lambda: rejected_names.value)),
        html.P({"data-testid": "ufc-file-status"}, use_computed(lambda: status.value)),
    )
