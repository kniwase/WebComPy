---
title: UI & Theme API
description: API reference for webcompy.ui components, headless primitives, theme management, styles, and code blocks.
---

# UI & Theme API

<!-- author:start:intro -->
API reference for `webcompy.ui`: themed components (`webcompy.ui.components`), accessible headless primitives (`webcompy.ui.headless`), theme state and composables (`webcompy.ui.theme`, `webcompy.ui.composables`), stylesheet helpers (`webcompy.ui._styles`), and code block lexers (`webcompy.ui.code_block`).
<!-- author:end:intro -->

<!-- generated:start -->

## Themed Components

### components.Accordion

```python
def Accordion(context: ComponentContext[ThemedAccordionProps]) -> Any
```

Key: `webcompy.ui.components._accordion:Accordion` · Exports: `from webcompy.ui import Accordion`, `from webcompy.ui.components import Accordion`

Render a themed accordion.

Composes the headless `Accordion` and forwards the themed Collapse class hooks and default transition class set to every item, so items share the collapse visuals (bordered sections, animated natural-height expansion). Behavior, the open policy, and accessibility come from the headless component; user classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the `items`, `single_open`, `on_toggle`, and `cls` props.

**Returns:** The rendered themed accordion element.

### components.Alert

```python
def Alert(context: ComponentContext[ThemedAlertProps]) -> Any
```

Key: `webcompy.ui.components._alert:Alert` · Exports: `from webcompy.ui import Alert`, `from webcompy.ui.components import Alert`

Render a themed inline alert.

Composes the headless `Alert` and supplies the default `webcompy-alert` classes with a `webcompy-alert--{variant}` modifier whose rules live in the shipped primitives stylesheet. Role mapping, dismissal, and accessibility come from the headless component; user classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the `variant`, `dismissable`, `on_dismiss`, `dismiss_label`, and class pass-through props, plus the message in the `default` slot.

**Returns:** The rendered themed alert element.

### components.AppShell

```python
def AppShell(context: ComponentContext[ThemedAppShellProps]) -> Any
```

Key: `webcompy.ui.components._app_shell:AppShell` · Exports: `from webcompy.ui import AppShell`, `from webcompy.ui.components import AppShell`

Render a themed application shell arranging header, sidebar, and main regions.

Composes the headless `AppShell` with the default `webcompy-app-shell` class hooks whose grid rules live in the layout stylesheet; absent slots are omitted entirely by the headless component. User classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the region class pass-through props and the `header` / `sidebar` / `main` slots.

**Returns:** The rendered themed app shell element.

### components.AreaChart

```python
def AreaChart(context: ComponentContext[ThemedAreaChartProps]) -> Any
```

Key: `webcompy.ui.components._area_chart:AreaChart` · Exports: `from webcompy.ui import AreaChart`, `from webcompy.ui.components import AreaChart`

Render a themed responsive SVG area chart.

Composes the headless `AreaChart` with the default `webcompy-area-chart` classes whose token-based rules live in the shipped primitives stylesheet, mapping wrapped series indices to chart color tokens on fill and stroke paths; user classes are appended after the themed defaults. Row normalization, zero-anchored domains, and query state precedence follow the headless component contract. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chart data props plus the `title`, `aria_label`, `legend`, `cls`, `cls_svg`, `cls_legend`, and `cls_tooltip` props.

**Returns:** The rendered themed area chart element.

### components.AudioPlayer

```python
def AudioPlayer(context: ComponentContext[ThemedAudioPlayerProps]) -> Any
```

Key: `webcompy.ui.components._audio_player:AudioPlayer` · Exports: `from webcompy.ui import AudioPlayer`, `from webcompy.ui.components import AudioPlayer`

Render a styled native audio player.

Composes the headless `AudioPlayer` with the `webcompy-audio-player` class placed before any user `cls` value. URL validation, blob URL lifecycle, playback attributes, and downloads follow the headless component contract. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the audio player props.

**Returns:** The rendered themed audio player element.

### components.Avatar

```python
def Avatar(context: ComponentContext[ThemedAvatarProps]) -> Any
```

Key: `webcompy.ui.components._avatar:Avatar` · Exports: `from webcompy.ui import Avatar`, `from webcompy.ui.components import Avatar`

Render a themed avatar image or deterministic initials fallback.

Composes the headless `Avatar` with the default `webcompy-avatar` class. User classes are appended after the themed defaults, with `cls_img` targeting the image and `cls_fallback` targeting the initials fallback.

**Args:**

- `context`: Component context carrying the `src`, `name`, `alt`, and `size` props plus the `cls`, `cls_img`, and `cls_fallback` class pass-through props.

**Returns:** The rendered themed avatar element.

### components.Badge

```python
def Badge(context: ComponentContext[ThemedBadgeProps]) -> Any
```

Key: `webcompy.ui.components._badge:Badge` · Exports: `from webcompy.ui import Badge`, `from webcompy.ui.components import Badge`

Render a themed status badge.

Composes the headless `Badge` with the default `webcompy-badge` class plus a `webcompy-badge--{variant}` modifier consuming design tokens. User classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the `variant` and `cls` props, plus the label in the `default` slot.

**Returns:** The rendered themed badge element.

### components.BarChart

```python
def BarChart(context: ComponentContext[ThemedBarChartProps]) -> Any
```

Key: `webcompy.ui.components._bar_chart:BarChart` · Exports: `from webcompy.ui import BarChart`, `from webcompy.ui.components import BarChart`

Render a themed responsive SVG bar chart.

Composes the headless `BarChart` with the default `webcompy-bar-chart` classes whose token-based rules live in the shipped primitives stylesheet, mapping wrapped series indices to chart color tokens; user classes are appended after the themed defaults. Row normalization, categorical slots, zero-anchored domains, and query state precedence follow the headless component contract. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chart data props plus the `title`, `aria_label`, `legend`, `cls`, `cls_svg`, `cls_legend`, and `cls_tooltip` props.

**Returns:** The rendered themed bar chart element.

### components.Breadcrumb

```python
def Breadcrumb(context: ComponentContext[ThemedBreadcrumbProps]) -> Any
```

Key: `webcompy.ui.components._breadcrumb:Breadcrumb` · Exports: `from webcompy.ui import Breadcrumb`, `from webcompy.ui.components import Breadcrumb`

Render a themed semantic trail composing the headless breadcrumb.

Safe links, the final `aria-current` item, and decorative separators follow the headless component contract, with token-based default classes supplied by the themed layer. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the breadcrumb props plus the `cls`, `cls_list`, `cls_item`, `cls_link`, `cls_current`, and `cls_separator` props.

**Returns:** The rendered themed breadcrumb element.

### components.BreadcrumbItem

```python
class BreadcrumbItem(TypedDict, total=False)
```

Key: `webcompy.ui.components._breadcrumb:BreadcrumbItem` · Exports: `from webcompy.ui import BreadcrumbItem`, `from webcompy.ui.components import BreadcrumbItem`

One item entry accepted by the themed `Breadcrumb` component.

### components.Button

```python
def Button(context: ComponentContext[ThemedButtonProps]) -> Any
```

Key: `webcompy.ui.components._button:Button` · Exports: `from webcompy.ui import Button`, `from webcompy.ui.components import Button`

Render a themed button with type, variant, size, and state props.

Composes the headless `Button` with the default `webcompy-button` class plus variant and size modifiers. User classes are appended after the themed defaults. The `type` prop defaults to `button`; `disabled` and `loading` accept a plain boolean or a signal-like object and are forwarded to the headless component unchanged. The `default` slot supplies the button content.

**Args:**

- `context`: Component context carrying the button props plus the `cls` prop and the `default` slot.

**Returns:** The rendered themed button element.

**Raises:**

- `ValueError`: If `type`, `variant`, or `size` is not a supported value.

### components.ButtonGroup

```python
def ButtonGroup(context: ComponentContext[ThemedButtonGroupProps]) -> Any
```

Key: `webcompy.ui.components._button_group:ButtonGroup` · Exports: `from webcompy.ui import ButtonGroup`, `from webcompy.ui.components import ButtonGroup`

Render a themed group wrapping related buttons.

Composes the headless `ButtonGroup` with the default `webcompy-button-group` class. User classes are appended after the themed defaults. The `aria_label` prop supplies the accessible name for the group when provided, and the `default` slot supplies the grouped buttons.

**Args:**

- `context`: Component context carrying the `aria_label` and `cls` props plus the `default` slot.

**Returns:** The rendered themed button group element.

### components.Card

```python
def Card(context: ComponentContext[ThemedCardProps]) -> Any
```

Key: `webcompy.ui.components._card:Card` · Exports: `from webcompy.ui import Card`, `from webcompy.ui.components import Card`

Render a themed structural card.

Composes the headless `Card` with the default `webcompy-card` and region classes (header/body/footer) whose token-based rules live in the shipped primitives stylesheet. Region rendering and slot wiring come from the headless component; user classes are appended after the themed defaults so user rules win at equal specificity.

**Args:**

- `context`: Component context carrying the region class pass-through props and the `header` / `default` / `footer` slots.

**Returns:** The rendered themed card element.

### components.ChatInput

```python
def ChatInput(context: ComponentContext[ThemedChatInputProps]) -> Any
```

Key: `webcompy.ui.components._chat_input:ChatInput` · Exports: `from webcompy.ui import ChatInput`, `from webcompy.ui.components import ChatInput`

Render a themed conversational message composer.

Composes the headless `ChatInput` component with token-based default classes. Enter-to-send, IME, auto-grow, and Stop-toggle behavior follows the headless component contract. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chat input props plus the `cls`, `cls_textarea`, `cls_actions`, `cls_submit`, and `cls_stop` props.

**Returns:** The rendered themed chat input element.

### components.ChatMessage

```python
def ChatMessage(context: ComponentContext[ThemedChatMessageProps]) -> Any
```

Key: `webcompy.ui.components._chat_message:ChatMessage` · Exports: `from webcompy.ui import ChatMessage`, `from webcompy.ui.components import ChatMessage`

Render a themed role-scoped conversational message bubble.

Composes the headless `ChatMessage` component with token-based default classes. When Markdown rendering is requested without slot content, the themed Markdown component renders the content so prose styling applies. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chat message props plus the `cls`, `cls_avatar`, `cls_body`, `cls_header`, `cls_content`, `cls_timestamp`, and `cls_streaming` props.

**Returns:** The rendered themed chat message element.

### components.ChatThread

```python
def ChatThread(context: ComponentContext[ThemedChatThreadProps]) -> Any
```

Key: `webcompy.ui.components._chat_thread:ChatThread` · Exports: `from webcompy.ui import ChatThread`, `from webcompy.ui.components import ChatThread`

Render a themed scrolling log region holding conversational messages.

Composes the headless `ChatThread` component with token-based default classes and forwards the default slot. Auto-scroll, pin tracking, and teardown follow the headless component contract. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chat thread props plus the `cls`, `cls_list`, and `cls_jump_button` props.

**Returns:** The rendered themed chat thread element.

### components.Checkbox

```python
def Checkbox(context: ComponentContext[CheckboxProps]) -> Any
```

Key: `webcompy.ui.components._checkbox:Checkbox` · Exports: `from webcompy.ui import Checkbox`, `from webcompy.ui.components import Checkbox`

Render a themed checkbox.

Composes the headless `Checkbox` and supplies token-based default classes for the root and its parts; behavior and accessibility wiring are inherited.

**Args:**

- `context`: Component context with the checkbox props.

**Returns:** The themed checkbox element.

### components.Chip

```python
def Chip(context: ComponentContext[ThemedChipProps]) -> Any
```

Key: `webcompy.ui.components._chip:Chip` · Exports: `from webcompy.ui import Chip`, `from webcompy.ui.components import Chip`

Render a themed tag label with an optional dismiss button.

Composes the headless `Chip` with the default `webcompy-chip` classes whose token-based rules live in the shipped primitives stylesheet. Label rendering, dismiss behaviour, and disabled handling follow the headless component contract; user classes are appended after the themed defaults. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chip props plus the `cls`, `cls_label`, and `cls_remove` props.

**Returns:** The rendered themed chip element.

### components.Code

```python
def Code(context: ComponentContext[ThemedCodeProps]) -> Any
```

Key: `webcompy.ui.components._code:Code` · Exports: `from webcompy.ui import Code`, `from webcompy.ui.components import Code`

Render themed inline code content.

Composes the headless `Code` with the default `webcompy-code` class. User classes are appended after the themed defaults. The `default` slot supplies the inline code content.

**Args:**

- `context`: Component context carrying the `cls` prop plus the `default` slot.

**Returns:** The rendered themed code element.

### components.CodeInput

```python
def CodeInput(context: ComponentContext[ThemedCodeInputProps]) -> Any
```

Key: `webcompy.ui.components._code_input:CodeInput` · Exports: `from webcompy.ui import CodeInput`, `from webcompy.ui.components import CodeInput`

Render a themed monospace editor composing the headless code input.

Line-number gutter counts, Tab indentation, and Escape focus escape follow the headless component contract, with token-based default classes supplied by the themed layer. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the code input props plus the `cls`, `cls_gutter`, `cls_line_number`, `cls_textarea`, and `cls_language` props.

**Returns:** The rendered themed code input element.

### components.Collapse

```python
def Collapse(context: ComponentContext[ThemedCollapseProps]) -> Any
```

Key: `webcompy.ui.components._collapse:Collapse` · Exports: `from webcompy.ui import Collapse`, `from webcompy.ui.components import Collapse`

Render a themed collapsible disclosure.

Composes the headless `Collapse` with the default `webcompy-collapse` transition class set. The expand/collapse animation uses the grid-template-rows technique (`0fr` to `1fr` on the content element with direct children clamped to `min-height: 0`), which animates to natural content height without any JS measurement; headless users can substitute their own technique through `transition_name`. Pass `animated=False` for instant expansion. Behavior and accessibility are inherited from the headless component; user classes are appended after the themed defaults so user rules win at equal specificity. The `open` prop accepts a signal-like object as well as a plain boolean (forwarded to the headless component unchanged).

**Args:**

- `context`: Component context carrying the `open`, `on_toggle`, `animated`, and class pass-through props, plus the `trigger` and `default` slots.

**Returns:** The rendered themed collapse element.

### components.ColorInput

```python
def ColorInput(context: ComponentContext[ThemedColorInputProps]) -> Any
```

Key: `webcompy.ui.components._color_input:ColorInput` · Exports: `from webcompy.ui import ColorInput`, `from webcompy.ui.components import ColorInput`

Render a themed color input composing the headless `ColorInput`.

Composes the headless `ColorInput` with the default `webcompy-color-input` class and color/text input classes. User classes are appended after the themed defaults. Hex normalization, rejection of shorthand and invalid values, two-input synchronization, and the canonical touched-and-invalid state follow the headless component contract.

**Args:**

- `context`: Component context carrying the color-input props plus the `cls`, `cls_color`, and `cls_text` props.

**Returns:** The rendered themed color-input element.

### components.Combobox

```python
def Combobox(context: ComponentContext[ThemedComboboxProps]) -> Any
```

Key: `webcompy.ui.components._combobox:Combobox` · Exports: `from webcompy.ui import Combobox`, `from webcompy.ui.components import Combobox`

Render a themed combobox composing the headless combobox.

Search filtering, keyboard navigation, overlay anchoring, and chip removal follow the headless component contract, with token-based default classes supplied by the themed layer. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the combobox props plus the `cls`, `cls_control`, `cls_input`, `cls_chips`, `cls_chip`, `cls_listbox`, `cls_option`, and `cls_empty` props.

**Returns:** The rendered themed combobox element.

### components.ComboboxOption

```python
class ComboboxOption(TypedDict, total=False)
```

Key: `webcompy.ui.components._combobox:ComboboxOption` · Exports: `from webcompy.ui import ComboboxOption`, `from webcompy.ui.components import ComboboxOption`

Props accepted by one themed `Combobox` option entry.

### components.Container

```python
def Container(context: ComponentContext[ThemedContainerProps]) -> Any
```

Key: `webcompy.ui.components._container:Container` · Exports: `from webcompy.ui import Container`, `from webcompy.ui.components import Container`

Render a themed content container constrained to a size preset.

Composes the headless `Container` with the default `webcompy-container` class plus a `webcompy-container--{size}` modifier whose max-width rules live in the layout stylesheet. User classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the `size` and class pass-through props plus the `default` slot.

**Returns:** The rendered themed container element.

**Raises:**

- `ValueError`: If `size` is not a supported preset.

### components.CopyButton

```python
def CopyButton(context: ComponentContext[ThemedCopyButtonProps]) -> Any
```

Key: `webcompy.ui.components._copy_button:CopyButton` · Exports: `from webcompy.ui import CopyButton`, `from webcompy.ui.components import CopyButton`

Render a themed button that copies text via the clipboard port.

Composes the headless `CopyButton` with the default `webcompy-copy-button` class and status class. User classes are appended after the themed defaults. Click activation, state transitions, reset behaviour, and the accessible status announcement follow the headless component contract. The `default` slot supplies the button label.

**Args:**

- `context`: Component context carrying the copy props plus the `cls` and `cls_status` props and the `default` slot.

**Returns:** The rendered themed copy button element.

### components.DataEditor

```python
def DataEditor(context: ComponentContext[ThemedDataEditorProps]) -> Any
```

Key: `webcompy.ui.components._data_editor:DataEditor` · Exports: `from webcompy.ui import DataEditor`, `from webcompy.ui.components import DataEditor`

Render a themed editable data grid composing the headless editor.

Composes the headless `DataEditor` with the default `webcompy-data-editor` classes. Inline editing, query states, column inference, dynamic rows, and diff reporting follow the headless component contract; user classes are appended after the themed defaults. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the data editor props plus the `cls`, `cls_table`, `cls_row`, `cls_cell`, and `cls_actions` props.

**Returns:** The rendered themed data editor element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### components.DataTable

```python
def DataTable(context: ComponentContext[ThemedDataTableProps]) -> Any
```

Key: `webcompy.ui.components._data_table:DataTable` · Exports: `from webcompy.ui import DataTable`, `from webcompy.ui.components import DataTable`

Render a themed data table with filtering, sorting, and pagination.

Composes the headless `DataTable` with the default `webcompy-data-table` classes whose token-based rules live in the shipped primitives stylesheet, including themed styling for the footer pagination. Row normalization, query states, the filter-sort-paginate pipeline, controlled/manual modes, selection, and CSV or custom export follow the headless component contract; user classes are appended after the themed defaults. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the data table props plus the `cls` and `cls_*` part props.

**Returns:** The rendered themed data table element.

### components.DateInput

```python
def DateInput(context: ComponentContext[ThemedDateInputProps]) -> Any
```

Key: `webcompy.ui.components._date_input:DateInput` · Exports: `from webcompy.ui import DateInput`, `from webcompy.ui.components import DateInput`

Render a themed date input composing the headless `DateInput`.

Composes the headless `DateInput` with the default `webcompy-date-input` class and input class. User classes are appended after the themed defaults. Calendar validation, `min`/`max` bounds, empty clearing, and the canonical touched-and-invalid state follow the headless component contract.

**Args:**

- `context`: Component context carrying the date-input props plus the `cls` and `cls_input` props.

**Returns:** The rendered themed date-input element.

### components.DateRangeInput

```python
def DateRangeInput(context: ComponentContext[ThemedDateRangeInputProps]) -> Any
```

Key: `webcompy.ui.components._date_range_input:DateRangeInput` · Exports: `from webcompy.ui import DateRangeInput`, `from webcompy.ui.components import DateRangeInput`

Render a themed date range composing the headless `DateRangeInput`.

Composes the headless `DateRangeInput` with the default `webcompy-date-range-input` class and start/end input classes. User classes are appended after the themed defaults. Range ordering, calendar validation, `min`/`max` bounds, empty endpoints, and the canonical touched-and-invalid state follow the headless component contract.

**Args:**

- `context`: Component context carrying the date-range props plus the `cls`, `cls_start`, and `cls_end` props.

**Returns:** The rendered themed date-range-input element.

### components.DateTimeInput

```python
def DateTimeInput(context: ComponentContext[ThemedDateTimeInputProps]) -> Any
```

Key: `webcompy.ui.components._date_time_input:DateTimeInput` · Exports: `from webcompy.ui import DateTimeInput`, `from webcompy.ui.components import DateTimeInput`

Render a themed datetime input composing the headless `DateTimeInput`.

Composes the headless `DateTimeInput` with the default `webcompy-date-time-input` classes. User classes are appended after the themed defaults. Naive local ISO validation, bounds, precision preservation, and the canonical touched-and-invalid state follow the headless component contract.

**Args:**

- `context`: Component context carrying the datetime-input props plus the `cls` and `cls_input` props.

**Returns:** The rendered themed datetime-input element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### components.Divider

```python
def Divider(context: ComponentContext[ThemedDividerProps]) -> Any
```

Key: `webcompy.ui.components._divider:Divider` · Exports: `from webcompy.ui import Divider`, `from webcompy.ui.components import Divider`

Render a themed separator dividing content into groups.

Composes the headless `Divider` with the default `webcompy-divider` class plus a `webcompy-divider--{orientation}` modifier whose border rules live in the layout stylesheet. User classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the `orientation` and class pass-through props.

**Returns:** The rendered themed divider element.

**Raises:**

- `ValueError`: If `orientation` is not `horizontal` or `vertical`.

### components.DownloadButton

```python
def DownloadButton(context: ComponentContext[ThemedDownloadButtonProps]) -> Any
```

Key: `webcompy.ui.components._download_button:DownloadButton` · Exports: `from webcompy.ui import DownloadButton`, `from webcompy.ui.components import DownloadButton`

Render a themed button that downloads a payload on click.

Composes the headless `DownloadButton` with the default `webcompy-download-button` class and label class. User classes are appended after the themed defaults. Callable evaluation, MIME type defaults, and dispatch follow the headless component contract. The `default` slot supplies the button label.

**Args:**

- `context`: Component context carrying the download props plus the `cls` and `cls_label` props and the `default` slot.

**Returns:** The rendered themed download button element.

**Raises:**

- `ValueError`: If `filename` is missing or blank.

### components.Drawer

```python
def Drawer(context: ComponentContext[DrawerProps]) -> Any
```

Key: `webcompy.ui.components._drawer:Drawer` · Exports: `from webcompy.ui import Drawer`, `from webcompy.ui.components import Drawer`

Render a themed drawer.

**Args:**

- `context`: Component context with drawer props.

**Returns:** The themed drawer element.

### components.Dropdown

```python
def Dropdown(context: ComponentContext[DropdownProps]) -> Any
```

Key: `webcompy.ui.components._dropdown:Dropdown` · Exports: `from webcompy.ui import Dropdown`, `from webcompy.ui.components import Dropdown`

Render a themed dropdown.

The menu is anchored to the trigger by default: the framework measures the trigger position while open and keeps the menu pinned below it across scroll and resize. Pass `positioning="none"` to control the menu position entirely through consumer CSS, and `align="end"` to right-align the menu to the trigger's end edge.

**Args:**

- `context`: Component context with dropdown props and slots.

**Returns:** The themed dropdown element.

### components.EmptyState

```python
def EmptyState(context: ComponentContext[ThemedEmptyStateProps]) -> Any
```

Key: `webcompy.ui.components._empty_state:EmptyState` · Exports: `from webcompy.ui import EmptyState`, `from webcompy.ui.components import EmptyState`

Render a themed empty-state placeholder with icon, text, and action areas.

Composes the headless `EmptyState` with the default `webcompy-empty-state` classes whose token-based rules live in the shipped primitives stylesheet. Slot rendering and the title/description prop fallbacks follow the headless component contract; user classes are appended after the themed defaults. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the empty-state props plus the `cls`, `cls_icon`, `cls_title`, `cls_description`, and `cls_action` props and the `icon`, `title`, `description`, and `action` slots.

**Returns:** The rendered themed empty-state element.

### components.Feedback

```python
def Feedback(context: ComponentContext[ThemedFeedbackProps]) -> Any
```

Key: `webcompy.ui.components._feedback:Feedback` · Exports: `from webcompy.ui import Feedback`, `from webcompy.ui.components import Feedback`

Render a themed feedback rating control composing the headless `Feedback`.

Composes the headless `Feedback` with the default `webcompy-feedback` classes. Rating variants, keyboard navigation, and validation follow the headless component contract; user classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the feedback props plus the `cls` and `cls_option` props.

**Returns:** The rendered themed feedback element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### components.Figure

```python
def Figure(context: ComponentContext[ThemedFigureProps]) -> Any
```

Key: `webcompy.ui.components._figure:Figure` · Exports: `from webcompy.ui import Figure`, `from webcompy.ui.components import Figure`

Render a themed image from bytes or a URL inside a figure element.

Composes the headless `Figure` with the `webcompy-figure` class family placed before any user `cls` or `cls_*` values. Image rendering, blob URL lifecycle, loading overlay, zoom modal, and downloads follow the headless component contract. The `caption` slot is forwarded to the headless component. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the figure props and the optional `caption` slot.

**Returns:** The rendered themed figure element.

### components.FileDropzone

```python
def FileDropzone(context: ComponentContext[FileDropzoneProps]) -> Any
```

Key: `webcompy.ui.components._file_dropzone:FileDropzone` · Exports: `from webcompy.ui import FileDropzone`, `from webcompy.ui.components import FileDropzone`

Render a themed file dropzone control.

Composes the headless `FileDropzone` and supplies token-based default classes; all drag-depth tracking, `has_file_payload` filtering, `accept` matching, User Activation preservation, reset, and accessibility behavior is inherited from the headless component. User class props are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the dropzone props and optional default slot content.

**Returns:** The rendered themed file dropzone element.

### components.FileDropzoneProps

```python
class FileDropzoneProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._file_dropzone:FileDropzoneProps` · Exports: `from webcompy.ui import FileDropzoneProps`, `from webcompy.ui.components import FileDropzoneProps`

Props for the themed `FileDropzone` component.

### components.FileInput

```python
def FileInput(context: ComponentContext[FileInputProps]) -> Any
```

Key: `webcompy.ui.components._file_input:FileInput` · Exports: `from webcompy.ui import FileInput`, `from webcompy.ui.components import FileInput`

Render a themed file input control.

Composes the headless `FileInput` and supplies token-based default classes; all binding, User Activation, `accept` filtering, reset, and accessibility behavior is inherited from the headless component. User class props are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the file input props.

**Returns:** The rendered themed file input element.

### components.FileInputProps

```python
class FileInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._file_input:FileInputProps` · Exports: `from webcompy.ui import FileInputProps`, `from webcompy.ui.components import FileInputProps`

Props for the themed `FileInput` component.

### components.FormField

```python
def FormField(context: ComponentContext[FormFieldProps]) -> Any
```

Key: `webcompy.ui.components._form_field:FormField` · Exports: `from webcompy.ui import FormField`, `from webcompy.ui.components import FormField`

Render a themed form field wrapper.

Composes the headless `FormField` and supplies token-based default classes for the label, control wrapper, and error region; the error gating behavior is inherited. Because slot content evaluates eagerly in this wrapper's pass, the association ids are generated here from the instance's transfer id, provided to the DI scope for the duration of this render pass only (siblings rendered afterwards never observe them), and forwarded to the headless wrapper as `control_id` / `error_id` props so caption, control, and error region agree.

**Args:**

- `context`: Component context with the field props and the control slot content.

**Returns:** The themed form field element.

### components.Grid

```python
def Grid(context: ComponentContext[ThemedGridProps]) -> Any
```

Key: `webcompy.ui.components._grid:Grid` · Exports: `from webcompy.ui import Grid`, `from webcompy.ui.components import Grid`

Render a themed grid arranging its children into a column layout.

Composes the headless `Grid` with the default `webcompy-grid` class whose column/gap rules live in the layout stylesheet. `columns` and `gap` are forwarded so the headless layer exposes them via `data-*` attributes and inline custom properties. User classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the `columns`, `gap`, and class pass-through props plus the `default` slot.

**Returns:** The rendered themed grid element.

**Raises:**

- `ValueError`: If `columns` is not a positive integer.

### components.Heading

```python
def Heading(context: ComponentContext[ThemedHeadingProps]) -> Any
```

Key: `webcompy.ui.components._heading:Heading` · Exports: `from webcompy.ui import Heading`, `from webcompy.ui.components import Heading`

Render a themed semantic heading element for the requested `level`.

Composes the headless `Heading` with the default `webcompy-heading` class. User classes are appended after the themed defaults. The `default` slot supplies the heading content.

**Args:**

- `context`: Component context carrying the `level` and `cls` props plus the `default` slot.

**Returns:** The rendered themed heading element.

**Raises:**

- `ValueError`: If `level` is not an integer in the range 1 to 6.

### components.IconButton

```python
def IconButton(context: ComponentContext[ThemedIconButtonProps]) -> Any
```

Key: `webcompy.ui.components._icon_button:IconButton` · Exports: `from webcompy.ui import IconButton`, `from webcompy.ui.components import IconButton`

Render a themed icon-only button labelled via `aria_label`.

Composes the headless `IconButton` with the default `webcompy-icon-button` class plus variant and size modifiers. User classes are appended after the themed defaults. The `type` prop defaults to `button`; `disabled` and `loading` accept a plain boolean or a signal-like object and are forwarded to the headless component unchanged. The `aria_label` prop must be a non-blank string. The `icon` slot supplies the icon content and the `default` slot supplies any additional content.

**Args:**

- `context`: Component context carrying the button props plus the `aria_label` and `cls` props and the `icon` and `default` slots.

**Returns:** The rendered themed icon button element.

**Raises:**

- `ValueError`: If `aria_label` is missing or blank, or if `type`, `variant`, or `size` is not a supported value.

### components.Input

```python
def Input(context: ComponentContext[InputProps]) -> Any
```

Key: `webcompy.ui.components._input:Input` · Exports: `from webcompy.ui import Input`, `from webcompy.ui.components import Input`

Render a themed text input.

Composes the headless `Input` and supplies token-based default classes; all binding, state, and accessibility behavior is inherited from the headless component. The `min`, `max`, and `step` props are forwarded whenever they are not `None`, and a bound numeric zero renders as `"0"` or `"0.0"`. The user `cls` is appended after the themed default so user rules win at equal specificity.

**Args:**

- `context`: Component context with the input props.

**Returns:** The themed input element.

### components.JsonViewer

```python
def JsonViewer(context: ComponentContext[ThemedJsonViewerProps]) -> Any
```

Key: `webcompy.ui.components._json_viewer:JsonViewer` · Exports: `from webcompy.ui import JsonViewer`, `from webcompy.ui.components import JsonViewer`

Render a themed collapsible JSON tree from the `data` prop.

Composes the headless `JsonViewer` with the `webcompy-json-viewer` class family placed before any user `cls` or `cls_*` values. Tree rendering, depth control, fallback handling, and copy behavior follow the headless component contract. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the themed JSON viewer props.

**Returns:** The rendered themed JSON viewer element.

### components.Kbd

```python
def Kbd(context: ComponentContext[ThemedKbdProps]) -> Any
```

Key: `webcompy.ui.components._kbd:Kbd` · Exports: `from webcompy.ui import Kbd`, `from webcompy.ui.components import Kbd`

Render a themed keyboard shortcut label.

Composes the headless `Kbd` with the default `webcompy-kbd` class. User classes are appended after the themed defaults. The `default` slot supplies the keyboard shortcut content.

**Args:**

- `context`: Component context carrying the `cls` prop plus the `default` slot.

**Returns:** The rendered themed kbd element.

### components.KeyValue

```python
def KeyValue(context: ComponentContext[ThemedKeyValueProps]) -> Any
```

Key: `webcompy.ui.components._key_value:KeyValue` · Exports: `from webcompy.ui import KeyValue`, `from webcompy.ui.components import KeyValue`

Render themed key-value pairs inside a definition list.

Composes the headless `KeyValue` with the default `webcompy-key-value` classes whose token-based rules live in the shipped primitives stylesheet. Definition-list rendering and the clipboard copy actions follow the headless component contract; user classes are appended after the themed defaults. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the key-value props plus the `cls`, `cls_item`, `cls_key`, `cls_value`, and `cls_copy` props.

**Returns:** The rendered themed key-value element.

### components.LineChart

```python
def LineChart(context: ComponentContext[ThemedLineChartProps]) -> Any
```

Key: `webcompy.ui.components._line_chart:LineChart` · Exports: `from webcompy.ui import LineChart`, `from webcompy.ui.components import LineChart`

Render a themed responsive SVG line chart.

Composes the headless `LineChart` with the default `webcompy-line-chart` classes whose token-based rules live in the shipped primitives stylesheet, mapping wrapped series indices to chart color tokens; user classes are appended after the themed defaults. Row normalization, query state precedence, and finite geometry follow the headless component contract. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chart data props plus the `title`, `aria_label`, `legend`, `cls`, `cls_svg`, `cls_legend`, and `cls_tooltip` props.

**Returns:** The rendered themed line chart element.

### components.LinkButton

```python
def LinkButton(context: ComponentContext[ThemedLinkButtonProps]) -> Any
```

Key: `webcompy.ui.components._link_button:LinkButton` · Exports: `from webcompy.ui import LinkButton`, `from webcompy.ui.components import LinkButton`

Render a themed link button anchor composing the headless `LinkButton`.

Composes the headless `LinkButton` with the default `webcompy-link-button` class. URL allowlist validation, external-link `rel` merging, and disabled handling follow the headless component contract; user classes are appended after the themed defaults. The `default` slot supplies the anchor content.

**Args:**

- `context`: Component context carrying the link props plus the `cls` prop and the `default` slot.

**Returns:** The rendered themed link button element.

### components.Markdown

```python
def Markdown(
    context: ComponentContext[ThemedMarkdownProps | str | SignalBase[str] | None],
) -> Any
```

Key: `webcompy.ui.components._markdown:Markdown` · Exports: `from webcompy.ui import Markdown`, `from webcompy.ui.components import Markdown`

Render themed pre-sanitized Markdown strings.

Composes the headless `Markdown` component with the `webcompy-markdown` and `prose` classes placed before any user `cls` value. Content is accepted as a props mapping, a direct string, or a signal or computed following the headless contract. The prose stylesheet is linked automatically by default via `WebComPyAppConfig.use_prose_style`. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the Markdown props or a direct content value.

**Returns:** The rendered themed Markdown element.

### components.Math

```python
def Math(context: ComponentContext[ThemedMathProps]) -> Any
```

Key: `webcompy.ui.components._math:Math` · Exports: `from webcompy.ui import Math`, `from webcompy.ui.components import Math`

Render a themed LaTeX expression as MathML Core.

Composes the headless `Math` component with the `webcompy-math` and `webcompy-math-fallback` classes placed before any user `cls` or `cls_fallback` values. Expression rendering, fallback handling, and reactive updates follow the headless component contract. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the `latex`, `display`, `cls`, and `cls_fallback` props.

**Returns:** The rendered themed math element.

### components.MenuButton

```python
def MenuButton(context: ComponentContext[ThemedMenuButtonProps]) -> Any
```

Key: `webcompy.ui.components._menu_button:MenuButton` · Exports: `from webcompy.ui import MenuButton`, `from webcompy.ui.components import MenuButton`

Render a themed menu button composing the headless `MenuButton`.

Composes the headless `MenuButton` with the default `webcompy-menu-button` classes. Menu anchoring, keyboard handling, outside-click closing, and item validation follow the headless component contract; user classes are appended after the themed defaults. The `trigger` slot overrides the `label` prop as the trigger content.

**Args:**

- `context`: Component context carrying the menu button props plus the `trigger` slot.

**Returns:** The rendered themed menu button element.

### components.Modal

```python
def Modal(context: ComponentContext[ModalProps]) -> Any
```

Key: `webcompy.ui.components._modal:Modal` · Exports: `from webcompy.ui import Modal`, `from webcompy.ui.components import Modal`

Render a themed modal dialog.

**Args:**

- `context`: Component context with modal props.

**Returns:** The themed modal element.

### components.NumberInput

```python
def NumberInput(context: ComponentContext[ThemedNumberInputProps]) -> Any
```

Key: `webcompy.ui.components._number_input:NumberInput` · Exports: `from webcompy.ui import NumberInput`, `from webcompy.ui.components import NumberInput`

Render a themed number input composing the headless `NumberInput`.

Decimal stepping, bounds, blur clamping, stepper disabling, and touched-and-invalid gating follow the headless component contract, with token-based default classes supplied by the themed layer.

**Args:**

- `context`: Component context carrying the number-input props plus the `cls`, `cls_input`, `cls_step_up`, and `cls_step_down` props.

**Returns:** The rendered themed number-input element.

### components.Pagination

```python
def Pagination(context: ComponentContext[ThemedPaginationProps]) -> Any
```

Key: `webcompy.ui.components._pagination:Pagination` · Exports: `from webcompy.ui import Pagination`, `from webcompy.ui.components import Pagination`

Render themed pagination controls with bounded page navigation.

Composes the headless `Pagination` with the default `webcompy-pagination` classes whose token-based rules live in the shipped primitives stylesheet. Page clamping, boundary disabling, ellipsis collapsing, and `on_page_change` notification follow the headless component contract; user classes are appended after the themed defaults. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the pagination props plus the `cls`, `cls_list`, `cls_item`, `cls_button`, `cls_prev`, `cls_next`, and `cls_ellipsis` props.

**Returns:** The rendered themed pagination element.

### components.ParameterForm

```python
def ParameterForm(context: ComponentContext[ThemedParameterFormProps]) -> Any
```

Key: `webcompy.ui.components._parameter_form:ParameterForm` · Exports: `from webcompy.ui import ParameterForm`, `from webcompy.ui.components import ParameterForm`

Render a themed parameter form composing the headless `ParameterForm`.

Composes the headless `ParameterForm` with the default `webcompy-parameter-form` class and body, actions, Apply, and Reset classes. User classes are appended after the themed defaults. The `builder` prop (receiving the shared `ParameterFormController`) and the `default` slot are forwarded to the headless component. A pre-constructed `controller` prop is forwarded as-is and replaces `fields` and `on_apply`: combining a non-`None` `controller` with a non-`None` `fields` (including an empty mapping) or a non-`None` `on_apply` raises, while `fields=None` and `on_apply=None` are accepted. Staged drafts, dirty tracking, the clean/invalid Apply gating, Reset restoration, and the single `on_apply` invocation follow the headless component contract.

**Args:**

- `context`: Component context carrying the parameter-form props (`fields`, `controller`, `builder`, `on_apply`, action labels, and `disabled`) plus the `cls`, `cls_body`, `cls_actions`, `cls_apply`, and `cls_reset` props, and the `default` slot used when no `builder` prop is given.

**Returns:** The rendered themed parameter-form element.

**Raises:**

- `WebComPyException`: When a `controller` prop is combined with a non-`None` `fields` or `on_apply` prop.

### components.Pills

```python
def Pills(context: ComponentContext[ThemedPillsProps]) -> Any
```

Key: `webcompy.ui.components._pills:Pills` · Exports: `from webcompy.ui import Pills`, `from webcompy.ui.components import Pills`

Render a themed pill group composing the headless `Pills`.

Composes the headless `Pills` with the default `webcompy-pills` classes. Single- and multi-selection semantics, keyboard navigation, and validation follow the headless component contract; user classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the pills props plus the `cls` and `cls_pill` props.

**Returns:** The rendered themed pills element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### components.Popover

```python
def Popover(context: ComponentContext[PopoverProps]) -> Any
```

Key: `webcompy.ui.components._popover:Popover` · Exports: `from webcompy.ui import Popover`, `from webcompy.ui.components import Popover`

Render a themed popover.

Composes the headless popover with the `webcompy-popover` class hooks and transition. The panel toggles on trigger click, closes on outside click or Escape, and anchors to its trigger by default; pass `positioning="none"` to position the panel entirely through consumer CSS.

**Args:**

- `context`: Component context with popover props and slots.

**Returns:** The themed popover element.

### components.PopoverProps

```python
class PopoverProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._popover:PopoverProps` · Exports: `from webcompy.ui import PopoverProps`, `from webcompy.ui.components import PopoverProps`

Props for the themed `Popover` component.

### components.Progress

```python
def Progress(context: ComponentContext[ThemedProgressProps]) -> Any
```

Key: `webcompy.ui.components._progress:Progress` · Exports: `from webcompy.ui import Progress`, `from webcompy.ui.components import Progress`

Render a themed progress bar.

Composes the headless `Progress` with the default `webcompy-progress` track and `webcompy-progress-fill` classes whose rules live in the shipped primitives stylesheet; the indeterminate mode animates an internal sweep and honors reduced motion. ARIA semantics and the reactive value binding come from the headless component, whose `value`, `min`, `max`, and `indeterminate` props accept signal-like objects as well as plain values.

**Args:**

- `context`: Component context carrying the `value`, `min`, `max`, `indeterminate`, `aria_label`, and class pass-through props.

**Returns:** The rendered themed progress element.

### components.Radio

```python
def Radio(context: ComponentContext[RadioProps]) -> Any
```

Key: `webcompy.ui.components._radio:Radio` · Exports: `from webcompy.ui import Radio`, `from webcompy.ui.components import Radio`

Render a themed standalone native radio for custom group compositions.

**Args:**

- `context`: Component context with the radio props.

**Returns:** The themed radio input element.

### components.RadioGroup

```python
def RadioGroup(context: ComponentContext[RadioGroupProps]) -> Any
```

Key: `webcompy.ui.components._radio:RadioGroup` · Exports: `from webcompy.ui import RadioGroup`, `from webcompy.ui.components import RadioGroup`

Render a themed radio group (fieldset with same-name radios).

Composes the headless `RadioGroup` and supplies token-based default classes for the fieldset, legend, items, and radios; the shared generated `name` and native keyboard behavior are inherited.

**Args:**

- `context`: Component context with the radio group props.

**Returns:** The themed fieldset element.

### components.RangeSlider

```python
def RangeSlider(context: ComponentContext[ThemedRangeSliderProps]) -> Any
```

Key: `webcompy.ui.components._range_slider:RangeSlider` · Exports: `from webcompy.ui import RangeSlider`, `from webcompy.ui.components import RangeSlider`

Render a themed range slider composing the headless control.

Dual-thumb clamping, accessible bounds, overlap elevation, and readout formatting follow the headless component contract, with token-based default classes supplied by the themed layer. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the range slider props plus the `cls`, `cls_track`, `cls_range`, `cls_thumb`, `cls_thumb_low`, `cls_thumb_high`, and `cls_readout` props.

**Returns:** The rendered themed range slider element.

### components.ScatterChart

```python
def ScatterChart(context: ComponentContext[ThemedScatterChartProps]) -> Any
```

Key: `webcompy.ui.components._scatter_chart:ScatterChart` · Exports: `from webcompy.ui import ScatterChart`, `from webcompy.ui.components import ScatterChart`

Render a themed responsive SVG scatter chart.

Composes the headless `ScatterChart` with the default `webcompy-scatter-chart` classes whose token-based rules live in the shipped primitives stylesheet, mapping wrapped series indices to chart color tokens; user classes are appended after the themed defaults. Row normalization, numeric-only explicit `x` handling, column inference, and query state precedence follow the headless component contract. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chart data props plus the `title`, `aria_label`, `legend`, `cls`, `cls_svg`, `cls_legend`, and `cls_tooltip` props.

**Returns:** The rendered themed scatter chart element.

### components.SegmentedControl

```python
def SegmentedControl(context: ComponentContext[ThemedSegmentedControlProps]) -> Any
```

Key: `webcompy.ui.components._segmented_control:SegmentedControl` · Exports: `from webcompy.ui import SegmentedControl`, `from webcompy.ui.components import SegmentedControl`

Render a themed radiogroup composing the headless `SegmentedControl`.

Radiogroup semantics and keyboard navigation follow the headless component contract, with token-based default classes supplied by the themed layer.

**Args:**

- `context`: Component context carrying the segmented-control props plus the `cls` and `cls_option` props.

**Returns:** The rendered themed segmented-control element.

### components.Select

```python
def Select(context: ComponentContext[SelectProps]) -> Any
```

Key: `webcompy.ui.components._select:Select` · Exports: `from webcompy.ui import Select`, `from webcompy.ui.components import Select`

Render a themed native select populated from an options prop.

Composes the headless `Select` and supplies token-based default classes; behavior and accessibility wiring are inherited.

**Args:**

- `context`: Component context with the select props.

**Returns:** The themed select element.

### components.SelectSlider

```python
def SelectSlider(context: ComponentContext[ThemedSelectSliderProps]) -> Any
```

Key: `webcompy.ui.components._select_slider:SelectSlider` · Exports: `from webcompy.ui import SelectSlider`, `from webcompy.ui.components import SelectSlider`

Render a themed select slider composing the headless `SelectSlider`.

Index-to-option mapping and `aria-valuetext` follow the headless component contract, with token-based default classes supplied by the themed layer.

**Args:**

- `context`: Component context carrying the select-slider props plus the `cls` and `cls_input` props.

**Returns:** The rendered themed select-slider element.

### components.Sidebar

```python
def Sidebar(context: ComponentContext[ThemedSidebarProps]) -> Any
```

Key: `webcompy.ui.components._sidebar:Sidebar` · Exports: `from webcompy.ui import Sidebar`, `from webcompy.ui.components import Sidebar`

Render a themed collapsible navigation sidebar with a toggle control.

Composes the headless `Sidebar` with the default `webcompy-sidebar` class hooks whose collapsed-width, drawer, toggle, and region rules live in the layout stylesheet. The `collapsed` prop accepts a signal-like object as well as a plain boolean and is forwarded to the headless component unchanged; when it is omitted, the key is left out entirely so the headless component enters its uncontrolled mode. User classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the `collapsed`, `on_toggle`, `drawer_mode`, `aria_label`, and class pass-through props plus the optional `toggle` and `default` slots.

**Returns:** The rendered themed sidebar element.

### components.Skeleton

```python
def Skeleton(context: ComponentContext[ThemedSkeletonProps]) -> Any
```

Key: `webcompy.ui.components._skeleton:Skeleton` · Exports: `from webcompy.ui import Skeleton`, `from webcompy.ui.components import Skeleton`

Render a themed loading placeholder.

Composes the headless `Skeleton` with the default `webcompy-skeleton` class plus a `webcompy-skeleton--{shape}` modifier. The themed layer supplies a shimmer animation that is suppressed under reduced motion. The `aria-hidden` decoration marking comes from the headless component; pair skeletons with an accessible loading indicator in the surrounding container.

**Args:**

- `context`: Component context carrying the `shape`, `width`, `height`, and `cls` props.

**Returns:** The rendered themed skeleton element.

### components.Slider

```python
def Slider(context: ComponentContext[ThemedSliderProps]) -> Any
```

Key: `webcompy.ui.components._slider:Slider` · Exports: `from webcompy.ui import Slider`, `from webcompy.ui.components import Slider`

Render a themed slider composing the headless `Slider`.

Binding, bounds, marks, readout formatting, and the canonical touched-and-invalid state follow the headless component contract, with token-based default classes supplied by the themed layer.

**Args:**

- `context`: Component context carrying the slider props plus the `cls`, `cls_input`, `cls_marks`, `cls_mark`, and `cls_readout` props.

**Returns:** The rendered themed slider element.

### components.Spinner

```python
def Spinner(context: ComponentContext[ThemedSpinnerProps]) -> Any
```

Key: `webcompy.ui.components._spinner:Spinner` · Exports: `from webcompy.ui import Spinner`, `from webcompy.ui.components import Spinner`

Render a themed loading spinner with token-based animation.

Composes the headless `Spinner` and supplies the default `webcompy-spinner` classes whose rules live in the shipped primitives stylesheet inside the `components` layer. The `size` prop selects the `sm`, `md` (default), or `lg` variant. The animation pauses under `prefers-reduced-motion`. Behavior, accessibility, and the `cls` pass-through are inherited from the headless component; user classes are appended after the themed defaults so user rules win at equal specificity.

**Args:**

- `context`: Component context carrying the `label`, `aria_label`, `cls`, and `size` props.

**Returns:** The rendered themed spinner element.

### components.SplitPane

```python
def SplitPane(context: ComponentContext[ThemedSplitPaneProps]) -> Any
```

Key: `webcompy.ui.components._split_pane:SplitPane` · Exports: `from webcompy.ui import SplitPane`, `from webcompy.ui.components import SplitPane`

Render a themed keyboard- and pointer-resizable two-pane container.

Composes the headless `SplitPane` with the default `webcompy-split-pane` classes whose token-based rules live in the shipped primitives stylesheet. Separator semantics, keyboard and pointer adjustment, clamping, and validation follow the headless component contract; user classes are appended after the themed defaults. Legacy `class_name`/`class_*` props raise `TypeError`, and invalid orientation or numeric props raise `ValueError`.

**Args:**

- `context`: Component context carrying the split pane props plus the `cls`, `cls_first`, `cls_second`, and `cls_handle` props and the `first` and `second` slots.

**Returns:** The rendered themed split pane element.

### components.Stack

```python
def Stack(context: ComponentContext[ThemedStackProps]) -> Any
```

Key: `webcompy.ui.components._stack:Stack` · Exports: `from webcompy.ui import Stack`, `from webcompy.ui.components import Stack`

Render a themed stack arranging its children along a single axis.

Composes the headless `Stack` with the default `webcompy-stack` class plus a `webcompy-stack--{direction}` modifier whose flex rules live in the layout stylesheet. `gap`, `align`, and `justify` are forwarded so the headless layer exposes them via `data-*` attributes and inline styles. User classes are appended after the themed defaults.

**Args:**

- `context`: Component context carrying the `direction`, `gap`, `align`, `justify`, and class pass-through props plus the `default` slot.

**Returns:** The rendered themed stack element.

**Raises:**

- `ValueError`: If `direction` is not `vertical` or `horizontal`.

### components.Stat

```python
def Stat(context: ComponentContext[ThemedStatProps]) -> Any
```

Key: `webcompy.ui.components._stat:Stat` · Exports: `from webcompy.ui import Stat`, `from webcompy.ui.components import Stat`

Render a themed KPI metric with an optional delta badge and sparkline.

Composes the headless `Stat` with the default `webcompy-stat` classes whose token-based rules live in the shipped primitives stylesheet. Delta polarity (including neutral zero and `inverse` semantics) and the guarded pure-SVG sparkline follow the headless component contract; user classes are appended after the themed defaults. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the stat props plus the `cls`, `cls_label`, `cls_value`, `cls_delta`, and `cls_sparkline` props.

**Returns:** The rendered themed stat element.

### components.StatusBox

```python
def StatusBox(context: ComponentContext[ThemedStatusBoxProps]) -> Any
```

Key: `webcompy.ui.components._status_box:StatusBox` · Exports: `from webcompy.ui import StatusBox`, `from webcompy.ui.components import StatusBox`

Render a themed collapsible multi-step status region.

Composes the headless `StatusBox` with the `webcompy-status-box` class family placed before any user `cls` or `cls_*` values. State handling, automatic expansion, and toggle behavior follow the headless component contract, and the `default` slot is forwarded. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the themed status box props plus the `default` slot.

**Returns:** The rendered themed status box element.

### components.Stepper

```python
def Stepper(context: ComponentContext[ThemedStepperProps]) -> Any
```

Key: `webcompy.ui.components._stepper:Stepper` · Exports: `from webcompy.ui import Stepper`, `from webcompy.ui.components import Stepper`

Render themed ordered step progress composing the headless stepper.

Step states, the active `aria-current` marker, and disabled click blocking follow the headless component contract, with token-based default classes supplied by the themed layer. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the stepper props plus the `cls`, `cls_list`, `cls_step`, `cls_indicator`, `cls_label`, `cls_description`, and `cls_connector` props.

**Returns:** The rendered themed stepper element.

### components.StepperStep

```python
class StepperStep(TypedDict, total=False)
```

Key: `webcompy.ui.components._stepper:StepperStep` · Exports: `from webcompy.ui import StepperStep`, `from webcompy.ui.components import StepperStep`

One step entry accepted by the themed `Stepper` component.

### components.Switch

```python
def Switch(context: ComponentContext[SwitchProps]) -> Any
```

Key: `webcompy.ui.components._switch:Switch` · Exports: `from webcompy.ui import Switch`, `from webcompy.ui.components import Switch`

Render a themed switch.

Composes the headless `Switch` and supplies token-based default classes for the track/thumb visuals and its parts; the `role="switch"` semantics and binding behavior are inherited.

**Args:**

- `context`: Component context with the switch props.

**Returns:** The themed switch element.

### components.Tabs

```python
def Tabs(context: ComponentContext[ThemedTabsProps]) -> Any
```

Key: `webcompy.ui.components._tabs:Tabs` · Exports: `from webcompy.ui import Tabs`, `from webcompy.ui.components import Tabs`

Render themed tabs with token-based defaults.

Composes the headless `Tabs` and supplies the default `webcompy-tabs*` classes whose rules live in the shipped primitives stylesheet inside the `components` layer. Panel switching is instant by design (inactive panels stay mounted and hidden); visual effects can be attached to the `data-state` attributes through the part class hooks. Behavior, accessibility, and class pass-through are inherited from the headless component; user classes are appended after the themed defaults so user rules win at equal specificity. The `active` prop accepts a signal-like object as well as a plain string (forwarded to the headless component unchanged).

**Args:**

- `context`: Component context carrying the `tabs`, `active`, `on_select`, `aria_label`, and class pass-through props.

**Returns:** The rendered themed tabs element.

### components.Text

```python
def Text(context: ComponentContext[ThemedTextProps]) -> Any
```

Key: `webcompy.ui.components._text:Text` · Exports: `from webcompy.ui import Text`, `from webcompy.ui.components import Text`

Render themed text content with the requested `variant` styling.

Composes the headless `Text` with the default `webcompy-text` class plus a variant modifier. User classes are appended after the themed defaults. The `default` slot supplies the text content.

**Args:**

- `context`: Component context carrying the `variant` and `cls` props plus the `default` slot.

**Returns:** The rendered themed text element.

**Raises:**

- `ValueError`: If `variant` is not a supported variant.

### components.Textarea

```python
def Textarea(context: ComponentContext[TextareaProps]) -> Any
```

Key: `webcompy.ui.components._textarea:Textarea` · Exports: `from webcompy.ui import Textarea`, `from webcompy.ui.components import Textarea`

Render a themed multiline text area.

Composes the headless `Textarea` and supplies token-based default classes; behavior and accessibility wiring are inherited.

**Args:**

- `context`: Component context with the textarea props.

**Returns:** The themed textarea element.

### ThemedAreaChartProps

```python
class ThemedAreaChartProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._area_chart:ThemedAreaChartProps` · Exports: `from webcompy.ui import AreaChartProps`, `from webcompy.ui.components import AreaChartProps`

Props accepted by the themed `AreaChart` component.

### ThemedAudioPlayerProps

```python
class ThemedAudioPlayerProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._audio_player:ThemedAudioPlayerProps` · Exports: `from webcompy.ui import AudioPlayerProps`, `from webcompy.ui.components import AudioPlayerProps`

Props accepted by the themed `AudioPlayer` component.

### ThemedBarChartProps

```python
class ThemedBarChartProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._bar_chart:ThemedBarChartProps` · Exports: `from webcompy.ui import BarChartProps`, `from webcompy.ui.components import BarChartProps`

Props accepted by the themed `BarChart` component.

### ThemedBreadcrumbProps

```python
class ThemedBreadcrumbProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._breadcrumb:ThemedBreadcrumbProps` · Exports: `from webcompy.ui import BreadcrumbProps`, `from webcompy.ui.components import BreadcrumbProps`

Props accepted by the themed `Breadcrumb` component.

### ThemedChatInputProps

```python
class ThemedChatInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._chat_input:ThemedChatInputProps` · Exports: `from webcompy.ui import ChatInputProps`, `from webcompy.ui.components import ChatInputProps`

Props accepted by the themed `ChatInput` component.

### ThemedChatMessageProps

```python
class ThemedChatMessageProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._chat_message:ThemedChatMessageProps` · Exports: `from webcompy.ui import ChatMessageProps`, `from webcompy.ui.components import ChatMessageProps`

Props accepted by the themed `ChatMessage` component.

### ThemedChatThreadProps

```python
class ThemedChatThreadProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._chat_thread:ThemedChatThreadProps` · Exports: `from webcompy.ui import ChatThreadProps`, `from webcompy.ui.components import ChatThreadProps`

Props accepted by the themed `ChatThread` component.

### ThemedChipProps

```python
class ThemedChipProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._chip:ThemedChipProps` · Exports: `from webcompy.ui import ChipProps`, `from webcompy.ui.components import ChipProps`

Props accepted by the themed `Chip` component.

### ThemedCodeInputProps

```python
class ThemedCodeInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._code_input:ThemedCodeInputProps` · Exports: `from webcompy.ui import CodeInputProps`, `from webcompy.ui.components import CodeInputProps`

Props accepted by the themed `CodeInput` component.

### ThemedColorInputProps

```python
class ThemedColorInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._color_input:ThemedColorInputProps` · Exports: `from webcompy.ui import ColorInputProps`, `from webcompy.ui.components import ColorInputProps`

Props accepted by the themed `ColorInput` component.

### ThemedComboboxProps

```python
class ThemedComboboxProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._combobox:ThemedComboboxProps` · Exports: `from webcompy.ui import ComboboxProps`, `from webcompy.ui.components import ComboboxProps`

Props accepted by the themed `Combobox` component.

### ThemedCopyButtonProps

```python
class ThemedCopyButtonProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._copy_button:ThemedCopyButtonProps` · Exports: `from webcompy.ui import CopyButtonProps`, `from webcompy.ui.components import CopyButtonProps`

Props accepted by the themed `CopyButton` component.

### ThemedDataEditorProps

```python
class ThemedDataEditorProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._data_editor:ThemedDataEditorProps` · Exports: `from webcompy.ui import DataEditorProps`, `from webcompy.ui.components import DataEditorProps`

Props accepted by the themed `DataEditor` component.

### ThemedDataTableProps

```python
class ThemedDataTableProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._data_table:ThemedDataTableProps` · Exports: `from webcompy.ui import DataTableProps`, `from webcompy.ui.components import DataTableProps`

Props accepted by the themed `DataTable` component.

### ThemedDateInputProps

```python
class ThemedDateInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._date_input:ThemedDateInputProps` · Exports: `from webcompy.ui import DateInputProps`, `from webcompy.ui.components import DateInputProps`

Props accepted by the themed `DateInput` component.

### ThemedDateRangeInputProps

```python
class ThemedDateRangeInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._date_range_input:ThemedDateRangeInputProps` · Exports: `from webcompy.ui import DateRangeInputProps`, `from webcompy.ui.components import DateRangeInputProps`

Props accepted by the themed `DateRangeInput` component.

### ThemedDateTimeInputProps

```python
class ThemedDateTimeInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._date_time_input:ThemedDateTimeInputProps` · Exports: `from webcompy.ui import DateTimeInputProps`, `from webcompy.ui.components import DateTimeInputProps`

Props accepted by the themed `DateTimeInput` component.

### ThemedDownloadButtonProps

```python
class ThemedDownloadButtonProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._download_button:ThemedDownloadButtonProps` · Exports: `from webcompy.ui import DownloadButtonProps`, `from webcompy.ui.components import DownloadButtonProps`

Props accepted by the themed `DownloadButton` component.

### ThemedEmptyStateProps

```python
class ThemedEmptyStateProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._empty_state:ThemedEmptyStateProps` · Exports: `from webcompy.ui import EmptyStateProps`, `from webcompy.ui.components import EmptyStateProps`

Props accepted by the themed `EmptyState` component.

### ThemedFeedbackProps

```python
class ThemedFeedbackProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._feedback:ThemedFeedbackProps` · Exports: `from webcompy.ui import FeedbackProps`, `from webcompy.ui.components import FeedbackProps`

Props accepted by the themed `Feedback` component.

### ThemedFigureProps

```python
class ThemedFigureProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._figure:ThemedFigureProps` · Exports: `from webcompy.ui import FigureProps`, `from webcompy.ui.components import FigureProps`

Props accepted by the themed `Figure` component.

### ThemedJsonViewerProps

```python
class ThemedJsonViewerProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._json_viewer:ThemedJsonViewerProps` · Exports: `from webcompy.ui import JsonViewerProps`, `from webcompy.ui.components import JsonViewerProps`

Props accepted by the themed `JsonViewer` component.

### ThemedKeyValueProps

```python
class ThemedKeyValueProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._key_value:ThemedKeyValueProps` · Exports: `from webcompy.ui import KeyValueProps`, `from webcompy.ui.components import KeyValueProps`

Props accepted by the themed `KeyValue` component.

### ThemedLineChartProps

```python
class ThemedLineChartProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._line_chart:ThemedLineChartProps` · Exports: `from webcompy.ui import LineChartProps`, `from webcompy.ui.components import LineChartProps`

Props accepted by the themed `LineChart` component.

### ThemedLinkButtonProps

```python
class ThemedLinkButtonProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._link_button:ThemedLinkButtonProps` · Exports: `from webcompy.ui import LinkButtonProps`, `from webcompy.ui.components import LinkButtonProps`

Props accepted by the themed `LinkButton` component.

### ThemedMarkdownProps

```python
class ThemedMarkdownProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._markdown:ThemedMarkdownProps` · Exports: `from webcompy.ui import MarkdownProps`, `from webcompy.ui.components import MarkdownProps`

Props accepted by the themed `Markdown` component.

### ThemedMathProps

```python
class ThemedMathProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._math:ThemedMathProps` · Exports: `from webcompy.ui import MathProps`, `from webcompy.ui.components import MathProps`

Props accepted by the themed `Math` component.

### ThemedMenuButtonProps

```python
class ThemedMenuButtonProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._menu_button:ThemedMenuButtonProps` · Exports: `from webcompy.ui import MenuButtonProps`, `from webcompy.ui.components import MenuButtonProps`

Props accepted by the themed `MenuButton` component.

### ThemedNumberInputProps

```python
class ThemedNumberInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._number_input:ThemedNumberInputProps` · Exports: `from webcompy.ui import NumberInputProps`, `from webcompy.ui.components import NumberInputProps`

Props accepted by the themed `NumberInput` component.

### ThemedPaginationProps

```python
class ThemedPaginationProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._pagination:ThemedPaginationProps` · Exports: `from webcompy.ui import PaginationProps`, `from webcompy.ui.components import PaginationProps`

Props accepted by the themed `Pagination` component.

### ThemedParameterFormProps

```python
class ThemedParameterFormProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._parameter_form:ThemedParameterFormProps` · Exports: `from webcompy.ui import ParameterFormProps`, `from webcompy.ui.components import ParameterFormProps`

Props accepted by the themed `ParameterForm` component.

The `fields` and `on_apply` props construct the form controller internally when no `controller` prop is given. A pre-constructed `controller` prop replaces both: supplying a non-`None` `fields` (including an empty mapping) or a non-`None` `on_apply` alongside a `controller` raises a `WebComPyException`, while `fields=None` and `on_apply=None` are accepted. The `builder` prop receives the controller, and the `default` slot renders the body when no builder is given.

### ThemedPillsProps

```python
class ThemedPillsProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._pills:ThemedPillsProps` · Exports: `from webcompy.ui import PillsProps`, `from webcompy.ui.components import PillsProps`

Props accepted by the themed `Pills` component.

### ThemedRangeSliderProps

```python
class ThemedRangeSliderProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._range_slider:ThemedRangeSliderProps` · Exports: `from webcompy.ui import RangeSliderProps`, `from webcompy.ui.components import RangeSliderProps`

Props accepted by the themed `RangeSlider` component.

### ThemedScatterChartProps

```python
class ThemedScatterChartProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._scatter_chart:ThemedScatterChartProps` · Exports: `from webcompy.ui import ScatterChartProps`, `from webcompy.ui.components import ScatterChartProps`

Props accepted by the themed `ScatterChart` component.

### ThemedSegmentedControlProps

```python
class ThemedSegmentedControlProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._segmented_control:ThemedSegmentedControlProps` · Exports: `from webcompy.ui import SegmentedControlProps`, `from webcompy.ui.components import SegmentedControlProps`

Props accepted by the themed `SegmentedControl` component.

### ThemedSelectSliderProps

```python
class ThemedSelectSliderProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._select_slider:ThemedSelectSliderProps` · Exports: `from webcompy.ui import SelectSliderProps`, `from webcompy.ui.components import SelectSliderProps`

Props accepted by the themed `SelectSlider` component.

### ThemedSliderProps

```python
class ThemedSliderProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._slider:ThemedSliderProps` · Exports: `from webcompy.ui import SliderProps`, `from webcompy.ui.components import SliderProps`

Props accepted by the themed `Slider` component.

### ThemedSplitPaneProps

```python
class ThemedSplitPaneProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._split_pane:ThemedSplitPaneProps` · Exports: `from webcompy.ui import SplitPaneProps`, `from webcompy.ui.components import SplitPaneProps`

Props accepted by the themed `SplitPane` component.

### ThemedStatProps

```python
class ThemedStatProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._stat:ThemedStatProps` · Exports: `from webcompy.ui import StatProps`, `from webcompy.ui.components import StatProps`

Props accepted by the themed `Stat` component.

### ThemedStatusBoxProps

```python
class ThemedStatusBoxProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._status_box:ThemedStatusBoxProps` · Exports: `from webcompy.ui import StatusBoxProps`, `from webcompy.ui.components import StatusBoxProps`

Props accepted by the themed `StatusBox` component.

### ThemedStepperProps

```python
class ThemedStepperProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._stepper:ThemedStepperProps` · Exports: `from webcompy.ui import StepperProps`, `from webcompy.ui.components import StepperProps`

Props accepted by the themed `Stepper` component.

### ThemedTimeInputProps

```python
class ThemedTimeInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._time_input:ThemedTimeInputProps` · Exports: `from webcompy.ui import TimeInputProps`, `from webcompy.ui.components import TimeInputProps`

Props accepted by the themed `TimeInput` component.

### ThemedTreeViewProps

```python
class ThemedTreeViewProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._tree_view:ThemedTreeViewProps` · Exports: `from webcompy.ui import TreeViewProps`, `from webcompy.ui.components import TreeViewProps`

Props accepted by the themed `TreeView` component.

### ThemedVideoPlayerProps

```python
class ThemedVideoPlayerProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._video_player:ThemedVideoPlayerProps` · Exports: `from webcompy.ui import VideoPlayerProps`, `from webcompy.ui.components import VideoPlayerProps`

Props accepted by the themed `VideoPlayer` component.

### components.ThemeSwitch

```python
def ThemeSwitch(context: ComponentContext[ThemedThemeSwitchProps]) -> Any
```

Key: `webcompy.ui.components._theme_switch:ThemeSwitch` · Exports: `from webcompy.ui import ThemeSwitch`, `from webcompy.ui.components import ThemeSwitch`

Render a themed control that updates the DI-provided theme state.

Composes the headless `ThemeSwitch` with the default `webcompy-theme-switch` class. User classes are appended after the themed defaults. The `mode` prop (`toggle` or `cycle`; default `toggle`) selects how activation advances the theme, and the `aria_label` prop supplies the accessible name for the control when provided. When rendered without a theme manager provided through dependency injection, the composed headless `ThemeSwitch` raises `LookupError`. The `default` slot supplies any control content.

**Args:**

- `context`: Component context carrying the `mode`, `aria_label`, and `cls` props plus the `default` slot.

**Returns:** The rendered themed theme switch element.

**Raises:**

- `ValueError`: If `mode` is not a supported value.

### components.TimeInput

```python
def TimeInput(context: ComponentContext[ThemedTimeInputProps]) -> Any
```

Key: `webcompy.ui.components._time_input:TimeInput` · Exports: `from webcompy.ui import TimeInput`, `from webcompy.ui.components import TimeInput`

Render a themed time input composing the headless `TimeInput`.

Composes the headless `TimeInput` with the default `webcompy-time-input` classes. User classes are appended after the themed defaults. Naive local ISO validation, bounds, precision preservation, and the canonical touched-and-invalid state follow the headless component contract.

**Args:**

- `context`: Component context carrying the time-input props plus the `cls` and `cls_input` props.

**Returns:** The rendered themed time-input element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### components.ToastHost

```python
def ToastHost(context: ComponentContext[ToastHostProps]) -> Any
```

Key: `webcompy.ui.components._toast:ToastHost` · Exports: `from webcompy.ui import ToastHost`, `from webcompy.ui.components import ToastHost`

Render a themed toast host.

**Args:**

- `context`: Component context with toast host props.

**Returns:** The themed toast host element.

### components.Tooltip

```python
def Tooltip(context: ComponentContext[TooltipProps]) -> Any
```

Key: `webcompy.ui.components._tooltip:Tooltip` · Exports: `from webcompy.ui import Tooltip`, `from webcompy.ui.components import Tooltip`

Render a themed tooltip.

Composes the headless tooltip with the `webcompy-tooltip` class hooks and transition. The tooltip opens on hover or focus, closes on leave, blur, or Escape, and anchors to its trigger by default; pass `positioning="none"` to position the content entirely through consumer CSS.

**Args:**

- `context`: Component context with tooltip props and slots.

**Returns:** The themed tooltip element.

### components.TooltipProps

```python
class TooltipProps(TypedDict, total=False)
```

Key: `webcompy.ui.components._tooltip:TooltipProps` · Exports: `from webcompy.ui import TooltipProps`, `from webcompy.ui.components import TooltipProps`

Props for the themed `Tooltip` component.

### components.TreeNode

```python
class TreeNode(TypedDict, total=False)
```

Key: `webcompy.ui.components._tree_view:TreeNode` · Exports: `from webcompy.ui import TreeNode`, `from webcompy.ui.components import TreeNode`

One node entry accepted by the themed `TreeView` component.

### components.TreeView

```python
def TreeView(context: ComponentContext[ThemedTreeViewProps]) -> Any
```

Key: `webcompy.ui.components._tree_view:TreeView` · Exports: `from webcompy.ui import TreeView`, `from webcompy.ui.components import TreeView`

Render a themed hierarchical tree view composing the headless tree.

Expansion, selection, roving focus, and keyboard navigation follow the headless component contract, with token-based default classes supplied by the themed layer. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the tree view props plus the `cls`, `cls_item`, `cls_row`, `cls_toggle`, `cls_label`, and `cls_group` props.

**Returns:** The rendered themed tree view element.

### components.VideoPlayer

```python
def VideoPlayer(context: ComponentContext[ThemedVideoPlayerProps]) -> Any
```

Key: `webcompy.ui.components._video_player:VideoPlayer` · Exports: `from webcompy.ui import VideoPlayer`, `from webcompy.ui.components import VideoPlayer`

Render a styled native video player.

Composes the headless `VideoPlayer` with the `webcompy-video-player` class placed before any user `cls` value. URL validation, blob URL lifecycle, playback attributes, poster, tracks, and downloads follow the headless component contract. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the video player props.

**Returns:** The rendered themed video player element.

## Headless Primitives

### headless.Accordion

```python
def Accordion(context: ComponentContext[AccordionProps]) -> Any
```

Key: `webcompy.ui.headless._accordion:Accordion` · Exports: `from webcompy.ui.headless import Accordion`

Render a stack of Collapse items sharing one open-state.

Each item renders as a headless `Collapse` whose open flag is a view of the accordion's shared set of open keys, so composition keeps Collapse independently useful while the policies apply across items. Multi-open is the default; `single_open=True` closes the other items whenever one opens. Item identity is key-based. `on_toggle` is invoked with `(key, is_open)` for every item whose open state changed, including siblings closed by the single-open policy (closures first, then openings). Only one level of items is supported; nesting accordions deeper is untested and documented as unsupported. The `items` list is read once at setup; a different item set requires remounting. No visual styling is emitted.

**Args:**

- `context`: Component context carrying the `items`, `single_open`, `on_toggle`, `transition_name`, and class pass-through props. `transition_name`, `cls_trigger`, and `cls_content` are forwarded to every composed Collapse.

**Returns:** The rendered headless accordion element.

### headless.Alert

```python
def Alert(context: ComponentContext[AlertProps]) -> Any
```

Key: `webcompy.ui.headless._alert:Alert` · Exports: `from webcompy.ui.headless import Alert`

Render an inline feedback region with variant-driven semantics.

The error and warning variants announce assertively through `role="alert"`; info and success are polite via `role="status"`. When `dismissable` is set the alert renders an accessible dismiss button; activating it hides the alert (the root carries the boolean `hidden` attribute, removing it from the accessibility tree) and invokes the optional `on_dismiss` callback. The `data-variant` attribute mirrors the variant for styling hooks; no interaction state beyond dismissal is exposed. No visual styling is emitted.

**Args:**

- `context`: Component context carrying the `variant`, `dismissable`, `on_dismiss`, `dismiss_label`, and class pass-through props. The `default` slot supplies the message.

**Returns:** The rendered headless alert element.

### headless.AppShell

```python
def AppShell(context: ComponentContext[AppShellProps]) -> Any
```

Key: `webcompy.ui.headless._app_shell:AppShell` · Exports: `from webcompy.ui.headless import AppShell`

Render an application shell arranging header, sidebar, and main regions.

The root element carries a CSS Grid class hook plus `data-has-header`, `data-has-sidebar`, and `data-has-main` attributes so styling can reflow the grid when a region is absent. Each supplied slot is wrapped in its semantic region element (`header`, `aside`, or `main`) carrying the matching region class hook; a slot that is not supplied emits no element at all, including no empty wrapper.

**Args:**

- `context`: Component context carrying the region class pass-through props and the `header` / `sidebar` / `main` slots.

**Returns:** The rendered headless app shell element.

### headless.AreaChart

```python
def AreaChart(context: ComponentContext[AreaChartProps]) -> Any
```

Key: `webcompy.ui.headless._area_chart:AreaChart` · Exports: `from webcompy.ui.headless import AreaChart`

Render a responsive SVG area chart.

`data` accepts row mappings, dataclass instances, `to_dict` objects, duck-typed scientific tabular objects (without importing optional libraries), a signal holding rows, a reactive query result, or `None`; optional `max_rows` caps materialized rows (`None` means unlimited); invalid shapes and invalid `x`/`y` prop types raise `TypeError` or `ValueError`. The finite `y` domain anchors at zero and each contiguous finite run renders a filled path anchored at the zero baseline plus a matching stroke path and focusable circle markers. Query error and loading states take precedence over empty and ready rendering, serve only an HTML status region (with a scheduling Retry action in the error state), and defer data validation until both clear. Ready charts use wrapped `data-series-index` values with no color styling attributes. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chart data props plus the `title`, `aria_label`, `legend`, `cls`, `cls_svg`, `cls_legend`, and `cls_tooltip` props.

**Returns:** The rendered headless area chart element.

### AreaChartProps

```python
class AreaChartProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._area_chart:AreaChartProps` · Exports: `from webcompy.ui.headless import AreaChartProps`

Props accepted by the headless `AreaChart` component.

### headless.AudioPlayer

```python
def AudioPlayer(context: ComponentContext[AudioPlayerProps]) -> Any
```

Key: `webcompy.ui.headless._audio_player:AudioPlayer` · Exports: `from webcompy.ui.headless import AudioPlayer`

Render a native audio player.

Valid URL strings render directly, while binary payloads render through a reactive object URL minted with the MIME type fixed at setup time. An absent source omits `src` entirely in both client and server rendering. A positive `start_time` replaces any URL fragment with a decimal `#t=<seconds>` media fragment. The `downloadable` prop adds a download button for the current binary payload. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the audio player props.

**Returns:** The rendered headless audio player element.

### AudioPlayerProps

```python
class AudioPlayerProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._audio_player:AudioPlayerProps` · Exports: `from webcompy.ui.headless import AudioPlayerProps`

Props accepted by the headless `AudioPlayer` component.

### headless.Avatar

```python
def Avatar(context: ComponentContext[AvatarProps]) -> Any
```

Key: `webcompy.ui.headless._avatar:Avatar` · Exports: `from webcompy.ui.headless import Avatar`

Render an avatar image or a deterministic initials fallback.

When `src` is provided the avatar renders an image; an image `error` event flips internal state so the avatar falls back to initials derived from `name`. The fallback trims and collapses whitespace in `name`, uses the first characters of the first and last words for multi-word names, up to the first two characters for a single-word name, and `?` for an empty name, carrying the collapsed name as its `aria-label`. The `size` prop (`sm`, `md`, or `lg`; default `md`) selects the avatar size; unknown values fall back to `md`.

**Args:**

- `context`: Component context carrying the `src`, `name`, `alt`, and `size` props plus the `cls`, `cls_img`, and `cls_fallback` class pass-through props.

**Returns:** The rendered headless avatar element.

### headless.Badge

```python
def Badge(context: ComponentContext[BadgeProps]) -> Any
```

Key: `webcompy.ui.headless._badge:Badge` · Exports: `from webcompy.ui.headless import Badge`

Render a compact status label.

The `data-variant` attribute carries the variant for styling hooks (unknown values fall back to `neutral`). The badge is a static label: it carries no interaction state and emits no visual styling.

**Args:**

- `context`: Component context carrying the `variant` and `cls` props. The `default` slot supplies the label content.

**Returns:** The rendered headless badge element.

### headless.BarChart

```python
def BarChart(context: ComponentContext[BarChartProps]) -> Any
```

Key: `webcompy.ui.headless._bar_chart:BarChart` · Exports: `from webcompy.ui.headless import BarChart`

Render a responsive SVG bar chart.

`data` accepts row mappings, dataclass instances, `to_dict` objects, duck-typed scientific tabular objects (without importing optional libraries), a signal holding rows, a reactive query result, or `None`; optional `max_rows` caps materialized rows (`None` means unlimited); invalid shapes and invalid `x`/`y` prop types raise `TypeError` or `ValueError`. Explicit `x` values always occupy categorical row-order slots (duplicate labels included) and the finite `y` domain anchors at zero. Query error and loading states take precedence over empty and ready rendering, serve only an HTML status region (with a scheduling Retry action in the error state), and defer data validation until both clear. Ready charts render grouped focusable bars with wrapped `data-series-index` values and no color styling attributes. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chart data props plus the `title`, `aria_label`, `legend`, `cls`, `cls_svg`, `cls_legend`, and `cls_tooltip` props.

**Returns:** The rendered headless bar chart element.

### BarChartProps

```python
class BarChartProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._bar_chart:BarChartProps` · Exports: `from webcompy.ui.headless import BarChartProps`

Props accepted by the headless `BarChart` component.

### headless.Breadcrumb

```python
def Breadcrumb(context: ComponentContext[BreadcrumbProps]) -> Any
```

Key: `webcompy.ui.headless._breadcrumb:Breadcrumb` · Exports: `from webcompy.ui.headless import Breadcrumb`

Render a semantic navigation trail.

The trail renders as a `nav` landmark containing an ordered list. Non-final items with a safe href render as links, unsafe hrefs render as plain text without an `href`, and the final item carries `aria-current="page"`. When `on_navigate` is provided for a non-final link and no navigation modifier key is pressed, the click prevents default browser navigation before invoking `on_navigate`. Decorative separators render only between items. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the breadcrumb props plus the `cls`, `cls_list`, `cls_item`, `cls_link`, `cls_current`, and `cls_separator` props.

**Returns:** The rendered headless breadcrumb element.

### headless.BreadcrumbItem

```python
class BreadcrumbItem(TypedDict, total=False)
```

Key: `webcompy.ui.headless._breadcrumb:BreadcrumbItem` · Exports: `from webcompy.ui.headless import BreadcrumbItem`

One item entry accepted by the headless `Breadcrumb` component.

### BreadcrumbProps

```python
class BreadcrumbProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._breadcrumb:BreadcrumbProps` · Exports: `from webcompy.ui.headless import BreadcrumbProps`

Props accepted by the headless `Breadcrumb` component.

### headless.Button

```python
def Button(context: ComponentContext[ButtonProps]) -> Any
```

Key: `webcompy.ui.headless._button:Button` · Exports: `from webcompy.ui.headless import Button`

Render a button with type, variant, size, and state props.

The `type` prop defaults to `button`. The `variant` and `size` props select the button presentation and are exposed via `data-variant` and `data-size` plus modifier classes, while `disabled` and `loading` suppress click activation. Each of `disabled` and `loading` accepts a plain boolean or a signal-like object; while loading, the button carries `aria-busy="true"` and is disabled. The `default` slot supplies the button content.

**Args:**

- `context`: Component context carrying the button props plus the `cls` prop and the `default` slot.

**Returns:** The rendered headless button element.

**Raises:**

- `ValueError`: If `type`, `variant`, or `size` is not a supported value.

### headless.ButtonGroup

```python
def ButtonGroup(context: ComponentContext[ButtonGroupProps]) -> Any
```

Key: `webcompy.ui.headless._button_group:ButtonGroup` · Exports: `from webcompy.ui.headless import ButtonGroup`

Render a group wrapping related buttons.

The wrapper carries `role="group"`. The `aria_label` prop supplies the accessible name for the group when provided, and the `default` slot supplies the grouped buttons.

**Args:**

- `context`: Component context carrying the `aria_label` and `cls` props plus the `default` slot.

**Returns:** The rendered headless button group element.

### headless.Card

```python
def Card(context: ComponentContext[CardProps]) -> Any
```

Key: `webcompy.ui.headless._card:Card` · Exports: `from webcompy.ui.headless import Card`

Render a structural container with header, body, and footer regions.

Card is behavior-free: it only wires named regions through so layout containers share class hooks instead of each application re-deriving them. A region element is rendered only when its slot is supplied (`header`, `default` for the body, `footer`). Part class props style individual regions; `cls` targets the root. No visual styling is emitted.

**Args:**

- `context`: Component context carrying the region class pass-through props and the `header` / `default` / `footer` slots.

**Returns:** The rendered headless card element.

### headless.ChatInput

```python
def ChatInput(context: ComponentContext[ChatInputProps]) -> Any
```

Key: `webcompy.ui.headless._chat_input:ChatInput` · Exports: `from webcompy.ui.headless import ChatInput`

Render a conversational message composer with a textarea and actions.

Enter submits trimmed non-empty text while idle, Shift+Enter inserts a newline, and Enter is suppressed during IME composition, while streaming, or while disabled. The textarea auto-grows in a live client up to `max_rows` and keeps fixed rows without inline height during server rendering. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chat input props plus the `cls`, `cls_textarea`, `cls_actions`, `cls_submit`, and `cls_stop` props.

**Returns:** The rendered headless chat input element.

### ChatInputProps

```python
class ChatInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._chat_input:ChatInputProps` · Exports: `from webcompy.ui.headless import ChatInputProps`

Props accepted by the headless `ChatInput` component.

### headless.ChatMessage

```python
def ChatMessage(context: ComponentContext[ChatMessageProps]) -> Any
```

Key: `webcompy.ui.headless._chat_message:ChatMessage` · Exports: `from webcompy.ui.headless import ChatMessage`

Render a single role-scoped conversational message bubble.

Unsafe avatar schemes are omitted entirely rather than rendered. Raw text content renders strictly as a text node, Markdown content delegates to the sanitized headless Markdown component, and default slot content renders directly. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chat message props plus the `cls`, `cls_avatar`, `cls_body`, `cls_header`, `cls_content`, `cls_timestamp`, and `cls_streaming` props.

**Returns:** The rendered headless chat message element.

### ChatMessageProps

```python
class ChatMessageProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._chat_message:ChatMessageProps` · Exports: `from webcompy.ui.headless import ChatMessageProps`

Props accepted by the headless `ChatMessage` component.

### headless.ChatThread

```python
def ChatThread(context: ComponentContext[ChatThreadProps]) -> Any
```

Key: `webcompy.ui.headless._chat_thread:ChatThread` · Exports: `from webcompy.ui.headless import ChatThread`

Render a scrolling log region holding conversational messages.

A pinned log auto-scrolls on appended and in-place growth in a live client, scrolling up pauses it and reveals a jump-to-bottom button, and server rendering performs no scroll reads or observer registration. All observers, listeners, proxies, and consumers are torn down on destroy. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chat thread props plus the `cls`, `cls_list`, and `cls_jump_button` props.

**Returns:** The rendered headless chat thread element.

### ChatThreadProps

```python
class ChatThreadProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._chat_thread:ChatThreadProps` · Exports: `from webcompy.ui.headless import ChatThreadProps`

Props accepted by the headless `ChatThread` component.

### headless.Checkbox

```python
def Checkbox(context: ComponentContext[CheckboxProps]) -> Any
```

Key: `webcompy.ui.headless._checkbox:Checkbox` · Exports: `from webcompy.ui.headless import Checkbox`

Render a native checkbox bound through the framework `:bind` mechanism.

The checkbox binds to either a forms-module `Field` carrying a `bool` value (`field` prop) or a raw value (`value` plus optional `on_change`); supplying both is an error. When a standalone `label` prop is given the input is wrapped in a native `<label>` for implicit association; inside a `FormField` the `label` prop is ignored because the FormField supplies the caption, and the native input adopts the field's generated ids instead. In the touched-invalid state the input carries `data-state="invalid"` and `aria-invalid`.

**Args:**

- `context`: Component context with the checkbox props. `cls` targets the root element (the wrapping label when present, otherwise the input), `cls_input` the input element, and `cls_label` the standalone label.

**Returns:** The rendered checkbox element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### headless.Chip

```python
def Chip(context: ComponentContext[ChipProps]) -> Any
```

Key: `webcompy.ui.headless._chip:Chip` · Exports: `from webcompy.ui.headless import Chip`

Render a tag label with an optional dismiss button.

The remove button renders when `removable` is set or an `on_remove` callback is provided; activating it invokes `on_remove` once unless the chip is `disabled`. A signal `removable` shows and hides the remove button reactively, and a signal `variant` updates `data-variant` reactively (the attribute is omitted while the variant is `None`). `remove_label` supplies the remove button's `aria-label` and `variant`, when given, is exposed as `data-variant`. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chip props plus the `cls`, `cls_label`, and `cls_remove` props.

**Returns:** The rendered headless chip element.

### ChipProps

```python
class ChipProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._chip:ChipProps` · Exports: `from webcompy.ui.headless import ChipProps`

Props accepted by the headless `Chip` component.

### headless.Code

```python
def Code(context: ComponentContext[CodeProps]) -> Any
```

Key: `webcompy.ui.headless._code:Code` · Exports: `from webcompy.ui.headless import Code`

Render inline code content.

The `default` slot supplies the inline code content.

**Args:**

- `context`: Component context carrying the `cls` prop plus the `default` slot.

**Returns:** The rendered headless code element.

### headless.CodeInput

```python
def CodeInput(context: ComponentContext[CodeInputProps]) -> Any
```

Key: `webcompy.ui.headless._code_input:CodeInput` · Exports: `from webcompy.ui.headless import CodeInput`

Render a monospace code editor with optional line numbers.

The editor renders a textarea with spellcheck disabled, an optional line-number gutter counting lines from the current value, and an optional language badge. Tab inserts the configured indent at the selection unless Escape armed focus escape, the control is disabled, or it is readonly, in which case Tab moves focus out without inserting. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the code input props plus the `cls`, `cls_gutter`, `cls_line_number`, `cls_textarea`, and `cls_language` props.

**Returns:** The rendered headless code input element.

### CodeInputProps

```python
class CodeInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._code_input:CodeInputProps` · Exports: `from webcompy.ui.headless import CodeInputProps`

Props accepted by the headless `CodeInput` component.

### headless.Collapse

```python
def Collapse(context: ComponentContext[CollapseProps]) -> Any
```

Key: `webcompy.ui.headless._collapse:Collapse` · Exports: `from webcompy.ui.headless import Collapse`

Render a disclosure trigger with an animated content region.

The trigger is a `button` carrying `aria-expanded`, `aria-controls`, and `data-state="open" | "closed"`. Activating it expands/collapses the content region, which is mounted only while open and animates through the Transition capability (a None-to-element swap, so the enter/leave sequences always run). While mounted the content element carries `data-state="open"`. The open state follows the overlay control model: an omitted `open` prop lets the component own internal state (uncontrolled); a signal-like value is written through on toggle; a plain boolean keeps the component parent-driven with changes delivered to `on_toggle`. Generated ids are per-instance and hydration-stable. No visual styling is emitted; animate the natural height in the themed layer via CSS-only techniques (see the themed Collapse documentation).

**Args:**

- `context`: Component context carrying the `open`, `on_toggle`, `transition_name`, and class pass-through props, plus the `default` slot rendered inside the content region.

**Returns:** The rendered headless collapse element.

### headless.ColorInput

```python
def ColorInput(context: ComponentContext[ColorInputProps]) -> Any
```

Key: `webcompy.ui.headless._color_input:ColorInput` · Exports: `from webcompy.ui.headless import ColorInput`

Render a native color input synchronized with a hex text input.

The inputs bind to either a forms-module `Field` (`field` prop) or a raw `#RRGGBB` hex string value (`value` plus optional `on_change`); supplying both is an error. The native color input and the hex text input always show the same value: entering a full `#RRGGBB` hex value in either input updates the other input and the bound value, normalizing uppercase hex to lowercase. Shorthand values such as `"#fff"` and other invalid strings are rejected without overwriting the bound value or the color input, with the typed draft text retained in the text input. The native color picker carries an accessible name derived from `aria_label` or the FormField label (`Color picker` by default). In raw mode the invalid state is exposed directly via `data-state="invalid"` on the text input; inside a `FormField` the field-mode invalid state follows the canonical touched-and-invalid gating, and blurring the text input touches the field.

**Args:**

- `context`: Component context carrying the color-input props plus the `cls`, `cls_color`, and `cls_text` props.

**Returns:** The rendered headless color-input element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### ColorInputProps

```python
class ColorInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._color_input:ColorInputProps` · Exports: `from webcompy.ui.headless import ColorInputProps`

Props accepted by the headless `ColorInput` component.

### ColumnConfig

```python
class ColumnConfig:
    key: str
    label: str | None = None
    sortable: bool = True
    filterable: bool = True
    formatter: Callable[[Any], str] | None = None
    align: Literal['left', 'center', 'right'] = 'left'
```

Key: `webcompy.ui.headless._data_table:ColumnConfig` · Exports: `from webcompy.ui import ColumnConfig`, `from webcompy.ui.components import ColumnConfig`, `from webcompy.ui.headless import ColumnConfig`

Configuration for a single data table column.

**Attributes:**

- `key`: Row mapping key identifying the column values.
- `label`: Header label shown for the column, or `None` to fall back to `key`.
- `sortable`: Whether clicking the header cycles the sort order.
- `filterable`: Whether the column values participate in text filtering.
- `formatter`: Optional callable formatting a cell value for display.
- `align`: Horizontal alignment of the column cells.

### headless.Combobox

```python
def Combobox(context: ComponentContext[ComboboxProps]) -> Any
```

Key: `webcompy.ui.headless._combobox:Combobox` · Exports: `from webcompy.ui.headless import Combobox`

Render a searchable single or multi-select combobox control.

The input carries `role="combobox"` and the options render through `Teleport` to `body` wrapped in a `Transition` as a `role="listbox"` anchored to the input by default. Typing filters options case-insensitively in `client` search mode or reports the query through `on_search` leaving the options unfiltered in `external` mode. Arrow keys, Home, and End move the active option, Enter selects it, and Escape closes the listbox. Selecting in single mode sets the value, displays the selected option label in the input, and closes (reverting uncommitted typing on close or blur when no external `query` is supplied); in multiple mode selected values render as removable chips and toggling keeps the listbox open. While open, capture-phase outside-click and Escape listeners plus anchor scroll/resize listeners are registered and removed on close or destroy.

**Args:**

- `context`: Component context carrying the combobox props plus the `cls`, `cls_control`, `cls_input`, `cls_chips`, `cls_chip`, `cls_listbox`, `cls_option`, and `cls_empty` props.

**Returns:** The rendered headless combobox element.

### headless.ComboboxOption

```python
class ComboboxOption(TypedDict, total=False)
```

Key: `webcompy.ui.headless._combobox:ComboboxOption` · Exports: `from webcompy.ui.headless import ComboboxOption`

Props accepted by one headless `Combobox` option entry.

### ComboboxProps

```python
class ComboboxProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._combobox:ComboboxProps` · Exports: `from webcompy.ui.headless import ComboboxProps`

Props accepted by the headless `Combobox` component.

### headless.Container

```python
def Container(context: ComponentContext[ContainerProps]) -> Any
```

Key: `webcompy.ui.headless._container:Container` · Exports: `from webcompy.ui.headless import Container`

Render a content container constrained to a size preset.

The `size` preset (`sm`, `md`, `lg`, `xl`, or `full`; default `lg`) is exposed via `data-size` and a modifier class so styling hooks can target it. The `default` slot supplies the constrained content.

**Args:**

- `context`: Component context carrying the `size` and class pass-through props plus the `default` slot.

**Returns:** The rendered headless container element.

**Raises:**

- `ValueError`: If `size` is not a supported preset.

### headless.CopyButton

```python
def CopyButton(context: ComponentContext[CopyButtonProps]) -> Any
```

Key: `webcompy.ui.headless._copy_button:CopyButton` · Exports: `from webcompy.ui.headless import CopyButton`

Render a button that copies text via the clipboard port.

Click activation writes the current `text` value through the DI-provided clipboard port scheduled on the async scheduler port, exposing `data-state="idle"`, `"copied"`, or `"error"` on the root element with an accessible status announcement for the outcome. Changing a `SignalBase` `text` or `reset_key` returns the state to `"idle"` (plain values are captured at setup and do not trigger a reset), a failure to resolve the clipboard or scheduler port sets `"error"` with a `"Copy failed"` announcement, and a no-op clipboard port keeps the state at `"idle"` without error. The `default` slot supplies the button label.

**Args:**

- `context`: Component context carrying the copy props plus the `cls` and `cls_status` props and the `default` slot.

**Returns:** The rendered headless copy button element.

### CopyButtonProps

```python
class CopyButtonProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._copy_button:CopyButtonProps` · Exports: `from webcompy.ui.headless import CopyButtonProps`

Props accepted by the headless `CopyButton` component.

### headless.DataEditor

```python
def DataEditor(context: ComponentContext[DataEditorProps]) -> Any
```

Key: `webcompy.ui.headless._data_editor:DataEditor` · Exports: `from webcompy.ui.headless import DataEditor`

Render an editable data grid with inline cell editors.

The grid binds to either a forms-module `Field` (`field` prop) or a `value` (plain sequence, duck-typed scientific tabular object, reactive signal, reactive query result, or `None`, plus optional `on_change`); supplying both is an error. Scientific tabular inputs (`ArrowTableBytes`, PyArrow tables/batches, polars/pandas data frames, non-empty columnar mappings, and 1D/2D arrays) are accepted without importing optional libraries. Zero-row schemas retain column headers across empty rendering, dynamic row addition, and static resets. Optional `max_rows` caps materialized rows (`None` means unlimited). Valid cell edits and dynamic row additions and deletions stage locally, write a fresh snapshot back to writable signals only, and report fresh copies (`list[dict[str, Any]]`) through `on_change` and `on_diff`. Reactive query results stay read-only, defer data validation while loading or errored, and preserve local drafts across upstream refetches until `reset_token` resyncs.

**Args:**

- `context`: Component context carrying the data editor props plus the `cls`, `cls_table`, `cls_row`, `cls_cell`, and `cls_actions` props.

**Returns:** The rendered headless data editor element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.
- `TypeError`: When data, columns, row_key, or select options have an unsupported shape.
- `ValueError`: When `num_rows`, an editor type, select options, or row keys are invalid.

### DataEditorProps

```python
class DataEditorProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._data_editor:DataEditorProps` · Exports: `from webcompy.ui.headless import DataEditorProps`

Props accepted by the headless `DataEditor` component.

### headless.DataTable

```python
def DataTable(context: ComponentContext[DataTableProps]) -> Any
```

Key: `webcompy.ui.headless._data_table:DataTable` · Exports: `from webcompy.ui.headless import DataTable`

Render tabular data through a filter, sort, paginate pipeline.

`data` accepts a plain or signal sequence of mappings, dataclass instances, or `to_dict` objects, duck-typed scientific tabular objects (`ArrowTableBytes`, PyArrow tables/batches, polars/pandas data frames, non-empty columnar mappings, and 1D/2D arrays) without importing optional libraries, or a duck-typed reactive query result exposing `data`, `error`, `state`, `is_loading`, `is_fetching`, `is_stale`, and `refetch`. Optional `max_rows` caps materialized rows (`None` means unlimited). Zero-row schemas retain column headers alongside the empty state and emit header-only CSV output on export. Invalid shapes raise `TypeError` or `ValueError`. Query states render loading, error (with a Retry button scheduling `refetch()` on the async scheduler port), and empty views, while fetching/stale flags surface as root indicators. Rows transform in filter, sort, paginate order; sortable headers cycle `aria-sort` ascending, descending, none (the attribute is emitted only on sortable columns of a sortable table); inferred columns are the ordered union of schema and row keys. `filterable`, `exportable`, `sortable`, `selectable`, and the presence of `page_size` are structural props read once at setup, so toggling them after mount does not add or remove the toolbar, sort buttons, `aria-sort` attributes, selection checkboxes, or footer pagination (the `page_size` value itself remains reactive). Selection (keyed by `row_key`) resets whenever the filter query or page changes; and CSV export writes filtered and sorted rows through the client download helper unless `on_export` overrides it. Controlled and manual modes are configured through `manual`, `manual_pagination`, `manual_sorting`, `manual_filtering`, `total_rows`, `on_page_change`, `sort_by`, `sort_direction`, `on_sort_change`, `on_filter_change`, `filter_debounce_ms`, `loading`, and `fetching`. When `manual_pagination` is enabled and `row_key` is omitted, rows are keyed by 0-based page-local position. Legacy `class_name`/`class_*` props and rows with unsupported shapes raise `TypeError`.

**Args:**

- `context`: Component context carrying the data table props plus the `cls` and `cls_*` part props.

**Returns:** The rendered headless data table element.

### DataTableProps

```python
class DataTableProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._data_table:DataTableProps` · Exports: `from webcompy.ui.headless import DataTableProps`

Props accepted by the headless `DataTable` component.

`filterable`, `exportable`, `sortable`, `selectable`, and the presence of `page_size` are structural props read once at setup; toggling them after mount does not add or remove the toolbar, sort buttons, `aria-sort` attributes, selection checkboxes, or footer pagination.

### headless.DateInput

```python
def DateInput(context: ComponentContext[DateInputProps]) -> Any
```

Key: `webcompy.ui.headless._date_input:DateInput` · Exports: `from webcompy.ui.headless import DateInput`

Render a native date input bound to an ISO date string value.

The input binds to either a forms-module `Field` (`field` prop) or a raw ISO `YYYY-MM-DD` string value (`value` plus optional `on_change`); supplying both is an error. Only real calendar dates within the optional `min`/`max` bounds are committed: impossible dates such as `"2026-02-30"` and out-of-bounds dates leave the bound value unchanged and are flagged invalid, with the typed draft text retained in the input. Clearing the input commits `None`. In raw mode the invalid state is exposed directly via `data-state="invalid"`; inside a `FormField` the field-mode invalid state follows the canonical touched-and-invalid gating (`aria-invalid`, `aria-describedby`, `data-state="invalid"`) until the input is blurred.

**Args:**

- `context`: Component context carrying the date-input props plus the `cls` and `cls_input` props.

**Returns:** The rendered headless date-input element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### DateInputProps

```python
class DateInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._date_input:DateInputProps` · Exports: `from webcompy.ui.headless import DateInputProps`

Props accepted by the headless `DateInput` component.

### headless.DateRangeInput

```python
def DateRangeInput(context: ComponentContext[DateRangeInputProps]) -> Any
```

Key: `webcompy.ui.headless._date_range_input:DateRangeInput` · Exports: `from webcompy.ui.headless import DateRangeInput`

Render start and end native date inputs bound to an ISO date range.

The inputs bind to either a forms-module `Field` (`field` prop) or a raw range value (`value` plus optional `on_change`); supplying both is an error. The range value is a `(start, end)` pair of ISO `YYYY-MM-DD` strings, where either endpoint may be `None` when cleared. A `start` equal to `end` is valid, while an inverted range (`start` after `end`), an impossible calendar date, or an endpoint outside the optional `min`/`max` bounds is flagged invalid without committing, with the typed draft text retained in the edited input. Both date inputs carry distinct accessible names derived from `aria_label` or the FormField label with ` (start)` / ` (end)` suffixes (`Start date` / `End date` by default) and the state attributes (`data-state`, `aria-invalid`, `aria-describedby`). In raw mode the invalid state is exposed directly via `data-state="invalid"`; inside a `FormField` the field-mode invalid state follows the canonical touched-and-invalid gating, and blurring either endpoint touches the field.

**Args:**

- `context`: Component context carrying the date-range props plus the `cls`, `cls_start`, and `cls_end` props.

**Returns:** The rendered headless date-range-input element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### DateRangeInputProps

```python
class DateRangeInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._date_range_input:DateRangeInputProps` · Exports: `from webcompy.ui.headless import DateRangeInputProps`

Props accepted by the headless `DateRangeInput` component.

### headless.DateTimeInput

```python
def DateTimeInput(context: ComponentContext[DateTimeInputProps]) -> Any
```

Key: `webcompy.ui.headless._date_time_input:DateTimeInput` · Exports: `from webcompy.ui.headless import DateTimeInput`

Render a native datetime-local input bound to a naive local ISO datetime string.

The input binds to either a forms-module `Field` (`field` prop) or a raw value (`value` plus optional `on_change`); supplying both is an error. Only strict ASCII naive local ISO datetimes within the optional `min`/`max` bounds are committed, preserving the supplied seconds precision. Unparseable or out-of-bounds text leaves the bound value unchanged and is retained in the input. Clearing the input commits `None`. In raw mode the invalid state is exposed directly via `data-state="invalid"`; inside a `FormField` the field-mode invalid state follows the canonical touched-and-invalid gating until the input is blurred.

**Args:**

- `context`: Component context carrying the datetime-input props plus the `cls` and `cls_input` props.

**Returns:** The rendered headless datetime-input element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied, `on_change` is given without a bound value, or the bound value signal is not writable.

### DateTimeInputProps

```python
class DateTimeInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._date_time_input:DateTimeInputProps` · Exports: `from webcompy.ui.headless import DateTimeInputProps`

Props accepted by the headless `DateTimeInput` component.

### headless.Divider

```python
def Divider(context: ComponentContext[DividerProps]) -> Any
```

Key: `webcompy.ui.headless._divider:Divider` · Exports: `from webcompy.ui.headless import Divider`

Render a separator dividing content into groups.

The `orientation` prop (`horizontal` or `vertical`; default `horizontal`) is exposed via `aria-orientation`, `data-orientation`, and a modifier class on an element carrying `role="separator"`.

**Args:**

- `context`: Component context carrying the `orientation` and class pass-through props.

**Returns:** The rendered headless divider element.

**Raises:**

- `ValueError`: If `orientation` is not `horizontal` or `vertical`.

### headless.DownloadButton

```python
def DownloadButton(context: ComponentContext[DownloadButtonProps]) -> Any
```

Key: `webcompy.ui.headless._download_button:DownloadButton` · Exports: `from webcompy.ui.headless import DownloadButton`

Render a button that downloads a payload on click.

Click activation evaluates a callable `data` payload at click time, defaults the MIME type to `text/plain;charset=utf-8` for `str` payloads and `application/octet-stream` for `bytes` payloads when `mime_type` is omitted, and dispatches through the client download helpers. A payload that is neither `str` nor `bytes` (after evaluating a callable) raises `TypeError` at click time. The `default` slot supplies the button label, wrapped in a label element targeted by `cls_label`.

**Args:**

- `context`: Component context carrying the download props plus the `cls` and `cls_label` props and the `default` slot.

**Returns:** The rendered headless download button element.

**Raises:**

- `ValueError`: If `filename` is missing or blank.

### DownloadButtonProps

```python
class DownloadButtonProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._download_button:DownloadButtonProps` · Exports: `from webcompy.ui.headless import DownloadButtonProps`

Props accepted by the headless `DownloadButton` component.

### headless.Drawer

```python
def Drawer(context: ComponentContext[DrawerProps]) -> Any
```

Key: `webcompy.ui.headless._drawer:Drawer` · Exports: `from webcompy.ui.headless import Drawer`

Render an edge drawer with the modal accessibility contract.

**Args:**

- `context`: Component context carrying drawer props and default slot.

**Returns:** The rendered drawer element.

### headless.Dropdown

```python
def Dropdown(context: ComponentContext[DropdownProps]) -> Any
```

Key: `webcompy.ui.headless._dropdown:Dropdown` · Exports: `from webcompy.ui.headless import Dropdown`

Render a dropdown trigger and menu with keyboard navigation.

The trigger is a button and the menu is a `role="menu"` list whose items carry `role="menuitem"`. The menu renders through `Teleport` to `body` wrapped in a `Transition`. While open, the menu is anchored to the trigger: the trigger rect is measured through the DOM port and supplied as inline `top`/`left` or `top`/`right` offsets, re-measured on document scroll and window resize.

**Args:**

- `context`: Component context with dropdown props and named slots `trigger` and `default`. `align` (`"start"` or `"end"`) picks the horizontal anchor edge; `positioning` (`"anchor"` or `"none"`) disables the built-in anchoring when set to `"none"`.

**Returns:** The rendered dropdown element.

### EditorColumnConfig

```python
class EditorColumnConfig(TypedDict, total=False)
```

Key: `webcompy.ui.headless._data_editor:EditorColumnConfig` · Exports: `from webcompy.ui import EditorColumnConfig`, `from webcompy.ui.components import EditorColumnConfig`, `from webcompy.ui.headless import EditorColumnConfig`

Column configuration for one editable `DataEditor` column.

**Attributes:**

- `key`: Row mapping key identifying the column values.
- `label`: Header label shown for the column, or `None` to fall back to `key`.
- `sortable`: Whether the column values participate in sorting.
- `filterable`: Whether the column values participate in filtering.
- `formatter`: Optional callable formatting a cell value for display.
- `align`: Horizontal alignment of the column cells.
- `editable`: Whether cells in the column may be edited. Omitted values default to `True` at runtime.
- `editor_type`: Inline editor kind for the column: `"text"`, `"number"`, `"bool"`, or `"select"`. Omitted values default to `"text"` at runtime.
- `options`: Choices for a `"select"` column, as option mappings or bare label strings.
- `default_value`: Initial value used for cells in newly added rows. The presence of this key distinguishes an explicit `None` default from an omitted default.

### headless.EmptyState

```python
def EmptyState(context: ComponentContext[EmptyStateProps]) -> Any
```

Key: `webcompy.ui.headless._empty_state:EmptyState` · Exports: `from webcompy.ui.headless import EmptyState`

Render an empty-state placeholder with icon, text, and action areas.

The `icon`, `title`, `description`, and `action` slots render their content when supplied; the `title` and `description` props act as fallbacks for the matching slots, and a supplied slot overrides its prop. A region element renders only when its slot or fallback prop supplies content; a signal `title` or `description` region appears and disappears reactively as its text becomes non-empty or empty. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the empty-state props plus the `cls`, `cls_icon`, `cls_title`, `cls_description`, and `cls_action` props and the `icon`, `title`, `description`, and `action` slots.

**Returns:** The rendered headless empty-state element.

### EmptyStateProps

```python
class EmptyStateProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._empty_state:EmptyStateProps` · Exports: `from webcompy.ui.headless import EmptyStateProps`

Props accepted by the headless `EmptyState` component.

### headless.Feedback

```python
def Feedback(context: ComponentContext[FeedbackProps]) -> Any
```

Key: `webcompy.ui.headless._feedback:Feedback` · Exports: `from webcompy.ui.headless import Feedback`

Render a headless feedback rating control.

The control renders a `radiogroup` of `radio` options for the selected `variant`: `"thumbs"` (the default; `0` for down and `1` for up), `"faces"` (`0..4`), or `"stars"` (`1..5`). The rating binds to either a forms-module `Field` (`field` prop) or a raw value (`value` plus optional `on_change`); supplying both is an error, and an explicit `value=None` stays bound. Re-activating the selected option clears to `None` when `clearable` is true (the default) and retains the value when it is false. `ArrowRight` and `ArrowLeft` wrap the selection and focus, and `Home` and `End` jump to the first and last options; `Space` and `Enter` activation is left to the native button click synthesis. When `disabled` is true, every option button is disabled and ignores clicks and keys. `required` maps to `aria-required` on the group container.

**Args:**

- `context`: Component context carrying the feedback props plus the `cls` and `cls_option` props.

**Returns:** The rendered headless feedback element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied, `on_change` is given without a bound value, or the bound value signal is not writable.
- `ValueError`: When `variant` is not a supported value.

### FeedbackProps

```python
class FeedbackProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._feedback:FeedbackProps` · Exports: `from webcompy.ui.headless import FeedbackProps`

Props accepted by the headless `Feedback` component.

### headless.Figure

```python
def Figure(context: ComponentContext[FigureProps]) -> Any
```

Key: `webcompy.ui.headless._figure:Figure` · Exports: `from webcompy.ui.headless import Figure`

Render an image from bytes, URL, Matplotlib figure/axes, or PIL image.

Binary `src` values as well as Matplotlib `Figure` / `Axes` and PIL `Image` objects are coerced once per assignment into image bytes (without importing optional libraries or retaining the raw figure reference) and rendered through a reactive `blob:` URL minted by `use_blob_url` with a MIME type fixed at setup time from the `mime_type` prop or the coerced initial bytes. Images always render via `<img>` with the `alt` text, never as inline `<svg>`. String URLs render directly after rejecting `javascript:`, `data:`, and `vbscript:` schemes. Optional `dpi` forwards resolution to Matplotlib `savefig`; optional `close_figure` closes Matplotlib figures only when `matplotlib.pyplot` is already loaded. The root carries a `data-state` of `loading`, `ready`, or `empty`; a truthy `loading` shows a `role="status"` overlay. An optional caption renders from the `caption` prop or the `caption` slot. When `zoomable` is true (the default) a zoom button and image click open a zoom `Modal` that closes on Escape, backdrop click, or its close button. When `downloadable` is omitted, it defaults at setup time from the coerced initial `src` (enabled for binary or coerced figure output, disabled for URL-only or `None`; pass `downloadable=True` when a signal starts non-binary and later receives bytes or figure objects). Downloads call `download_bytes` with the fixed MIME type and derive the default filename extension from that MIME type. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the figure props and the optional `caption` slot.

**Returns:** The rendered headless figure element.

### FigureProps

```python
class FigureProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._figure:FigureProps` · Exports: `from webcompy.ui.headless import FigureProps`

Props accepted by the headless `Figure` component.

### headless.FileDropzone

```python
def FileDropzone(context: ComponentContext[FileDropzoneProps]) -> Any
```

Key: `webcompy.ui.headless._file_dropzone:FileDropzone` · Exports: `from webcompy.ui.headless import FileDropzone`

Render an accessible drag-and-drop and click/keyboard file dropzone.

Tracks nested `dragenter` / `dragleave` balance via `drag_depth` to prevent child-crossing flicker, ignores non-file drags using `FilePort.has_file_payload`, filters both `@change` and `@drop` against `accept` via `matches_accept`, and preserves browser User Activation using a native `<label for>` paired with a visually hidden `<input type="file">`. Providing a `default` slot replaces the built-in prompt, hint, and file summary. Passing a plain list to `value` seeds initial state only; pass a `Signal` or `Field` for live updates. Supplying both `field` and `value` raises `WebComPyException`.

**Args:**

- `context`: Component context carrying dropzone props and optional default slot content.

**Returns:** The rendered headless file dropzone element.

### headless.FileDropzoneProps

```python
class FileDropzoneProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._file_dropzone:FileDropzoneProps` · Exports: `from webcompy.ui.headless import FileDropzoneProps`

Props for the headless `FileDropzone` component.

### headless.FileInput

```python
def FileInput(context: ComponentContext[FileInputProps]) -> Any
```

Key: `webcompy.ui.headless._file_input:FileInput` · Exports: `from webcompy.ui.headless import FileInput`

Render an accessible file input preserving native User Activation.

Renders a native `<label for>` trigger paired with a visually hidden `<input type="file">` so clicks and keyboard activation open the OS file picker synchronously on the main thread. Binds to `list[LocalFile]` via `field` or `value`/`on_change` (supplying both raises `WebComPyException`) without `:bind`, clears the underlying input value after selection and on empty-list resets, and places an optional Clear `<button type="button">` outside the label. Passing a plain list to `value` seeds initial state only; pass a `Signal` or `Field` for live updates.

**Args:**

- `context`: Component context carrying the file input props.

**Returns:** The rendered headless file input element.

### headless.FileInputProps

```python
class FileInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._file_input:FileInputProps` · Exports: `from webcompy.ui.headless import FileInputProps`

Props for the headless `FileInput` component.

### headless.FormField

```python
def FormField(context: ComponentContext[FormFieldProps]) -> Any
```

Key: `webcompy.ui.headless._form_field:FormField` · Exports: `from webcompy.ui.headless import FormField`

Compose a caption, a bound control, and an accessible error region.

The field's association ids are generated from the instance's hydration-stable transfer id (or taken from the `control_id`/ `error_id` props when a themed wrapper supplies them) and provided through the component DI scope for the duration of this render pass only, so controls rendered afterwards as siblings never observe them. Bound controls rendered in the default slot adopt the ids: the native control receives the `id` referenced by the caption's `<label for>`, and, while the field is touched and invalid, `aria-invalid="true"` plus an `aria-describedby` link to the error region. Error messages render only in the touched-invalid state, so an invalid-but-untouched form shows nothing on load. Group controls (`RadioGroup`) self-label with a `legend`; pass no `label` here for those. The root carries `data-state` following the same gating. The `field` prop is required; raw value mode controls are used without a FormField.

**Args:**

- `context`: Component context with the field props and the control slot content. `cls` targets the root, `cls_label` the caption, `cls_control` the control wrapper, and `cls_error` the error region.

**Returns:** The rendered wrapper element.

**Raises:**

- `WebComPyException`: When no `field` prop is given.

### headless.Grid

```python
def Grid(context: ComponentContext[GridProps]) -> Any
```

Key: `webcompy.ui.headless._grid:Grid` · Exports: `from webcompy.ui.headless import Grid`

Render a grid arranging its children into a column layout.

The `columns` prop (a positive integer; default `1`) is exposed via `data-columns` and the `--wc-grid-columns` custom property. The optional `gap` string is exposed via `data-gap` and the `--wc-grid-gap` custom property. The `default` slot supplies the gridded children.

**Args:**

- `context`: Component context carrying the `columns`, `gap`, and class pass-through props plus the `default` slot.

**Returns:** The rendered headless grid element.

**Raises:**

- `ValueError`: If `columns` is not a positive integer.

### headless.Heading

```python
def Heading(context: ComponentContext[HeadingProps]) -> Any
```

Key: `webcompy.ui.headless._heading:Heading` · Exports: `from webcompy.ui.headless import Heading`

Render a semantic heading element for the requested `level`.

The `level` prop (an integer from 1 to 6; default `2`) selects the heading element rendered, and the `default` slot supplies the heading content.

**Args:**

- `context`: Component context carrying the `level` and `cls` props plus the `default` slot.

**Returns:** The rendered headless heading element.

**Raises:**

- `ValueError`: If `level` is not an integer in the range 1 to 6.

### headless.IconButton

```python
def IconButton(context: ComponentContext[IconButtonProps]) -> Any
```

Key: `webcompy.ui.headless._icon_button:IconButton` · Exports: `from webcompy.ui.headless import IconButton`

Render an icon-only button labelled via `aria_label`.

The `type` prop defaults to `button`. The `variant` and `size` props select the button presentation and are exposed via `data-variant` and `data-size` plus modifier classes, while `disabled` and `loading` suppress click activation. Each of `disabled` and `loading` accepts a plain boolean or a signal-like object; while loading, the button carries `aria-busy="true"` and is disabled. The `aria_label` prop must be a non-blank string supplying the accessible name for the icon-only control. The `icon` slot supplies the icon content and the `default` slot supplies any additional content.

**Args:**

- `context`: Component context carrying the button props plus the `aria_label` and `cls` props and the `icon` and `default` slots.

**Returns:** The rendered headless icon button element.

**Raises:**

- `ValueError`: If `aria_label` is missing or blank, or if `type`, `variant`, or `size` is not a supported value.

### headless.Input

```python
def Input(context: ComponentContext[InputProps]) -> Any
```

Key: `webcompy.ui.headless._input:Input` · Exports: `from webcompy.ui.headless import Input`

Render a native text input bound through the framework `:bind` mechanism.

The input binds to either a forms-module `Field` (`field` prop) or a raw value (`value` plus optional `on_change`); supplying both is an error. The `min`, `max`, and `step` props are forwarded to the native element whenever they are not `None`, so a bound numeric zero renders as `"0"` or `"0.0"` instead of being omitted. Inside a `FormField` the native element adopts the field's generated ids so the label association and error description resolve; standalone the control renders without them. In the touched-invalid state the input carries `data-state="invalid"` and `aria-invalid`.

**Args:**

- `context`: Component context with the input props. `input_type` selects the native type (one of text, email, password, search, tel, url, number) and stays static.

**Returns:** The rendered native `<input>` element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied, an unsupported `input_type` is requested, or `on_change` is given without a bound value.

### headless.JsonViewer

```python
def JsonViewer(context: ComponentContext[JsonViewerProps]) -> Any
```

Key: `webcompy.ui.headless._json_viewer:JsonViewer` · Exports: `from webcompy.ui.headless import JsonViewer`

Render a collapsible JSON tree from the `data` prop.

Mapping and sequence values render as a `role="tree"` viewer whose nodes start expanded when their depth is below `expand_depth` and can be toggled individually afterwards. Keys and string values render strictly as text, circular references and excessively deep or non-JSON values render deterministic fallback text without raising, and the copy action writes a safely serialized JSON text through the clipboard port. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the JSON viewer props.

**Returns:** The rendered headless JSON viewer element.

### JsonViewerProps

```python
class JsonViewerProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._json_viewer:JsonViewerProps` · Exports: `from webcompy.ui.headless import JsonViewerProps`

Props accepted by the headless `JsonViewer` component.

### headless.Kbd

```python
def Kbd(context: ComponentContext[KbdProps]) -> Any
```

Key: `webcompy.ui.headless._kbd:Kbd` · Exports: `from webcompy.ui.headless import Kbd`

Render a keyboard shortcut label.

The `default` slot supplies the keyboard shortcut content.

**Args:**

- `context`: Component context carrying the `cls` prop plus the `default` slot.

**Returns:** The rendered headless kbd element.

### headless.KeyValue

```python
def KeyValue(context: ComponentContext[KeyValueProps]) -> Any
```

Key: `webcompy.ui.headless._key_value:KeyValue` · Exports: `from webcompy.ui.headless import KeyValue`

Render key-value pairs inside a definition list.

Items are supplied as an ordered mapping or a sequence of `(key, value)` pairs rendered as `<dt>`/`<dd>` elements in order, each pair wrapped in an item element carrying `cls_item`. When `copyable` is set, each item gains a copy button writing the stringified value through the DI clipboard port scheduled on the async scheduler port; failures never surface as unhandled task exceptions. A signal `copyable` shows and hides the copy buttons reactively. When `items` is a signal, adding, removing, or updating entries re-renders the definition list reactively, and a signal `layout` updates `data-layout` reactively. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the key-value props plus the `cls`, `cls_item`, `cls_key`, `cls_value`, and `cls_copy` props.

**Returns:** The rendered headless key-value element.

### KeyValueProps

```python
class KeyValueProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._key_value:KeyValueProps` · Exports: `from webcompy.ui.headless import KeyValueProps`

Props accepted by the headless `KeyValue` component.

### headless.LineChart

```python
def LineChart(context: ComponentContext[LineChartProps]) -> Any
```

Key: `webcompy.ui.headless._line_chart:LineChart` · Exports: `from webcompy.ui.headless import LineChart`

Render a responsive SVG line chart.

`data` accepts row mappings, dataclass instances, `to_dict` objects, duck-typed scientific tabular objects (without importing optional libraries), a signal holding rows, a reactive query result, or `None`; optional `max_rows` caps materialized rows (`None` means unlimited); invalid shapes and invalid `x`/`y` prop types raise `TypeError` or `ValueError`. Query error and loading states take precedence over empty and ready rendering, serve only an HTML status region (with a scheduling Retry action in the error state), and defer data validation until both clear. Ready charts render finite split path segments and focusable circle markers with wrapped `data-series-index` values and no color styling attributes. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chart data props plus the `title`, `aria_label`, `legend`, `cls`, `cls_svg`, `cls_legend`, and `cls_tooltip` props.

**Returns:** The rendered headless line chart element.

### LineChartProps

```python
class LineChartProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._line_chart:LineChartProps` · Exports: `from webcompy.ui.headless import LineChartProps`

Props accepted by the headless `LineChart` component.

### headless.LinkButton

```python
def LinkButton(context: ComponentContext[LinkButtonProps]) -> Any
```

Key: `webcompy.ui.headless._link_button:LinkButton` · Exports: `from webcompy.ui.headless import LinkButton`

Render a headless link button anchor.

The anchor displays its `default` slot. The `href` URL must pass the shared allowlist validation with the `http`, `https`, and `mailto` schemes; an omitted, `None`, non-string, or unsafe initial `href` raises synchronously, including while `disabled` is true. A later unsafe reactive `href` update omits the `href` attribute before the error is reported. When `external` is true, `target` becomes `"_blank"` and the `noopener` and `noreferrer` tokens are merged into `rel`; the same merge applies when the effective target is `"_blank"`. While `disabled` is true, `href`, `target`, and `rel` are omitted and the anchor carries `role="link"` with `aria-disabled="true"`.

**Args:**

- `context`: Component context carrying the link props plus the `cls` prop and the `default` slot.

**Returns:** The rendered headless link button element.

### LinkButtonProps

```python
class LinkButtonProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._link_button:LinkButtonProps` · Exports: `from webcompy.ui.headless import LinkButtonProps`

Props accepted by the headless `LinkButton` component.

### headless.Markdown

```python
def Markdown(context: ComponentContext[MarkdownProps | str | SignalBase[str] | None]) -> Any
```

Key: `webcompy.ui.headless._markdown:Markdown` · Exports: `from webcompy.ui.headless import Markdown`

Render a pre-sanitized Markdown string reactively.

Content is accepted as a props mapping with a `content` value, as a direct string, as a signal or computed via the props mapping, or passed directly as a signal or computed. Prose is sanitized outside code spans and fenced blocks before rendering. Signal-backed content re-renders through a monotonic version key. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the Markdown props or a direct content value.

**Returns:** The rendered headless Markdown element.

### MarkdownProps

```python
class MarkdownProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._markdown:MarkdownProps` · Exports: `from webcompy.ui.headless import MarkdownProps`

Props accepted by the headless `Markdown` component.

### headless.Math

```python
def Math(context: ComponentContext[MathProps]) -> Any
```

Key: `webcompy.ui.headless._math:Math` · Exports: `from webcompy.ui.headless import Math`

Render a LaTeX expression as MathML Core.

The expression is converted to native MathML Core in pure Python, or delegated to a `MathRenderer` provided through the DI `MATH_RENDERER_KEY` when one is present in scope. Malformed, deeply nested, or unsafe expressions fall back to strictly escaped source text inside a fallback wrapper. The root element carries `data-display` and `data-state` attributes, and signal-backed `latex` or `display` props re-render on change. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the `latex`, `display`, `cls`, and `cls_fallback` props.

**Returns:** The rendered headless math element.

### MathProps

```python
class MathProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._math:MathProps` · Exports: `from webcompy.ui.headless import MathProps`

Props accepted by the headless `Math` component.

### MediaTrack

```python
class MediaTrack(TypedDict)
```

Key: `webcompy.ui.headless._video_player:MediaTrack` · Exports: `from webcompy.ui import MediaTrack`, `from webcompy.ui.components import MediaTrack`, `from webcompy.ui.headless import MediaTrack`

Metadata describing a single timed text track for a video player.

### headless.MenuButton

```python
def MenuButton(context: ComponentContext[MenuButtonProps]) -> Any
```

Key: `webcompy.ui.headless._menu_button:MenuButton` · Exports: `from webcompy.ui.headless import MenuButton`

Render a headless menu button with an anchored menu.

The trigger is a `button` with `aria-haspopup="menu"`; the `trigger` slot overrides the `label` prop as its content, and omitting both renders an empty trigger button. While open, the `role="menu"` listing renders instantly through `Teleport` to `body`, anchored to the trigger unless `positioning` is `"none"`. Activating an enabled item refocuses the trigger, closes the menu, and then invokes the item callback once. Escape closes and refocuses only while open, a capture-phase outside click closes, and a reactive `disabled` transition to true closes without moving focus.

**Args:**

- `context`: Component context carrying the menu button props plus the `trigger` slot.

**Returns:** The rendered headless menu button element.

**Raises:**

- `TypeError`: When `items` is not a sequence of mappings (or is a bare string or binary value), or when an entry is not a mapping.
- `ValueError`: When an entry is missing a string `label` or a callable `on_select`, or when `placement`, `align`, or `positioning` is not a supported value.

### MenuButtonProps

```python
class MenuButtonProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._menu_button:MenuButtonProps` · Exports: `from webcompy.ui.headless import MenuButtonProps`

Props accepted by the headless `MenuButton` component.

### MenuItem

```python
class MenuItem(TypedDict, total=True)
```

Key: `webcompy.ui.headless._menu_button:MenuItem` · Exports: `from webcompy.ui import MenuItem`, `from webcompy.ui.components import MenuItem`, `from webcompy.ui.headless import MenuItem`

One selectable entry in a `MenuButton` menu.

**Attributes:**

- `label`: Visible menu item label.
- `on_select`: Callback invoked once when the item is activated.
- `disabled`: Whether this item is disabled.

### headless.Modal

```python
def Modal(context: ComponentContext[ModalProps]) -> Any
```

Key: `webcompy.ui.headless._modal:Modal` · Exports: `from webcompy.ui.headless import Modal`

Render an accessible modal dialog without visual styling.

The dialog renders through `Teleport` to `body` wrapped in a `Transition`. While open, focus is trapped, Escape invokes `on_close`, and an optional backdrop click invokes `on_close`. Focus returns to the trigger on close.

**Args:**

- `context`: Component context carrying modal props and the default slot for panel content.

**Returns:** The rendered modal element.

### headless.NumberInput

```python
def NumberInput(context: ComponentContext[NumberInputProps]) -> Any
```

Key: `webcompy.ui.headless._number_input:NumberInput` · Exports: `from webcompy.ui.headless import NumberInput`

Render a numeric input with bounded stepper buttons.

The input binds to either a forms-module `Field` (`field` prop) or a raw numeric value (`value` plus optional `on_change`); supplying both is an error. Stepping uses exact `Decimal` arithmetic clamped to `[min, max]`, where `min` or `max` of `None` leaves that side unbounded. Finite out-of-range typed input is clamped on blur, while unparseable intermediate text leaves the bound value unchanged and stays in the field. Inside a `FormField` the control follows the canonical touched-and-invalid state attributes.

**Args:**

- `context`: Component context carrying the number-input props plus the `cls`, `cls_input`, `cls_step_up`, and `cls_step_down` props.

**Returns:** The rendered headless number-input element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.
- `ValueError`: When `step` is not positive, `min` exceeds `max`, or a fractional `step` is used with an `int`-valued signal.

### NumberInputProps

```python
class NumberInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._number_input:NumberInputProps` · Exports: `from webcompy.ui.headless import NumberInputProps`

Props accepted by the headless `NumberInput` component.

### headless.Pagination

```python
def Pagination(context: ComponentContext[PaginationProps]) -> Any
```

Key: `webcompy.ui.headless._pagination:Pagination` · Exports: `from webcompy.ui.headless import Pagination`

Render bounded pagination controls with an `aria-current` page.

The `page` prop may be a plain integer (uncontrolled: an internal state seeded from it drives the active page), a `SignalBase` (written through on navigation when writable), or omitted (uncontrolled starting at page 1). `total_pages` accepts the same shapes; values of `0` or `1` disable both navigation buttons. The displayed page is clamped to `[1, max(1, total_pages)]`, Previous is disabled on the first page and Next on the last page, and distant ranges collapse behind ellipsis indicators honouring `sibling_count` (default `1`). Every effective navigation updates the active page and invokes `on_page_change` with the new page. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the pagination props plus the `cls`, `cls_list`, `cls_item`, `cls_button`, `cls_prev`, `cls_next`, and `cls_ellipsis` props.

**Returns:** The rendered headless pagination element.

### PaginationProps

```python
class PaginationProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._pagination:PaginationProps` · Exports: `from webcompy.ui.headless import PaginationProps`

Props accepted by the headless `Pagination` component.

### headless.ParameterForm

```python
def ParameterForm(context: ComponentContext[ParameterFormProps]) -> Any
```

Key: `webcompy.ui.headless._parameter_form:ParameterForm` · Exports: `from webcompy.ui.headless import ParameterForm`

Render staged parameter controls with explicit Apply and Reset actions.

The `fields` prop registers committed `Field` or signal targets keyed by name. Alternatively, a pre-constructed `controller` prop supplies the staged registry directly: its `fields` and `on_apply` are already bound, pairs may be added through `controller.register`, and combining a non-`None` `controller` with a non-`None` `fields` (including an empty mapping) or a non-`None` `on_apply` raises. Staged drafts are handed to the `builder` prop as a `ParameterFormController`; the builder's return value renders the control body, typically controls bound to `controller.drafts` entries. When no `builder` is given, the `default` slot renders the body instead. The controller tracks `dirty` (any draft differing from its committed value). Apply checks invalid drafts first (even untouched or value-equal drafts with parse errors) and calls `touch_all()` to surface the errors, commits nothing, and does not invoke `on_apply`; Apply while clean is then a no-op; a dirty, valid Apply commits every draft and invokes `on_apply` once with the committed values mapping. Reset restores the drafts from the committed values and clears dirty state without invoking `on_apply`. The action buttons use the `apply_label` and `reset_label` props, defaulting to `"Apply"` and `"Reset"`. The controller is disposed when the form is destroyed, safe to call repeatedly.

**Args:**

- `context`: Component context carrying the parameter-form props (`fields`, `controller`, `builder`, `on_apply`, action labels, and `disabled`) plus the `cls`, `cls_body`, `cls_actions`, `cls_apply`, and `cls_reset` props, and the `default` slot used when no `builder` prop is given.

**Returns:** The rendered headless parameter-form element.

**Raises:**

- `WebComPyException`: When a `controller` prop is combined with a non-`None` `fields` or `on_apply` prop.

### ParameterFormController

```python
class ParameterFormController:
    def __init__(
        self,
        fields: Mapping[str, Field[Any] | SignalBase[Any]] | None = None,
        on_apply: Callable[[dict[str, Any]], None] | None = None,
    ) -> None
```

Key: `webcompy.ui.headless._parameter_form:ParameterFormController` · Exports: `from webcompy.ui import ParameterFormController`, `from webcompy.ui.components import ParameterFormController`, `from webcompy.ui.headless import ParameterFormController`

Own the staged draft state handed to a `ParameterForm` builder.

Instances are created by `ParameterForm` from its `fields` and `on_apply` props, or by callers and passed through the `controller` prop. Each committed `fields` entry gets a staged draft clone: a `Field` committed target produces a draft `Field` carrying the same validators, and a signal committed target produces a plain draft signal. Callers may also construct an empty controller and add committed and draft pairs later through `register`. Controls rendered by the builder bind to the drafts, so edits stay staged until Apply commits them back to the committed targets or Reset restores them.

**Args:**

- `fields`: Committed `Field` or signal targets keyed by name, or `None` for an empty registry whose entries are added later through `register`.
- `on_apply`: Optional callback invoked once with the committed values mapping after a successful Apply.

**Attributes:**

- `drafts`: Staged draft `Field` or signal per committed key.
- `dirty`: True while any draft value differs from its committed value.

**Raises:**

- `WebComPyException`: When a committed target supplied through `fields` is neither a `Field` nor a plain writable `Signal` (for example a `Computed` or read-only signal).

#### Members

**`apply`** (method)

```python
def apply(self) -> None
```

Commit staged drafts when dirty and valid, otherwise block.

**`dispose`** (method)

```python
def dispose(self) -> None
```

Destroy reactive subscriptions owned by this controller.

**`register`** (method)

```python
def register(
    self,
    key: str,
    committed: Field[Any] | SignalBase[Any],
    draft: Field[Any] | SignalBase[Any],
) -> None
```

Register a committed and staged draft pair under `key`.

**Args:**

- `key`: Registration key for the committed and draft pair.
- `committed`: Committed `Field` or writable signal target.
- `draft`: Staged draft `Field` or writable signal target paired with `committed`.

**Raises:**

- `WebComPyException`: When `key` is already registered, when exactly one of `committed` and `draft` is a `Field`, or when either target is not writable (a `Field` whose `value` fails `is_bind_target`, or a non-`Field` target that is not a plain writable `Signal`).

**`reset`** (method)

```python
def reset(self) -> None
```

Restore every staged draft from its committed value.

**`touch_all`** (method)

```python
def touch_all(self) -> None
```

Mark every staged draft `Field` as touched.

### ParameterFormProps

```python
class ParameterFormProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._parameter_form:ParameterFormProps` · Exports: `from webcompy.ui.headless import ParameterFormProps`

Props accepted by the headless `ParameterForm` component.

The `fields` and `on_apply` props construct the form controller internally when no `controller` prop is given. A pre-constructed `controller` prop replaces both: supplying a non-`None` `fields` (including an empty mapping) or a non-`None` `on_apply` alongside a `controller` raises a `WebComPyException`, while `fields=None` and `on_apply=None` are accepted. The `builder` prop receives the controller, and the `default` slot renders the body when no builder is given.

### PillOption

```python
class PillOption(TypedDict, total=True)
```

Key: `webcompy.ui.headless._pills:PillOption` · Exports: `from webcompy.ui import PillOption`, `from webcompy.ui.components import PillOption`, `from webcompy.ui.headless import PillOption`

One option entry for the headless `Pills` component.

**Attributes:**

- `value`: Option value selected into the bound value.
- `label`: Visible pill label.
- `disabled`: Whether this option is disabled.

### headless.Pills

```python
def Pills(context: ComponentContext[PillsProps]) -> Any
```

Key: `webcompy.ui.headless._pills:Pills` · Exports: `from webcompy.ui.headless import Pills`

Render a pill group with single- or multi-selection semantics.

In `"single"` mode (the default) the group renders as a `radiogroup` of `radio` options with roving tabindex; re-activating the selected option clears to `None` when `clearable` is true. In `"multi"` mode the group renders as a `group` of toggle buttons where `None` is treated as an empty selection and arrow keys only move focus. The selection binds to either a forms-module `Field` (`field` prop) or a raw value (`value` plus optional `on_change`); supplying both is an error.

**Args:**

- `context`: Component context carrying the pills props plus the `cls` and `cls_pill` props.

**Returns:** The rendered headless pills element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied, `on_change` is given without a bound value, or the bound value signal is not writable.
- `ValueError`: When the selection mode is invalid.

### PillsProps

```python
class PillsProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._pills:PillsProps` · Exports: `from webcompy.ui.headless import PillsProps`

Props accepted by the headless `Pills` component.

### headless.Popover

```python
def Popover(context: ComponentContext[PopoverProps]) -> Any
```

Key: `webcompy.ui.headless._popover:Popover` · Exports: `from webcompy.ui.headless import Popover`

Render a non-modal popover toggled by its trigger button.

The trigger is a `button` with `aria-haspopup="dialog"`; the panel renders through `Teleport` to `body` wrapped in a `Transition` as a non-modal `role="dialog"` element anchored to the trigger by default. Clicking the trigger toggles the panel (stopping propagation); a capture-phase outside click or the Escape key closes it and returns focus to the trigger. Every close path (trigger toggle, outside click, and Escape) invokes both `on_close` and `on_open_change(False)` when provided; when neither callback is provided the component writes its internal state or external signal directly, and with callbacks the internal uncontrolled state is also closed while an external signal remains the callback's responsibility. While open, the trigger carries `aria-controls` pointing at the panel; the attribute is omitted while closed. Listeners are registered only while open and removed on close or destroy.

**Args:**

- `context`: Component context carrying popover props and the `trigger` and `default` slots. `placement` and `align` select the anchor position; `positioning` set to `"none"` disables built-in anchoring.

**Returns:** The rendered popover element.

### headless.PopoverProps

```python
class PopoverProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._popover:PopoverProps` · Exports: `from webcompy.ui.headless import PopoverProps`

Props for the headless `Popover` component.

### headless.Progress

```python
def Progress(context: ComponentContext[ProgressProps]) -> Any
```

Key: `webcompy.ui.headless._progress:Progress` · Exports: `from webcompy.ui.headless import Progress`

Render a progressbar with determinate or indeterminate semantics.

The root carries `role="progressbar"` with reactive `aria-valuemin` and `aria-valuemax` from the bounds props; reversed bounds (`min` greater than `max`) are normalized by swapping so the emitted ARIA stays self-consistent. In determinate mode it sets `aria-valuenow` from the value clamped to the bounds and exposes `data-state="determinate"`; in indeterminate mode `aria-valuenow` is omitted (an ARIA progressbar without a current value is indeterminate) and `data-state="indeterminate"` is exposed. Supply `aria_label` for the accessible name; without it the progressbar renders unnamed. A fill element is provided for the determinate bar; its `width` style tracks the clamped percentage (indeterminate visuals belong to the themed layer). No other visual styling is emitted.

**Args:**

- `context`: Component context carrying the `value`, `min`, `max`, `indeterminate`, `aria_label`, and class pass-through props.

**Returns:** The rendered headless progress element.

### headless.Radio

```python
def Radio(context: ComponentContext[RadioProps]) -> Any
```

Key: `webcompy.ui.headless._radio:Radio` · Exports: `from webcompy.ui.headless import Radio`

Render a standalone native radio for custom group compositions.

The radio's `checked` state compares the shared group binding (a `Field` or raw `Signal` in the `value` prop) with the static `option_value` prop, and selecting it writes `option_value` back through the framework `:bind` mechanism. A plain (non-Signal) `value` is rejected: the group signal must be shared across the radios, so bind a `Field` or pass a `Signal`. The caller supplies the shared `name` so native arrow-key navigation applies; `RadioGroup` is the intended default for grouped radios.

**Args:**

- `context`: Component context with the radio props.

**Returns:** The rendered native `<input type="radio">` element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied, no binding is given, `value` carries a plain non-Signal value, or `option_value`/`name` are missing.

### headless.RadioGroup

```python
def RadioGroup(context: ComponentContext[RadioGroupProps]) -> Any
```

Key: `webcompy.ui.headless._radio:RadioGroup` · Exports: `from webcompy.ui.headless import RadioGroup`

Render a fieldset of same-name native radios from an options prop.

The group binds the selected item's string value to either a forms-module `Field` (`field` prop) or a raw value (`value` plus optional `on_change`); supplying both is an error. One radio per option is rendered inside a native `<label>`, all sharing a `name` generated from the instance's hydration-stable transfer id, so native arrow-key navigation moves selection within the group without custom keyboard code. The optional `legend` captions the group (the group self-labels; a surrounding `FormField` should omit its `label` for group controls). In the touched-invalid state the fieldset carries `data-state="invalid"` and `aria-invalid`.

**Args:**

- `context`: Component context with the radio group props. `cls` targets the fieldset root, `cls_legend` the legend, `cls_input` the radios, and `cls_label` the option labels.

**Returns:** The rendered `<fieldset>` element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or no binding is given.

### headless.RangeSlider

```python
def RangeSlider(context: ComponentContext[RangeSliderProps]) -> Any
```

Key: `webcompy.ui.headless._range_slider:RangeSlider` · Exports: `from webcompy.ui.headless import RangeSlider`

Render two synchronized range thumbs bound to a numeric pair.

Both thumbs share the full `min` to `max` track coordinate space while their accessible value bounds clamp to the bound pair, so thumb movement never crosses: the low thumb clamps to `[min, high]` and the high thumb to `[low, max]`. Updates write the `(low, high)` tuple atomically and invoke `on_change` once. When both thumbs meet, the active thumb is elevated so either thumb remains operable.

**Args:**

- `context`: Component context carrying the range slider props plus the `cls`, `cls_track`, `cls_range`, `cls_thumb`, `cls_thumb_low`, `cls_thumb_high`, and `cls_readout` props.

**Returns:** The rendered headless range slider element.

**Raises:**

- `ValueError`: When `min` is not below `max` or `step` is not positive.

### RangeSliderProps

```python
class RangeSliderProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._range_slider:RangeSliderProps` · Exports: `from webcompy.ui.headless import RangeSliderProps`

Props accepted by the headless `RangeSlider` component.

### headless.ScatterChart

```python
def ScatterChart(context: ComponentContext[ScatterChartProps]) -> Any
```

Key: `webcompy.ui.headless._scatter_chart:ScatterChart` · Exports: `from webcompy.ui.headless import ScatterChart`

Render a responsive SVG scatter chart.

`data` accepts row mappings, dataclass instances, `to_dict` objects, duck-typed scientific tabular objects (without importing optional libraries), a signal holding rows, a reactive query result, or `None`; optional `max_rows` caps materialized rows (`None` means unlimited); invalid shapes and invalid `x`/`y` prop types raise `TypeError` or `ValueError`. Explicit `x` values use a linear numeric scale only, omitting points with non-numeric or non-finite coordinates; with omitted `x` and `y`, two or more numeric columns infer the first as `x` and the rest as series. Query error and loading states take precedence over empty and ready rendering, serve only an HTML status region (with a scheduling Retry action in the error state), and defer data validation until both clear. Ready charts render focusable circles with wrapped `data-series-index` values and no color styling attributes. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the chart data props plus the `title`, `aria_label`, `legend`, `cls`, `cls_svg`, `cls_legend`, and `cls_tooltip` props.

**Returns:** The rendered headless scatter chart element.

### ScatterChartProps

```python
class ScatterChartProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._scatter_chart:ScatterChartProps` · Exports: `from webcompy.ui.headless import ScatterChartProps`

Props accepted by the headless `ScatterChart` component.

### headless.SegmentedControl

```python
def SegmentedControl(context: ComponentContext[SegmentedControlProps]) -> Any
```

Key: `webcompy.ui.headless._segmented_control:SegmentedControl` · Exports: `from webcompy.ui.headless import SegmentedControl`

Render a `radiogroup` of `radio` options with keyboard support.

Options render inside a `role="radiogroup"` container as `role="radio"` items carrying `aria-checked`. The selection binds to either a forms-module `Field` (`field` prop) or a raw value (`value` plus optional `on_change`); supplying both is an error. `ArrowRight` and `ArrowLeft` move across enabled options with wrapping, and `Home` and `End` move to the first and last enabled options.

**Args:**

- `context`: Component context carrying the segmented-control props plus the `cls` and `cls_option` props.

**Returns:** The rendered headless segmented-control element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.
- `ValueError`: When `options` is empty.

### SegmentedControlProps

```python
class SegmentedControlProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._segmented_control:SegmentedControlProps` · Exports: `from webcompy.ui.headless import SegmentedControlProps`

Props accepted by the headless `SegmentedControl` component.

### headless.Select

```python
def Select(context: ComponentContext[SelectProps]) -> Any
```

Key: `webcompy.ui.headless._select:Select` · Exports: `from webcompy.ui.headless import Select`

Render a native select populated from an options prop.

The select binds to either a forms-module `Field` (`field` prop) or a raw value (`value` plus optional `on_change`); supplying both is an error. Bound values are option strings: the Signal must carry a `str` value, and each option's `value` is written back unchanged on selection. Options are rendered as native `<option>` elements, each reflecting the `selected` state so server-rendered output matches the current value. Inside a `FormField` the native element adopts the field's generated ids; standalone the control renders without them.

**Args:**

- `context`: Component context with the select props. `options` is a sequence of `SelectOption` value/label pairs; an empty label falls back to the option value.

**Returns:** The rendered native `<select>` element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### headless.SelectSlider

```python
def SelectSlider(context: ComponentContext[SelectSliderProps]) -> Any
```

Key: `webcompy.ui.headless._select_slider:SelectSlider` · Exports: `from webcompy.ui.headless import SelectSlider`

Render a range input stepping through ordered discrete options.

Each index of the non-empty `options` sequence maps onto one position of a native range input; moving the input writes the selected option back to either a forms-module `Field` (`field` prop) or a raw value (`value` plus optional `on_change`), and supplying both is an error. The input exposes `aria-valuetext` matching the selected option label.

**Args:**

- `context`: Component context carrying the select-slider props plus the `cls` and `cls_input` props.

**Returns:** The rendered headless select-slider element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.
- `ValueError`: When `options` is empty.

### SelectSliderProps

```python
class SelectSliderProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._select_slider:SelectSliderProps` · Exports: `from webcompy.ui.headless import SelectSliderProps`

Props accepted by the headless `SelectSlider` component.

### headless.Sidebar

```python
def Sidebar(context: ComponentContext[SidebarProps]) -> Any
```

Key: `webcompy.ui.headless._sidebar:Sidebar` · Exports: `from webcompy.ui.headless import Sidebar`

Render a collapsible navigation sidebar with a toggle control.

The root region carries `data-state="open" | "closed"` and `data-drawer` attributes, and always contains the toggle button and the `default` slot content. The toggle is a `button` carrying `aria-expanded` (`"true"` when expanded, `"false"` when collapsed) and `aria-controls` pointing at the generated region id. The collapsed state follows the control model used by disclosure components: an omitted `collapsed` prop lets the component own internal state (uncontrolled); a signal-like value is written through on toggle; a plain boolean keeps the component parent-driven with changes delivered to `on_toggle`. In drawer mode, a document `keydown` listener for `Escape` is attached while the drawer is open; pressing Escape collapses it, removes the listener, and restores focus to the toggle button. Generated ids are per-instance and hydration-stable.

**Args:**

- `context`: Component context carrying the `collapsed`, `on_toggle`, `drawer_mode`, `aria_label`, and class pass-through props plus the optional `toggle` and `default` slots.

**Returns:** The rendered headless sidebar element.

### headless.Skeleton

```python
def Skeleton(context: ComponentContext[SkeletonProps]) -> Any
```

Key: `webcompy.ui.headless._skeleton:Skeleton` · Exports: `from webcompy.ui.headless import Skeleton`

Render a decorative loading placeholder.

The placeholder is marked `aria-hidden="true"`: skeletons are visual decoration and must not reach assistive technology. The surrounding container must carry the accessible loading indication (e.g. a `Spinner` with `role="status"` or visible loading text). `shape` selects the geometry hook (`data-shape`: rectangle, line, or circle; unknown values fall back to rectangle); optional `width` and `height` strings are applied as inline styles. The shimmer animation belongs to the themed layer.

**Args:**

- `context`: Component context carrying the `shape`, `width`, `height`, and `cls` props.

**Returns:** The rendered headless skeleton element.

### headless.Slider

```python
def Slider(context: ComponentContext[SliderProps]) -> Any
```

Key: `webcompy.ui.headless._slider:Slider` · Exports: `from webcompy.ui.headless import Slider`

Render a native range input bound to a numeric value.

The slider binds to either a forms-module `Field` (`field` prop) or a raw numeric value (`value` plus optional `on_change`); supplying both is an error. The `min`, `max`, and `step` props bound the range, `marks` labels positions along it, and `format_value` formats the readout shown beside the input. Inside a `FormField` the control follows the canonical touched-and-invalid state attributes.

**Args:**

- `context`: Component context carrying the slider props plus the `cls`, `cls_input`, `cls_marks`, `cls_mark`, and `cls_readout` props.

**Returns:** The rendered headless slider element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.
- `ValueError`: When `min` is not below `max` or `step` is not positive.

### SliderProps

```python
class SliderProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._slider:SliderProps` · Exports: `from webcompy.ui.headless import SliderProps`

Props accepted by the headless `Slider` component.

### headless.Spinner

```python
def Spinner(context: ComponentContext[SpinnerProps]) -> Any
```

Key: `webcompy.ui.headless._spinner:Spinner` · Exports: `from webcompy.ui.headless import Spinner`

Render an accessible loading status region without visual styling.

The root element carries `role="status"`, `data-state="loading"`, and the framework class followed by the user `cls` classes. The accessible name comes from `label` rendered as visually hidden text; when `label` is empty, `aria_label` is applied as the `aria-label` attribute instead. Supplying neither leaves the status region unnamed. No colors, spacing, typography, or animation are emitted; style the component through `cls` and the `data-state` attribute.

**Args:**

- `context`: Component context carrying the `label`, `aria_label`, and `cls` props.

**Returns:** The rendered headless spinner element.

### headless.SplitPane

```python
def SplitPane(context: ComponentContext[SplitPaneProps]) -> Any
```

Key: `webcompy.ui.headless._split_pane:SplitPane` · Exports: `from webcompy.ui.headless import SplitPane`

Render a keyboard- and pointer-resizable two-pane container.

The two panes named by the `first` and `second` slots are separated by a `role="separator"` handle whose split ratio is clamped to `[min_ratio, max_ratio]`. The handle exposes the percent-scale (`0` to `100`) `aria-valuemin`, `aria-valuemax`, and `aria-valuenow` attributes; `aria-orientation` is `"vertical"` for a horizontal split and `"horizontal"` for a vertical split, while the root carries `data-orientation` with the configured orientation. Arrow keys adjust the ratio by `step` (`ArrowRight`/`ArrowLeft` horizontally, `ArrowDown`/`ArrowUp` vertically) and `Home`/`End` jump to the bounds; pointer or mouse drags on the handle adjust the ratio live through document-level move/up listeners that are removed on release and on destroy. Every adjustment is reported through `on_change`. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the split pane props plus the `cls`, `cls_first`, `cls_second`, and `cls_handle` props and the `first` and `second` slots.

**Returns:** The rendered headless split pane element.

**Raises:**

- `ValueError`: When `orientation` is not `"horizontal"` or `"vertical"`, a numeric prop is not finite, the ratio bounds do not satisfy `0 <= min_ratio < max_ratio <= 1`, or `step` is not positive.

### SplitPaneProps

```python
class SplitPaneProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._split_pane:SplitPaneProps` · Exports: `from webcompy.ui.headless import SplitPaneProps`

Props accepted by the headless `SplitPane` component.

### headless.Stack

```python
def Stack(context: ComponentContext[StackProps]) -> Any
```

Key: `webcompy.ui.headless._stack:Stack` · Exports: `from webcompy.ui.headless import Stack`

Render a stack arranging its children along a single axis.

The `direction` prop (`vertical` or `horizontal`; default `vertical`) is exposed via `data-direction` and a modifier class. Optional `gap`, `align`, and `justify` strings are exposed via `data-*` attributes and applied as inline styles (`--wc-stack-gap`, `align-items`, and `justify-content`). The `default` slot supplies the arranged children.

**Args:**

- `context`: Component context carrying the `direction`, `gap`, `align`, `justify`, and class pass-through props plus the `default` slot.

**Returns:** The rendered headless stack element.

**Raises:**

- `ValueError`: If `direction` is not `vertical` or `horizontal`.

### headless.Stat

```python
def Stat(context: ComponentContext[StatProps]) -> Any
```

Key: `webcompy.ui.headless._stat:Stat` · Exports: `from webcompy.ui.headless import Stat`

Render a KPI metric with an optional delta badge and sparkline.

A zero `delta` renders with neutral trend polarity, `inverse` inverts the polarity of non-zero deltas, and the `sparkline` series renders as a pure-SVG polyline normalized to `[0, 100]` (omitted entirely when empty, including when a signal series later becomes empty, with constant series on the `y=50` midline). A missing `delta` omits the trend badge. Non-finite numeric samples are dropped from the sparkline and a non-finite delta renders with neutral polarity. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the stat props plus the `cls`, `cls_label`, `cls_value`, `cls_delta`, and `cls_sparkline` props.

**Returns:** The rendered headless stat element.

### StatProps

```python
class StatProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._stat:StatProps` · Exports: `from webcompy.ui.headless import StatProps`

Props accepted by the headless `Stat` component.

### headless.StatusBox

```python
def StatusBox(context: ComponentContext[StatusBoxProps]) -> Any
```

Key: `webcompy.ui.headless._status_box:StatusBox` · Exports: `from webcompy.ui.headless import StatusBox`

Render a collapsible multi-step status region.

The root carries `data-state` and `data-expanded` attributes and a header button with `aria-expanded` and `aria-controls`. The content region is mounted only while expanded and holds the step list plus the `default` slot. Without an explicit `expanded` prop the region starts expanded unless the initial state is `"complete"` and then follows state transitions automatically until the user toggles it manually; an explicit plain boolean starts with a manual override, and a signal `expanded` value is bound directly. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the status box props plus the `default` slot rendered inside the content region.

**Returns:** The rendered headless status box element.

**Raises:**

- `ValueError`: If the initial `state` is not `"running"`, `"complete"`, or `"error"`. Invalid reactive state updates are ignored and keep the last valid state.

### StatusBoxProps

```python
class StatusBoxProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._status_box:StatusBoxProps` · Exports: `from webcompy.ui.headless import StatusBoxProps`

Props accepted by the headless `StatusBox` component.

### headless.Stepper

```python
def Stepper(context: ComponentContext[StepperProps]) -> Any
```

Key: `webcompy.ui.headless._stepper:Stepper` · Exports: `from webcompy.ui.headless import Stepper`

Render ordered step progress.

Each step carries `data-state` reflecting `completed`, `active`, `upcoming`, or `error`; the active step also carries `aria-current="step"`. Disabled steps carry `aria-disabled` and `data-disabled` and never invoke `on_step_click`. Steps render inside an ordered list on a root container exposing `data-orientation`. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the stepper props plus the `cls`, `cls_list`, `cls_step`, `cls_indicator`, `cls_label`, `cls_description`, and `cls_connector` props.

**Returns:** The rendered headless stepper element.

### StepperProps

```python
class StepperProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._stepper:StepperProps` · Exports: `from webcompy.ui.headless import StepperProps`

Props accepted by the headless `Stepper` component.

### headless.StepperStep

```python
class StepperStep(TypedDict, total=False)
```

Key: `webcompy.ui.headless._stepper:StepperStep` · Exports: `from webcompy.ui.headless import StepperStep`

One step entry accepted by the headless `Stepper` component.

### headless.Switch

```python
def Switch(context: ComponentContext[SwitchProps]) -> Any
```

Key: `webcompy.ui.headless._switch:Switch` · Exports: `from webcompy.ui.headless import Switch`

Render a checkbox-based switch with `role="switch"` semantics.

The switch binds like a `Checkbox` (`field` or `value` plus optional `on_change`, mutually exclusive) and toggles through the native checkbox interaction, preserving keyboard behavior. The input exposes `aria-checked` reflecting the current state. A standalone `label` wraps the input in a `<label>`; inside a `FormField` the label prop is ignored and the input adopts the field's generated ids.

**Args:**

- `context`: Component context with the switch props. `cls` targets the root (wrapping label or input), `cls_input` the input, and `cls_label` the standalone label.

**Returns:** The rendered switch element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### headless.Tabs

```python
def Tabs(context: ComponentContext[TabsProps]) -> Any
```

Key: `webcompy.ui.headless._tabs:Tabs` · Exports: `from webcompy.ui.headless import Tabs`

Render an accessible tablist whose panels all stay mounted.

The root contains a `role="tablist"` bar of `role="tab"` buttons followed by every `role="tabpanel"`. Inactive panels are hidden with the boolean `hidden` attribute instead of being unmounted, so panel internal state (form input, scroll, component lifecycle) survives switches and switching is instant. Tab switching drives no animation: element replacement is outside the Transition capability's contract.

The active tab resolves in three modes: an omitted `active` prop lets the component own internal state (uncontrolled); a `SignalBase` value is written through on activation; a plain string keeps the component parent-controlled, with changes delivered only to `on_select`. Each tab carries `aria-selected`, `aria-controls` and `data-state="active" | "inactive"` with roving focus semantics (active `tabindex="0"`, inactive `"-1"`); Left/Right arrows move focus with wrapping and activate automatically, Home/End jump to the first/last tab. Generated ids are per-instance and hydration-stable. The `tabs` list is read once at setup; a different tab set requires remounting. Style through `cls` and the part class props and the `data-state` attributes.

**Args:**

- `context`: Component context carrying the `tabs`, `active`, `on_select`, `aria_label`, and class pass-through props.

**Returns:** The rendered headless tabs element.

### headless.Text

```python
def Text(context: ComponentContext[TextProps]) -> Any
```

Key: `webcompy.ui.headless._text:Text` · Exports: `from webcompy.ui.headless import Text`

Render text content with the requested `variant` styling hook.

The `variant` prop (`body`, `muted`, or `caption`; default `body`) selects the text presentation: `body` and `muted` render a `<p>` element, while `caption` renders a `<span>`. The `default` slot supplies the text content.

**Args:**

- `context`: Component context carrying the `variant` and `cls` props plus the `default` slot.

**Returns:** The rendered headless text element.

**Raises:**

- `ValueError`: If `variant` is not a supported variant.

### headless.Textarea

```python
def Textarea(context: ComponentContext[TextareaProps]) -> Any
```

Key: `webcompy.ui.headless._textarea:Textarea` · Exports: `from webcompy.ui.headless import Textarea`

Render a native textarea bound through the framework `:bind` mechanism.

The textarea binds to either a forms-module `Field` (`field` prop) or a raw value (`value` plus optional `on_change`); supplying both is an error. Inside a `FormField` the native element adopts the field's generated ids; standalone the control renders without them. The bound text content is the reactive value (textareas expose no `value` attribute in markup), matching the framework binding rules.

**Args:**

- `context`: Component context with the textarea props. `rows` sets the visible line count.

**Returns:** The rendered native `<textarea>` element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied or `on_change` is given without a bound value.

### headless.ThemeSwitch

```python
def ThemeSwitch(context: ComponentContext[ThemeSwitchProps]) -> Any
```

Key: `webcompy.ui.headless._theme_switch:ThemeSwitch` · Exports: `from webcompy.ui.headless import ThemeSwitch`

Render a control that updates the DI-provided theme state.

The `mode` prop (`toggle` or `cycle`; default `toggle`) selects how activation advances the theme provided through dependency injection: `toggle` switches between light and dark, while `cycle` advances through every available theme. The reactive theme value is exposed via `data-state` and the `mode` via `data-mode`. The `aria_label` prop supplies the accessible name for the control when provided. The control requires a theme manager provided through dependency injection and raises `LookupError` when none is provided. The `default` slot supplies any control content.

**Args:**

- `context`: Component context carrying the `mode`, `aria_label`, and `cls` props plus the `default` slot.

**Returns:** The rendered headless theme switch element.

**Raises:**

- `ValueError`: If `mode` is not a supported value.
- `LookupError`: If no `ThemeManager` is provided in the active DI scope.

### headless.TimeInput

```python
def TimeInput(context: ComponentContext[TimeInputProps]) -> Any
```

Key: `webcompy.ui.headless._time_input:TimeInput` · Exports: `from webcompy.ui.headless import TimeInput`

Render a native time input bound to a naive local ISO time string.

The input binds to either a forms-module `Field` (`field` prop) or a raw value (`value` plus optional `on_change`); supplying both is an error. Only strict ASCII naive local ISO times within the optional `min`/`max` bounds are committed, preserving the supplied seconds precision. Unparseable or out-of-bounds text leaves the bound value unchanged and is retained in the input. Clearing the input commits `None`. In raw mode the invalid state is exposed directly via `data-state="invalid"`; inside a `FormField` the field-mode invalid state follows the canonical touched-and-invalid gating until the input is blurred.

**Args:**

- `context`: Component context carrying the time-input props plus the `cls` and `cls_input` props.

**Returns:** The rendered headless time-input element.

**Raises:**

- `WebComPyException`: When both binding modes are supplied, `on_change` is given without a bound value, or the bound value signal is not writable.

### TimeInputProps

```python
class TimeInputProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._time_input:TimeInputProps` · Exports: `from webcompy.ui.headless import TimeInputProps`

Props accepted by the headless `TimeInput` component.

### headless.ToastHost

```python
def ToastHost(context: ComponentContext[ToastHostProps]) -> Any
```

Key: `webcompy.ui.headless._toast:ToastHost` · Exports: `from webcompy.ui.headless import ToastHost`

Render a toast queue inside a Teleport'd live region.

Each toast item is wrapped in its own `Transition` with `on_leave_end` removing the record from the queue.

**Args:**

- `context`: Component context with toast queue and handlers.

**Returns:** The rendered host element.

### headless.Tooltip

```python
def Tooltip(context: ComponentContext[TooltipProps]) -> Any
```

Key: `webcompy.ui.headless._tooltip:Tooltip` · Exports: `from webcompy.ui.headless import Tooltip`

Render a non-modal tooltip that opens on hover or focus.

The trigger wraps the trigger content and the tooltip content renders through `Teleport` to `body` wrapped in a `Transition`, anchored to the trigger by default. While open, the trigger carries `aria-describedby` pointing at the tooltip element (`role="tooltip"`); the attribute is omitted while closed. Hover/focus opens the tooltip, leave/blur and the document Escape key close it, and a disabled tooltip never opens on hover or focus. Trigger content should be focusable so keyboard and screen-reader users can reach it: a plain-text trigger receives `tabindex="0"` on the wrapper span, while content containing a focusable element (such as a button or link) leaves the wrapper unfocusable to avoid an extra tab stop and opens from the descendant's `focusin`. Movement between trigger descendants (a `relatedTarget` inside the trigger) does not close and reopen the tooltip.

**Args:**

- `context`: Component context carrying tooltip props and slots. When a `trigger` slot is provided it becomes the trigger content and the content element uses the `content` prop (or the `default` slot); otherwise the `default` slot becomes the trigger content and the content element uses the `content` prop. `placement` and `align` select the anchor position; `positioning` set to `"none"` disables built-in anchoring.

**Returns:** The rendered tooltip element.

### headless.TooltipProps

```python
class TooltipProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._tooltip:TooltipProps` · Exports: `from webcompy.ui.headless import TooltipProps`

Props for the headless `Tooltip` component.

### headless.TreeNode

```python
class TreeNode(TypedDict, total=False)
```

Key: `webcompy.ui.headless._tree_view:TreeNode` · Exports: `from webcompy.ui.headless import TreeNode`

One node entry accepted by the headless `TreeView` component.

### headless.TreeView

```python
def TreeView(context: ComponentContext[TreeViewProps]) -> Any
```

Key: `webcompy.ui.headless._tree_view:TreeView` · Exports: `from webcompy.ui.headless import TreeView`

Render a hierarchical tree view with keyboard navigation.

The root renders as `role="tree"` and each node as a nested `role="treeitem"` carrying `aria-level`, `aria-selected`, a roving `tabindex`, and `aria-expanded` only on branches. Expanded branches render their children inside a `role="group"` list. Arrow keys move focus between visible items, ArrowRight expands a collapsed branch or moves to its first child, ArrowLeft collapses an expanded branch or moves to the parent, Home and End jump to the first and last visible items, clicking an enabled item selects and focuses it (while branch toggle buttons only expand or collapse), and Enter or Space selects the focused item unless disabled. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the tree view props plus the `cls`, `cls_item`, `cls_row`, `cls_toggle`, `cls_label`, and `cls_group` props.

**Returns:** The rendered headless tree view element.

### TreeViewProps

```python
class TreeViewProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._tree_view:TreeViewProps` · Exports: `from webcompy.ui.headless import TreeViewProps`

Props accepted by the headless `TreeView` component.

### headless.VideoPlayer

```python
def VideoPlayer(context: ComponentContext[VideoPlayerProps]) -> Any
```

Key: `webcompy.ui.headless._video_player:VideoPlayer` · Exports: `from webcompy.ui.headless import VideoPlayer`

Render a native video player.

Valid URL strings render directly, while binary payloads render through a reactive object URL minted with the MIME type fixed at setup time. An absent source omits `src` entirely in both client and server rendering, and a validated `poster` plus ordered `tracks` render when supplied. A positive `start_time` replaces any URL fragment with a decimal `#t=<seconds>` media fragment. The `downloadable` prop adds a download button for the current binary payload. Legacy `class_name`/`class_*` props raise `TypeError`.

**Args:**

- `context`: Component context carrying the video player props.

**Returns:** The rendered headless video player element.

### VideoPlayerProps

```python
class VideoPlayerProps(TypedDict, total=False)
```

Key: `webcompy.ui.headless._video_player:VideoPlayerProps` · Exports: `from webcompy.ui.headless import VideoPlayerProps`

Props accepted by the headless `VideoPlayer` component.

## Math Rendering

### MATH_RENDERER_KEY

```python
MATH_RENDERER_KEY: InjectKey[MathRenderer] = InjectKey('webcompy.ui.math.renderer')
```

Key: `webcompy.ui.math._protocol:MATH_RENDERER_KEY` · Exports: `from webcompy.ui import MATH_RENDERER_KEY`, `from webcompy.ui.components import MATH_RENDERER_KEY`, `from webcompy.ui.headless import MATH_RENDERER_KEY`, `from webcompy.ui.math import MATH_RENDERER_KEY`

Dependency-injection key for the `MathRenderer` consulted by `Math`.

### MathRenderer

```python
class MathRenderer(Protocol)
```

Key: `webcompy.ui.math._protocol:MathRenderer` · Exports: `from webcompy.ui import MathRenderer`, `from webcompy.ui.components import MathRenderer`, `from webcompy.ui.headless import MathRenderer`, `from webcompy.ui.math import MathRenderer`

Protocol for renderers converting LaTeX source to elements.

Implementations receive the source expression and a display flag and return the element to mount in place of the expression.

#### Members

**`render`** (method)

```python
def render(self, latex: str, *, display: bool) -> ElementAbstract
```

Render a LaTeX expression to an element.

**Args:**

- `latex`: LaTeX source to render.
- `display`: Whether to render as block-level display math.

**Returns:** The element representing the rendered expression.

## Theme, Tokens, Composables & Styles

### build_ui_style_bundles

```python
def build_ui_style_bundles(
    styles_files: Mapping[str, bytes] | None = None,
) -> Mapping[str, bytes]
```

Key: `webcompy.ui._styles:build_ui_style_bundles` · Exports: `from webcompy.ui._styles import build_ui_style_bundles`

Build the bundled framework CSS assets from source stylesheet files.

Expands local `@import url("./...")` directives inside `index.css` in order while preserving the six-layer `@layer` declaration at the top. `prose.css` is kept as an independent bundle so applications may opt out.

**Args:**

- `styles_files`: Optional mapping of source stylesheet filenames to raw bytes. When `None`, reads directly from the package data directory.

**Returns:** Immutable mapping from logical bundle name (`"index.css"` and `"prose.css"`) to bundled UTF-8 CSS bytes.

**Raises:**

- `ValueError`: If `index.css` or `prose.css` is missing, an imported stylesheet is missing, or a circular import is detected.

### Density

```python
Density = Literal['comfortable', 'compact']
```

Key: `webcompy.ui.theme._theme:Density` · Exports: `from webcompy.ui.theme import Density`

Built-in density mode name.

### get_bundled_index_css

```python
def get_bundled_index_css() -> bytes
```

Key: `webcompy.ui._styles:get_bundled_index_css` · Exports: `from webcompy.ui._styles import get_bundled_index_css`

Return the bundled UTF-8 bytes of the default framework UI stylesheet.

**Returns:** Concatenated `index.css` bundle bytes with all imports expanded.

### get_bundled_prose_css

```python
def get_bundled_prose_css() -> bytes
```

Key: `webcompy.ui._styles:get_bundled_prose_css` · Exports: `from webcompy.ui._styles import get_bundled_prose_css`

Return the bundled UTF-8 bytes of the framework prose typography stylesheet.

**Returns:** UTF-8 bytes of the `prose.css` bundle.

### get_styles_dir

```python
def get_styles_dir() -> Traversable
```

Key: `webcompy.ui._styles:get_styles_dir` · Exports: `from webcompy.ui._styles import get_styles_dir`

Return the directory containing the framework stylesheet files.

### get_styles_file

```python
def get_styles_file(name: str) -> bytes | None
```

Key: `webcompy.ui._styles:get_styles_file` · Exports: `from webcompy.ui._styles import get_styles_file`

Return the content of one framework stylesheet file.

**Args:**

- `name`: Filename relative to the styles directory.

**Returns:** The file content as bytes, or `None` when `name` is not one of the bundled framework stylesheets or the file is missing.

### get_styles_files

```python
def get_styles_files() -> dict[str, bytes]
```

Key: `webcompy.ui._styles:get_styles_files` · Exports: `from webcompy.ui._styles import get_styles_files`

Return a mapping of relative filename to file content for the framework CSS.

Works both for installed wheels and for source-tree development because `importlib.resources.files` resolves to the package data on disk in either case.

### load_ui_styles_manifest

```python
def load_ui_styles_manifest() -> Mapping[str, str]
```

Key: `webcompy.ui._styles:load_ui_styles_manifest` · Exports: `from webcompy.ui._styles import load_ui_styles_manifest`

Return the immutable logical-to-hashed manifest for framework UI CSS bundles.

**Returns:** Immutable mapping from logical bundle filename (`"index.css"`, `"prose.css"`) to its content-hashed serving filename (for example `"index.a1b2c3d4.css"`).

### read_theme_from_cookie

```python
def read_theme_from_cookie(
    headers: Mapping[str, str] | Sequence[tuple[str, str]] | None,
) -> Theme
```

Key: `webcompy.ui.theme._server:read_theme_from_cookie` · Exports: `from webcompy.ui.theme import read_theme_from_cookie`

Extract the theme preference from request headers.

Searches the `Cookie` header for the `webcompy-theme` cookie and decodes its value.

**Args:**

- `headers`: Request headers as a mapping or a sequence of `(name, value)` pairs.

**Returns:** The requested theme, or `Theme.SYSTEM` when the cookie is absent, empty, or contains an unrecognized value.

### read_ui_style_file

```python
def read_ui_style_file(hashed_name: str) -> bytes
```

Key: `webcompy.ui._styles:read_ui_style_file` · Exports: `from webcompy.ui._styles import read_ui_style_file`

Read bundled bytes of a framework UI CSS asset by its content-hashed name.

**Args:**

- `hashed_name`: Content-hashed serving filename from the UI CSS manifest.

**Returns:** UTF-8 encoded CSS bundle bytes.

**Raises:**

- `KeyError`: If `hashed_name` is not listed in the UI CSS manifest.

### Theme

```python
class Theme(StrEnum)
```

Key: `webcompy.ui.theme._theme:Theme` · Exports: `from webcompy.ui.theme import Theme`

Color scheme preference with light, dark, and system variants.

Each member's value is the string form persisted in the theme cookie.

### THEME_KEY

```python
THEME_KEY: InjectKey[object] = InjectKey[object]('webcompy-ui-theme')
```

Key: `webcompy.ui.theme._theme:THEME_KEY` · Exports: `from webcompy.ui.theme import THEME_KEY`

DI key under which an application provides its `ThemeManager`.

### ThemeManager

```python
class ThemeManager:
    def __init__(
        self,
        app: WebComPyApp,
        render_context: Any,
        initial: Theme,
        preset: ThemePreset | None = None,
        density: Density | None = None,
    ) -> None
```

Key: `webcompy.ui.theme._manager:ThemeManager` · Exports: `from webcompy.ui.theme import ThemeManager`

Reactive theme state holding a `Signal[Theme]` and a derived CSS style.

The derived style emits explicit `color-scheme` declarations and dark-token overrides for the active theme, registered with the app via `register_style`. Theme changes are persisted through the theme cookie unless persistence is disabled in the app configuration.

**Args:**

- `app`: Owning application, used to register the reactive style.
- `render_context`: Active render context.
- `initial`: Starting preference; a `Theme` member, a matching string, or any other value normalized to `Theme.SYSTEM`.
- `preset`: Starting theme preset, or `None` to fall back to the app config preset, else the default preset.
- `density`: Starting density, or `None` to fall back to the app config density, else the default density.

**Attributes:**

- `signal`: Reactive signal holding the current theme.
- `value`: Current theme.
- `preset_signal`: Read-only reactive view of the active preset.
- `density_signal`: Read-only reactive view of the active density.
- `preset`: Active theme preset.
- `density`: Active density.

#### Members

**`cycle`** (method)

```python
def cycle(self) -> None
```

Advance the theme through light, dark, then system, wrapping around.

**`density`** (property)

```python
@property
def density(self) -> Density
```

Active density.

**`density_signal`** (property)

```python
@property
def density_signal(self) -> ReadonlySignal[Density]
```

Read-only reactive view of the active density.

**`preset`** (property)

```python
@property
def preset(self) -> ThemePreset
```

Active theme preset.

**`preset_signal`** (property)

```python
@property
def preset_signal(self) -> ReadonlySignal[ThemePreset]
```

Read-only reactive view of the active preset.

**`register_style`** (method)

```python
def register_style(self) -> None
```

Register the reactive theme CSS with the app.

**`set`** (method)

```python
def set(self, theme: Theme) -> None
```

Set the active theme and persist it when persistence is enabled.

**Args:**

- `theme`: Theme to activate.

**`set_density`** (method)

```python
def set_density(self, density: Density) -> None
```

Set the active density, raising `ValueError` for unknown names.

**Args:**

- `density`: Density to activate.

**`set_preset`** (method)

```python
def set_preset(self, preset: ThemePreset) -> None
```

Set the active preset, raising `ValueError` for unknown names.

**Args:**

- `preset`: Preset to activate.

**`signal`** (property)

```python
@property
def signal(self) -> Signal[Theme]
```

Reactive signal holding the current theme.

**`toggle`** (method)

```python
def toggle(self) -> None
```

Toggle light and dark, resolving `SYSTEM` against the OS preference.

**`value`** (property)

```python
@property
def value(self) -> Theme
```

Current theme.

### ThemePreset

```python
ThemePreset = Literal['default', 'slate', 'scientific']
```

Key: `webcompy.ui.theme._theme:ThemePreset` · Exports: `from webcompy.ui.theme import ThemePreset`

Built-in theme preset name.

### ToastRecord

```python
class ToastRecord:
    id: str
    message: str
    variant: Literal['info', 'success', 'warning', 'error']
    duration: float | None
    leaving: bool = False
```

Key: `webcompy.ui.composables._toast:ToastRecord` · Exports: `from webcompy.ui.composables import ToastRecord`

Single toast entry.

### ToastState

```python
class ToastState:
    def __init__(
        self,
        toasts: Signal[list[ToastRecord]],
        dismiss: Callable[[str], None],
    ) -> None
```

Key: `webcompy.ui.composables._toast:ToastState` · Exports: `from webcompy.ui.composables import ToastState`

Queue state and dismissal handle for a Toast host.

### Tokens

```python
class Tokens
```

Key: `webcompy.ui.tokens._tokens:Tokens` · Exports: `from webcompy.ui.tokens import Tokens`

Container exposing typed CSS design token namespaces.

**Attributes:**

- `color`: Color token namespace.
- `space`: Spacing token namespace.
- `radius`: Border radius token namespace.
- `shadow`: Box shadow token namespace.
- `font`: Typography token namespace.
- `z`: Z-index token namespace.
- `control`: Control sizing token namespace.
- `chart`: Chart palette token namespace.
- `syntax`: Syntax highlighting token namespace.

### ui_style_asset_url

```python
def ui_style_asset_url(
    base_url: str,
    logical_name: str,
    *,
    manifest: Mapping[str, str] | None = None,
) -> str
```

Key: `webcompy.ui._styles:ui_style_asset_url` · Exports: `from webcompy.ui._styles import ui_style_asset_url`

Build the serving URL for a logical framework UI CSS bundle.

**Args:**

- `base_url`: Application base URL prefix (for example `"/"` or `"/docs/"`).
- `logical_name`: Logical bundle filename (`"index.css"` or `"prose.css"`).
- `manifest`: Optional logical-to-hashed manifest override.

**Returns:** URL path pointing to the content-hashed UI CSS bundle.

**Raises:**

- `KeyError`: If `logical_name` is not listed in the UI CSS manifest.

### ui_style_file_names

```python
def ui_style_file_names() -> tuple[str, ...]
```

Key: `webcompy.ui._styles:ui_style_file_names` · Exports: `from webcompy.ui._styles import ui_style_file_names`

Return all content-hashed framework UI CSS bundle serving filenames.

**Returns:** Sorted tuple of hashed serving filenames declared in the UI CSS manifest.

### use_focus_trap

```python
def use_focus_trap(ref: Any, *, enabled: bool = True) -> None
```

Key: `webcompy.ui.composables._focus_trap:use_focus_trap` · Exports: `from webcompy.ui.composables import use_focus_trap`

Trap keyboard focus within a referenced element.

Must be called inside component setup. Outside setup a `UserWarning` is emitted and no listener is registered. During server rendering no listener is registered either. In a live client a document keydown listener wraps `Tab` and `Shift+Tab` at the boundaries of the referenced element, recaptures focus to the first (`Tab`) or last (`Shift+Tab`) focusable element when the active element is outside the referenced element, and is removed when the component is destroyed, including when async setup fails or is cancelled.

**Args:**

- `ref`: Reference to the element within which focus is trapped.
- `enabled`: Whether the trap is active.

### use_id

```python
def use_id(prefix: str = 'wc') -> str
```

Key: `webcompy.ui.composables._id:use_id` · Exports: `from webcompy.ui.composables import use_id`

Return a hydration-stable identifier for the calling component.

The identifier is derived from the active component context's transfer id and a per-component call ordinal stored on that context, so repeated calls inside one component produce distinct ids while the same setup sequence produces the same ids on the server and during hydration.

**Args:**

- `prefix`: Prefix prepended to the generated identifier.

**Returns:** A deterministic identifier derived from the component transfer id and the call ordinal within the component.

### use_media_query

```python
def use_media_query(query: str, *, default: bool = False) -> ReadonlySignal[bool]
```

Key: `webcompy.ui.composables._media_query:use_media_query` · Exports: `from webcompy.ui.composables import use_media_query`

Return a read-only signal tracking a media query.

Must be called inside component setup. Outside setup a `UserWarning` is emitted and a read-only signal seeded with `default` is returned without subscribing. During server rendering the signal is seeded with `default` without subscribing. In a live client the signal is seeded from the resolved media query port and updated through its subscription, which is removed when the component is destroyed, including when async setup fails or is cancelled.

**Args:**

- `query`: Media query string to observe.
- `default`: Value used on the server before any match is known.

**Returns:** A read-only signal holding the current match state.

### use_outside_click

```python
def use_outside_click(
    ref: Any,
    handler: Callable[[Any], Any],
    *,
    enabled: bool = True,
    capture: bool = True,
) -> None
```

Key: `webcompy.ui.composables._outside_click:use_outside_click` · Exports: `from webcompy.ui.composables import use_outside_click`

Register a handler for clicks outside a referenced element.

Must be called inside component setup. Outside setup a `UserWarning` is emitted and no listener is registered. During server rendering no listener is registered either. In a live client a document click listener is registered with the requested capture phase and removed when the component is destroyed, including when async setup fails or is cancelled.

**Args:**

- `ref`: Reference to the element treated as inside.
- `handler`: Callable invoked with the event on an outside click.
- `enabled`: Whether the listener is active.
- `capture`: Whether to register in the capture phase.

### use_theme

```python
def use_theme() -> tuple[Signal[Theme], ThemeController]
```

Key: `webcompy.ui.composables._theme:use_theme` · Exports: `from webcompy.ui.composables import use_theme`, `from webcompy.ui.theme import use_theme`

Resolve the reactive theme signal and a `ThemeController` from DI.

Requires a `ThemeManager` to have been provided under `THEME_KEY` in the active DI scope.

**Returns:** A `(signal, controller)` pair: the reactive `Signal[Theme]` and a `ThemeController` bound to the same manager.

**Raises:**

- `LookupError`: If no theme manager is registered in the active DI scope.
- `TypeError`: If the injected value is not a `ThemeManager`.

### use_toast

```python
def use_toast() -> tuple[ToastPush, ToastState]
```

Key: `webcompy.ui.composables._toast:use_toast` · Exports: `from webcompy.ui.composables import use_toast`

Create a component-scoped toast queue.

**Returns:** A tuple of a push function and the queue state. The push function accepts a message, variant, and duration in seconds (`None` disables auto-dismiss).

## Code Block & Syntax Highlighting

### BashLexer

```python
class BashLexer
```

Key: `webcompy.ui.code_block.lexers._bash:BashLexer` · Exports: `from webcompy.ui.code_block.lexers import BashLexer`

Tokenize bash/shell source with a single grouped regular expression.

Words are classified as keywords or builtins against fixed sets; shell variable references like `$NAME` and `${NAME}` are preserved verbatim as identifier tokens.

**Attributes:**

- `name`: Primary name `"bash"`.
- `aliases`: Alternative lookup names (`"sh"`, `"shell"`, `"zsh"`).
- `file_extensions`: Registered file extensions (`.sh`, `.bash`, `.zsh`).

#### Members

**`tokenize`** (method)

```python
def tokenize(self, code: str) -> Iterable[Token]
```

Tokenize bash source in source order.

**Args:**

- `code`: Source text to tokenize; empty input yields no tokens.

**Yields:** Token: Classified spans whose concatenated values equal `code` exactly.

### CodeBlock

```python
def CodeBlock(context: ComponentContext[CodeBlockProps]) -> Any
```

Key: `webcompy.ui.code_block._component:CodeBlock` · Exports: `from webcompy.ui.code_block import CodeBlock`

Render source code with syntax highlighting inside `pre`/`code`.

Tokenizes the code with the lexer registered for `lang` and renders one `<span>` per token as a direct child of the `<code>` element. When the language is unknown or tokenization produces no tokens, the whole code is rendered as a single `tok-ident` span. Empty code renders no token spans. When `code` is a `Signal`, the spans re-render from a reactive token list whenever the signal value changes. When `copyable` is `True`, the block is wrapped in a container with a copy-to-clipboard button alongside the `<pre>` element.

**Args:**

- `context`: Component context carrying the `code`, `lang`, optional `copyable`, and `cls` / `cls_pre` / `cls_copy` styling props.

**Returns:** The rendered element tree: a `pre.code-block` wrapping a `code.language-{lang}` element whose direct children are the token spans, or a `div.code-block-container` containing a copy button and `pre.code-block` when `copyable` is `True`.

### get_lexer

```python
def get_lexer(name: str) -> Lexer
```

Key: `webcompy.ui.code_block.lexers._registry:get_lexer` · Exports: `from webcompy.ui.code_block import get_lexer`, `from webcompy.ui.code_block.lexers import get_lexer`

Return the lexer registered under `name`, an alias, or a file extension.

Lookup is case-insensitive and also accepts file extensions with or without a leading dot.

**Args:**

- `name`: Primary name, alias, or file extension to resolve.

**Returns:** The registered lexer.

**Raises:**

- `LexerNotFoundError`: If no lexer matches `name`.

### highlight

```python
def highlight(code: str, lang: str) -> str
```

Key: `webcompy.ui.code_block._highlight:highlight` · Exports: `from webcompy.ui.code_block import highlight`

Highlight source code as an HTML string of token spans.

Escapes HTML special characters in token text. When the language is unknown or the lexer yields no tokens, emits a single `<span class="tok-ident">` containing the escaped code.

**Args:**

- `code`: Source code to highlight.
- `lang`: Language name, alias, or file extension for lexer lookup.

**Returns:** A string of `<span class="...">` token spans.

### Lexer

```python
class Lexer(Protocol)
```

Key: `webcompy.ui.code_block.lexers._base:Lexer` · Exports: `from webcompy.ui.code_block import Lexer`, `from webcompy.ui.code_block.lexers import Lexer`

Protocol for source code tokenizers.

**Attributes:**

- `name`: Primary language identifier used for registry lookup.
- `aliases`: Alternative names the lexer is registered under.
- `file_extensions`: File extensions (with leading dot) the lexer is registered under.

#### Members

**`tokenize`** (method)

```python
def tokenize(self, code: str) -> Iterable[Token]
```

Tokenize source text into classified spans.

**Args:**

- `code`: Source text to tokenize; empty input yields no tokens.

**Returns:** Tokens in source order whose concatenated values equal `code` exactly.

### LexerInfo

```python
class LexerInfo:
    name: str
    aliases: tuple[str, ...]
    file_extensions: tuple[str, ...]
    source: str
```

Key: `webcompy.ui.code_block.lexers._base:LexerInfo` · Exports: `from webcompy.ui.code_block import LexerInfo`

Introspection record describing a registered lexer.

**Attributes:**

- `name`: Primary language identifier.
- `aliases`: Alternative lookup names.
- `file_extensions`: Registered file extensions (with leading dot).
- `source`: Origin label: `"builtin"`, `"pygments:<lexname>"`, or `"custom"`.

### LexerNotFoundError

```python
class LexerNotFoundError(KeyError):
    def __init__(self, name: str) -> None
```

Key: `webcompy.ui.code_block.lexers._registry:LexerNotFoundError` · Exports: `from webcompy.ui.code_block import LexerNotFoundError`, `from webcompy.ui.code_block.lexers import LexerNotFoundError`

Raised by `get_lexer` when no lexer matches the requested name.

The error message lists the currently registered lexer names.

**Args:**

- `name`: The lookup name that failed to resolve.

**Attributes:**

- `name`: The lookup name that failed to resolve.

### list_lexers

```python
def list_lexers() -> list[LexerInfo]
```

Key: `webcompy.ui.code_block.lexers._registry:list_lexers` · Exports: `from webcompy.ui.code_block import list_lexers`, `from webcompy.ui.code_block.lexers import list_lexers`

Return introspection records for every registered lexer.

**Returns:** `LexerInfo` records sorted by primary name, one per lexer.

### PYGMENTS_SHORT_CLASS

```python
PYGMENTS_SHORT_CLASS: dict[TokenType, str] = ...
```

Key: `webcompy.ui.code_block._compatibility:PYGMENTS_SHORT_CLASS` · Exports: `from webcompy.ui.code_block import PYGMENTS_SHORT_CLASS`

Pygments short class emitted alongside each semantic `tok-*` class.

An empty string means no Pygments class is emitted for that token type.

### PythonLexer

```python
class PythonLexer:
    def __init__(self) -> None
```

Key: `webcompy.ui.code_block.lexers._python:PythonLexer` · Exports: `from webcompy.ui.code_block.lexers import PythonLexer`

Tokenize Python source on top of the `tokenize` module.

Emits the defined name after `class`/`def` as a function token, classifies operators per Pygments conventions, and colors f-string literal parts as strings. Syntactically invalid input falls back to a single identifier token containing the whole source.

**Attributes:**

- `name`: Primary name `"python"`.
- `aliases`: Alternative lookup names (`"py"`, `"python3"`).
- `file_extensions`: Registered file extensions (`.py`, `.pyw`).

#### Members

**`tokenize`** (method)

```python
def tokenize(self, code: str) -> Iterable[Token]
```

Tokenize Python source in source order.

**Args:**

- `code`: Source text to tokenize; empty input yields no tokens.

**Yields:** Token: Classified spans whose concatenated values equal `code` exactly; syntactically invalid input is yielded as a single identifier token.

### register_builtin_lexers

```python
def register_builtin_lexers() -> None
```

Key: `webcompy.ui.code_block.lexers._registry:register_builtin_lexers` · Exports: `from webcompy.ui.code_block import register_builtin_lexers`, `from webcompy.ui.code_block.lexers import register_builtin_lexers`

Register the built-in Python, Bash, and TOML lexers.

Idempotent: performs no work when a Python lexer is already registered. The registrations are labeled `"builtin"`.

### register_lexer

```python
def register_lexer(lexer: Lexer, *, override: bool = False, source: str = 'custom') -> None
```

Key: `webcompy.ui.code_block.lexers._registry:register_lexer` · Exports: `from webcompy.ui.code_block import register_lexer`, `from webcompy.ui.code_block.lexers import register_lexer`

Register a lexer under its name, aliases, and file extensions.

**Args:**

- `lexer`: Lexer instance implementing the `Lexer` protocol.
- `override`: Replace an existing registration under the same primary name.
- `source`: Origin label recorded for `list_lexers` introspection.

**Raises:**

- `TypeError`: If `lexer` does not implement the `Lexer` protocol.
- `ValueError`: If the primary name is already registered while `override` is `False`.

### Token

```python
class Token:
    type: TokenType
    value: str
```

Key: `webcompy.ui.code_block._tokens:Token` · Exports: `from webcompy.ui.code_block import Token`

A single classified span of highlighted source text.

Immutable and hashable; the fields cannot be reassigned.

**Attributes:**

- `type`: Category of the token.
- `value`: Raw source text of the span, preserved verbatim.

**Raises:**

- `TypeError`: If `type` is not a `TokenType` or `value` is not a `str`.

### TokenType

```python
class TokenType(StrEnum)
```

Key: `webcompy.ui.code_block._tokens:TokenType` · Exports: `from webcompy.ui.code_block import TokenType`

Category a highlighted token belongs to.

Each member's value is the suffix of the emitted `tok-{value}` CSS class name.

### TomlLexer

```python
class TomlLexer
```

Key: `webcompy.ui.code_block.lexers._toml:TomlLexer` · Exports: `from webcompy.ui.code_block.lexers import TomlLexer`

Tokenize TOML source with a single grouped regular expression.

Recognizes sections, strings, dates, numbers, booleans, and operators; section headers are additionally classified from a dedicated section pattern.

**Attributes:**

- `name`: Primary name `"toml"`.
- `aliases`: Alternative lookup names (none).
- `file_extensions`: Registered file extensions (`.toml`).

#### Members

**`tokenize`** (method)

```python
def tokenize(self, code: str) -> Iterable[Token]
```

Tokenize TOML source in source order.

**Args:**

- `code`: Source text to tokenize; empty input yields no tokens.

**Yields:** Token: Classified spans whose concatenated values equal `code` exactly.

<!-- generated:end -->

## Next steps

<!-- author:start:see-also -->
- Core guides: [UI Primitives](/documents/ui/primitives), [Overlay Components](/documents/ui/overlay), [Disclosure & Feedback](/documents/ui/disclosure), and [Styling & Themes](/documents/basic/styling-and-themes).
- Architecture & styling: [UI Headless Contract](/documents/advanced/ui-headless-contract) and [Styling Deep Dive](/documents/advanced/styling-deep-dive).
<!-- author:end:see-also -->
