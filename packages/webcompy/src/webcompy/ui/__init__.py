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
        Avatar,
        Badge,
        Button,
        ButtonGroup,
        Card,
        Checkbox,
        Code,
        Collapse,
        Container,
        CopyButton,
        CopyButtonProps,
        Divider,
        DownloadButton,
        DownloadButtonProps,
        Drawer,
        Dropdown,
        FileDropzone,
        FileDropzoneProps,
        FileInput,
        FileInputProps,
        FormField,
        Grid,
        Heading,
        IconButton,
        Input,
        Kbd,
        Modal,
        NumberInput,
        NumberInputProps,
        Progress,
        Radio,
        RadioGroup,
        SegmentedControl,
        SegmentedControlProps,
        Select,
        SelectSlider,
        SelectSliderProps,
        Sidebar,
        Skeleton,
        Slider,
        SliderProps,
        Spinner,
        Stack,
        Switch,
        Tabs,
        Text,
        Textarea,
        ThemeSwitch,
        ToastHost,
    )

_SUBMODULES: frozenset[str] = frozenset({"code_block", "components", "headless", "theme", "tokens"})

_LAZY_ATTRS: dict[str, tuple[str, str]] = {
    "Accordion": (".components", "Accordion"),
    "Alert": (".components", "Alert"),
    "AppShell": (".components", "AppShell"),
    "Avatar": (".components", "Avatar"),
    "Badge": (".components", "Badge"),
    "Button": (".components", "Button"),
    "ButtonGroup": (".components", "ButtonGroup"),
    "Card": (".components", "Card"),
    "Checkbox": (".components", "Checkbox"),
    "Code": (".components", "Code"),
    "Collapse": (".components", "Collapse"),
    "Container": (".components", "Container"),
    "CopyButton": (".components", "CopyButton"),
    "CopyButtonProps": (".components", "CopyButtonProps"),
    "Divider": (".components", "Divider"),
    "DownloadButton": (".components", "DownloadButton"),
    "DownloadButtonProps": (".components", "DownloadButtonProps"),
    "Drawer": (".components", "Drawer"),
    "Dropdown": (".components", "Dropdown"),
    "FileDropzone": (".components", "FileDropzone"),
    "FileDropzoneProps": (".components", "FileDropzoneProps"),
    "FileInput": (".components", "FileInput"),
    "FileInputProps": (".components", "FileInputProps"),
    "FormField": (".components", "FormField"),
    "Grid": (".components", "Grid"),
    "Heading": (".components", "Heading"),
    "IconButton": (".components", "IconButton"),
    "Input": (".components", "Input"),
    "Kbd": (".components", "Kbd"),
    "Modal": (".components", "Modal"),
    "NumberInput": (".components", "NumberInput"),
    "NumberInputProps": (".components", "NumberInputProps"),
    "Progress": (".components", "Progress"),
    "Radio": (".components", "Radio"),
    "RadioGroup": (".components", "RadioGroup"),
    "SegmentedControl": (".components", "SegmentedControl"),
    "SegmentedControlProps": (".components", "SegmentedControlProps"),
    "Select": (".components", "Select"),
    "SelectSlider": (".components", "SelectSlider"),
    "SelectSliderProps": (".components", "SelectSliderProps"),
    "Sidebar": (".components", "Sidebar"),
    "Skeleton": (".components", "Skeleton"),
    "Slider": (".components", "Slider"),
    "SliderProps": (".components", "SliderProps"),
    "Spinner": (".components", "Spinner"),
    "Stack": (".components", "Stack"),
    "Switch": (".components", "Switch"),
    "Tabs": (".components", "Tabs"),
    "Text": (".components", "Text"),
    "Textarea": (".components", "Textarea"),
    "ThemeSwitch": (".components", "ThemeSwitch"),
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
    "Avatar",
    "Badge",
    "Button",
    "ButtonGroup",
    "Card",
    "Checkbox",
    "Code",
    "Collapse",
    "Container",
    "CopyButton",
    "CopyButtonProps",
    "Divider",
    "DownloadButton",
    "DownloadButtonProps",
    "Drawer",
    "Dropdown",
    "FileDropzone",
    "FileDropzoneProps",
    "FileInput",
    "FileInputProps",
    "FormField",
    "Grid",
    "Heading",
    "IconButton",
    "Input",
    "Kbd",
    "Modal",
    "NumberInput",
    "NumberInputProps",
    "Progress",
    "Radio",
    "RadioGroup",
    "SegmentedControl",
    "SegmentedControlProps",
    "Select",
    "SelectSlider",
    "SelectSliderProps",
    "Sidebar",
    "Skeleton",
    "Slider",
    "SliderProps",
    "Spinner",
    "Stack",
    "Switch",
    "Tabs",
    "Text",
    "Textarea",
    "ThemeSwitch",
    "ToastHost",
    "code_block",
    "components",
    "headless",
    "theme",
    "tokens",
]
