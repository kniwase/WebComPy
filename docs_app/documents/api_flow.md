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

- `items`: Entries forwarded to the component.
- `single_open`: Optional single open forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `content`: Content forwarded to the component `default` slot.
- `variant`: Optional variant forwarded to the component.
- `dismissable`: Optional dismissable forwarded to the component.
- `on_dismiss`: Optional on dismiss forwarded to the component.
- `dismiss_label`: Optional dismiss label forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `cls`: Static classes forwarded to the component.
- `cls_header`: Optional cls header forwarded to the component.
- `cls_sidebar`: Optional cls sidebar forwarded to the component.
- `cls_main`: Optional cls main forwarded to the component.

**Returns:** A context manager collecting the enclosed children into the component.

**`area_chart`** (method)

```python
def area_chart(
    self,
    data: Any = None,
    *,
    x: Any = None,
    y: Any = None,
    title: str | None = None,
    aria_label: str | None = None,
    legend: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render an area chart and mount it into the collector.

**Args:**

- `data`: Data forwarded to the component.
- `x`: Optional x forwarded to the component.
- `y`: Optional y forwarded to the component.
- `title`: Title text forwarded to the component.
- `aria_label`: Optional accessible label.
- `legend`: Optional legend forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `src`: Media source forwarded to the component.
- `mime_type`: Optional mime type forwarded to the component.
- `controls`: Optional controls forwarded to the component.
- `autoplay`: Optional autoplay forwarded to the component.
- `loop`: Optional loop forwarded to the component.
- `muted`: Optional muted forwarded to the component.
- `preload`: Optional preload forwarded to the component.
- `start_time`: Optional start time forwarded to the component.
- `downloadable`: Optional downloadable forwarded to the component.
- `filename`: Optional filename forwarded to the component.
- `aria_label`: Optional accessible label.
- `cls`: Static classes forwarded to the component.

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

- `src`: Media source forwarded to the component.
- `name`: Optional registration key and HTML `name` value.
- `alt`: Optional alt forwarded to the component.
- `size`: Optional size forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `content`: Content forwarded to the component `default` slot.
- `variant`: Optional variant forwarded to the component.
- `cls`: Static classes forwarded to the component.

**`bar_chart`** (method)

```python
def bar_chart(
    self,
    data: Any = None,
    *,
    x: Any = None,
    y: Any = None,
    title: str | None = None,
    aria_label: str | None = None,
    legend: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render a bar chart and mount it into the collector.

**Args:**

- `data`: Data forwarded to the component.
- `x`: Optional x forwarded to the component.
- `y`: Optional y forwarded to the component.
- `title`: Title text forwarded to the component.
- `aria_label`: Optional accessible label.
- `legend`: Optional legend forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `items`: Entries forwarded to the component.
- `separator`: Optional separator forwarded to the component.
- `aria_label`: Optional accessible label.
- `on_navigate`: Optional on navigate forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `label`: Button label forwarded to the component `default` slot.
- `variant`: Optional variant forwarded to the component.
- `size`: Optional size forwarded to the component.
- `disabled`: Optional flag or signal disabling the component.
- `loading`: Optional loading forwarded to the component.
- `on_click`: Optional callback invoked when the control is clicked.
- `cls`: Static classes forwarded to the component.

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

- `cls`: Static classes forwarded to the component.
- `cls_header`: Optional cls header forwarded to the component.
- `cls_body`: Optional cls body forwarded to the component.
- `cls_footer`: Optional cls footer forwarded to the component.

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
- `on_submit`: Optional on submit forwarded to the component.
- `on_stop`: Optional on stop forwarded to the component.
- `streaming`: Optional streaming forwarded to the component.
- `placeholder`: Optional placeholder text.
- `rows`: Optional rows forwarded to the component.
- `max_rows`: Optional max rows forwarded to the component.
- `submit_label`: Optional submit label forwarded to the component.
- `stop_label`: Optional stop label forwarded to the component.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `cls`: Static classes forwarded to the component.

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
- `markdown`: Optional markdown forwarded to the component.
- `avatar`: Optional avatar forwarded to the component.
- `avatar_alt`: Optional avatar alt forwarded to the component.
- `name`: Optional registration key and HTML `name` value.
- `timestamp`: Optional timestamp forwarded to the component.
- `streaming`: Optional streaming forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `bottom_threshold`: Optional bottom threshold forwarded to the component.
- `aria_label`: Optional accessible label.
- `jump_label`: Optional jump label forwarded to the component.
- `auto_scroll`: Optional auto scroll forwarded to the component.
- `scroll_trigger`: Optional scroll trigger forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `label`: Label text forwarded to the component.
- `removable`: Optional removable forwarded to the component.
- `on_remove`: Optional on remove forwarded to the component.
- `variant`: Optional variant forwarded to the component.
- `disabled`: Optional flag or signal disabling the component.
- `remove_label`: Optional remove label forwarded to the component.
- `cls`: Static classes forwarded to the component.

**`code`** (method)

```python
def code(self, content: Any = None, *, cls: ClassValue = None) -> None
```

Render inline code and mount it into the collector.

**Args:**

- `content`: Content forwarded to the component `default` slot.
- `cls`: Static classes forwarded to the component.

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
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `size`: Optional size forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `text`: Text forwarded to the component.
- `disabled`: Optional flag or signal disabling the component.
- `reset_key`: Optional reset key forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
    filterable: bool | SignalBase[bool] | None = None,
    sortable: bool | SignalBase[bool] | None = None,
    page_size: int | SignalBase[Any] | None = None,
    page: int | SignalBase[Any] | None = None,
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
- `filterable`: Optional flag or signal enabling filtering.
- `sortable`: Optional flag or signal enabling sorting.
- `page_size`: Optional rows per page.
- `page`: Optional current page.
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
- `min`: Optional min forwarded to the component.
- `max`: Optional max forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `min`: Optional min forwarded to the component.
- `max`: Optional max forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `min`: Optional min forwarded to the component.
- `max`: Optional max forwarded to the component.
- `step`: Optional step forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

**Returns:** The signal bound to the rendered input.

**Raises:**

- `WebComPyException`: When `field` is combined with `value` or `validators`, when non-`None` `validators` are passed outside a parameter form, or when registration inside a parameter form fails.

**`divider`** (method)

```python
def divider(self, orientation: Any = None, *, cls: ClassValue = None) -> None
```

Render a divider and mount it into the collector.

**Args:**

- `orientation`: Orientation forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `data`: Data forwarded to the component.
- `filename`: Optional filename forwarded to the component.
- `mime_type`: Optional mime type forwarded to the component.
- `disabled`: Optional flag or signal disabling the component.
- `cls`: Static classes forwarded to the component.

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

- `open`: Optional open forwarded to the component.
- `aria_label`: Optional accessible label.
- `aria_labelledby`: Optional aria labelledby forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `trigger`: Trigger content forwarded to the component `trigger` slot.
- `content`: Content forwarded to the component `default` slot.
- `open`: Optional open forwarded to the component.
- `placement`: Optional placement forwarded to the component.
- `align`: Optional align forwarded to the component.
- `positioning`: Optional positioning forwarded to the component.
- `transition_name`: Optional transition name forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `title`: Title text forwarded to the component.
- `description`: Optional description forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `open`: Optional open forwarded to the component.
- `on_toggle`: Optional on toggle forwarded to the component.
- `animated`: Optional animated forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `variant`: Optional variant forwarded to the component.
- `clearable`: Optional clearable forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `src`: Media source forwarded to the component.
- `alt`: Optional alt forwarded to the component.
- `mime_type`: Optional mime type forwarded to the component.
- `caption`: Optional caption forwarded to the component.
- `loading`: Optional loading forwarded to the component.
- `zoomable`: Optional zoomable forwarded to the component.
- `downloadable`: Optional downloadable forwarded to the component.
- `filename`: Optional filename forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `accept`: Optional accept forwarded to the component.
- `multiple`: Optional multiple forwarded to the component.
- `on_reject`: Optional on reject forwarded to the component.
- `clearable`: Optional clearable forwarded to the component.
- `placeholder`: Optional placeholder text.
- `hint`: Optional hint forwarded to the component.
- `clear_label`: Optional clear label forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `accept`: Optional accept forwarded to the component.
- `multiple`: Optional multiple forwarded to the component.
- `on_reject`: Optional on reject forwarded to the component.
- `clearable`: Optional clearable forwarded to the component.
- `placeholder`: Optional placeholder text.
- `button_label`: Optional button label forwarded to the component.
- `clear_label`: Optional clear label forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `accept`: Optional accept forwarded to the component.
- `multiple`: Optional multiple forwarded to the component.
- `on_reject`: Optional on reject forwarded to the component.
- `clearable`: Optional clearable forwarded to the component.
- `placeholder`: Optional placeholder text.
- `hint`: Optional hint forwarded to the component.
- `clear_label`: Optional clear label forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `columns`: Column count or configurations forwarded to the component.
- `gap`: Optional gap forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `content`: Heading text forwarded to the component `default` slot.
- `level`: Optional level forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `content`: Icon content forwarded to the component `default` slot.
- `aria_label`: Optional accessible label.
- `variant`: Optional variant forwarded to the component.
- `size`: Optional size forwarded to the component.
- `disabled`: Optional flag or signal disabling the component.
- `loading`: Optional loading forwarded to the component.
- `on_click`: Optional callback invoked when the control is clicked.
- `cls`: Static classes forwarded to the component.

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

- `data`: Data forwarded to the component.
- `expand_depth`: Optional expand depth forwarded to the component.
- `copyable`: Optional copyable forwarded to the component.
- `root_name`: Optional root name forwarded to the component.
- `cls`: Static classes forwarded to the component.

**`kbd`** (method)

```python
def kbd(self, content: Any = None, *, cls: ClassValue = None) -> None
```

Render a keyboard key hint and mount it into the collector.

**Args:**

- `content`: Content forwarded to the component `default` slot.
- `cls`: Static classes forwarded to the component.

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

- `items`: Entries forwarded to the component.
- `copyable`: Optional copyable forwarded to the component.
- `layout`: Optional layout forwarded to the component.
- `cls`: Static classes forwarded to the component.

**`line_chart`** (method)

```python
def line_chart(
    self,
    data: Any = None,
    *,
    x: Any = None,
    y: Any = None,
    title: str | None = None,
    aria_label: str | None = None,
    legend: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render a line chart and mount it into the collector.

**Args:**

- `data`: Data forwarded to the component.
- `x`: Optional x forwarded to the component.
- `y`: Optional y forwarded to the component.
- `title`: Title text forwarded to the component.
- `aria_label`: Optional accessible label.
- `legend`: Optional legend forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `label`: Link label forwarded to the component `default` slot.
- `href`: Link target forwarded to the link button.
- `external`: Optional external forwarded to the component.
- `target`: Optional target forwarded to the component.
- `rel`: Optional rel forwarded to the component.
- `disabled`: Optional flag or signal disabling the component.
- `aria_label`: Optional accessible label.
- `cls`: Static classes forwarded to the component.

**`markdown`** (method)

```python
def markdown(self, content: Any = None, *, cls: ClassValue = None) -> None
```

Render markdown content and mount it into the collector.

**Args:**

- `content`: Markdown source forwarded to the markdown component.
- `cls`: Static classes forwarded to the component.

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
- `display`: Optional display forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `label`: Label text forwarded to the component.
- `items`: Entries forwarded to the component.
- `placement`: Optional placement forwarded to the component.
- `align`: Optional align forwarded to the component.
- `positioning`: Optional positioning forwarded to the component.
- `disabled`: Optional flag or signal disabling the component.
- `aria_label`: Optional accessible label.
- `cls`: Static classes forwarded to the component.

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

- `label`: Label text forwarded to the component.
- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `delta`: Optional delta forwarded to the component.
- `delta_label`: Optional delta label forwarded to the component.
- `inverse`: Optional inverse forwarded to the component.
- `sparkline`: Optional sparkline forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `open`: Optional open forwarded to the component.
- `aria_label`: Optional accessible label.
- `aria_labelledby`: Optional aria labelledby forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `page`: Current page forwarded to the component.
- `total_pages`: Optional total pages forwarded to the component.
- `on_page_change`: Optional on page change forwarded to the component.
- `sibling_count`: Optional sibling count forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `options`: Choice options forwarded to the component.
- `selection_mode`: Optional selection mode forwarded to the component.
- `clearable`: Optional clearable forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `trigger`: Trigger content forwarded to the component `trigger` slot.
- `content`: Content forwarded to the component `default` slot.
- `open`: Optional open forwarded to the component.
- `on_close`: Optional on close forwarded to the component.
- `on_open_change`: Optional on open change forwarded to the component.
- `aria_label`: Optional accessible label.
- `aria_labelledby`: Optional aria labelledby forwarded to the component.
- `placement`: Optional placement forwarded to the component.
- `align`: Optional align forwarded to the component.
- `positioning`: Optional positioning forwarded to the component.
- `transition_name`: Optional transition name forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `min`: Optional min forwarded to the component.
- `max`: Optional max forwarded to the component.
- `indeterminate`: Optional indeterminate forwarded to the component.
- `aria_label`: Optional accessible label.
- `cls`: Static classes forwarded to the component.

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
- `options`: Choice options forwarded to the component.
- `legend`: Optional legend forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
    title: str | None = None,
    aria_label: str | None = None,
    legend: bool | None = None,
    cls: ClassValue = None,
) -> None
```

Render a scatter chart and mount it into the collector.

**Args:**

- `data`: Data forwarded to the component.
- `x`: Optional x forwarded to the component.
- `y`: Optional y forwarded to the component.
- `title`: Title text forwarded to the component.
- `aria_label`: Optional accessible label.
- `legend`: Optional legend forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `options`: Choice options forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `options`: Choice options forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `options`: Choice options forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `collapsed`: Optional collapsed forwarded to the component.
- `on_toggle`: Optional on toggle forwarded to the component.
- `drawer_mode`: Optional drawer mode forwarded to the component.
- `aria_label`: Optional accessible label.
- `cls`: Static classes forwarded to the component.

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

- `shape`: Skeleton shape forwarded to the component.
- `width`: Optional width forwarded to the component.
- `height`: Optional height forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `label`: Label text forwarded to the component.
- `aria_label`: Optional accessible label.
- `size`: Optional size forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `first`: First pane content forwarded to the component.
- `second`: Second pane content forwarded to the component.
- `orientation`: Orientation forwarded to the component.
- `ratio`: Optional ratio forwarded to the component.
- `min_ratio`: Optional min ratio forwarded to the component.
- `max_ratio`: Optional max ratio forwarded to the component.
- `step`: Optional step forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `cls`: Static classes forwarded to the component.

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

- `direction`: Optional direction forwarded to the component.
- `gap`: Optional gap forwarded to the component.
- `align`: Optional align forwarded to the component.
- `justify`: Optional justify forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `label`: Label text forwarded to the component.
- `value`: Static value, caller signal, or omitted sentinel selecting auto-created state.
- `delta`: Optional delta forwarded to the component.
- `delta_label`: Optional delta label forwarded to the component.
- `inverse`: Optional inverse forwarded to the component.
- `sparkline`: Optional sparkline forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `label`: Label text forwarded to the component.
- `state`: Optional state forwarded to the component.
- `expanded`: Optional expanded forwarded to the component.
- `steps`: Step entries forwarded to the component.
- `on_toggle`: Optional on toggle forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `steps`: Step entries forwarded to the component.
- `active`: Optional active forwarded to the component.
- `orientation`: Orientation forwarded to the component.
- `on_step_click`: Optional on step click forwarded to the component.
- `aria_label`: Optional accessible label.
- `cls`: Static classes forwarded to the component.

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

- `tabs`: Tab entries forwarded to the component.
- `active`: Optional active forwarded to the component.
- `on_select`: Optional on select forwarded to the component.
- `aria_label`: Optional accessible label.
- `cls`: Static classes forwarded to the component.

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

- `content`: Text content forwarded to the component `default` slot.
- `variant`: Optional variant forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- `rows`: Optional rows forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `mode`: Mode forwarded to the component.
- `aria_label`: Optional accessible label.
- `cls`: Static classes forwarded to the component.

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
- `min`: Optional min forwarded to the component.
- `max`: Optional max forwarded to the component.
- `step`: Optional step forwarded to the component.
- `on_change`: Optional callback invoked with each new value.
- `aria_label`: Optional accessible label.
- `disabled`: Optional flag or signal disabling the component.
- `required`: Optional required marker forwarded to the component.
- `cls`: Static classes forwarded to the component.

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

- `trigger`: Trigger content forwarded to the component `trigger` slot.
- `content`: Content forwarded to the component `default` slot.
- `open`: Optional open forwarded to the component.
- `on_open_change`: Optional on open change forwarded to the component.
- `placement`: Optional placement forwarded to the component.
- `align`: Optional align forwarded to the component.
- `positioning`: Optional positioning forwarded to the component.
- `transition_name`: Optional transition name forwarded to the component.
- `disabled`: Optional flag or signal disabling the component.
- `cls`: Static classes forwarded to the component.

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

- `items`: Entries forwarded to the component.
- `selected`: Optional selected forwarded to the component.
- `expanded`: Optional expanded forwarded to the component.
- `default_expanded`: Optional default expanded forwarded to the component.
- `on_select`: Optional on select forwarded to the component.
- `on_expand_change`: Optional on expand change forwarded to the component.
- `aria_label`: Optional accessible label.
- `cls`: Static classes forwarded to the component.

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

- `src`: Media source forwarded to the component.
- `mime_type`: Optional mime type forwarded to the component.
- `controls`: Optional controls forwarded to the component.
- `autoplay`: Optional autoplay forwarded to the component.
- `loop`: Optional loop forwarded to the component.
- `muted`: Optional muted forwarded to the component.
- `preload`: Optional preload forwarded to the component.
- `start_time`: Optional start time forwarded to the component.
- `downloadable`: Optional downloadable forwarded to the component.
- `filename`: Optional filename forwarded to the component.
- `aria_label`: Optional accessible label.
- `poster`: Optional poster forwarded to the component.
- `tracks`: Optional tracks forwarded to the component.
- `cls`: Static classes forwarded to the component.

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
- Concept guides: [From Streamlit](/documents/migration/from-streamlit) and [UI & Theme API](/documents/api/ui).
<!-- author:end:see-also -->
