---
title: Flow UI API
description: API reference for webcompy.flow imperative UI builder (FlowUI and define_flow_component).
---

# Flow UI API

<!-- author:start:intro -->
Reference for `webcompy.flow` (`FlowUI` and `define_flow_component`).
<!-- author:end:intro -->

<!-- generated:start -->

## Imperative UI Builder (webcompy.flow)

### define_flow_component

```python
def define_flow_component(
    custom_element_name: str | None = None,
    *,
    display: ComponentDisplay | None = None,
    cls: ClassValue = None,
) -> _FlowComponentDecorator
```

Key: `webcompy.flow._flow:define_flow_component` · Exports: `from webcompy.flow import define_flow_component`

Compile an imperative builder function into a component generator.

The decorator factory must be called with parentheses. When `custom_element_name` is omitted, the tag is derived from the builder function's name by converting PascalCase to kebab-case. The builder receives a `FlowUI` facade and, for two-argument builders, the component context carrying the component props.

**Args:**

- `custom_element_name`: Custom element tag name (lowercase, must contain a hyphen). Derived from the builder function's name when omitted.
- `display`: CSS `display` mode applied to the component element.
- `cls`: Static host wrapper `ClassValue` styling classes.

**Returns:** A decorator producing a `ComponentGenerator` for the builder: one-argument builders yield a generator over untyped props, and two-argument builders yield a generator over the props type taken from the builder's context annotation.

**Raises:**

- `WebComPyComponentException`: If the decorator factory is applied without being called, if the explicit or derived custom element name violates the custom-element naming rules, or if `display` is invalid.

### FlowUI

```python
class FlowUI:
    def __init__(self, _context: ComponentContext[Any] | None = None) -> None
```

Key: `webcompy.flow._flow:FlowUI` · Exports: `from webcompy.flow import FlowUI`

Facade that collects builder calls into a component subtree.

The facade is created by `define_flow_component` for each builder invocation and appends the emitted elements, in call order, to the collector backing the component being built. Container context managers push a child collector onto an explicit stack and always unwind that stack on exit, discarding partial content when the block raises.

**Args:**

- `_context`: Component context supplying props and slot content for the component being built, or `None` outside a component setup.

#### Members

**`accordion`** (method)

```python
def accordion(
    self,
    items: Any = None,
    *,
    single_open: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render an accordion and mount it into the collector.

**Args:**

- `items`: Sequence of accordion section definitions.
- `single_open`: Whether opening one section automatically closes the others.
- `cls`: Additional CSS classes applied to the accordion.

**`alert`** (method)

```python
def alert(
    self,
    content: Any = None,
    *,
    variant: str | None = None,
    dismissable: bool | None = None,
    on_dismiss: Callable[[], None] | None = None,
    dismiss_label: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render an alert and mount it into the collector.

**Args:**

- `content`: Alert message rendered inside the default slot.
- `variant`: Visual style variant indicating alert severity.
- `dismissable`: Whether the alert renders a dismiss button.
- `on_dismiss`: Callback invoked when the alert is dismissed.
- `dismiss_label`: Accessible label for the dismiss button.
- `cls`: Additional CSS classes applied to the alert.

**`app_shell`** (method)

```python
def app_shell(
    self,
    *,
    cls: ClassValue = None,
    cls_header: ClassValue = None,
    cls_sidebar: ClassValue = None,
    cls_main: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect children into the main region of an application shell.

**Args:**

- `cls`: Additional CSS classes applied to the app shell root.
- `cls_header`: CSS classes applied to the header region.
- `cls_sidebar`: CSS classes applied to the sidebar region.
- `cls_main`: CSS classes applied to the main content region.

**Returns:** A context manager collecting the enclosed children into the component.

**`area_chart`** (method)

```python
def area_chart(
    self,
    data: Any = None,
    *,
    x: Any = None,
    y: Any = None,
    max_rows: int | None = None,
    title: str | None = None,
    aria_label: str | None = None,
    legend: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render an area chart and mount it into the collector.

**Args:**

- `data`: Tabular or series data plotted by the chart.
- `x`: Field name used for the x-axis.
- `y`: Field name or sequence of field names used for the y-axis.
- `max_rows`: Optional non-negative limit on materialized rows.
- `title`: Optional chart title.
- `aria_label`: Optional accessible label.
- `legend`: Whether to display the chart legend.
- `cls`: Additional CSS classes applied to the area chart.

**`audio_player`** (method)

```python
def audio_player(
    self,
    src: Any = None,
    *,
    mime_type: str | None = None,
    controls: bool | None = None,
    autoplay: bool | None = None,
    loop: bool | None = None,
    muted: bool | None = None,
    preload: str | None = None,
    start_time: Any = None,
    downloadable: bool | None = None,
    filename: str | None = None,
    aria_label: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render an audio player and mount it into the collector.

**Args:**

- `src`: Audio source URL, raw bytes, or reactive signal.
- `mime_type`: MIME type used when `src` provides raw binary bytes.
- `controls`: Whether to display native browser playback controls.
- `autoplay`: Whether playback starts automatically when ready.
- `loop`: Whether playback restarts automatically after ending.
- `muted`: Whether audio starts muted.
- `preload`: Browser media preload hint (such as `none`, `metadata`, or `auto`).
- `start_time`: Initial playback offset in seconds.
- `downloadable`: Whether to expose a download action.
- `filename`: Suggested filename used when downloading the audio.
- `aria_label`: Optional accessible label.
- `cls`: Additional CSS classes applied to the audio player.

**`avatar`** (method)

```python
def avatar(
    self,
    src: Any = None,
    *,
    name: str | None = None,
    alt: str | None = None,
    size: Any = None,
    cls: ClassValue = None,
) -> None
```

Render an avatar and mount it into the collector.

**Args:**

- `src`: Image source URL for the avatar.
- `name`: Optional display or fallback name forwarded to the avatar component.
- `alt`: Alternative text for the avatar image.
- `size`: Avatar size (`sm`, `md`, or `lg`).
- `cls`: Additional CSS classes applied to the avatar.

**`badge`** (method)

```python
def badge(
    self,
    content: Any = None,
    *,
    variant: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a badge and mount it into the collector.

**Args:**

- `content`: Badge label rendered inside the default slot.
- `variant`: Visual style variant for the badge.
- `cls`: Additional CSS classes applied to the badge.

**`bar_chart`** (method)

```python
def bar_chart(
    self,
    data: Any = None,
    *,
    x: Any = None,
    y: Any = None,
    max_rows: int | None = None,
    title: str | None = None,
    aria_label: str | None = None,
    legend: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render a bar chart and mount it into the collector.

**Args:**

- `data`: Tabular or series data plotted by the chart.
- `x`: Field name used for the x-axis.
- `y`: Field name or sequence of field names used for the y-axis.
- `max_rows`: Optional non-negative limit on materialized rows.
- `title`: Optional chart title.
- `aria_label`: Optional accessible label.
- `legend`: Whether to display the chart legend.
- `cls`: Additional CSS classes applied to the bar chart.

**`breadcrumb`** (method)

```python
def breadcrumb(
    self,
    items: Any = None,
    *,
    separator: str | None = None,
    aria_label: str | None = None,
    on_navigate: Callable[[Any], None] | None = None,
    cls: ClassValue = None,
) -> None
```

Render a breadcrumb trail and mount it into the collector.

**Args:**

- `items`: Ordered sequence of breadcrumb trail entries.
- `separator`: Separator text rendered between breadcrumb items.
- `aria_label`: Optional accessible label.
- `on_navigate`: Callback invoked with the destination when a breadcrumb item is clicked.
- `cls`: Additional CSS classes applied to the breadcrumb trail.

**`button`** (method)

```python
def button(
    self,
    label: Any = None,
    *,
    variant: str | None = None,
    size: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    loading: bool | None = None,
    on_click: Callable[[Any], None] | None = None,
    cls: ClassValue = None,
) -> None
```

Render a button whose label enters the default slot.

**Args:**

- `label`: Button text rendered inside the default slot.
- `variant`: Visual style variant (`primary`, `secondary`, `ghost`, or `danger`).
- `size`: Button size (`sm`, `md`, or `lg`).
- `disabled`: Optional flag or signal disabling the component.
- `loading`: Whether to show a loading state on the button.
- `on_click`: Optional callback invoked when the control is clicked.
- `cls`: Additional CSS classes applied to the button.

**`card`** (method)

```python
def card(
    self,
    *,
    cls: ClassValue = None,
    cls_header: ClassValue = None,
    cls_body: ClassValue = None,
    cls_footer: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect children into a card container.

**Args:**

- `cls`: Additional CSS classes applied to the card root.
- `cls_header`: CSS classes applied to the header region.
- `cls_body`: CSS classes applied to the body region.
- `cls_footer`: CSS classes applied to the footer region.

**Returns:** A context manager collecting the enclosed children into the component.

**`chat_input`** (method)

```python
def chat_input(
    self,
    value: Any = _UNSET,
    *,
    on_change: Callable[[Any], None] | None = None,
    on_submit: Callable[[Any], None] | None = None,
    on_stop: Callable[[], None] | None = None,
    streaming: bool | SignalBase[bool] | None = None,
    placeholder: str | None = None,
    rows: int | None = None,
    max_rows: int | None = None,
    submit_label: str | None = None,
    stop_label: str | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a chat input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `on_change`: Optional callback invoked with each new value.
- `on_submit`: Callback invoked with the message text when submitted.
- `on_stop`: Callback invoked when the stop button is clicked during streaming.
- `streaming`: Whether the input displays an active streaming state.
- `placeholder`: Optional placeholder text.
- `rows`: Initial visible row count for the textarea.
- `max_rows`: Maximum row count the textarea grows to while typing.
- `submit_label`: Accessible or visible label for the submit button.
- `stop_label`: Accessible or visible label for the stop button.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `cls`: Additional CSS classes applied to the chat input.

**Returns:** The signal bound to the rendered chat input.

**`chat_message`** (method)

```python
def chat_message(
    self,
    content: Any = None,
    *,
    role: str | None = None,
    markdown: bool | None = None,
    avatar: Any = None,
    avatar_alt: str | None = None,
    name: str | None = None,
    timestamp: str | None = None,
    streaming: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render a chat message and mount it into the collector.

**Args:**

- `content`: Message content forwarded to the chat message component.
- `role`: Message role forwarded to the chat message component.
- `markdown`: Whether to render message content as Markdown.
- `avatar`: Avatar image URL for the message sender.
- `avatar_alt`: Alternative text for the sender avatar image.
- `name`: Optional sender display name forwarded to the chat message component.
- `timestamp`: Optional timestamp displayed with the message.
- `streaming`: Whether the message is currently streaming.
- `cls`: Additional CSS classes applied to the chat message.

**`chat_thread`** (method)

```python
def chat_thread(
    self,
    *,
    bottom_threshold: Any = None,
    aria_label: str | None = None,
    jump_label: str | None = None,
    auto_scroll: bool | None = None,
    scroll_trigger: Any = None,
    cls: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect chat messages into a thread container.

**Args:**

- `bottom_threshold`: Pixel distance from the bottom considered scrolled to the latest message.
- `aria_label`: Optional accessible label.
- `jump_label`: Label text for the jump-to-bottom button.
- `auto_scroll`: Whether to scroll automatically when new content arrives near the bottom.
- `scroll_trigger`: Signal whose updates trigger an auto-scroll check.
- `cls`: Additional CSS classes applied to the chat thread.

**Returns:** A context manager collecting the enclosed children into the component.

**`checkbox`** (method)

```python
def checkbox(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    label: str | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a checkbox input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional parameter form registration key.
- `label`: Optional standalone label text.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the input.
- `required`: Optional required marker forwarded to the input.
- `cls`: Static classes forwarded to the checkbox.

**Returns:** The signal bound to the rendered checkbox.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`chip`** (method)

```python
def chip(
    self,
    label: Any = None,
    *,
    removable: bool | None = None,
    on_remove: Callable[[], None] | None = None,
    variant: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    remove_label: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a chip and mount it into the collector.

**Args:**

- `label`: Text label displayed inside the chip.
- `removable`: Whether the chip renders a remove button.
- `on_remove`: Callback invoked when the remove button is clicked.
- `variant`: Visual style variant for the chip.
- `disabled`: Optional flag or signal disabling the component.
- `remove_label`: Accessible label for the remove button.
- `cls`: Additional CSS classes applied to the chip.

**`code`** (method)

```python
def code(self, content: Any = None, *, cls: ClassValue = None) -> None
```

Render inline code and mount it into the collector.

**Args:**

- `content`: Code text rendered inside the default slot.
- `cls`: Additional CSS classes applied to the code element.

**`code_input`** (method)

```python
def code_input(
    self,
    value: Any = _UNSET,
    *,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    language: str | None = None,
    indent: str | None = None,
    line_numbers: bool | None = None,
    rows: int | None = None,
    placeholder: str | None = None,
    readonly: bool | SignalBase[bool] | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a code input and return its bound signal.

**Args:**

- `value`: Static text, caller signal, or omitted sentinel selecting auto-created state.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `language`: Optional language label forwarded to the editor.
- `indent`: Optional indentation unit forwarded to the editor.
- `line_numbers`: Optional flag showing line numbers.
- `rows`: Optional visible row count forwarded to the editor.
- `placeholder`: Optional placeholder text.
- `readonly`: Optional flag or signal marking the editor read-only.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the input.
- `cls`: Static classes forwarded to the code input.

**Returns:** The signal bound to the rendered code input.

**Raises:**

- `WebComPyException`: When non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`color_input`** (method)

```python
def color_input(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a color input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether a color value is required.
- `cls`: Additional CSS classes applied to the color input.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`columns`** (method)

```python
def columns(
    self,
    cols: int = 2,
    *,
    gap: str | None = None,
    cls: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect children into a grid container.

**Args:**

- `cols`: Number of grid columns.
- `gap`: CSS gap value forwarded to the grid container.
- `cls`: Static classes forwarded to the grid container.

**Returns:** A context manager collecting mounted children into a grid.

**`combobox`** (method)

```python
def combobox(
    self,
    value: Any = _UNSET,
    *,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    options: Sequence[Any] | SignalBase[Any] | None = None,
    multiple: bool | SignalBase[bool] | None = None,
    on_change: Callable[[Any], None] | None = None,
    placeholder: str | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a combobox input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional parameter form registration key.
- `options`: Optional choices forwarded to the combobox.
- `multiple`: Optional flag or signal selecting multiple values.
- `on_change`: Optional callback invoked with each new value.
- `placeholder`: Optional placeholder text.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the input.
- `cls`: Static classes forwarded to the combobox.

**Returns:** The signal bound to the rendered combobox.

**Raises:**

- `WebComPyException`: When non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`container`** (method)

```python
def container(
    self,
    *,
    size: str | None = None,
    cls: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect children into a container.

**Args:**

- `size`: Maximum width preset (`sm`, `md`, `lg`, `xl`, or `full`).
- `cls`: Additional CSS classes applied to the container.

**Returns:** A context manager collecting the enclosed children into the component.

**`copy_button`** (method)

```python
def copy_button(
    self,
    text: Any = None,
    *,
    disabled: bool | SignalBase[bool] | None = None,
    reset_key: Any = None,
    cls: ClassValue = None,
) -> None
```

Render a copy button and mount it into the collector.

**Args:**

- `text`: Text string or signal copied to the clipboard when clicked.
- `disabled`: Optional flag or signal disabling the component.
- `reset_key`: Value whose changes reset the copied confirmation state.
- `cls`: Additional CSS classes applied to the copy button.

**`data_editor`** (method)

```python
def data_editor(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    columns: Sequence[Any] | None = None,
    max_rows: int | None = None,
    on_change: Callable[[list[dict[str, Any]]], None] | None = None,
    on_diff: Callable[[dict[str, Any]], None] | None = None,
    row_key: str | Callable[[dict[str, Any]], Any] | None = None,
    num_rows: str | None = None,
    reset_token: SignalBase[Any] | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a data editor and return its bound rows signal.

**Args:**

- `value`: Static rows, caller signal or query result, or the omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional parameter form registration key.
- `columns`: Optional column configurations for the editor.
- `max_rows`: Optional non-negative limit on materialized rows.
- `on_change`: Optional callback invoked with edited rows.
- `on_diff`: Optional callback invoked with each cell diff.
- `row_key`: Optional stable row key or key extractor.
- `num_rows`: Optional row capacity mode forwarded to the editor.
- `reset_token`: Optional signal whose changes reset the editor.
- `cls`: Static classes forwarded to the data editor.

**Returns:** The signal bound to the rendered data editor rows.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, when a query result or an invalid external signal or field is used inside a parameter form, or when registration inside a parameter form fails.

**`data_table`** (method)

```python
def data_table(
    self,
    data: Any = None,
    *,
    selection: str | None = None,
    columns: Sequence[Any] | None = None,
    row_key: str | Callable[[Any], Any] | None = None,
    max_rows: int | None = None,
    filter_query: str | SignalBase[Any] | None = None,
    filterable: bool | SignalBase[bool] | None = None,
    sortable: bool | SignalBase[bool] | None = None,
    page_size: int | SignalBase[Any] | None = None,
    page: int | SignalBase[Any] | None = None,
    manual: bool | SignalBase[bool] | None = None,
    manual_pagination: bool | SignalBase[bool] | None = None,
    manual_sorting: bool | SignalBase[bool] | None = None,
    manual_filtering: bool | SignalBase[bool] | None = None,
    total_rows: int | SignalBase[int] | None = None,
    on_page_change: Callable[[int], None] | None = None,
    sort_by: str | None | SignalBase[Any] = None,
    sort_direction: Literal['none', 'ascending', 'descending'] | SignalBase[Any] | None = None,
    on_sort_change: Callable[[str | None, Literal['none', 'ascending', 'descending']], None] | None = None,
    on_filter_change: Callable[[str], None] | None = None,
    filter_debounce_ms: int | None = None,
    on_export: Callable[[], None] | None = None,
    loading: bool | SignalBase[bool] | None = None,
    fetching: bool | SignalBase[bool] | None = None,
    exportable: bool | SignalBase[bool] | None = None,
    export_filename: str | SignalBase[Any] | None = None,
    empty_message: str | SignalBase[Any] | None = None,
    loading_message: str | SignalBase[Any] | None = None,
    on_selection_change: Callable[[Any], None] | None = None,
    cls: ClassValue = None,
) -> Signal[Any] | None
```

Render a data table and optionally return its selection signal.

**Args:**

- `data`: Rows, signal, or query result forwarded to the data table component.
- `selection`: Selection mode: `None` returns `None`, a single-selection mode returns a signal holding the selected key or `None`, and a multi-selection mode returns a signal holding the selected keys or rows.
- `columns`: Optional column configurations for the table.
- `row_key`: Optional stable row key or key extractor.
- `max_rows`: Optional non-negative limit on materialized rows.
- `filter_query`: Optional filter query string or signal.
- `filterable`: Optional flag or signal enabling filtering.
- `sortable`: Optional flag or signal enabling sorting.
- `page_size`: Optional rows per page.
- `page`: Optional current page or page signal.
- `manual`: Optional shortcut enabling manual pagination, sorting, and filtering unless individually overridden.
- `manual_pagination`: Optional flag overriding `manual` for pagination slicing and page-local row indexing.
- `manual_sorting`: Optional flag overriding `manual` for sorting delegation.
- `manual_filtering`: Optional flag overriding `manual` for filtering delegation.
- `total_rows`: Optional total row count or signal for manual pagination.
- `on_page_change`: Optional callback invoked with the next 1-based page number.
- `sort_by`: Optional controlled sort column key or signal.
- `sort_direction`: Optional controlled sort direction or signal.
- `on_sort_change`: Optional callback invoked with the next `(sort_by, sort_direction)` pair.
- `on_filter_change`: Optional callback invoked with committed filter text.
- `filter_debounce_ms`: Optional non-negative debounce delay in milliseconds for filter notifications.
- `on_export`: Optional callback replacing built-in CSV export.
- `loading`: Optional explicit initial loading flag or signal.
- `fetching`: Optional explicit background-fetching flag or signal composed with query-result SWR state.
- `exportable`: Optional flag or signal enabling export.
- `export_filename`: Optional export filename.
- `empty_message`: Optional empty-state message.
- `loading_message`: Optional loading message.
- `on_selection_change`: Optional callback invoked with the selected keys.
- `cls`: Static classes forwarded to the data table.

**Returns:** `None` without selection, a single-selection signal, or a multi-selection signal according to `selection`.

**Raises:**

- `ValueError`: When `selection` is not `None`, `"single"`, or `"multi"`.

**`date_input`** (method)

```python
def date_input(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    min: Any = None,
    max: Any = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a date input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `min`: Earliest selectable date string.
- `max`: Latest selectable date string.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether a date is required.
- `cls`: Additional CSS classes applied to the date input.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`date_range_input`** (method)

```python
def date_range_input(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    min: Any = None,
    max: Any = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a date range input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `min`: Earliest selectable date string.
- `max`: Latest selectable date string.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether a date range is required.
- `cls`: Additional CSS classes applied to the date range input.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`date_time_input`** (method)

```python
def date_time_input(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    min: Any = None,
    max: Any = None,
    step: Any = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a date-time input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `min`: Earliest selectable date-time string.
- `max`: Latest selectable date-time string.
- `step`: Step granularity in seconds for the date-time input.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether a date-time value is required.
- `cls`: Additional CSS classes applied to the date-time input.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`divider`** (method)

```python
def divider(self, orientation: Any = None, *, cls: ClassValue = None) -> None
```

Render a divider and mount it into the collector.

**Args:**

- `orientation`: Layout orientation (`horizontal` or `vertical`).
- `cls`: Additional CSS classes applied to the divider.

**`download_button`** (method)

```python
def download_button(
    self,
    data: Any = None,
    *,
    filename: str | None = None,
    mime_type: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    cls: ClassValue = None,
) -> None
```

Render a download button and mount it into the collector.

**Args:**

- `data`: Payload bytes, string, or callable producing the download content.
- `filename`: Suggested filename for the downloaded file.
- `mime_type`: MIME type metadata for the downloaded payload.
- `disabled`: Optional flag or signal disabling the component.
- `cls`: Additional CSS classes applied to the download button.

**`drawer`** (method)

```python
def drawer(
    self,
    *,
    open: bool | SignalBase[bool] | None = None,
    aria_label: str | None = None,
    aria_labelledby: str | None = None,
    cls: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect children into a drawer overlay.

**Args:**

- `open`: Whether the drawer is open or follows a boolean signal.
- `aria_label`: Optional accessible label.
- `aria_labelledby`: ID of the element that labels this drawer for assistive technologies.
- `cls`: Additional CSS classes applied to the drawer.

**Returns:** A context manager collecting the enclosed children into the component.

**`dropdown`** (method)

```python
def dropdown(
    self,
    trigger: Any = None,
    content: Any = None,
    *,
    open: bool | SignalBase[bool] | None = None,
    placement: str | None = None,
    align: str | None = None,
    positioning: str | None = None,
    transition_name: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a dropdown and mount it into the collector.

**Args:**

- `trigger`: Element or text placed in the `trigger` slot.
- `content`: Dropdown menu content rendered inside the default slot.
- `open`: Whether the dropdown is open or follows a boolean signal.
- `placement`: Preferred side relative to the trigger.
- `align`: Alignment along the trigger cross-axis.
- `positioning`: Positioning strategy (`anchor` by default, or `none` for manual positioning).
- `transition_name`: Optional CSS transition name applied to open/close animations.
- `cls`: Additional CSS classes applied to the dropdown.

**`each`** (method)

```python
def each(
    self,
    items: Any,
    render_fn: Callable[[FlowUI, Any], None],
    key: Callable[[Any], str | int] | None = None,
) -> None
```

Render one scoped branch per item of a sequence or signal sequence.

**Args:**

- `items`: Static sequence or signal holding the items to render.
- `render_fn`: Callback receiving a scoped `FlowUI` and one item for each entry.
- `key`: Optional callable deriving a stable `str` or `int` reconciliation key from an item. `None` rebuilds every item on change.

**`empty_state`** (method)

```python
def empty_state(
    self,
    title: Any = None,
    *,
    description: Any = None,
    cls: ClassValue = None,
) -> None
```

Render an empty-state message and mount it into the collector.

**Args:**

- `title`: Primary heading shown in the empty state.
- `description`: Supporting description explaining the empty state.
- `cls`: Additional CSS classes applied to the empty state.

**`expander`** (method)

```python
def expander(
    self,
    label: Any = None,
    *,
    open: bool | SignalBase[bool] | None = None,
    on_toggle: Callable[[Any], None] | None = None,
    animated: bool | None = None,
    cls: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect children into a collapsible expander region.

**Args:**

- `label`: Expander trigger label forwarded to the collapse component.
- `open`: Whether the expander starts open or follows a boolean signal.
- `on_toggle`: Callback invoked with the new open state when toggled.
- `animated`: Whether expand and collapse transitions are animated.
- `cls`: Additional CSS classes applied to the expander.

**Returns:** A context manager collecting the enclosed children into the component.

**`feedback`** (method)

```python
def feedback(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    variant: str | None = None,
    clearable: bool | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a feedback selector and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `variant`: Icon scale style used for feedback choices.
- `clearable`: Whether the selected feedback can be cleared.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether feedback input is required.
- `cls`: Additional CSS classes applied to the feedback selector.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`figure`** (method)

```python
def figure(
    self,
    src: Any = None,
    *,
    alt: str | None = None,
    mime_type: str | None = None,
    dpi: int | None = None,
    close_figure: bool | None = None,
    caption: Any = None,
    loading: str | None = None,
    zoomable: bool | None = None,
    downloadable: bool | None = None,
    filename: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a figure and mount it into the collector.

**Args:**

- `src`: Image URL, raw bytes, Matplotlib figure/axes, PIL image, or reactive signal.
- `alt`: Alternative text describing the image.
- `mime_type`: MIME type used when `src` provides binary bytes or coerced figure output.
- `dpi`: Optional resolution forwarded to Matplotlib `savefig`.
- `close_figure`: Whether to close a Matplotlib figure via an already loaded `matplotlib.pyplot` module after rendering.
- `caption`: Optional caption displayed beneath the image.
- `loading`: Whether to show a loading overlay while the image is loading.
- `zoomable`: Whether clicking the image opens a zoomed modal view.
- `downloadable`: Whether to show a download action for the image.
- `filename`: Suggested filename used when downloading the image.
- `cls`: Additional CSS classes applied to the figure.

**`file_dropzone`** (method)

```python
def file_dropzone(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    accept: str | None = None,
    multiple: bool | SignalBase[bool] | None = None,
    on_reject: Callable[[Any], None] | None = None,
    clearable: bool | None = None,
    placeholder: str | None = None,
    hint: str | None = None,
    clear_label: str | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a file dropzone and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `accept`: Accepted MIME types or filename extensions.
- `multiple`: Whether selecting multiple files is allowed.
- `on_reject`: Callback invoked when dropped or selected files fail validation.
- `clearable`: Whether selected files can be cleared.
- `placeholder`: Optional placeholder text.
- `hint`: Helper text displayed inside the dropzone.
- `clear_label`: Label displayed on the clear button.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether selecting at least one file is required.
- `cls`: Additional CSS classes applied to the file dropzone.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`file_input`** (method)

```python
def file_input(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    accept: str | None = None,
    multiple: bool | SignalBase[bool] | None = None,
    on_reject: Callable[[Any], None] | None = None,
    clearable: bool | None = None,
    placeholder: str | None = None,
    button_label: str | None = None,
    clear_label: str | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a file input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `accept`: Accepted MIME types or filename extensions.
- `multiple`: Whether selecting multiple files is allowed.
- `on_reject`: Callback invoked when selected files fail validation.
- `clearable`: Whether selected files can be cleared.
- `placeholder`: Optional placeholder text.
- `button_label`: Label displayed on the file selection button.
- `clear_label`: Label displayed on the clear button.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether selecting at least one file is required.
- `cls`: Additional CSS classes applied to the file input.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`file_uploader`** (method)

```python
def file_uploader(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    accept: str | None = None,
    multiple: bool | SignalBase[bool] | None = None,
    on_reject: Callable[[Any], None] | None = None,
    clearable: bool | None = None,
    placeholder: str | None = None,
    hint: str | None = None,
    clear_label: str | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a file uploader as a dropzone alias and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `accept`: Accepted MIME types or filename extensions.
- `multiple`: Whether selecting multiple files is allowed.
- `on_reject`: Callback invoked when dropped or selected files fail validation.
- `clearable`: Whether selected files can be cleared.
- `placeholder`: Optional placeholder text.
- `hint`: Helper text displayed inside the uploader.
- `clear_label`: Label displayed on the clear button.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether selecting at least one file is required.
- `cls`: Additional CSS classes applied to the file uploader.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`grid`** (method)

```python
def grid(
    self,
    columns: int = 2,
    *,
    gap: Any = None,
    cls: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect children into a grid container.

**Args:**

- `columns`: Number of columns in the grid layout.
- `gap`: CSS gap value between grid cells.
- `cls`: Additional CSS classes applied to the grid container.

**Returns:** A context manager collecting the enclosed children into the component.

**`heading`** (method)

```python
def heading(
    self,
    content: Any = None,
    *,
    level: int | SignalBase[Any] | None = None,
    cls: ClassValue = None,
) -> None
```

Render a heading and mount it into the collector.

**Args:**

- `content`: Heading text rendered inside the default slot.
- `level`: Heading level (for example, `1` through `6`).
- `cls`: Additional CSS classes applied to the heading.

**`icon_button`** (method)

```python
def icon_button(
    self,
    content: Any = None,
    *,
    aria_label: str | None = None,
    variant: str | None = None,
    size: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    loading: bool | None = None,
    on_click: Callable[[Any], None] | None = None,
    cls: ClassValue = None,
) -> None
```

Render an icon button and mount it into the collector.

**Args:**

- `content`: Icon content rendered inside the button's default slot.
- `aria_label`: Optional accessible label.
- `variant`: Visual style variant (`primary`, `secondary`, `ghost`, or `danger`).
- `size`: Button size (`sm`, `md`, or `lg`).
- `disabled`: Optional flag or signal disabling the component.
- `loading`: Whether to show a loading state on the button.
- `on_click`: Optional callback invoked when the control is clicked.
- `cls`: Additional CSS classes applied to the icon button.

**`input`** (method)

```python
def input(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    input_type: str | None = None,
    placeholder: str | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a text input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `input_type`: Optional native input type.
- `placeholder`: Optional placeholder text.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the input.
- `required`: Optional required marker forwarded to the input.
- `cls`: Static classes forwarded to the text input.

**Returns:** The signal bound to the rendered text input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`json_viewer`** (method)

```python
def json_viewer(
    self,
    data: Any = None,
    *,
    expand_depth: int | None = None,
    copyable: bool | None = None,
    root_name: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render structured data as a tree and mount it into the collector.

**Args:**

- `data`: JSON-compatible value or signal to display as a collapsible tree.
- `expand_depth`: Initial nesting depth expanded by default.
- `copyable`: Whether to show copy actions for values and nodes.
- `root_name`: Optional label displayed for the root node.
- `cls`: Additional CSS classes applied to the JSON viewer.

**`kbd`** (method)

```python
def kbd(self, content: Any = None, *, cls: ClassValue = None) -> None
```

Render a keyboard key hint and mount it into the collector.

**Args:**

- `content`: Key label rendered inside the keyboard hint.
- `cls`: Additional CSS classes applied to the key hint.

**`key_value`** (method)

```python
def key_value(
    self,
    items: Any = None,
    *,
    copyable: bool | None = None,
    layout: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render key-value pairs and mount them into the collector.

**Args:**

- `items`: Mapping or sequence of `(key, value)` pairs to display.
- `copyable`: Whether values include a copy button.
- `layout`: Layout style for displaying key-value pairs.
- `cls`: Additional CSS classes applied to the key-value list.

**`line_chart`** (method)

```python
def line_chart(
    self,
    data: Any = None,
    *,
    x: Any = None,
    y: Any = None,
    max_rows: int | None = None,
    title: str | None = None,
    aria_label: str | None = None,
    legend: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render a line chart and mount it into the collector.

**Args:**

- `data`: Tabular or series data plotted by the chart.
- `x`: Field name used for the x-axis.
- `y`: Field name or sequence of field names used for the y-axis.
- `max_rows`: Optional non-negative limit on materialized rows.
- `title`: Optional chart title.
- `aria_label`: Optional accessible label.
- `legend`: Whether to display the chart legend.
- `cls`: Additional CSS classes applied to the line chart.

**`link_button`** (method)

```python
def link_button(
    self,
    label: Any = None,
    href: Any = None,
    *,
    external: bool | None = None,
    target: Any = None,
    rel: Any = None,
    disabled: bool | SignalBase[bool] | None = None,
    aria_label: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a link button carrying the label in its default slot.

**Args:**

- `label`: Link text rendered inside the default slot.
- `href`: Link target forwarded to the link button.
- `external`: Whether to treat the destination as an external link.
- `target`: HTML `target` attribute (for example, `_blank`).
- `rel`: HTML `rel` attribute applied to the anchor element.
- `disabled`: Optional flag or signal disabling the component.
- `aria_label`: Optional accessible label.
- `cls`: Additional CSS classes applied to the link button.

**`markdown`** (method)

```python
def markdown(self, content: Any = None, *, cls: ClassValue = None) -> None
```

Render markdown content and mount it into the collector.

**Args:**

- `content`: Markdown source forwarded to the markdown component.
- `cls`: Additional CSS classes applied to the markdown container.

**`math`** (method)

```python
def math(
    self,
    latex: Any = None,
    *,
    display: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render mathematical notation and mount it into the collector.

**Args:**

- `latex`: LaTeX source forwarded to the math component.
- `display`: Whether to render the expression in display (block) mode instead of inline.
- `cls`: Additional CSS classes applied to the math element.

**`menu_button`** (method)

```python
def menu_button(
    self,
    label: Any = None,
    items: Any = None,
    *,
    placement: str | None = None,
    align: str | None = None,
    positioning: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    aria_label: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a menu button and mount it into the collector.

**Args:**

- `label`: Label displayed on the trigger button.
- `items`: Sequence of menu item definitions.
- `placement`: Preferred side relative to the trigger (`top`, `bottom`, `left`, or `right`).
- `align`: Alignment relative to the trigger (`start` or `end`).
- `positioning`: Positioning strategy (`anchor` or `none`).
- `disabled`: Optional flag or signal disabling the component.
- `aria_label`: Optional accessible label.
- `cls`: Additional CSS classes applied to the menu button.

**`metric`** (method)

```python
def metric(
    self,
    label: Any = None,
    value: Any = None,
    *,
    delta: Any = None,
    delta_label: str | None = None,
    inverse: bool | None = None,
    sparkline: Any = None,
    cls: ClassValue = None,
) -> None
```

Render a statistic summary as a Streamlit-style metric alias.

**Args:**

- `label`: Label describing the metric.
- `value`: Displayed metric value or signal.
- `delta`: Optional numeric change indicator.
- `delta_label`: Optional descriptive label accompanying `delta`.
- `inverse`: Whether to invert positive/negative delta styling.
- `sparkline`: Optional sequence of numeric values rendered as a sparkline.
- `cls`: Additional CSS classes applied to the metric block.

**`modal`** (method)

```python
def modal(
    self,
    *,
    open: bool | SignalBase[bool] | None = None,
    aria_label: str | None = None,
    aria_labelledby: str | None = None,
    cls: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect children into a modal overlay.

**Args:**

- `open`: Whether the modal is open or follows a boolean signal.
- `aria_label`: Optional accessible label.
- `aria_labelledby`: ID of the element that labels this modal for assistive technologies.
- `cls`: Additional CSS classes applied to the modal.

**Returns:** A context manager collecting the enclosed children into the component.

**`mount`** (method)

```python
def mount(
    self,
    target: ComponentGenerator[Any] | ElementAbstract,
    *,
    span: int | None = None,
    grow: int | float | None = None,
    shrink: int | float | None = None,
    width: str | None = None,
    height: str | None = None,
    align: str | None = None,
    justify: str | None = None,
    padding: str | None = None,
    cls: ClassValue = None,
) -> None
```

Mount a target element or zero-argument component into the collector.

**Args:**

- `target`: Element to mount, or a zero-argument component generator invoked with no arguments.
- `span`: Grid column span written as `span <n>`; must be a non-boolean integer greater than or equal to 1.
- `grow`: Flex grow factor; must be a finite non-boolean number greater than or equal to 0.
- `shrink`: Flex shrink factor; must be a finite non-boolean number greater than or equal to 0.
- `width`: CSS width value forwarded to the wrapper.
- `height`: CSS height value forwarded to the wrapper.
- `align`: CSS `align-self` value forwarded to the wrapper.
- `justify`: CSS `justify-self` value forwarded to the wrapper.
- `padding`: CSS padding value forwarded to the wrapper.
- `cls`: Static classes applied to the wrapper element.

**Raises:**

- `TypeError`: If `target` is neither a component generator nor a declarative element.
- `ValueError`: If `span`, `grow`, or `shrink` is invalid.

**`number_input`** (method)

```python
def number_input(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    min: int | float | str | SignalBase[Any] | None = None,
    max: int | float | str | SignalBase[Any] | None = None,
    step: int | float | str | SignalBase[Any] | None = None,
    placeholder: str | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a numeric input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `min`: Optional lower bound forwarded to the numeric input.
- `max`: Optional upper bound forwarded to the numeric input.
- `step`: Optional step forwarded to the numeric input.
- `placeholder`: Optional placeholder text.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the input.
- `required`: Optional required marker forwarded to the input.
- `cls`: Static classes forwarded to the numeric input.

**Returns:** The signal bound to the rendered numeric input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`pagination`** (method)

```python
def pagination(
    self,
    page: Any = None,
    *,
    total_pages: int | SignalBase[Any] | None = None,
    on_page_change: Callable[[Any], None] | None = None,
    sibling_count: int | None = None,
    cls: ClassValue = None,
) -> None
```

Render pagination controls and mount them into the collector.

**Args:**

- `page`: Current 1-based page number or signal.
- `total_pages`: Total number of available pages.
- `on_page_change`: Callback invoked with the newly selected page number.
- `sibling_count`: Number of page buttons shown adjacent to the active page.
- `cls`: Additional CSS classes applied to the pagination control.

**`parameter_form`** (method)

```python
def parameter_form(
    self,
    *,
    on_apply: Callable[[dict[str, Any]], None] | None = None,
    apply_label: str | None = None,
    reset_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    cls: ClassValue = None,
) -> AbstractContextManager[ParameterFormController]
```

Stage input edits inside the block until explicit Apply or Reset.

**Args:**

- `on_apply`: Optional callback invoked once with the committed values mapping after a successful Apply.
- `apply_label`: Label for the Apply action button.
- `reset_label`: Label for the Reset action button.
- `disabled`: Static flag or signal disabling the Apply and Reset actions.
- `cls`: Static classes forwarded to the parameter form.

**Returns:** A context manager yielding the parameter form controller that owns the staged drafts registered inside the block.

**`pills`** (method)

```python
def pills(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    options: Sequence[Any] | SignalBase[Any] | None = None,
    selection_mode: str | None = None,
    clearable: bool | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a pills selector and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `options`: Sequence of pill option entries.
- `selection_mode`: Selection behavior (single or multiple).
- `clearable`: Whether the current selection can be cleared.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether a selection is required.
- `cls`: Additional CSS classes applied to the pills selector.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`popover`** (method)

```python
def popover(
    self,
    trigger: Any = None,
    content: Any = None,
    *,
    open: bool | SignalBase[bool] | None = None,
    on_close: Callable[[], None] | None = None,
    on_open_change: Callable[[bool], None] | None = None,
    aria_label: str | None = None,
    aria_labelledby: str | None = None,
    placement: str | None = None,
    align: str | None = None,
    positioning: str | None = None,
    transition_name: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a popover and mount it into the collector.

**Args:**

- `trigger`: Element or text placed in the `trigger` slot.
- `content`: Popover panel body rendered inside the default slot.
- `open`: Whether the popover is open or follows a boolean signal.
- `on_close`: Callback invoked when the popover requests to close.
- `on_open_change`: Callback invoked with the new open state when visibility changes.
- `aria_label`: Optional accessible label.
- `aria_labelledby`: ID of the element that labels this popover for assistive technologies.
- `placement`: Preferred side relative to the trigger (for example, `top` or `bottom`).
- `align`: Alignment along the trigger cross-axis.
- `positioning`: Positioning strategy (`anchor` by default, or `none` for manual positioning).
- `transition_name`: Optional CSS transition name applied to open/close animations.
- `cls`: Additional CSS classes applied to the popover.

**`progress`** (method)

```python
def progress(
    self,
    value: Any = None,
    *,
    min: Any = None,
    max: Any = None,
    indeterminate: bool | None = None,
    aria_label: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a progress indicator and mount it into the collector.

**Args:**

- `value`: Current progress value or numeric signal.
- `min`: Minimum bound of the progress range.
- `max`: Maximum bound of the progress range.
- `indeterminate`: Whether to display an indeterminate loading animation.
- `aria_label`: Optional accessible label.
- `cls`: Additional CSS classes applied to the progress bar.

**`radio_group`** (method)

```python
def radio_group(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    options: Sequence[Any] | SignalBase[Any] | None = None,
    legend: str | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a radio group input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `options`: Sequence of selectable radio option entries.
- `legend`: Group legend displayed for the radio buttons.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether a selection is required.
- `cls`: Additional CSS classes applied to the radio group.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`range_slider`** (method)

```python
def range_slider(
    self,
    value: Any = _UNSET,
    *,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    min: int | float | str | SignalBase[Any] | None = None,
    max: int | float | str | SignalBase[Any] | None = None,
    step: int | float | str | SignalBase[Any] | None = None,
    format_value: Callable[[Any], str] | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    aria_label_low: str | None = None,
    aria_label_high: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a dual-thumb range slider and return its bound signal.

**Args:**

- `value`: Static pair, caller signal, or omitted sentinel selecting auto-created state.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `min`: Optional lower bound forwarded to the range slider.
- `max`: Optional upper bound forwarded to the range slider.
- `step`: Optional step forwarded to the range slider.
- `format_value`: Optional callable formatting the readout.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `aria_label_low`: Optional accessible label for the low thumb.
- `aria_label_high`: Optional accessible label for the high thumb.
- `disabled`: Optional flag or signal disabling the input.
- `cls`: Static classes forwarded to the range slider.

**Returns:** The signal bound to the rendered range slider.

**Raises:**

- `WebComPyException`: When non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`scatter_chart`** (method)

```python
def scatter_chart(
    self,
    data: Any = None,
    *,
    x: Any = None,
    y: Any = None,
    max_rows: int | None = None,
    title: str | None = None,
    aria_label: str | None = None,
    legend: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render a scatter chart and mount it into the collector.

**Args:**

- `data`: Tabular or series data plotted by the chart.
- `x`: Field name used for the x-axis.
- `y`: Field name or sequence of field names used for the y-axis.
- `max_rows`: Optional non-negative limit on materialized rows.
- `title`: Optional chart title.
- `aria_label`: Optional accessible label.
- `legend`: Whether to display the chart legend.
- `cls`: Additional CSS classes applied to the scatter chart.

**`segmented_control`** (method)

```python
def segmented_control(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    options: Sequence[Any] | SignalBase[Any] | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a segmented control input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `options`: Sequence of segment option entries.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether a selection is required.
- `cls`: Additional CSS classes applied to the segmented control.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`select`** (method)

```python
def select(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    options: Sequence[Any] | SignalBase[Any] | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a select input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `options`: Sequence of selectable option entries.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether the select input is marked as required.
- `cls`: Additional CSS classes applied to the select input.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`select_slider`** (method)

```python
def select_slider(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    options: Sequence[Any] | SignalBase[Any] | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a select slider input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `options`: Ordered sequence of discrete option entries.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether a value is required.
- `cls`: Additional CSS classes applied to the select slider.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`show`** (method)

```python
def show(self, cond: bool | SignalBase[bool]) -> AbstractContextManager[None]
```

Toggle visibility of the enclosed block without removing it from the DOM.

**Args:**

- `cond`: Static flag or signal controlling visibility. A falsy value hides the enclosed children while keeping them in the rendered tree.

**Returns:** A context manager collecting the enclosed children.

**`sidebar`** (method)

```python
def sidebar(
    self,
    *,
    collapsed: bool | SignalBase[bool] | None = None,
    on_toggle: Callable[[Any], None] | None = None,
    drawer_mode: bool | None = None,
    aria_label: str | None = None,
    cls: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect children into a sidebar container.

**Args:**

- `collapsed`: Whether the sidebar starts collapsed or follows a boolean signal.
- `on_toggle`: Callback invoked with the new collapsed state when toggled.
- `drawer_mode`: Whether the sidebar renders in drawer mode.
- `aria_label`: Optional accessible label.
- `cls`: Additional CSS classes applied to the sidebar.

**Returns:** A context manager collecting the enclosed children into the component.

**`skeleton`** (method)

```python
def skeleton(
    self,
    shape: Any = None,
    *,
    width: Any = None,
    height: Any = None,
    cls: ClassValue = None,
) -> None
```

Render a skeleton placeholder and mount it into the collector.

**Args:**

- `shape`: Placeholder shape (such as text, circle, or rectangle).
- `width`: CSS width of the skeleton placeholder.
- `height`: CSS height of the skeleton placeholder.
- `cls`: Additional CSS classes applied to the skeleton.

**`slider`** (method)

```python
def slider(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    min: int | float | str | SignalBase[Any] | None = None,
    max: int | float | str | SignalBase[Any] | None = None,
    step: int | float | str | SignalBase[Any] | None = None,
    marks: Mapping[int | float, str] | None = None,
    format_value: Callable[[Any], str] | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a slider input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `min`: Optional lower bound forwarded to the slider.
- `max`: Optional upper bound forwarded to the slider.
- `step`: Optional step forwarded to the slider.
- `marks`: Optional mapping of numeric positions to labels.
- `format_value`: Optional callable formatting the readout.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the input.
- `required`: Optional required marker forwarded to the input.
- `cls`: Static classes forwarded to the slider.

**Returns:** The signal bound to the rendered slider.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`slot`** (method)

```python
def slot(self, name: str = 'default') -> None
```

Project the named slot content supplied by the parent component.

**Args:**

- `name`: Name of the slot to project.

**`spinner`** (method)

```python
def spinner(
    self,
    label: Any = None,
    *,
    aria_label: str | None = None,
    size: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a spinner and mount it into the collector.

**Args:**

- `label`: Visible status text displayed alongside the spinner.
- `aria_label`: Optional accessible label.
- `size`: Spinner size (`sm`, `md`, or `lg`).
- `cls`: Additional CSS classes applied to the spinner.

**`split_pane`** (method)

```python
def split_pane(
    self,
    first: Any = None,
    second: Any = None,
    *,
    orientation: str | None = None,
    ratio: Any = None,
    min_ratio: Any = None,
    max_ratio: Any = None,
    step: Any = None,
    on_change: Callable[[Any], None] | None = None,
    cls: ClassValue = None,
) -> None
```

Render a split pane and mount it into the collector.

**Args:**

- `first`: Content rendered in the first pane.
- `second`: Content rendered in the second pane.
- `orientation`: Split direction (horizontal or vertical).
- `ratio`: Initial size ratio between the first and second panes, or a signal.
- `min_ratio`: Minimum allowed ratio for the first pane.
- `max_ratio`: Maximum allowed ratio for the first pane.
- `step`: Adjustment increment used for keyboard resizing.
- `on_change`: Optional callback invoked with each new value.
- `cls`: Additional CSS classes applied to the split pane.

**`stack`** (method)

```python
def stack(
    self,
    *,
    direction: str | None = None,
    gap: Any = None,
    align: str | None = None,
    justify: str | None = None,
    cls: ClassValue = None,
) -> AbstractContextManager[None]
```

Collect children into a stack container.

**Args:**

- `direction`: Flex direction (`vertical` or `horizontal`).
- `gap`: CSS gap value between stacked children.
- `align`: CSS `align-items` value for children.
- `justify`: CSS `justify-content` value for children.
- `cls`: Additional CSS classes applied to the stack container.

**Returns:** A context manager collecting the enclosed children into the component.

**`stat`** (method)

```python
def stat(
    self,
    label: Any = None,
    value: Any = None,
    *,
    delta: Any = None,
    delta_label: str | None = None,
    inverse: bool | None = None,
    sparkline: Any = None,
    cls: ClassValue = None,
) -> None
```

Render a statistic summary and mount it into the collector.

**Args:**

- `label`: Label describing the statistic.
- `value`: Displayed statistic value or signal.
- `delta`: Optional numeric change indicator.
- `delta_label`: Optional descriptive label accompanying `delta`.
- `inverse`: Whether to invert positive/negative delta styling.
- `sparkline`: Optional sequence of numeric values rendered as a sparkline.
- `cls`: Additional CSS classes applied to the stat block.

**`status_box`** (method)

```python
def status_box(
    self,
    label: Any = None,
    *,
    state: str | None = None,
    expanded: bool | SignalBase[bool] | None = None,
    steps: Any = None,
    on_toggle: Callable[[Any], None] | None = None,
    cls: ClassValue = None,
) -> None
```

Render a titled status region and mount it into the collector.

**Args:**

- `label`: Header label describing the status region.
- `state`: Current status state (`running`, `complete`, or `error`).
- `expanded`: Whether the status details start expanded or follow a boolean signal.
- `steps`: Optional sequence of step strings or mappings shown inside the box.
- `on_toggle`: Callback invoked with the new expanded state when toggled.
- `cls`: Additional CSS classes applied to the status box.

**`stepper`** (method)

```python
def stepper(
    self,
    steps: Any = None,
    *,
    active: Any = None,
    orientation: str | None = None,
    on_step_click: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a stepper and mount it into the collector.

**Args:**

- `steps`: Ordered sequence of step definitions.
- `active`: Index or key of the active step, or a signal.
- `orientation`: Layout orientation of the stepper.
- `on_step_click`: Callback invoked when a step is clicked.
- `aria_label`: Optional accessible label.
- `cls`: Additional CSS classes applied to the stepper.

**`switch`** (method)

```python
def switch(
    self,
    value: Any,
    cases: Mapping[Any, Callable[[FlowUI], None]],
    default: Callable[[FlowUI], None] | None = None,
) -> None
```

Render the branch whose mapping key matches a static value or signal.

**Args:**

- `value`: Static value or signal used as the mapping lookup key.
- `cases`: Mapping from case keys to callbacks receiving a scoped `FlowUI`.
- `default`: Callback receiving a scoped `FlowUI` for unmatched values, or `None` to render nothing when no case matches.

**`tabs`** (method)

```python
def tabs(
    self,
    tabs: Any = None,
    *,
    active: Any = None,
    on_select: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render tabbed panels and mount them into the collector.

**Args:**

- `tabs`: Sequence of tab definitions.
- `active`: Key of the active tab or a signal controlling it.
- `on_select`: Callback invoked with the selected tab key.
- `aria_label`: Optional accessible label.
- `cls`: Additional CSS classes applied to the tabs container.

**`text`** (method)

```python
def text(
    self,
    content: Any = None,
    *,
    variant: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render body text and mount it into the collector.

**Args:**

- `content`: Text content rendered inside the default slot.
- `variant`: Typography variant (`body`, `muted`, or `caption`).
- `cls`: Additional CSS classes applied to the text element.

**`text_input`** (method)

```python
def text_input(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    input_type: str | None = None,
    placeholder: str | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a text input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `input_type`: Optional native input type.
- `placeholder`: Optional placeholder text.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the input.
- `required`: Optional required marker forwarded to the input.
- `cls`: Static classes forwarded to the text input.

**Returns:** The signal bound to the rendered text input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`textarea`** (method)

```python
def textarea(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    placeholder: str | None = None,
    rows: int | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a textarea input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `placeholder`: Optional placeholder text.
- `rows`: Visible line height of the textarea.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether text input is required.
- `cls`: Additional CSS classes applied to the textarea.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`theme_switch`** (method)

```python
def theme_switch(
    self,
    mode: Any = None,
    *,
    aria_label: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a theme switch and mount it into the collector.

**Args:**

- `mode`: Switch behavior (`toggle` or `cycle`).
- `aria_label`: Optional accessible label.
- `cls`: Additional CSS classes applied to the theme switch.

**`time_input`** (method)

```python
def time_input(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    min: Any = None,
    max: Any = None,
    step: Any = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a time input and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional registration key and HTML `name` value.
- `min`: Earliest selectable time string.
- `max`: Latest selectable time string.
- `step`: Step granularity in seconds for the time input.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Whether a time value is required.
- `cls`: Additional CSS classes applied to the time input.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`toggle`** (method)

```python
def toggle(
    self,
    value: Any = _UNSET,
    *,
    field: Field[Any] | None = None,
    validators: Sequence[Validator[Any]] | None = None,
    name: str | None = None,
    label: str | None = None,
    on_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    required: bool | None = None,
    cls: ClassValue = None,
) -> Signal[Any]
```

Render a switch toggle and return its bound signal.

**Args:**

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `field`: Optional form field binding used instead of `value`.
- `validators`: Optional validators applied to the staged field inside a parameter form.
- `name`: Optional parameter form registration key.
- `label`: Optional standalone label text.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the input.
- `required`: Optional required marker forwarded to the input.
- `cls`: Static classes forwarded to the toggle.

**Returns:** The signal bound to the rendered toggle.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`tooltip`** (method)

```python
def tooltip(
    self,
    trigger: Any = None,
    content: Any = None,
    *,
    open: bool | SignalBase[bool] | None = None,
    on_open_change: Callable[[bool], None] | None = None,
    placement: str | None = None,
    align: str | None = None,
    positioning: str | None = None,
    transition_name: str | None = None,
    disabled: bool | SignalBase[bool] | None = None,
    cls: ClassValue = None,
) -> None
```

Render a tooltip and mount it into the collector.

**Args:**

- `trigger`: Element or text placed in the `trigger` slot.
- `content`: Tooltip body rendered inside the default slot.
- `open`: Whether the tooltip is open or follows a boolean signal.
- `on_open_change`: Callback invoked with the new open state when visibility changes.
- `placement`: Preferred side relative to the trigger (for example, `top` or `bottom`).
- `align`: Alignment along the trigger cross-axis.
- `positioning`: Positioning strategy (`anchor` by default, or `none` for manual positioning).
- `transition_name`: Optional CSS transition name applied to open/close animations.
- `disabled`: Optional flag or signal disabling the component.
- `cls`: Additional CSS classes applied to the tooltip.

**`tree_view`** (method)

```python
def tree_view(
    self,
    items: Any = None,
    *,
    selected: Any = None,
    expanded: Any = None,
    default_expanded: Any = None,
    on_select: Callable[[Any], None] | None = None,
    on_expand_change: Callable[[Any], None] | None = None,
    aria_label: str | None = None,
    cls: ClassValue = None,
) -> None
```

Render a tree view and mount it into the collector.

**Args:**

- `items`: Sequence of hierarchical tree node definitions.
- `selected`: Selected node ID or signal controlling selection.
- `expanded`: Expanded node IDs or signal controlling expansion.
- `default_expanded`: Node IDs initially expanded when uncontrolled.
- `on_select`: Callback invoked with the selected node ID.
- `on_expand_change`: Callback invoked when node expansion changes.
- `aria_label`: Optional accessible label.
- `cls`: Additional CSS classes applied to the tree view.

**`video_player`** (method)

```python
def video_player(
    self,
    src: Any = None,
    *,
    mime_type: str | None = None,
    controls: bool | None = None,
    autoplay: bool | None = None,
    loop: bool | None = None,
    muted: bool | None = None,
    preload: str | None = None,
    start_time: Any = None,
    downloadable: bool | None = None,
    filename: str | None = None,
    aria_label: str | None = None,
    poster: Any = None,
    tracks: Any = None,
    cls: ClassValue = None,
) -> None
```

Render a video player and mount it into the collector.

**Args:**

- `src`: Video source URL, raw bytes, or reactive signal.
- `mime_type`: MIME type used when `src` provides raw binary bytes.
- `controls`: Whether to display native browser playback controls.
- `autoplay`: Whether playback starts automatically when ready.
- `loop`: Whether playback restarts automatically after ending.
- `muted`: Whether audio starts muted.
- `preload`: Browser media preload hint (such as `none`, `metadata`, or `auto`).
- `start_time`: Initial playback offset in seconds.
- `downloadable`: Whether to expose a download action.
- `filename`: Suggested filename used when downloading the video.
- `aria_label`: Optional accessible label.
- `poster`: Poster image URL displayed before playback starts.
- `tracks`: Sequence of caption or subtitle track definitions.
- `cls`: Additional CSS classes applied to the video player.

**`when`** (method)

```python
def when(
    self,
    cond: Any,
    then: Callable[[FlowUI], None],
    otherwise: Callable[[FlowUI], None] | None = None,
) -> None
```

Render one of two branches selected by a static value or signal.

**Args:**

- `cond`: Static value or signal tested for truthiness.
- `then`: Callback receiving a scoped `FlowUI` for the truthy branch.
- `otherwise`: Callback receiving a scoped `FlowUI` for the falsy branch, or `None` to render nothing when falsy.

**`write`** (method)

```python
def write(self, *args: Any) -> None
```

Render each argument by dispatching on its runtime type.

**Args:**

- `*args`: Values to render in order.

**`write_stream`** (method)

```python
def write_stream(
    self,
    stream: Iterable[Any] | AsyncIterable[Any],
    *,
    cls: ClassValue = None,
) -> ReadonlySignal[str]
```

Stream chunks into a markdown component and return the text signal.

**Args:**

- `stream`: Synchronous or asynchronous iterable of chunks.
- `cls`: Static classes forwarded to the markdown component.

**Returns:** A read-only signal holding the accumulated streamed text.

<!-- generated:end -->

## Next steps

<!-- author:start:see-also -->
- Concept guides: [Flow UI](/documents/basic/flow-ui), [From Streamlit](/documents/migration/from-streamlit), and [UI & Theme API](/documents/api/ui).
<!-- author:end:see-also -->
