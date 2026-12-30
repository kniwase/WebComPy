"""Themed UI primitives composing headless components with token-based styling."""

from __future__ import annotations

import importlib as _importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from webcompy.ui.components._accordion import Accordion
    from webcompy.ui.components._alert import Alert
    from webcompy.ui.components._app_shell import AppShell
    from webcompy.ui.components._area_chart import AreaChart, AreaChartProps
    from webcompy.ui.components._audio_player import AudioPlayer, AudioPlayerProps
    from webcompy.ui.components._avatar import Avatar
    from webcompy.ui.components._badge import Badge
    from webcompy.ui.components._bar_chart import BarChart, BarChartProps
    from webcompy.ui.components._breadcrumb import Breadcrumb, BreadcrumbItem, BreadcrumbProps
    from webcompy.ui.components._button import Button
    from webcompy.ui.components._button_group import ButtonGroup
    from webcompy.ui.components._card import Card
    from webcompy.ui.components._chat_input import ChatInput, ChatInputProps
    from webcompy.ui.components._chat_message import ChatMessage, ChatMessageProps
    from webcompy.ui.components._chat_thread import ChatThread, ChatThreadProps
    from webcompy.ui.components._checkbox import Checkbox
    from webcompy.ui.components._chip import Chip, ChipProps
    from webcompy.ui.components._code import Code
    from webcompy.ui.components._code_input import CodeInput, CodeInputProps
    from webcompy.ui.components._collapse import Collapse
    from webcompy.ui.components._color_input import ColorInput, ColorInputProps
    from webcompy.ui.components._combobox import Combobox, ComboboxOption, ComboboxProps
    from webcompy.ui.components._container import Container
    from webcompy.ui.components._copy_button import CopyButton, CopyButtonProps
    from webcompy.ui.components._data_editor import DataEditor, DataEditorProps, EditorColumnConfig
    from webcompy.ui.components._data_table import ColumnConfig, DataTable, DataTableProps
    from webcompy.ui.components._date_input import DateInput, DateInputProps
    from webcompy.ui.components._date_range_input import DateRangeInput, DateRangeInputProps
    from webcompy.ui.components._date_time_input import DateTimeInput, DateTimeInputProps
    from webcompy.ui.components._divider import Divider
    from webcompy.ui.components._download_button import DownloadButton, DownloadButtonProps
    from webcompy.ui.components._drawer import Drawer
    from webcompy.ui.components._dropdown import Dropdown
    from webcompy.ui.components._empty_state import EmptyState, EmptyStateProps
    from webcompy.ui.components._feedback import Feedback, FeedbackProps
    from webcompy.ui.components._figure import Figure, FigureProps
    from webcompy.ui.components._file_dropzone import FileDropzone, FileDropzoneProps
    from webcompy.ui.components._file_input import FileInput, FileInputProps
    from webcompy.ui.components._form_field import FormField
    from webcompy.ui.components._grid import Grid
    from webcompy.ui.components._heading import Heading
    from webcompy.ui.components._icon_button import IconButton
    from webcompy.ui.components._input import Input
    from webcompy.ui.components._json_viewer import JsonViewer, JsonViewerProps
    from webcompy.ui.components._kbd import Kbd
    from webcompy.ui.components._key_value import KeyValue, KeyValueProps
    from webcompy.ui.components._line_chart import LineChart, LineChartProps
    from webcompy.ui.components._link_button import LinkButton, LinkButtonProps
    from webcompy.ui.components._markdown import Markdown, MarkdownProps
    from webcompy.ui.components._math import Math, MathProps
    from webcompy.ui.components._menu_button import MenuButton, MenuButtonProps, MenuItem
    from webcompy.ui.components._modal import Modal
    from webcompy.ui.components._number_input import NumberInput, NumberInputProps
    from webcompy.ui.components._pagination import Pagination, PaginationProps
    from webcompy.ui.components._parameter_form import (
        ParameterForm,
        ParameterFormController,
        ParameterFormProps,
    )
    from webcompy.ui.components._pills import PillOption, Pills, PillsProps
    from webcompy.ui.components._popover import Popover, PopoverProps
    from webcompy.ui.components._progress import Progress
    from webcompy.ui.components._radio import Radio, RadioGroup
    from webcompy.ui.components._range_slider import RangeSlider, RangeSliderProps
    from webcompy.ui.components._scatter_chart import ScatterChart, ScatterChartProps
    from webcompy.ui.components._segmented_control import SegmentedControl, SegmentedControlProps
    from webcompy.ui.components._select import Select
    from webcompy.ui.components._select_slider import SelectSlider, SelectSliderProps
    from webcompy.ui.components._sidebar import Sidebar
    from webcompy.ui.components._skeleton import Skeleton
    from webcompy.ui.components._slider import Slider, SliderProps
    from webcompy.ui.components._spinner import Spinner
    from webcompy.ui.components._split_pane import SplitPane, SplitPaneProps
    from webcompy.ui.components._stack import Stack
    from webcompy.ui.components._stat import Stat, StatProps
    from webcompy.ui.components._status_box import StatusBox, StatusBoxProps
    from webcompy.ui.components._stepper import Stepper, StepperProps, StepperStep
    from webcompy.ui.components._switch import Switch
    from webcompy.ui.components._tabs import Tabs
    from webcompy.ui.components._text import Text
    from webcompy.ui.components._textarea import Textarea
    from webcompy.ui.components._theme_switch import ThemeSwitch
    from webcompy.ui.components._time_input import TimeInput, TimeInputProps
    from webcompy.ui.components._toast import ToastHost
    from webcompy.ui.components._tooltip import Tooltip, TooltipProps
    from webcompy.ui.components._tree_view import TreeNode, TreeView, TreeViewProps
    from webcompy.ui.components._video_player import MediaTrack, VideoPlayer, VideoPlayerProps
    from webcompy.ui.math import MATH_RENDERER_KEY, MathRenderer

_LAZY_ATTRS: dict[str, tuple[str, str]] = {
    "Accordion": ("._accordion", "Accordion"),
    "Alert": ("._alert", "Alert"),
    "AppShell": ("._app_shell", "AppShell"),
    "AreaChart": ("._area_chart", "AreaChart"),
    "AreaChartProps": ("._area_chart", "AreaChartProps"),
    "AudioPlayer": ("._audio_player", "AudioPlayer"),
    "AudioPlayerProps": ("._audio_player", "AudioPlayerProps"),
    "Avatar": ("._avatar", "Avatar"),
    "Badge": ("._badge", "Badge"),
    "BarChart": ("._bar_chart", "BarChart"),
    "BarChartProps": ("._bar_chart", "BarChartProps"),
    "Breadcrumb": ("._breadcrumb", "Breadcrumb"),
    "BreadcrumbItem": ("._breadcrumb", "BreadcrumbItem"),
    "BreadcrumbProps": ("._breadcrumb", "BreadcrumbProps"),
    "Button": ("._button", "Button"),
    "ButtonGroup": ("._button_group", "ButtonGroup"),
    "Card": ("._card", "Card"),
    "ChatInput": ("._chat_input", "ChatInput"),
    "ChatInputProps": ("._chat_input", "ChatInputProps"),
    "ChatMessage": ("._chat_message", "ChatMessage"),
    "ChatMessageProps": ("._chat_message", "ChatMessageProps"),
    "ChatThread": ("._chat_thread", "ChatThread"),
    "ChatThreadProps": ("._chat_thread", "ChatThreadProps"),
    "Checkbox": ("._checkbox", "Checkbox"),
    "Chip": ("._chip", "Chip"),
    "ChipProps": ("._chip", "ChipProps"),
    "Code": ("._code", "Code"),
    "CodeInput": ("._code_input", "CodeInput"),
    "CodeInputProps": ("._code_input", "CodeInputProps"),
    "Collapse": ("._collapse", "Collapse"),
    "ColorInput": ("._color_input", "ColorInput"),
    "ColorInputProps": ("._color_input", "ColorInputProps"),
    "ColumnConfig": ("._data_table", "ColumnConfig"),
    "Combobox": ("._combobox", "Combobox"),
    "ComboboxOption": ("._combobox", "ComboboxOption"),
    "ComboboxProps": ("._combobox", "ComboboxProps"),
    "Container": ("._container", "Container"),
    "CopyButton": ("._copy_button", "CopyButton"),
    "CopyButtonProps": ("._copy_button", "CopyButtonProps"),
    "DataEditor": ("._data_editor", "DataEditor"),
    "DataEditorProps": ("._data_editor", "DataEditorProps"),
    "DataTable": ("._data_table", "DataTable"),
    "DataTableProps": ("._data_table", "DataTableProps"),
    "DateInput": ("._date_input", "DateInput"),
    "DateInputProps": ("._date_input", "DateInputProps"),
    "DateRangeInput": ("._date_range_input", "DateRangeInput"),
    "DateRangeInputProps": ("._date_range_input", "DateRangeInputProps"),
    "DateTimeInput": ("._date_time_input", "DateTimeInput"),
    "DateTimeInputProps": ("._date_time_input", "DateTimeInputProps"),
    "Divider": ("._divider", "Divider"),
    "DownloadButton": ("._download_button", "DownloadButton"),
    "DownloadButtonProps": ("._download_button", "DownloadButtonProps"),
    "Drawer": ("._drawer", "Drawer"),
    "Dropdown": ("._dropdown", "Dropdown"),
    "EditorColumnConfig": ("._data_editor", "EditorColumnConfig"),
    "EmptyState": ("._empty_state", "EmptyState"),
    "EmptyStateProps": ("._empty_state", "EmptyStateProps"),
    "Feedback": ("._feedback", "Feedback"),
    "FeedbackProps": ("._feedback", "FeedbackProps"),
    "Figure": ("._figure", "Figure"),
    "FigureProps": ("._figure", "FigureProps"),
    "FileDropzone": ("._file_dropzone", "FileDropzone"),
    "FileDropzoneProps": ("._file_dropzone", "FileDropzoneProps"),
    "FileInput": ("._file_input", "FileInput"),
    "FileInputProps": ("._file_input", "FileInputProps"),
    "FormField": ("._form_field", "FormField"),
    "Grid": ("._grid", "Grid"),
    "Heading": ("._heading", "Heading"),
    "IconButton": ("._icon_button", "IconButton"),
    "Input": ("._input", "Input"),
    "JsonViewer": ("._json_viewer", "JsonViewer"),
    "JsonViewerProps": ("._json_viewer", "JsonViewerProps"),
    "Kbd": ("._kbd", "Kbd"),
    "KeyValue": ("._key_value", "KeyValue"),
    "KeyValueProps": ("._key_value", "KeyValueProps"),
    "LineChart": ("._line_chart", "LineChart"),
    "LineChartProps": ("._line_chart", "LineChartProps"),
    "LinkButton": ("._link_button", "LinkButton"),
    "LinkButtonProps": ("._link_button", "LinkButtonProps"),
    "Markdown": ("._markdown", "Markdown"),
    "MarkdownProps": ("._markdown", "MarkdownProps"),
    "MATH_RENDERER_KEY": ("..math", "MATH_RENDERER_KEY"),
    "Math": ("._math", "Math"),
    "MathProps": ("._math", "MathProps"),
    "MathRenderer": ("..math", "MathRenderer"),
    "MediaTrack": ("._video_player", "MediaTrack"),
    "MenuButton": ("._menu_button", "MenuButton"),
    "MenuButtonProps": ("._menu_button", "MenuButtonProps"),
    "MenuItem": ("._menu_button", "MenuItem"),
    "Modal": ("._modal", "Modal"),
    "NumberInput": ("._number_input", "NumberInput"),
    "NumberInputProps": ("._number_input", "NumberInputProps"),
    "Pagination": ("._pagination", "Pagination"),
    "PaginationProps": ("._pagination", "PaginationProps"),
    "ParameterForm": ("._parameter_form", "ParameterForm"),
    "ParameterFormController": ("._parameter_form", "ParameterFormController"),
    "ParameterFormProps": ("._parameter_form", "ParameterFormProps"),
    "PillOption": ("._pills", "PillOption"),
    "Pills": ("._pills", "Pills"),
    "PillsProps": ("._pills", "PillsProps"),
    "Popover": ("._popover", "Popover"),
    "PopoverProps": ("._popover", "PopoverProps"),
    "Progress": ("._progress", "Progress"),
    "Radio": ("._radio", "Radio"),
    "RadioGroup": ("._radio", "RadioGroup"),
    "RangeSlider": ("._range_slider", "RangeSlider"),
    "RangeSliderProps": ("._range_slider", "RangeSliderProps"),
    "ScatterChart": ("._scatter_chart", "ScatterChart"),
    "ScatterChartProps": ("._scatter_chart", "ScatterChartProps"),
    "SegmentedControl": ("._segmented_control", "SegmentedControl"),
    "SegmentedControlProps": ("._segmented_control", "SegmentedControlProps"),
    "Select": ("._select", "Select"),
    "SelectSlider": ("._select_slider", "SelectSlider"),
    "SelectSliderProps": ("._select_slider", "SelectSliderProps"),
    "Sidebar": ("._sidebar", "Sidebar"),
    "Skeleton": ("._skeleton", "Skeleton"),
    "Slider": ("._slider", "Slider"),
    "SliderProps": ("._slider", "SliderProps"),
    "Spinner": ("._spinner", "Spinner"),
    "SplitPane": ("._split_pane", "SplitPane"),
    "SplitPaneProps": ("._split_pane", "SplitPaneProps"),
    "Stack": ("._stack", "Stack"),
    "Stat": ("._stat", "Stat"),
    "StatProps": ("._stat", "StatProps"),
    "StatusBox": ("._status_box", "StatusBox"),
    "StatusBoxProps": ("._status_box", "StatusBoxProps"),
    "Stepper": ("._stepper", "Stepper"),
    "StepperProps": ("._stepper", "StepperProps"),
    "StepperStep": ("._stepper", "StepperStep"),
    "Switch": ("._switch", "Switch"),
    "Tabs": ("._tabs", "Tabs"),
    "Text": ("._text", "Text"),
    "Textarea": ("._textarea", "Textarea"),
    "ThemeSwitch": ("._theme_switch", "ThemeSwitch"),
    "TimeInput": ("._time_input", "TimeInput"),
    "TimeInputProps": ("._time_input", "TimeInputProps"),
    "ToastHost": ("._toast", "ToastHost"),
    "Tooltip": ("._tooltip", "Tooltip"),
    "TooltipProps": ("._tooltip", "TooltipProps"),
    "TreeNode": ("._tree_view", "TreeNode"),
    "TreeView": ("._tree_view", "TreeView"),
    "TreeViewProps": ("._tree_view", "TreeViewProps"),
    "VideoPlayer": ("._video_player", "VideoPlayer"),
    "VideoPlayerProps": ("._video_player", "VideoPlayerProps"),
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
    "MATH_RENDERER_KEY",
    "Accordion",
    "Alert",
    "AppShell",
    "AreaChart",
    "AreaChartProps",
    "AudioPlayer",
    "AudioPlayerProps",
    "Avatar",
    "Badge",
    "BarChart",
    "BarChartProps",
    "Breadcrumb",
    "BreadcrumbItem",
    "BreadcrumbProps",
    "Button",
    "ButtonGroup",
    "Card",
    "ChatInput",
    "ChatInputProps",
    "ChatMessage",
    "ChatMessageProps",
    "ChatThread",
    "ChatThreadProps",
    "Checkbox",
    "Chip",
    "ChipProps",
    "Code",
    "CodeInput",
    "CodeInputProps",
    "Collapse",
    "ColorInput",
    "ColorInputProps",
    "ColumnConfig",
    "Combobox",
    "ComboboxOption",
    "ComboboxProps",
    "Container",
    "CopyButton",
    "CopyButtonProps",
    "DataEditor",
    "DataEditorProps",
    "DataTable",
    "DataTableProps",
    "DateInput",
    "DateInputProps",
    "DateRangeInput",
    "DateRangeInputProps",
    "DateTimeInput",
    "DateTimeInputProps",
    "Divider",
    "DownloadButton",
    "DownloadButtonProps",
    "Drawer",
    "Dropdown",
    "EditorColumnConfig",
    "EmptyState",
    "EmptyStateProps",
    "Feedback",
    "FeedbackProps",
    "Figure",
    "FigureProps",
    "FileDropzone",
    "FileDropzoneProps",
    "FileInput",
    "FileInputProps",
    "FormField",
    "Grid",
    "Heading",
    "IconButton",
    "Input",
    "JsonViewer",
    "JsonViewerProps",
    "Kbd",
    "KeyValue",
    "KeyValueProps",
    "LineChart",
    "LineChartProps",
    "LinkButton",
    "LinkButtonProps",
    "Markdown",
    "MarkdownProps",
    "Math",
    "MathProps",
    "MathRenderer",
    "MediaTrack",
    "MenuButton",
    "MenuButtonProps",
    "MenuItem",
    "Modal",
    "NumberInput",
    "NumberInputProps",
    "Pagination",
    "PaginationProps",
    "ParameterForm",
    "ParameterFormController",
    "ParameterFormProps",
    "PillOption",
    "Pills",
    "PillsProps",
    "Popover",
    "PopoverProps",
    "Progress",
    "Radio",
    "RadioGroup",
    "RangeSlider",
    "RangeSliderProps",
    "ScatterChart",
    "ScatterChartProps",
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
    "SplitPane",
    "SplitPaneProps",
    "Stack",
    "Stat",
    "StatProps",
    "StatusBox",
    "StatusBoxProps",
    "Stepper",
    "StepperProps",
    "StepperStep",
    "Switch",
    "Tabs",
    "Text",
    "Textarea",
    "ThemeSwitch",
    "TimeInput",
    "TimeInputProps",
    "ToastHost",
    "Tooltip",
    "TooltipProps",
    "TreeNode",
    "TreeView",
    "TreeViewProps",
    "VideoPlayer",
    "VideoPlayerProps",
]
