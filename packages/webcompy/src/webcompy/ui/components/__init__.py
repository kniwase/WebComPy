"""Themed UI primitives composing headless components with token-based styling."""

from __future__ import annotations

import importlib as _importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from webcompy.ui.components._accordion import Accordion
    from webcompy.ui.components._alert import Alert
    from webcompy.ui.components._app_shell import AppShell
    from webcompy.ui.components._badge import Badge
    from webcompy.ui.components._card import Card
    from webcompy.ui.components._checkbox import Checkbox
    from webcompy.ui.components._collapse import Collapse
    from webcompy.ui.components._container import Container
    from webcompy.ui.components._divider import Divider
    from webcompy.ui.components._drawer import Drawer
    from webcompy.ui.components._dropdown import Dropdown
    from webcompy.ui.components._file_dropzone import FileDropzone, FileDropzoneProps
    from webcompy.ui.components._file_input import FileInput, FileInputProps
    from webcompy.ui.components._form_field import FormField
    from webcompy.ui.components._grid import Grid
    from webcompy.ui.components._input import Input
    from webcompy.ui.components._modal import Modal
    from webcompy.ui.components._progress import Progress
    from webcompy.ui.components._radio import Radio, RadioGroup
    from webcompy.ui.components._select import Select
    from webcompy.ui.components._sidebar import Sidebar
    from webcompy.ui.components._skeleton import Skeleton
    from webcompy.ui.components._spinner import Spinner
    from webcompy.ui.components._stack import Stack
    from webcompy.ui.components._switch import Switch
    from webcompy.ui.components._tabs import Tabs
    from webcompy.ui.components._textarea import Textarea
    from webcompy.ui.components._toast import ToastHost

_LAZY_ATTRS: dict[str, tuple[str, str]] = {
    "Accordion": ("._accordion", "Accordion"),
    "Alert": ("._alert", "Alert"),
    "AppShell": ("._app_shell", "AppShell"),
    "Badge": ("._badge", "Badge"),
    "Card": ("._card", "Card"),
    "Checkbox": ("._checkbox", "Checkbox"),
    "Collapse": ("._collapse", "Collapse"),
    "Container": ("._container", "Container"),
    "Divider": ("._divider", "Divider"),
    "Drawer": ("._drawer", "Drawer"),
    "Dropdown": ("._dropdown", "Dropdown"),
    "FileDropzone": ("._file_dropzone", "FileDropzone"),
    "FileDropzoneProps": ("._file_dropzone", "FileDropzoneProps"),
    "FileInput": ("._file_input", "FileInput"),
    "FileInputProps": ("._file_input", "FileInputProps"),
    "FormField": ("._form_field", "FormField"),
    "Grid": ("._grid", "Grid"),
    "Input": ("._input", "Input"),
    "Modal": ("._modal", "Modal"),
    "Progress": ("._progress", "Progress"),
    "Radio": ("._radio", "Radio"),
    "RadioGroup": ("._radio", "RadioGroup"),
    "Select": ("._select", "Select"),
    "Sidebar": ("._sidebar", "Sidebar"),
    "Skeleton": ("._skeleton", "Skeleton"),
    "Spinner": ("._spinner", "Spinner"),
    "Stack": ("._stack", "Stack"),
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
    "AppShell",
    "Badge",
    "Card",
    "Checkbox",
    "Collapse",
    "Container",
    "Divider",
    "Drawer",
    "Dropdown",
    "FileDropzone",
    "FileDropzoneProps",
    "FileInput",
    "FileInputProps",
    "FormField",
    "Grid",
    "Input",
    "Modal",
    "Progress",
    "Radio",
    "RadioGroup",
    "Select",
    "Sidebar",
    "Skeleton",
    "Spinner",
    "Stack",
    "Switch",
    "Tabs",
    "Textarea",
    "ToastHost",
]
