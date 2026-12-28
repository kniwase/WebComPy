"""First-party UI toolkit: theme system, code blocks, and UI primitives.

The themed components are re-exported as the default convenient path;
the headless variants stay under :mod:`webcompy.ui.headless` for
full design control.
"""

from __future__ import annotations

import importlib as _importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from webcompy.ui import code_block, components, headless, theme, tokens
    from webcompy.ui.components import (
        Accordion,
        Alert,
        AppShell,
        Badge,
        Card,
        Checkbox,
        Collapse,
        Container,
        Divider,
        Drawer,
        Dropdown,
        FileDropzone,
        FileDropzoneProps,
        FileInput,
        FileInputProps,
        FormField,
        Grid,
        Input,
        Modal,
        Progress,
        Radio,
        RadioGroup,
        Select,
        Sidebar,
        Skeleton,
        Spinner,
        Stack,
        Switch,
        Tabs,
        Textarea,
        ToastHost,
    )

_SUBMODULES: frozenset[str] = frozenset({"code_block", "components", "headless", "theme", "tokens"})

_LAZY_ATTRS: dict[str, tuple[str, str]] = {
    "Accordion": (".components", "Accordion"),
    "Alert": (".components", "Alert"),
    "AppShell": (".components", "AppShell"),
    "Badge": (".components", "Badge"),
    "Card": (".components", "Card"),
    "Checkbox": (".components", "Checkbox"),
    "Collapse": (".components", "Collapse"),
    "Container": (".components", "Container"),
    "Divider": (".components", "Divider"),
    "Drawer": (".components", "Drawer"),
    "Dropdown": (".components", "Dropdown"),
    "FileDropzone": (".components", "FileDropzone"),
    "FileDropzoneProps": (".components", "FileDropzoneProps"),
    "FileInput": (".components", "FileInput"),
    "FileInputProps": (".components", "FileInputProps"),
    "FormField": (".components", "FormField"),
    "Grid": (".components", "Grid"),
    "Input": (".components", "Input"),
    "Modal": (".components", "Modal"),
    "Progress": (".components", "Progress"),
    "Radio": (".components", "Radio"),
    "RadioGroup": (".components", "RadioGroup"),
    "Select": (".components", "Select"),
    "Sidebar": (".components", "Sidebar"),
    "Skeleton": (".components", "Skeleton"),
    "Spinner": (".components", "Spinner"),
    "Stack": (".components", "Stack"),
    "Switch": (".components", "Switch"),
    "Tabs": (".components", "Tabs"),
    "Textarea": (".components", "Textarea"),
    "ToastHost": (".components", "ToastHost"),
}


def __getattr__(name: str) -> Any:
    if name in _SUBMODULES:
        module = _importlib.import_module(f".{name}", __name__)
        globals()[name] = module
        return module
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
    "code_block",
    "components",
    "headless",
    "theme",
    "tokens",
]
