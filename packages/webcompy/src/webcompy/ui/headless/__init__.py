"""Behavior-only UI primitives: state, ARIA, and keyboard logic without styling."""

from __future__ import annotations

import importlib as _importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from webcompy.ui.headless._accordion import Accordion
    from webcompy.ui.headless._alert import Alert
    from webcompy.ui.headless._badge import Badge
    from webcompy.ui.headless._card import Card
    from webcompy.ui.headless._checkbox import Checkbox
    from webcompy.ui.headless._collapse import Collapse
    from webcompy.ui.headless._drawer import Drawer
    from webcompy.ui.headless._dropdown import Dropdown
    from webcompy.ui.headless._file_dropzone import FileDropzone, FileDropzoneProps
    from webcompy.ui.headless._file_input import FileInput, FileInputProps
    from webcompy.ui.headless._form_field import FormField
    from webcompy.ui.headless._input import Input
    from webcompy.ui.headless._modal import Modal
    from webcompy.ui.headless._progress import Progress
    from webcompy.ui.headless._radio import Radio, RadioGroup
    from webcompy.ui.headless._select import Select
    from webcompy.ui.headless._skeleton import Skeleton
    from webcompy.ui.headless._spinner import Spinner
    from webcompy.ui.headless._switch import Switch
    from webcompy.ui.headless._tabs import Tabs
    from webcompy.ui.headless._textarea import Textarea
    from webcompy.ui.headless._toast import ToastHost

_LAZY_ATTRS: dict[str, tuple[str, str]] = {
    "Accordion": ("._accordion", "Accordion"),
    "Alert": ("._alert", "Alert"),
    "Badge": ("._badge", "Badge"),
    "Card": ("._card", "Card"),
    "Checkbox": ("._checkbox", "Checkbox"),
    "Collapse": ("._collapse", "Collapse"),
    "Drawer": ("._drawer", "Drawer"),
    "Dropdown": ("._dropdown", "Dropdown"),
    "FileDropzone": ("._file_dropzone", "FileDropzone"),
    "FileDropzoneProps": ("._file_dropzone", "FileDropzoneProps"),
    "FileInput": ("._file_input", "FileInput"),
    "FileInputProps": ("._file_input", "FileInputProps"),
    "FormField": ("._form_field", "FormField"),
    "Input": ("._input", "Input"),
    "Modal": ("._modal", "Modal"),
    "Progress": ("._progress", "Progress"),
    "Radio": ("._radio", "Radio"),
    "RadioGroup": ("._radio", "RadioGroup"),
    "Select": ("._select", "Select"),
    "Skeleton": ("._skeleton", "Skeleton"),
    "Spinner": ("._spinner", "Spinner"),
    "Switch": ("._switch", "Switch"),
    "Tabs": ("._tabs", "Tabs"),
    "Textarea": ("._textarea", "Textarea"),
    "ToastHost": ("._toast", "ToastHost"),
}


def __getattr__(name: str) -> Any:
    spec = _LAZY_ATTRS.get(name)
    if spec is not None:
        module_name, attr_name = spec
        module = _importlib.import_module(module_name, __name__)
        value = getattr(module, attr_name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


__all__ = [
    "Accordion",
    "Alert",
    "Badge",
    "Card",
    "Checkbox",
    "Collapse",
    "Drawer",
    "Dropdown",
    "FileDropzone",
    "FileDropzoneProps",
    "FileInput",
    "FileInputProps",
    "FormField",
    "Input",
    "Modal",
    "Progress",
    "Radio",
    "RadioGroup",
    "Select",
    "Skeleton",
    "Spinner",
    "Switch",
    "Tabs",
    "Textarea",
    "ToastHost",
]
