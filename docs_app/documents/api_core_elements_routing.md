---
title: Elements, Routing & DI API
description: API reference for webcompy.elements, webcompy.elements.raw, webcompy.reactive_view, webcompy.router, and webcompy.di.
---

# Elements, Routing & DI API

<!-- author:start:intro -->
API reference for `webcompy.elements` (`ElementFactory`, `slot`, `SlotEntry`, lowercase tag factories, non-`__all__` namespace aliases `elements.input`, `elements.map`, `elements.object`, control flow, and boundaries), `webcompy.elements.raw` (lazy dict-based helpers and uppercase tag factories), `webcompy.reactive_view` (`reactive_view`, `ReactiveViewSlot`), `webcompy.router`, and `webcompy.di`.
<!-- author:end:intro -->

<!-- generated:start -->

## Elements, Control Flow & Head

### AttrValue

```python
AttrValue: TypeAlias = SignalBase[Any] | str | int | bool
```

Key: `webcompy.elements.typealias._element_property:AttrValue` · Exports: `from webcompy.elements.typealias import AttrValue`

An attribute value: a plain value or a reactive signal providing one.

### ClassValue

```python
ClassValue: TypeAlias = ...
```

Key: `webcompy.elements._dsl:ClassValue` · Exports: `from webcompy.elements import ClassValue`, `from webcompy.flow import ClassValue`

Recursive class attribute value accepted by `cls` attributes and styling hooks.

### client_only

```python
def client_only(
    children: Callable[[], ElementChildren],
    fallback: Callable[[], ElementChildren] | None = None,
) -> ClientOnlyElement
```

Key: `webcompy.elements.generators:client_only` · Exports: `from webcompy.elements import client_only`

Create an element rendered only in the browser.

On server rendering and static generation the `fallback` (or nothing) is emitted instead, keeping browser-only content out of the prerender.

**Args:**

- `children`: Generator producing the browser-only content.
- `fallback`: Generator producing server-side placeholder content.

**Returns:** A `ClientOnlyElement` switching content by environment.

### ClientOnlyElement

```python
class ClientOnlyElement(DynamicElement):
    def __init__(
        self,
        children: Callable[[], ElementChildren],
        fallback: Callable[[], ElementChildren] | None = None,
    ) -> None
```

Key: `webcompy.elements.types._client_only:ClientOnlyElement` · Exports: `from webcompy.elements import ClientOnly`, `from webcompy.elements import ClientOnlyElement`, `from webcompy.elements.types import ClientOnlyElement`

Element whose children render only in a live-client context.

During server rendering and static generation the fallback generator (or an empty text node) is rendered instead; the children generator is evaluated only when client-side rendering or hydration runs in an active live-client context.

**Args:**

- `children`: Zero-argument callable producing the live-client children.
- `fallback`: Zero-argument callable producing server-side placeholder children.

### DomNodeRef

```python
class DomNodeRef:
    def __init__(self) -> None
```

Key: `webcompy.elements.types._refference:DomNodeRef` · Exports: `from webcompy.elements import DomNodeRef`

Handle to the DOM node mounted for an element created with `noderef`.

Attribute access and assignment transparently proxy to the underlying DOM node, so most DOM APIs can be used on the handle directly.

**Attributes:**

- `element`: The captured DOM node; raises `WebComPyException` when the referenced element is not mounted yet.

#### Members

**`element`** (property)

```python
@property
def element(self) -> DOMNode
```

Return the captured DOM node.

**Raises:**

- `WebComPyException`: When the referenced element is not mounted.

**Returns:** The captured DOM node.

**`get_bounding_client_rect`** (async_method)

```python
async def get_bounding_client_rect(self) -> BoundingClientRect
```

Measure the live bounding rectangle of the referenced element asynchronously.

**Raises:**

- `WebComPyException`: When the referenced element is not mounted yet.

**Returns:** Viewport-relative `BoundingClientRect` coordinates in pixels.

### Element

```python
class Element(ElementBase):
    def __init__(
        self,
        tag_name: HtmlTags | str,
        attrs: dict[str, AttrValue] | None = None,
        events: dict[str, EventHandler] | None = None,
        ref: DomNodeRef | None = None,
        children: Iterable[ElementChildren] | None = None,
        *,
        preserve_children: bool = False,
        _dsl_config: _DslElementConfig | None = None,
        _deferred_computed_attrs: dict[str, Callable[[], Any]] | None = None,
        _defer_bind_computed: bool = False,
        _key: str | int | None = None,
    ) -> None
```

Key: `webcompy.elements.types._element:Element` · Exports: `from webcompy.elements.types import Element`, `from webcompy.template import Element`

A DOM element node with attributes, events, children, and a `:bind` option.

Attribute values may be reactive signals, events bind via `event()` keys, `:ref` captures the node in a `DomNodeRef`, and `:bind` sets up two-way form control binding.

**Args:**

- `tag_name`: HTML, SVG, or MathML tag name rendered by this element.
- `attrs`: Attribute name-to-value mapping; values may be reactive.
- `events`: Event name-to-handler mapping.
- `ref`: Reference receiving the created DOM node.
- `children`: Child elements, strings, or reactive values.
- `preserve_children`: When `True` the element's DOM children are managed externally and never reconciled by the framework.
- `_dsl_config`: Retained pre-expansion configuration used for immutable subscript derivation.
- `_deferred_computed_attrs`: Factories creating element-owned reactive attribute computeds on render or mount.
- `_defer_bind_computed`: When `True`, defer radio `:bind` computed creation until render or mount.
- `_key`: Optional reconciliation key metadata never emitted to the DOM.

### ElementAbstract

```python
class ElementAbstract(SignalReceivable):
    def __init__(self) -> None
```

Key: `webcompy.elements.types._abstract:ElementAbstract` · Exports: `from webcompy.elements.types import ElementAbstract`, `from webcompy.flow import ElementAbstract`, `from webcompy.template import ElementAbstract`

Base class of all virtual DOM nodes.

Manages the lifecycle shared by every element node: DOM node creation, mounting into the parent, hydration adoption of server-rendered nodes, callback cleanup, and explicit framework-owned signal disposal on removal without implicitly claiming borrowed attributes.

### ElementBase

```python
class ElementBase(ElementWithChildren)
```

Key: `webcompy.elements.types._element:ElementBase` · Internal allowlist entry

Base of concrete DOM element nodes.

Handles DOM node creation and hydration adoption, applying the processed attributes, reactive attribute updates, event listeners, and two-way bind property callbacks to the underlying node.

### ElementChildren

```python
ElementChildren: TypeAlias = ElementAbstract | SignalBase[Any] | str | None
```

Key: `webcompy.elements.typealias._element_property:ElementChildren` · Exports: `from webcompy.elements.typealias import ElementChildren`, `from webcompy.flow import ElementChildren`, `from webcompy.template import ElementChildren`

A child node: an element, a reactive value rendering as text, a plain string, or `None`.

### ElementFactory

```python
class ElementFactory:
    def __init__(self, tag_name: str) -> None
```

Key: `webcompy.elements._dsl:ElementFactory` · Exports: `from webcompy.elements import ElementFactory`

Callable and subscriptable factory for one lowercase HTML tag.

**Args:**

- `tag_name`: Canonical lowercase HTML tag name.

#### Members

**`is_void`** (property)

```python
@property
def is_void(self) -> bool
```

Return whether this factory represents an HTML void tag.

**Returns:** `True` for void HTML elements, `False` otherwise.

**`tag_name`** (property)

```python
@property
def tag_name(self) -> str
```

Return the canonical lowercase HTML tag name.

**Returns:** The tag name string produced by this factory.

### ErrorBoundaryElement

```python
class ErrorBoundaryElement(DynamicElement):
    def __init__(
        self,
        children: Callable[[], ElementChildren],
        fallback: Callable[[Exception, Callable[[], None]], ElementChildren],
        on_error: Callable[[Exception], Any] | None = None,
        catch_events: bool = False,
    ) -> None
```

Key: `webcompy.elements.types._error_boundary:ErrorBoundaryElement` · Exports: `from webcompy.elements import ErrorBoundary`, `from webcompy.elements import ErrorBoundaryElement`, `from webcompy.elements.types import ErrorBoundaryElement`

Element catching render errors from its children and rendering a fallback.

When child generation or rendering raises, the fallback generator runs with the caught exception and a reset callable, and the fallback children replace the failing tree. `reset()` retries the original children.

**Args:**

- `children`: Zero-argument callable producing the guarded children.
- `fallback`: Callable receiving the caught exception and the `reset` callable, producing replacement children.
- `on_error`: Optional callback invoked with each caught exception.
- `catch_events`: When `True` errors raised by event handlers of descendant elements are also captured by this boundary.

#### Members

**`reset`** (method)

```python
def reset(self) -> None
```

Retry rendering the original children after a fallback was shown.

### EventHandler

```python
EventHandler: TypeAlias = Callable[[DOMEvent], Any] | Callable[[DOMEvent], Coroutine[Any, Any, Any]]
```

Key: `webcompy.elements.typealias._element_property:EventHandler` · Exports: `from webcompy.elements.typealias import EventHandler`

An event listener callback: a synchronous function or a coroutine receiving a `DOMEvent`.

### FragmentElement

```python
class FragmentElement(DynamicElement):
    def __init__(self, children: list[ElementAbstract] | None = None) -> None
```

Key: `webcompy.elements.types._fragment:FragmentElement` · Exports: `from webcompy.elements.types import FragmentElement`, `from webcompy.flow import FragmentElement`, `from webcompy.template import FragmentElement`

Container rendering its children inline without a DOM wrapper.

**Args:**

- `children`: Child elements placed directly into the parent's DOM node.

### HeadElement

```python
class HeadElement(ElementWithChildren):
    def __init__(self, head_props: HeadPropsStore) -> None
```

Key: `webcompy.elements._head:HeadElement` · Exports: `from webcompy.elements import HeadElement`

Virtual element collecting document head content for an app.

Aggregates the title, meta tags, links, scripts, and styles declared by the application and components, then renders them into the document `<head>` in a live-client context or as HTML strings during server rendering. Supported for direct configuration or via `app.head(...)`.

**Args:**

- `head_props`: Store shared by the owning app holding the current title and meta state.

**Attributes:**

- `head_data`: Collected head configuration: reactive `title` and `meta` entries plus accumulated `link` and `script` lists.
- `html_attrs`: Attribute name-to-value mapping currently set on the `<html>` element, with reactive values resolved.

#### Members

**`append_link`** (method)

```python
def append_link(self, attributes: dict[str, str])
```

Append a `<link>` element with the given attributes.

**Args:**

- `attributes`: Attribute name-to-value mapping for the link tag.

**`append_script`** (method)

```python
def append_script(
    self,
    attributes: dict[str, str],
    script: str | None = None,
    pre_paint: bool = False,
)
```

Append a `<script>` element.

**Args:**

- `attributes`: Attribute name-to-value mapping for the script tag.
- `script`: Inline script source, or `None` for an external script.
- `pre_paint`: Whether to schedule the script in the `<head>` pre-paint slot before stylesheets.

**`append_style`** (method)

```python
def append_style(self, content: str | Computed[str] | PrePaintStyle) -> None
```

Append a `<style>` element to the head.

**Args:**

- `content`: Style sheet content (static CSS, reactive `Computed`, or declarative `PrePaintStyle`).

**`get_head_content_html`** (method)

```python
def get_head_content_html(
    self,
    extra_pre_paint_html: str = '',
    script_attr_rewriter: Callable[[dict[str, str]], dict[str, str]] | None = None,
    pre_paint_script_src: str | None = None,
) -> str
```

Render the collected head content as HTML.

**Args:**

- `extra_pre_paint_html`: Pre-rendered HTML fragment for external pre-paint scripts injected right before head link tags.
- `script_attr_rewriter`: Optional callback rewriting pre-paint script attributes (for example, asset cache-busting).
- `pre_paint_script_src`: URL of the synchronous external pre-paint script bundle executed immediately after `#wc-pre-paint`.

**Returns:** Multi-line HTML string with the title, meta tags, default styles, dynamic styles, `#wc-pre-paint` manifest, synchronous pre-paint script, and link elements.

**`get_layered_styles_html`** (method)

```python
def get_layered_styles_html(self) -> str
```

Render the component default style and collected Critical CSS as HTML.

**Returns:** Multi-line HTML string starting with the framework component default style, followed by `<style data-webcompy-css>` when the active render context collected at least one rule.

**`head_data`** (property)

```python
@property
def head_data(self) -> dict
```

Return the collected head configuration.

**Returns:** Mapping holding the reactive `title` and `meta` entries plus the accumulated `link` and `script` lists.

**`html_attrs`** (property)

```python
@property
def html_attrs(self) -> dict[str, str]
```

Return resolved attributes currently set on the `<html>` element.

**Returns:** Attribute name-to-value mapping with reactive values resolved.

**`remove_html_attr`** (method)

```python
def remove_html_attr(self, key: str)
```

Remove a previously set attribute from the `<html>` element.

**Args:**

- `key`: Attribute name.

**`set_head`** (method)

```python
def set_head(self, head: Head) -> None
```

Set title, links, scripts, and replace-or-add meta entries.

**Args:**

- `head`: Mapping with optional `title` (str), `meta` (name-to-content mapping), `link` (attribute mappings), and `script` ( `(attributes, source)` pairs ) entries.

**`set_html_attr`** (method)

```python
def set_html_attr(self, key: str, value: str | Computed[str])
```

Set an attribute on the document `<html>` element.

**Args:**

- `key`: Attribute name.
- `value`: Attribute value, either static or reactive.

**`set_meta`** (method)

```python
def set_meta(self, key: str, attributes: dict[str, str])
```

Set the attributes of a meta element registered under `key`.

**Args:**

- `key`: Registry key identifying the meta element.
- `attributes`: Attribute name-to-value mapping for the meta tag.

**`set_title`** (method)

```python
def set_title(self, title: str)
```

Set the document title.

**Args:**

- `title`: New title text.

**`update_head`** (method)

```python
def update_head(self, head: Head) -> None
```

Merge the given head configuration into the current one.

**Args:**

- `head`: Mapping with optional `title` (str), `meta` (name-to-content mapping), `link` (attribute mappings), and `script` ( `(attributes, source)` pairs ) entries; absent keys leave the current configuration untouched.

### HtmlTags

```python
HtmlTags: TypeAlias = ...
```

Key: `webcompy.elements.typealias._html_tag_names:HtmlTags` · Exports: `from webcompy.elements.typealias import HtmlTags`

All HTML tag names accepted by `create_element`, grouped by content category.

### is_bind_target

```python
def is_bind_target(value: Any) -> bool
```

Key: `webcompy.elements._bind:is_bind_target` · Exports: `from webcompy.flow import is_bind_target`

Return True only for a plain writable Signal instance (not subclasses).

### MultiLineTextElement

```python
class MultiLineTextElement(RepeatElement):
    def __init__(self, text: str | SignalBase[Any]) -> None
```

Key: `webcompy.elements.types._repeat:MultiLineTextElement` · Exports: `from webcompy.elements.types import MultiLineTextElement`

Text element rendering each line of a multi-line value as a separate node.

The string (or reactive value) is split on `\n` and each line becomes a text node followed by a `NewLine` element, so the line breaks react to value changes through the underline repeat machinery.

**Args:**

- `text`: Static string or reactive value whose multi-line text is rendered.

### NewLine

```python
class NewLine(ElementAbstract):
    def __init__(self) -> None
```

Key: `webcompy.elements.types._text:NewLine` · Exports: `from webcompy.elements.types import NewLine`

Element rendering as a `<br>` DOM node.

### raw_html

```python
def raw_html(html: str | SignalBase[Any], *, wrapper: str = 'span') -> RawHTMLElement
```

Key: `webcompy.elements.generators:raw_html` · Exports: `from webcompy.elements import raw_html`

Create an element injecting raw HTML into a wrapper element.

**Args:**

- `html`: HTML string or reactive value set as `innerHTML`.
- `wrapper`: Tag name of the element the HTML is injected into.

**Returns:** A `RawHTMLElement` rendering the raw HTML.

### repeat

```python
def repeat(
    sequence: SignalBase[dict[K, V]] | SignalBase[list[V]],
    template: Callable[[V], ElementChildren] | Callable[[V, K], ElementChildren],
    key: Callable[[V], K] | None = None,
) -> RepeatElement
```

Key: `webcompy.elements.generators:repeat` · Exports: `from webcompy.elements import repeat`, `from webcompy.flow import repeat`

Create an element repeating `template` for each item of a reactive sequence.

The sequence may be a `ReactiveList` or `ReactiveDict` signal. Dict sequences and keyed lists (with `key`) pass `(value, key)` to `template` and reconcile by key; unkeyed lists pass `(value)` and rebuild fully on change.

**Args:**

- `sequence`: Reactive list or dict signal providing the items.
- `template`: Callable building children for one item: `(value, key)` for dicts and keyed lists, or `(value)` for unkeyed lists.
- `key`: Callable deriving a stable key from a list item; disallowed for dict sequences, which are keyed by definition.

**Returns:** A `RepeatElement` that re-renders as the sequence changes.

### RepeatElement

```python
class RepeatElement(DynamicElement):
    def __init__(
        self,
        sequence: SignalBase[dict[K, V]] | SignalBase[list[V]],
        template: Callable[[V], ElementChildren] | Callable[[V, K], ElementChildren],
        key: Callable[[V], K] | None = None,
    ) -> None
```

Key: `webcompy.elements.types._repeat:RepeatElement` · Exports: `from webcompy.elements.types import RepeatElement`

Element rendering one child per item of a reactive sequence.

A `ReactiveList` or `ReactiveDict` signal drives the children. Dict sequences and keyed lists (with `key`) pass `(value, key)` to `template` and reconcile by key; unkeyed lists pass `(value)` and rebuild fully on change.

**Args:**

- `sequence`: Reactive list or dict signal providing the items.
- `template`: Callable building children for one item: `(value, key)` for dicts and keyed lists, or `(value)` for unkeyed lists.
- `key`: Callable deriving a stable key from a list item; disallowed for dict sequences.

**Raises:**

- `ValueError`: When `sequence` is not a signal, or `key` is given for a dict sequence.

### slot

```python
def slot(
    name_or_generator: str | Callable[[], ElementChildren | Sequence[ElementChildren]],
    generator: Callable[[], ElementChildren | Sequence[ElementChildren]] | None = None,
    /,
) -> SlotEntry
```

Key: `webcompy.elements._dsl:slot` · Exports: `from webcompy.elements import slot`

Create a named or lazy slot projection entry for a component subscript.

Supported forms are `slot("name")[children]` (eager named slot), `slot("name", fn)` (lazy named slot), and `slot(fn)` (lazy default slot).

**Args:**

- `name_or_generator`: Slot name string, or zero-argument generator callable for the default slot.
- `generator`: Optional zero-argument generator callable when a slot name is supplied as the first argument.

**Returns:** A `SlotEntry` to pass inside a component `[...]` subscript.

**Raises:**

- `WebComPyComponentException`: If arguments do not match a valid slot declaration form.

### SlotEntry

```python
class SlotEntry:
    def __init__(self, name: str, generator: NodeGenerator | None = None) -> None
```

Key: `webcompy.elements._dsl:SlotEntry` · Exports: `from webcompy.elements import SlotEntry`

Declarative slot projection entry accepted only inside component subscripts.

**Args:**

- `name`: Target slot name on the receiving component.
- `generator`: Zero-argument callable for lazy slots, or `None` for eager slots populated via `[...]`.

#### Members

**`is_lazy`** (property)

```python
@property
def is_lazy(self) -> bool
```

Return whether this entry wraps a lazy slot generator callable.

**Returns:** `True` when backed by a lazy callable, `False` otherwise.

**`name`** (property)

```python
@property
def name(self) -> str
```

Return the target slot name.

**Returns:** The slot name string.

### suspense

```python
def suspense(
    *,
    fallback: NodeGenerator,
    children: NodeGenerator,
    error_fallback: NodeGenerator | None = None,
    timeout: float = 10.0,
) -> SuspenseElement
```

Key: `webcompy.elements.generators:suspense` · Exports: `from webcompy.elements import suspense`

Create an element awaiting async child setup before showing children.

The fallback renders while children's async setup resolves; on server environments resolution block rendering up to `timeout` seconds.

**Args:**

- `fallback`: Generator rendered while the children are pending.
- `children`: Generator producing the content shown once resolved.
- `error_fallback`: Generator rendered when child async setup raises.
- `timeout`: Seconds to wait for async resolution before falling back.

**Returns:** A `SuspenseElement` managing the pending/resolved states.

### SuspenseElement

```python
class SuspenseElement(DynamicElement):
    def __init__(
        self,
        fallback: Callable[[], ElementChildren],
        children: Callable[[], ElementChildren],
        error_fallback: Callable[[], ElementChildren] | None = None,
        timeout: float = 10.0,
    ) -> None
```

Key: `webcompy.elements.types._suspense:SuspenseElement` · Exports: `from webcompy.elements import Suspense`, `from webcompy.elements import SuspenseElement`, `from webcompy.elements.types import SuspenseElement`

Element awaiting async child setup, showing fallback content meanwhile.

The fallback renders while the children generator and any pending async component setup inside it resolve; once resolved (or timed out or failed with an error fallback) the appropriate content replaces the fallback, patching the DOM to reuse untouched nodes.

**Args:**

- `fallback`: Zero-argument callable producing the pending placeholder.
- `children`: Zero-argument callable producing the content shown once all async setup resolves.
- `error_fallback`: Zero-argument callable producing content shown when child async setup raises.
- `timeout`: Seconds to await async resolution before using the fallback (or error fallback) instead.

### switch

```python
def switch(*cases: SwitchCase, default: NodeGenerator | None = None)
```

Key: `webcompy.elements.generators:switch` · Exports: `from webcompy.elements import switch`

Create an element rendering the first case whose condition is truthy.

**Args:**

- `*cases`: `SwitchCase` pairs of a reactive condition and a child generator.
- `default`: Generator rendered when no case condition is truthy.

**Returns:** A `SwitchElement` swapping its children as conditions change.

### SwitchCase

```python
class SwitchCase(TypedDict)
```

Key: `webcompy.elements.generators:SwitchCase` · Exports: `from webcompy.flow import SwitchCase`

Condition and content generator pairing for one `switch` branch.

**Attributes:**

- `case`: Reactive condition tested for truthiness.
- `generator`: Generator producing the branch content when this case is the first truthy one.

### SwitchCases

```python
SwitchCases: TypeAlias = SwitchCasesSignal | SwitchCasesSignalList
```

Key: `webcompy.elements.types._switch:SwitchCases` · Exports: `from webcompy.elements.types import SwitchCases`

Case list: a static `(condition, generator)` list or a reactive signal of it.

### SwitchElement

```python
class SwitchElement(DynamicElement):
    def __init__(self, cases: SwitchCases, default: NodeGenerator | None) -> None
```

Key: `webcompy.elements.types._switch:SwitchElement` · Exports: `from webcompy.elements.types import SwitchElement`

Element rendering the first case whose condition is truthy.

Conditions may be reactive values or plain values; when any signals change, the first matching branch re-renders, patching reused DOM nodes and swapping the rest.

**Args:**

- `cases`: Static list of `(condition, generator)` pairs, or a reactive signal providing it.
- `default`: Generator rendered when no case condition is truthy.

### TeleportElement

```python
class TeleportElement(DynamicElement):
    def __init__(self, props: TeleportProps, *children: ElementChildren) -> None
```

Key: `webcompy.elements.types._teleport:TeleportElement` · Exports: `from webcompy.elements import Teleport`, `from webcompy.elements import TeleportElement`, `from webcompy.elements.types import TeleportElement`

Element rendering its children inside a remote DOM target.

The children are mounted into the first element matching the `to` CSS selector, while an anchor comment node marks the position in the source tree (or the children render inline when no target matches). Multiple teleports sharing a target render contiguous per-teleport blocks in registration order without interleaving, preserving non-teleport target siblings via live DOM node anchoring.

**Args:**

- `props`: Mapping holding the `to` CSS selector and the optional `ssr` flag (default `True`) controlling server-side emission of the children into the resolved target.
- `*children`: Child elements, strings, or reactive values moved to the target container.

**Raises:**

- `ValueError`: When the `to` selector is not a non-empty static string.

### text

```python
def text(text: str | SignalBase[Any], enable_multiline: bool = True)
```

Key: `webcompy.elements.generators:text` · Exports: `from webcompy.elements import text`, `from webcompy.elements.raw import TEXT`

Create a text node element, replacing line breaks with newline elements.

**Args:**

- `text`: Static string or reactive value rendered as text.
- `enable_multiline`: When `True` render each line as a text node followed by a `NewLine`; otherwise render the plain string.

**Returns:** A `TextElement` or `MultiLineTextElement`.

### TextElement

```python
class TextElement(ElementAbstract):
    def __init__(self, text: str | SignalBase[Any]) -> None
```

Key: `webcompy.elements.types._text:TextElement` · Exports: `from webcompy.elements.types import TextElement`, `from webcompy.flow import TextElement`

Text node element whose content may track a reactive value.

**Args:**

- `text`: Static string rendered as a single text node, or a reactive value whose changes update the node's text content.

### TransitionElement

```python
class TransitionElement(DynamicElement):
    def __init__(
        self,
        props: dict[str, Any],
        child_generator: Callable[[], ElementChildren],
    ) -> None
```

Key: `webcompy.elements.types._transition:TransitionElement` · Exports: `from webcompy.elements import Transition`, `from webcompy.elements import TransitionElement`, `from webcompy.elements.types import TransitionElement`

Element animating enter/leave transitions for a single conditional child.

The child generator must yield at most one element with a single DOM node. When it changes, CSS classes named after the `name` prop drive the enter/leave phases (`{name}-enter-from` etc.), and the leaving node is removed only after its transition or animation finishes.

**Args:**

- `props`: Mapping with the `name` (class prefix) and optional `duration` (milliseconds) props.
- `child_generator`: Zero-argument callable producing the single child element, or `None` to remove it.

**Raises:**

- `WebComPyException`: When the `name` prop is missing or the `duration` prop is not a non-negative finite number.

## Reactive View

### reactive_view

```python
reactive_view: _ReactiveView = _ReactiveView()
```

Key: `webcompy.reactive_view._slot:reactive_view` · Exports: `from webcompy.reactive_view import reactive_view`

Stateless singleton for `with reactive_view:`, `with reactive_view() as h:`, and `@reactive_view`.

### ReactiveViewSlot

```python
class ReactiveViewSlot(FragmentElement):
    def __init__(self, children: list[ElementAbstract] | None = None) -> None
```

Key: `webcompy.reactive_view._slot:ReactiveViewSlot` · Exports: `from webcompy.reactive_view import ReactiveViewSlot`

Embeddable slot node returned by `with reactive_view() as handle:`.

**Args:**

- `children`: Optional child elements placed inline inside the parent DOM node.

#### Members

**`set`** (method)

```python
def set(self, value: Any) -> None
```

Assign the rendered value for this slot inside a transformed block.

**Args:**

- `value`: Single child value, sequence of children, signal, or `None`.

**Raises:**

- `WebComPyComponentException`: Always raised when executed untransformed.

## Router & Navigation

### create_typed_route

```python
def create_typed_route(
    *,
    params_type: type[ParamsType] = _DEFAULT_PARAMS_TYPE,
    query_type: type[QueryParamsType] = _DEFAULT_QUERY_TYPE,
    path_params_type: type[PathParamsType] = _DEFAULT_PATH_PARAMS_TYPE,
) -> TypedRoute[ParamsType, QueryParamsType, PathParamsType]
```

Key: `webcompy.router._component:create_typed_route` · Exports: `from webcompy.router import create_typed_route`

Build a typed `(context, link)` pair for route declarations.

The returned tuple parameterizes `TypedRouterContext` and `TypedRouterLink` with the given param types.

**Args:**

- `params_type`: Type of the navigation state param dict.
- `query_type`: Type of the query param dict.
- `path_params_type`: Type of the path param dict.

**Returns:** A tuple of the matching `TypedRouterContext` and `TypedRouterLink` parameterizations.

### lazy

```python
def lazy(import_path: str, caller_file: str) -> ComponentGenerator
```

Key: `webcompy.router._lazy:lazy` · Exports: `from webcompy.router import lazy`

Create a lazily-resolved component generator for a route.

**Args:**

- `import_path`: `"module:Attribute"` path of the generator to resolve on demand.
- `caller_file`: Path of the file declaring the lazy route.

**Returns:** A `LazyComponentGenerator` resolving `import_path` on first use.

**Raises:**

- `WebComPyRouterException`: If `import_path` is not in the `"module:Attribute"` form, uses a relative module path, or `caller_file` is empty.

### LazyComponentGenerator

```python
class LazyComponentGenerator(ComponentGenerator):
    def __init__(self, import_path: str, caller_file: str) -> None
```

Key: `webcompy.router._lazy:LazyComponentGenerator` · Exports: `from webcompy.router import LazyComponentGenerator`

A `ComponentGenerator` that resolves its real generator on demand.

The underlying generator is imported lazily at `"module:Attribute"` on first use, keeping the route module out of the initial bundle. Attribute lookups delegate to the resolved generator.

**Args:**

- `import_path`: `"module:Attribute"` path of the generator.
- `caller_file`: Path of the file that declared the lazy route.

### RoutedComponent

```python
RoutedComponent = ComponentContext[RouterContext]
```

Key: `webcompy.router._component:RoutedComponent` · Exports: `from webcompy.router import RoutedComponent`

Component context of a component rendered by the router with a `RouterContext`.

### Router

```python
class Router(_RouteCollector):
    def __init__(
        self,
        *pages: RouterPage,
        default: ComponentGenerator[TypedRouterContext[Any, Any, Any]] | None = None,
        history: HistoryPort | None = None,
        mode: Literal['hash', 'history'] = 'hash',
        base_url: str = '',
        preload: bool = True,
    ) -> None
```

Key: `webcompy.router._router:Router` · Exports: `from webcompy.router import Router`

Route table with nested page chains, sub-routers, and navigation hooks.

Supports both declarative `RouterPage` tables and imperative or decorator-based registration (`page`, `add_page`, `add_lazy_page`, `include_router`, `not_found`) compiled lazily onto a single route table. Resolves the current match reactively and runs an async-capable guard pipeline before committing navigations through the history port.

See https://webcompy.net/llms.txt for LLM-readable routing docs.

**Args:**

- `*pages`: Initial route page declarations.
- `default`: Component rendered when no route matches, or `None` for a "Not Found" fallback.
- `history`: History port driving the current path. When `None`, the port is resolved from the DI scope on first use.
- `mode`: Routing mode (`"hash"` or `"history"`). Ignored when `history` is provided.
- `base_url`: Leading path segment stripped from paths in `"history"` mode.
- `preload`: Whether lazy routes are preloaded when the router starts.

**Attributes:**

- `before_route_change`: Hooks run before a route change commits.
- `after_route_change`: Hooks run after a route change committed.
- `on_route_error`: Handlers invoked when route resolution or guard execution fails.
- `current_match`: `Computed[RouteMatch | None]` for the active path; `None` when no route matches.

#### Members

**`add_after_change_hook`** (method)

```python
def add_after_change_hook(self, callback: AfterHookT) -> AfterHookT
```

Register a callback invoked after a route change commits.

**Args:**

- `callback`: Callable receiving the committed target path string.

**Returns:** The passed `callback` callable unchanged.

**`add_before_change_hook`** (method)

```python
def add_before_change_hook(self, guard: BeforeGuardT) -> BeforeGuardT
```

Register a guard invoked before a route change commits.

**Args:**

- `guard`: Callable receiving `(from_path, to_path)` and returning a `GuardResult` (or awaitable yielding one).

**Returns:** The passed `guard` callable unchanged.

**`add_lazy_page`** (method)

```python
def add_lazy_page(
    self,
    path: str,
    import_path: str,
    caller_file: str,
    *,
    path_params: list[dict[str, str]] | None = None,
    meta: Any = None,
    resources: Sequence[str] | None = None,
    prerender: bool | None = None,
) -> ComponentGenerator[TypedRouterContext[Any, Any, Any]]
```

Register a lazily imported route component on this router.

**Args:**

- `path`: Route URL path pattern.
- `import_path`: Absolute dotted `"module:Attribute"` import path.
- `caller_file`: Path of the file declaring the lazy route.
- `path_params`: Optional SSG variant parameter dicts.
- `meta`: Optional route metadata.
- `resources`: Optional package-relative resource paths for preloading.
- `prerender`: Optional SSG prerender override for this route.

**Returns:** The created lazy `ComponentGenerator`.

**`add_page`** (method)

```python
def add_page(
    self,
    path: str,
    component: ComponentGenerator[Any] | RoutedComponentDef,
    *,
    custom_element_name: str | None = None,
    display: ComponentDisplay | None = None,
    cls: ClassValue = None,
    path_params: list[dict[str, str]] | None = None,
    meta: Any = None,
    resources: Sequence[str] | None = None,
    prerender: bool | None = None,
) -> ComponentGenerator[Any]
```

Register a route component imperatively on this router.

**Args:**

- `path`: Route URL path pattern.
- `component`: Raw setup function or `ComponentGenerator` to associate with `path`.
- `custom_element_name`: Optional explicit custom element tag name for a raw setup function (rejected when `component` is already a generator).
- `display`: Optional CSS `display` mode for a raw setup function (rejected when `component` is already a generator).
- `cls`: Optional static host wrapper `ClassValue` styling classes (rejected when `component` is already a generator).
- `path_params`: Optional SSG variant parameter dicts.
- `meta`: Optional route metadata.
- `resources`: Optional package-relative resource paths for preloading.
- `prerender`: Optional SSG prerender override for this route.

**Returns:** The registered `ComponentGenerator`.

**`add_route_error_hook`** (method)

```python
def add_route_error_hook(self, handler: RouteErrorHookT) -> RouteErrorHookT
```

Register a handler invoked when routing or guard execution fails.

**Args:**

- `handler`: Callable receiving the raised exception and returning `True` to suppress propagation.

**Returns:** The passed `handler` callable unchanged.

**`current_match`** (method)

```python
def current_match(self)
```

Current match for the active path.

**Returns:** A `Computed[RouteMatch | None]` whose `.value` is the matching `RouteMatch`, or `None` when no route matches the current path.

**Raises:**

- `Exception`: If route matching raises and no `on_route_error` handler suppresses the error.

**`get_route_prerender`** (method)

```python
def get_route_prerender(self, index: int) -> bool | None
```

Return the effective per-route prerender override for route *index*.

**Args:**

- `index`: Index into the flattened route table.

**Returns:** `True` or `False` when an explicit `prerender` setting applies to the route, or `None` when no ancestor or leaf page specified one.

**`include_router`** (method)

```python
def include_router(
    self,
    sub_router: SubRouter,
    *,
    prefix: str = '',
    layout: ComponentGenerator[RouterContextT] | None = None,
    path_params: list[dict[str, str]] | None = None,
    meta: Any = None,
    resources: Sequence[str] | None = None,
    prerender: bool | None = None,
) -> None
```

Include a `SubRouter` into this router.

**Args:**

- `sub_router`: Sub-router group to expand and append.
- `prefix`: Additional URL prefix prepended at include time.
- `layout`: Optional layout override replacing the sub-router's layout.
- `path_params`: Optional SSG variant parameter dicts merged with group defaults.
- `meta`: Optional metadata merged with group defaults.
- `resources`: Optional resource paths merged with group defaults.
- `prerender`: Optional prerender default overriding the sub-router's group default.

**`not_found`** (method)

```python
def not_found(
    self,
    component: ComponentGenerator[Any] | RoutedComponentDef | None = None,
    *,
    custom_element_name: str | None = None,
    display: ComponentDisplay | None = None,
    cls: ClassValue = None,
) -> ComponentGenerator[Any] | _RouteDecorator
```

Register the fallback component rendered when no route matches.

**Args:**

- `component`: Raw setup function or existing `ComponentGenerator` when used without parentheses, or `None` when used as a decorator factory.
- `custom_element_name`: Optional explicit custom element tag name.
- `display`: Optional CSS `display` mode for a raw setup function.
- `cls`: Optional static host wrapper `ClassValue` styling classes.

**Returns:** The registered `ComponentGenerator`, or a decorator accepting a setup function or `ComponentGenerator`.

**`page`** (method)

```python
def page(
    self,
    path: str,
    *,
    custom_element_name: str | None = None,
    display: ComponentDisplay | None = None,
    cls: ClassValue = None,
    path_params: list[dict[str, str]] | None = None,
    meta: Any = None,
    resources: Sequence[str] | None = None,
    prerender: bool | None = None,
) -> _RouteDecorator
```

Register a route component on this router via decorator syntax.

**Args:**

- `path`: Route URL path pattern.
- `custom_element_name`: Optional explicit custom element tag name.
- `display`: Optional CSS `display` mode for a raw setup function.
- `cls`: Optional static host wrapper `ClassValue` styling classes.
- `path_params`: Optional SSG variant parameter dicts.
- `meta`: Optional route metadata.
- `resources`: Optional package-relative resource paths for preloading.
- `prerender`: Optional SSG prerender override for this route.

**Returns:** A decorator registering a setup function or existing `ComponentGenerator` and returning the `ComponentGenerator`.

**`preload_lazy_routes`** (method)

```python
def preload_lazy_routes(self, *, force: bool = False) -> None
```

Resolve lazy route components ahead of navigation.

**Args:**

- `force`: Resolve even when `preload` was disabled at construction.

**`preload_route`** (method)

```python
def preload_route(self, path: str) -> None
```

Preload lazy components and declared resources for a route path.

**Args:**

- `path`: Target route path (optional query or hash suffixes are stripped before route matching).

### RouterContext

```python
RouterContext: TypeAlias = TypedRouterContext[dict[str, Any], dict[str, str], dict[str, str]]
```

Key: `webcompy.router._context:RouterContext` · Exports: `from webcompy.router import RouterContext`

Type alias of `TypedRouterContext` with untyped parameter dicts.

### RouterKey

```python
RouterKey = InjectKey[Router]('webcompy-router')
```

Key: `webcompy.router._keys:RouterKey` · Exports: `from webcompy.router import RouterKey`

DI key under which the application `Router` is provided.

### RouterLink

```python
RouterLink: TypeAlias = TypedRouterLink[dict[str, Any], dict[str, str], dict[str, str]]
```

Key: `webcompy.router._link:RouterLink` · Exports: `from webcompy.router import RouterLink`

Type alias of `TypedRouterLink` with untyped parameter dicts.

### RouterView

```python
class RouterView(DynamicElement):
    def __init__(self) -> None
```

Key: `webcompy.router._view:RouterView` · Exports: `from webcompy.router import RouterView`

Dynamic element rendering the component for the currently matched route level.

Each `RouterView` renders one level of the matched route chain and reuses the mounted component while that level's identity is unchanged across navigations.

### SubRouter

```python
class SubRouter(_RouteCollector):
    def __init__(
        self,
        *pages: RouterPage,
        prefix: str = '',
        layout: ComponentGenerator[RouterContextT] | None = None,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> None
```

Key: `webcompy.router._sub_router:SubRouter` · Exports: `from webcompy.router import SubRouter`

Modular route group with optional prefix, layout, and group defaults.

Collects `RouterPage` declarations via dictionary tables, decorators (`@sub.page`, `@sub.layout`), imperative helpers, or nested `include_router` calls. When included into a `Router` or another `SubRouter`, groups with a layout expand as a parent `RouterPage` with `children`; groups without a layout expand flat with the effective prefix prepended and defaults inherited.

**Args:**

- `*pages`: Initial `RouterPage` declarations.
- `prefix`: URL path prefix applied to routes in this group.
- `layout`: Optional layout component wrapping child routes via a nested `RouterView`.
- `path_params`: Default SSG variant parameter dicts for this group.
- `meta`: Default route metadata merged into child routes.
- `resources`: Default package-relative resource paths for preloading.
- `prerender`: Default SSG prerender flag inherited when children do not specify one.

#### Members

**`add_lazy_page`** (method)

```python
def add_lazy_page(
    self,
    path: str,
    import_path: str,
    caller_file: str,
    *,
    path_params: list[dict[str, str]] | None = None,
    meta: Any = None,
    resources: Sequence[str] | None = None,
    prerender: bool | None = None,
) -> ComponentGenerator[TypedRouterContext[Any, Any, Any]]
```

Register a lazily imported route component on this sub-router.

**Args:**

- `path`: Route path relative to this sub-router's prefix.
- `import_path`: Absolute dotted `"module:Attribute"` import path.
- `caller_file`: Path of the file declaring the lazy route.
- `path_params`: Optional SSG variant parameter dicts.
- `meta`: Optional route metadata.
- `resources`: Optional package-relative resource paths for preloading.
- `prerender`: Optional SSG prerender override for this route.

**Returns:** The created lazy `ComponentGenerator`.

**`add_page`** (method)

```python
def add_page(
    self,
    path: str,
    component: ComponentGenerator[Any] | RoutedComponentDef,
    *,
    custom_element_name: str | None = None,
    display: ComponentDisplay | None = None,
    cls: ClassValue = None,
    path_params: list[dict[str, str]] | None = None,
    meta: Any = None,
    resources: Sequence[str] | None = None,
    prerender: bool | None = None,
) -> ComponentGenerator[Any]
```

Register a route component imperatively on this sub-router.

**Args:**

- `path`: Route path relative to this sub-router's prefix.
- `component`: Raw setup function or `ComponentGenerator` to associate with `path`.
- `custom_element_name`: Optional explicit custom element tag name for a raw setup function (rejected when `component` is already a generator).
- `display`: Optional CSS `display` mode for a raw setup function (rejected when `component` is already a generator).
- `cls`: Optional static host wrapper `ClassValue` styling classes (rejected when `component` is already a generator).
- `path_params`: Optional SSG variant parameter dicts.
- `meta`: Optional route metadata.
- `resources`: Optional package-relative resource paths for preloading.
- `prerender`: Optional SSG prerender override for this route.

**Returns:** The registered `ComponentGenerator`.

**`include_router`** (method)

```python
def include_router(
    self,
    sub_router: SubRouter,
    *,
    prefix: str = '',
    layout: ComponentGenerator[RouterContextT] | None = None,
    path_params: list[dict[str, str]] | None = None,
    meta: Any = None,
    resources: Sequence[str] | None = None,
    prerender: bool | None = None,
) -> None
```

Mount a child `SubRouter` inside this sub-router.

**Args:**

- `sub_router`: Child sub-router to merge into this group.
- `prefix`: Additional URL prefix prepended at include time.
- `layout`: Optional layout override replacing the child's layout.
- `path_params`: Optional SSG variant parameter dicts merged with child defaults.
- `meta`: Optional metadata merged with child defaults.
- `resources`: Optional resource paths merged with child defaults.
- `prerender`: Optional prerender default overriding the child's group default.

**Raises:**

- `WebComPyRouterException`: On self-inclusion or circular `SubRouter` graphs.

**`layout`** (method)

```python
def layout(
    self,
    component: ComponentGenerator[Any] | RoutedComponentDef | None = None,
    *,
    custom_element_name: str | None = None,
    display: ComponentDisplay | None = None,
    cls: ClassValue = None,
) -> ComponentGenerator[Any] | _RouteDecorator
```

Attach a layout component wrapping routes in this sub-router.

**Args:**

- `component`: Raw setup function or existing `ComponentGenerator` when used without parentheses, or `None` when used as a decorator factory.
- `custom_element_name`: Optional explicit custom element tag name.
- `display`: Optional CSS `display` mode for a raw setup function.
- `cls`: Optional static host wrapper `ClassValue` styling classes.

**Returns:** The registered `ComponentGenerator`, or a decorator accepting a setup function or `ComponentGenerator`.

**`page`** (method)

```python
def page(
    self,
    path: str,
    *,
    custom_element_name: str | None = None,
    display: ComponentDisplay | None = None,
    cls: ClassValue = None,
    path_params: list[dict[str, str]] | None = None,
    meta: Any = None,
    resources: Sequence[str] | None = None,
    prerender: bool | None = None,
) -> _RouteDecorator
```

Register a route component via decorator syntax.

**Args:**

- `path`: Route path relative to this sub-router's prefix.
- `custom_element_name`: Optional explicit custom element tag name.
- `display`: Optional CSS `display` mode for a raw setup function.
- `cls`: Optional static host wrapper `ClassValue` styling classes.
- `path_params`: Optional SSG variant parameter dicts.
- `meta`: Optional route metadata.
- `resources`: Optional package-relative resource paths for preloading.
- `prerender`: Optional SSG prerender override for this route.

**Returns:** A decorator registering a setup function or existing `ComponentGenerator` and returning the `ComponentGenerator`.

### use_router

```python
def use_router() -> Router
```

Key: `webcompy.router._composables:use_router` · Exports: `from webcompy.router import use_router`

Resolve the application `Router` from the active DI scope.

**Returns:** The `Router` provided in the current DI scope.

## Dependency Injection

### DIScope

```python
class DIScope:
    def __init__(
        self,
        providers: dict[object, Any] | None = None,
        parent: DIScope | None = None,
    ) -> None
```

Key: `webcompy.di._scope:DIScope` · Exports: `from webcompy import DIScope`, `from webcompy.di import DIScope`

Provider map with parent delegation, child scopes, and disposal.

`inject` resolves keys from the local provider map, then from the parent scope. Callable providers (that are not classes) are invoked lazily on first injection and cached. `dispose` marks the scope and all descendants as disposed; injection on a disposed scope falls through to the parent or `default`.

**Args:**

- `providers`: Initial key-to-value mappings for the scope.
- `parent`: Parent scope consulted when a key is not local.

#### Members

**`create_child`** (method)

```python
def create_child(self) -> DIScope
```

Create a child scope with this scope as parent.

**Returns:** The new child `DIScope` instance.

**Raises:**

- `RuntimeError`: If the scope has been disposed.

**`dispose`** (method)

```python
def dispose(self) -> None
```

Dispose this scope, all child scopes, and its providers.

**`inject`** (method)

```python
def inject(self, key: object, default: Any = _MISSING) -> Any
```

Resolve a key from this scope, delegating to the parent.

**Args:**

- `key`: Dependency key to resolve.
- `default`: Value to return when the key is not provided. When omitted, resolution failure raises `InjectionError`.

**Returns:** The value provided for `key`.

**Raises:**

- `InjectionError`: If the key is not provided (in this scope, its parent, or any ancestor) and no `default` is given.

**`provide`** (method)

```python
def provide(self, key: object, value: Any) -> None
```

Register a value for a key in this scope.

**Args:**

- `key`: Dependency key to register.
- `value`: Provider value stored for the key.

**Raises:**

- `RuntimeError`: If the scope has been disposed.

### HYDRATION_DATA_KEY

```python
HYDRATION_DATA_KEY = InjectKey[dict[str, Any]]('webcompy-hydration-data')
```

Key: `webcompy.di._keys:HYDRATION_DATA_KEY` · Exports: `from webcompy.di import HYDRATION_DATA_KEY`, `from webcompy.hydration import HYDRATION_DATA_KEY`

Key for the pending async-result payload transferred from SSR to the hydrated client.

### HYDRATION_SIGNAL_DATA_KEY

```python
HYDRATION_SIGNAL_DATA_KEY = InjectKey[dict[str, dict[str, Any]]]('webcompy-hydration-signal-data')
```

Key: `webcompy.di._keys:HYDRATION_SIGNAL_DATA_KEY` · Exports: `from webcompy.di import HYDRATION_SIGNAL_DATA_KEY`

Key for the signal value payload transferred from SSR to the hydrated client.

### inject

```python
def inject(key: object, default: Any = _MISSING) -> Any
```

Key: `webcompy.di:inject` · Exports: `from webcompy import inject`, `from webcompy.di import inject`, `from webcompy.hydration import inject`, `from webcompy.template import inject`

Resolve a dependency from the active DI scope.

Looks up `key` in the currently active `DIScope` (or the app-level scope when no render scope is active), delegating to parent scopes.

**Args:**

- `key`: Dependency key to resolve.
- `default`: Value to return when the key is not provided. When omitted, resolution failure raises `InjectionError`.

**Returns:** The value provided for `key`.

**Raises:**

- `InjectionError`: If the key is not provided and no `default` is given.

### InjectionError

```python
class InjectionError(Exception):
    def __init__(self, key: object) -> None
```

Key: `webcompy.di._exceptions:InjectionError` · Exports: `from webcompy import InjectionError`, `from webcompy.di import InjectionError`

Raised when a dependency key has no provider in any scope.

**Args:**

- `key`: Dependency key that could not be resolved. `InjectKey` instances and types are rendered by name in the message.

### InjectKey

```python
class InjectKey(Generic[T]):
    def __init__(self, name: str) -> None
```

Key: `webcompy.di._key:InjectKey` · Exports: `from webcompy import InjectKey`, `from webcompy.di import InjectKey`

Typed, identity-based key for dependency injection lookups.

Keys compare and hash by identity rather than by name, so two keys created with the same name remain distinct. The type parameter documents the value type provided under the key.

**Args:**

- `name`: Human-readable name used in messages and `repr`.

**Attributes:**

- `name`: Human-readable name of the key, set at construction.

#### Members

**`name`** (property)

```python
@property
def name(self) -> str
```

Human-readable name of the key, set at construction.

### provide

```python
def provide(key: object, value: Any) -> None
```

Key: `webcompy.di:provide` · Exports: `from webcompy import provide`, `from webcompy.di import provide`

Provide a value for a dependency key in the active DI scope.

Registers `key` with `value` in the currently active `DIScope`. When no render scope is active, the app-level DI scope is used.

**Args:**

- `key`: Dependency key to register (an `InjectKey` or a type).
- `value`: Provider value stored for the key.

**Raises:**

- `InjectionError`: If no active scope and no app-level scope exists.

### RESOURCE_DATA_KEY

```python
RESOURCE_DATA_KEY = InjectKey[dict[str, str]]('webcompy-resource-data')
```

Key: `webcompy.di._keys:RESOURCE_DATA_KEY` · Exports: `from webcompy.di import RESOURCE_DATA_KEY`

Key for the cached app-package resource payload transferred from SSR to the hydrated client.

### RPC_MIDDLEWARE_KEY

```python
RPC_MIDDLEWARE_KEY = InjectKey[object]('webcompy-rpc-middleware')
```

Key: `webcompy.di._keys:RPC_MIDDLEWARE_KEY` · Exports: `from webcompy.rpc import RPC_MIDDLEWARE_KEY`

Key for the per-context `RpcMiddlewareRegistry` consulted by HTTP RPC operations.

### SUSPENSE_RESOLVING_KEY

```python
SUSPENSE_RESOLVING_KEY = InjectKey[bool]('webcompy-internal-suspense-resolving')
```

Key: `webcompy.di._keys:SUSPENSE_RESOLVING_KEY` · Exports: `from webcompy.di import SUSPENSE_RESOLVING_KEY`

Key for the flag set while a `Suspense` boundary is resolving its async children.

## HTML Tag Factories

| Symbol | Key | Signature | Summary |
| --- | --- | --- | --- |
| `a` | `webcompy.elements._tags:a` | `a = ElementFactory('a')` | Lowercase HTML `<a>` element factory. |
| `abbr` | `webcompy.elements._tags:abbr` | `abbr = ElementFactory('abbr')` | Lowercase HTML `<abbr>` element factory. |
| `address` | `webcompy.elements._tags:address` | `address = ElementFactory('address')` | Lowercase HTML `<address>` element factory. |
| `area` | `webcompy.elements._tags:area` | `area = ElementFactory('area')` | Lowercase HTML `<area>` element factory. |
| `article` | `webcompy.elements._tags:article` | `article = ElementFactory('article')` | Lowercase HTML `<article>` element factory. |
| `aside` | `webcompy.elements._tags:aside` | `aside = ElementFactory('aside')` | Lowercase HTML `<aside>` element factory. |
| `audio` | `webcompy.elements._tags:audio` | `audio = ElementFactory('audio')` | Lowercase HTML `<audio>` element factory. |
| `b` | `webcompy.elements._tags:b` | `b = ElementFactory('b')` | Lowercase HTML `<b>` element factory. |
| `bdi` | `webcompy.elements._tags:bdi` | `bdi = ElementFactory('bdi')` | Lowercase HTML `<bdi>` element factory. |
| `bdo` | `webcompy.elements._tags:bdo` | `bdo = ElementFactory('bdo')` | Lowercase HTML `<bdo>` element factory. |
| `blockquote` | `webcompy.elements._tags:blockquote` | `blockquote = ElementFactory('blockquote')` | Lowercase HTML `<blockquote>` element factory. |
| `br` | `webcompy.elements._tags:br` | `br = ElementFactory('br')` | Lowercase HTML `<br>` element factory. |
| `button` | `webcompy.elements._tags:button` | `button = ElementFactory('button')` | Lowercase HTML `<button>` element factory. |
| `canvas` | `webcompy.elements._tags:canvas` | `canvas = ElementFactory('canvas')` | Lowercase HTML `<canvas>` element factory. |
| `caption` | `webcompy.elements._tags:caption` | `caption = ElementFactory('caption')` | Lowercase HTML `<caption>` element factory. |
| `cite` | `webcompy.elements._tags:cite` | `cite = ElementFactory('cite')` | Lowercase HTML `<cite>` element factory. |
| `code` | `webcompy.elements._tags:code` | `code = ElementFactory('code')` | Lowercase HTML `<code>` element factory. |
| `col` | `webcompy.elements._tags:col` | `col = ElementFactory('col')` | Lowercase HTML `<col>` element factory. |
| `colgroup` | `webcompy.elements._tags:colgroup` | `colgroup = ElementFactory('colgroup')` | Lowercase HTML `<colgroup>` element factory. |
| `data` | `webcompy.elements._tags:data` | `data = ElementFactory('data')` | Lowercase HTML `<data>` element factory. |
| `datalist` | `webcompy.elements._tags:datalist` | `datalist = ElementFactory('datalist')` | Lowercase HTML `<datalist>` element factory. |
| `dd` | `webcompy.elements._tags:dd` | `dd = ElementFactory('dd')` | Lowercase HTML `<dd>` element factory. |
| `del_` | `webcompy.elements._tags:del_` | `del_ = ElementFactory('del')` | Lowercase HTML `<del>` element factory. |
| `details` | `webcompy.elements._tags:details` | `details = ElementFactory('details')` | Lowercase HTML `<details>` element factory. |
| `dfn` | `webcompy.elements._tags:dfn` | `dfn = ElementFactory('dfn')` | Lowercase HTML `<dfn>` element factory. |
| `dialog` | `webcompy.elements._tags:dialog` | `dialog = ElementFactory('dialog')` | Lowercase HTML `<dialog>` element factory. |
| `div` | `webcompy.elements._tags:div` | `div = ElementFactory('div')` | Lowercase HTML `<div>` element factory. |
| `dl` | `webcompy.elements._tags:dl` | `dl = ElementFactory('dl')` | Lowercase HTML `<dl>` element factory. |
| `dt` | `webcompy.elements._tags:dt` | `dt = ElementFactory('dt')` | Lowercase HTML `<dt>` element factory. |
| `em` | `webcompy.elements._tags:em` | `em = ElementFactory('em')` | Lowercase HTML `<em>` element factory. |
| `embed` | `webcompy.elements._tags:embed` | `embed = ElementFactory('embed')` | Lowercase HTML `<embed>` element factory. |
| `fieldset` | `webcompy.elements._tags:fieldset` | `fieldset = ElementFactory('fieldset')` | Lowercase HTML `<fieldset>` element factory. |
| `figcaption` | `webcompy.elements._tags:figcaption` | `figcaption = ElementFactory('figcaption')` | Lowercase HTML `<figcaption>` element factory. |
| `figure` | `webcompy.elements._tags:figure` | `figure = ElementFactory('figure')` | Lowercase HTML `<figure>` element factory. |
| `footer` | `webcompy.elements._tags:footer` | `footer = ElementFactory('footer')` | Lowercase HTML `<footer>` element factory. |
| `form` | `webcompy.elements._tags:form` | `form = ElementFactory('form')` | Lowercase HTML `<form>` element factory. |
| `h1` | `webcompy.elements._tags:h1` | `h1 = ElementFactory('h1')` | Lowercase HTML `<h1>` element factory. |
| `h2` | `webcompy.elements._tags:h2` | `h2 = ElementFactory('h2')` | Lowercase HTML `<h2>` element factory. |
| `h3` | `webcompy.elements._tags:h3` | `h3 = ElementFactory('h3')` | Lowercase HTML `<h3>` element factory. |
| `h4` | `webcompy.elements._tags:h4` | `h4 = ElementFactory('h4')` | Lowercase HTML `<h4>` element factory. |
| `h5` | `webcompy.elements._tags:h5` | `h5 = ElementFactory('h5')` | Lowercase HTML `<h5>` element factory. |
| `h6` | `webcompy.elements._tags:h6` | `h6 = ElementFactory('h6')` | Lowercase HTML `<h6>` element factory. |
| `header` | `webcompy.elements._tags:header` | `header = ElementFactory('header')` | Lowercase HTML `<header>` element factory. |
| `hr` | `webcompy.elements._tags:hr` | `hr = ElementFactory('hr')` | Lowercase HTML `<hr>` element factory. |
| `i` | `webcompy.elements._tags:i` | `i = ElementFactory('i')` | Lowercase HTML `<i>` element factory. |
| `iframe` | `webcompy.elements._tags:iframe` | `iframe = ElementFactory('iframe')` | Lowercase HTML `<iframe>` element factory. |
| `img` | `webcompy.elements._tags:img` | `img = ElementFactory('img')` | Lowercase HTML `<img>` element factory. |
| `input_` | `webcompy.elements._tags:input_` | `input_ = ElementFactory('input')` | Lowercase HTML `<input>` element factory. |
| `ins` | `webcompy.elements._tags:ins` | `ins = ElementFactory('ins')` | Lowercase HTML `<ins>` element factory. |
| `kbd` | `webcompy.elements._tags:kbd` | `kbd = ElementFactory('kbd')` | Lowercase HTML `<kbd>` element factory. |
| `label` | `webcompy.elements._tags:label` | `label = ElementFactory('label')` | Lowercase HTML `<label>` element factory. |
| `legend` | `webcompy.elements._tags:legend` | `legend = ElementFactory('legend')` | Lowercase HTML `<legend>` element factory. |
| `li` | `webcompy.elements._tags:li` | `li = ElementFactory('li')` | Lowercase HTML `<li>` element factory. |
| `main` | `webcompy.elements._tags:main` | `main = ElementFactory('main')` | Lowercase HTML `<main>` element factory. |
| `map_` | `webcompy.elements._tags:map_` | `map_ = ElementFactory('map')` | Lowercase HTML `<map>` element factory. |
| `mark` | `webcompy.elements._tags:mark` | `mark = ElementFactory('mark')` | Lowercase HTML `<mark>` element factory. |
| `math` | `webcompy.elements._tags:math` | `math = ElementFactory('math')` | MathML `<math>` element factory. |
| `menu` | `webcompy.elements._tags:menu` | `menu = ElementFactory('menu')` | Lowercase HTML `<menu>` element factory. |
| `meter` | `webcompy.elements._tags:meter` | `meter = ElementFactory('meter')` | Lowercase HTML `<meter>` element factory. |
| `nav` | `webcompy.elements._tags:nav` | `nav = ElementFactory('nav')` | Lowercase HTML `<nav>` element factory. |
| `object_` | `webcompy.elements._tags:object_` | `object_ = ElementFactory('object')` | Lowercase HTML `<object>` element factory. |
| `ol` | `webcompy.elements._tags:ol` | `ol = ElementFactory('ol')` | Lowercase HTML `<ol>` element factory. |
| `optgroup` | `webcompy.elements._tags:optgroup` | `optgroup = ElementFactory('optgroup')` | Lowercase HTML `<optgroup>` element factory. |
| `option` | `webcompy.elements._tags:option` | `option = ElementFactory('option')` | Lowercase HTML `<option>` element factory. |
| `output` | `webcompy.elements._tags:output` | `output = ElementFactory('output')` | Lowercase HTML `<output>` element factory. |
| `p` | `webcompy.elements._tags:p` | `p = ElementFactory('p')` | Lowercase HTML `<p>` element factory. |
| `param` | `webcompy.elements._tags:param` | `param = ElementFactory('param')` | Lowercase HTML `<param>` element factory. |
| `picture` | `webcompy.elements._tags:picture` | `picture = ElementFactory('picture')` | Lowercase HTML `<picture>` element factory. |
| `portal` | `webcompy.elements._tags:portal` | `portal = ElementFactory('portal')` | Lowercase HTML `<portal>` element factory. |
| `pre` | `webcompy.elements._tags:pre` | `pre = ElementFactory('pre')` | Lowercase HTML `<pre>` element factory. |
| `progress` | `webcompy.elements._tags:progress` | `progress = ElementFactory('progress')` | Lowercase HTML `<progress>` element factory. |
| `q` | `webcompy.elements._tags:q` | `q = ElementFactory('q')` | Lowercase HTML `<q>` element factory. |
| `rp` | `webcompy.elements._tags:rp` | `rp = ElementFactory('rp')` | Lowercase HTML `<rp>` element factory. |
| `rt` | `webcompy.elements._tags:rt` | `rt = ElementFactory('rt')` | Lowercase HTML `<rt>` element factory. |
| `ruby` | `webcompy.elements._tags:ruby` | `ruby = ElementFactory('ruby')` | Lowercase HTML `<ruby>` element factory. |
| `s` | `webcompy.elements._tags:s` | `s = ElementFactory('s')` | Lowercase HTML `<s>` element factory. |
| `samp` | `webcompy.elements._tags:samp` | `samp = ElementFactory('samp')` | Lowercase HTML `<samp>` element factory. |
| `section` | `webcompy.elements._tags:section` | `section = ElementFactory('section')` | Lowercase HTML `<section>` element factory. |
| `select` | `webcompy.elements._tags:select` | `select = ElementFactory('select')` | Lowercase HTML `<select>` element factory. |
| `small` | `webcompy.elements._tags:small` | `small = ElementFactory('small')` | Lowercase HTML `<small>` element factory. |
| `source` | `webcompy.elements._tags:source` | `source = ElementFactory('source')` | Lowercase HTML `<source>` element factory. |
| `span` | `webcompy.elements._tags:span` | `span = ElementFactory('span')` | Lowercase HTML `<span>` element factory. |
| `strong` | `webcompy.elements._tags:strong` | `strong = ElementFactory('strong')` | Lowercase HTML `<strong>` element factory. |
| `sub` | `webcompy.elements._tags:sub` | `sub = ElementFactory('sub')` | Lowercase HTML `<sub>` element factory. |
| `summary` | `webcompy.elements._tags:summary` | `summary = ElementFactory('summary')` | Lowercase HTML `<summary>` element factory. |
| `sup` | `webcompy.elements._tags:sup` | `sup = ElementFactory('sup')` | Lowercase HTML `<sup>` element factory. |
| `svg` | `webcompy.elements._tags:svg` | `svg = ElementFactory('svg')` | SVG `<svg>` element factory. |
| `table` | `webcompy.elements._tags:table` | `table = ElementFactory('table')` | Lowercase HTML `<table>` element factory. |
| `tbody` | `webcompy.elements._tags:tbody` | `tbody = ElementFactory('tbody')` | Lowercase HTML `<tbody>` element factory. |
| `td` | `webcompy.elements._tags:td` | `td = ElementFactory('td')` | Lowercase HTML `<td>` element factory. |
| `textarea` | `webcompy.elements._tags:textarea` | `textarea = ElementFactory('textarea')` | Lowercase HTML `<textarea>` element factory. |
| `tfoot` | `webcompy.elements._tags:tfoot` | `tfoot = ElementFactory('tfoot')` | Lowercase HTML `<tfoot>` element factory. |
| `th` | `webcompy.elements._tags:th` | `th = ElementFactory('th')` | Lowercase HTML `<th>` element factory. |
| `thead` | `webcompy.elements._tags:thead` | `thead = ElementFactory('thead')` | Lowercase HTML `<thead>` element factory. |
| `time` | `webcompy.elements._tags:time` | `time = ElementFactory('time')` | Lowercase HTML `<time>` element factory. |
| `tr` | `webcompy.elements._tags:tr` | `tr = ElementFactory('tr')` | Lowercase HTML `<tr>` element factory. |
| `track` | `webcompy.elements._tags:track` | `track = ElementFactory('track')` | Lowercase HTML `<track>` element factory. |
| `u` | `webcompy.elements._tags:u` | `u = ElementFactory('u')` | Lowercase HTML `<u>` element factory. |
| `ul` | `webcompy.elements._tags:ul` | `ul = ElementFactory('ul')` | Lowercase HTML `<ul>` element factory. |
| `var` | `webcompy.elements._tags:var` | `var = ElementFactory('var')` | Lowercase HTML `<var>` element factory. |
| `video` | `webcompy.elements._tags:video` | `video = ElementFactory('video')` | Lowercase HTML `<video>` element factory. |
| `wbr` | `webcompy.elements._tags:wbr` | `wbr = ElementFactory('wbr')` | Lowercase HTML `<wbr>` element factory. |

## Raw Element Helpers

### break_line

```python
def break_line() -> NewLine
```

Key: `webcompy.elements.raw._factory:break_line` · Exports: `from webcompy.elements.raw import break_line`

Create a line break element.

**Returns:** A `NewLine` element rendering as a `<br>` node.

### create_element

```python
def create_element(
    tag_name: HtmlTags | str,
    /,
    attributes: Mapping[str | EventKey | DomNodeRefKey | PreserveChildrenKey, AttrValue | EventHandler | DomNodeRef | None],
    *children: ElementChildren,
) -> Element
```

Key: `webcompy.elements.raw._factory:create_element` · Exports: `from webcompy.elements.raw import create_element`

Create a reactive element of the given tag from an attribute mapping.

Attribute values accept reactive signals that keep the DOM attribute in sync, event keys from `event()` attach handlers, `noderef` captures the node in a `DomNodeRef`, and `preserve_children_key` preserves externally managed child DOM nodes during hydration.

**Args:**

- `tag_name`: HTML, SVG, or MathML tag name.
- `attributes`: Mapping of attribute names (plus `event()`, `noderef`, and `preserve_children_key` keys) to static, reactive, or `None` values.
- `*children`: Child elements, strings, or reactive values.

**Returns:** The configured `Element` node.

### DomNodeRefKey

```python
DomNodeRefKey = NewType('DomNodeRefKey', str)
```

Key: `webcompy.elements.raw._factory:DomNodeRefKey` · Exports: `from webcompy.elements.raw import DomNodeRefKey`

Attribute dictionary key type identifying a `DomNodeRef` binding.

### event

```python
def event(event_name: str) -> EventKey
```

Key: `webcompy.elements.raw._factory:event` · Exports: `from webcompy.elements.raw import event`

Return an attribute key binding an event handler for `event_name`.

Use the returned key in a `create_element` or uppercase tag factory attribute mapping with a callable value to attach a listener for the named DOM event, including custom hyphenated or namespaced events.

**Args:**

- `event_name`: DOM event name such as `click`, `input`, or `sl-change`.

**Returns:** Attribute key that routes the corresponding value as an event handler.

### EventKey

```python
EventKey = NewType('EventKey', str)
```

Key: `webcompy.elements.raw._factory:EventKey` · Exports: `from webcompy.elements.raw import EventKey`

Attribute dictionary key type identifying an event handler binding.

### noderef

```python
noderef = DomNodeRefKey(':ref')
```

Key: `webcompy.elements.raw._factory:noderef` · Exports: `from webcompy.elements.raw import noderef`

Attribute key marking a `DomNodeRef` value that captures the element's DOM node.

### preserve_children_key

```python
preserve_children_key = PreserveChildrenKey(':preserve_children')
```

Key: `webcompy.elements.raw._factory:preserve_children_key` · Exports: `from webcompy.elements.raw import preserve_children_key`

Attribute key toggling child DOM preservation during hydration when set to a `bool`.

### PreserveChildrenKey

```python
PreserveChildrenKey = NewType('PreserveChildrenKey', str)
```

Key: `webcompy.elements.raw._factory:PreserveChildrenKey` · Exports: `from webcompy.elements.raw import PreserveChildrenKey`

Attribute dictionary key type controlling child DOM preservation during hydration.

## Raw HTML Tag Factories

| Symbol | Key | Signature | Summary |
| --- | --- | --- | --- |
| `A` | `webcompy.elements.raw._tags:A` | `A = partial(create_element, 'a')` | HTML `<a>` element factory. |
| `ABBR` | `webcompy.elements.raw._tags:ABBR` | `ABBR = partial(create_element, 'abbr')` | HTML `<abbr>` element factory. |
| `ADDRESS` | `webcompy.elements.raw._tags:ADDRESS` | `ADDRESS = partial(create_element, 'address')` | HTML `<address>` element factory. |
| `AREA` | `webcompy.elements.raw._tags:AREA` | `AREA = partial(create_element, 'area')` | HTML `<area>` element factory. |
| `ARTICLE` | `webcompy.elements.raw._tags:ARTICLE` | `ARTICLE = partial(create_element, 'article')` | HTML `<article>` element factory. |
| `ASIDE` | `webcompy.elements.raw._tags:ASIDE` | `ASIDE = partial(create_element, 'aside')` | HTML `<aside>` element factory. |
| `AUDIO` | `webcompy.elements.raw._tags:AUDIO` | `AUDIO = partial(create_element, 'audio')` | HTML `<audio>` element factory. |
| `B` | `webcompy.elements.raw._tags:B` | `B = partial(create_element, 'b')` | HTML `<b>` element factory. |
| `BDI` | `webcompy.elements.raw._tags:BDI` | `BDI = partial(create_element, 'bdi')` | HTML `<bdi>` element factory. |
| `BDO` | `webcompy.elements.raw._tags:BDO` | `BDO = partial(create_element, 'bdo')` | HTML `<bdo>` element factory. |
| `BLOCKQUOTE` | `webcompy.elements.raw._tags:BLOCKQUOTE` | `BLOCKQUOTE = partial(create_element, 'blockquote')` | HTML `<blockquote>` element factory. |
| `BR` | `webcompy.elements.raw._tags:BR` | `BR = lambda: break_line()` | HTML `<br>` element factory. |
| `BUTTON` | `webcompy.elements.raw._tags:BUTTON` | `BUTTON = partial(create_element, 'button')` | HTML `<button>` element factory. |
| `CANVAS` | `webcompy.elements.raw._tags:CANVAS` | `CANVAS = partial(create_element, 'canvas')` | HTML `<canvas>` element factory. |
| `CAPTION` | `webcompy.elements.raw._tags:CAPTION` | `CAPTION = partial(create_element, 'caption')` | HTML `<caption>` element factory. |
| `CITE` | `webcompy.elements.raw._tags:CITE` | `CITE = partial(create_element, 'cite')` | HTML `<cite>` element factory. |
| `CODE` | `webcompy.elements.raw._tags:CODE` | `CODE = partial(create_element, 'code')` | HTML `<code>` element factory. |
| `COL` | `webcompy.elements.raw._tags:COL` | `COL = partial(create_element, 'col')` | HTML `<col>` element factory. |
| `COLGROUP` | `webcompy.elements.raw._tags:COLGROUP` | `COLGROUP = partial(create_element, 'colgroup')` | HTML `<colgroup>` element factory. |
| `DATA` | `webcompy.elements.raw._tags:DATA` | `DATA = partial(create_element, 'data')` | HTML `<data>` element factory. |
| `DATALIST` | `webcompy.elements.raw._tags:DATALIST` | `DATALIST = partial(create_element, 'datalist')` | HTML `<datalist>` element factory. |
| `DD` | `webcompy.elements.raw._tags:DD` | `DD = partial(create_element, 'dd')` | HTML `<dd>` element factory. |
| `DEL` | `webcompy.elements.raw._tags:DEL` | `DEL = partial(create_element, 'del')` | HTML `<del>` element factory. |
| `DETAILS` | `webcompy.elements.raw._tags:DETAILS` | `DETAILS = partial(create_element, 'details')` | HTML `<details>` element factory. |
| `DFN` | `webcompy.elements.raw._tags:DFN` | `DFN = partial(create_element, 'dfn')` | HTML `<dfn>` element factory. |
| `DIALOG` | `webcompy.elements.raw._tags:DIALOG` | `DIALOG = partial(create_element, 'dialog')` | HTML `<dialog>` element factory. |
| `DIV` | `webcompy.elements.raw._tags:DIV` | `DIV = partial(create_element, 'div')` | HTML `<div>` element factory. |
| `DL` | `webcompy.elements.raw._tags:DL` | `DL = partial(create_element, 'dl')` | HTML `<dl>` element factory. |
| `DT` | `webcompy.elements.raw._tags:DT` | `DT = partial(create_element, 'dt')` | HTML `<dt>` element factory. |
| `EM` | `webcompy.elements.raw._tags:EM` | `EM = partial(create_element, 'em')` | HTML `<em>` element factory. |
| `EMBED` | `webcompy.elements.raw._tags:EMBED` | `EMBED = partial(create_element, 'embed')` | HTML `<embed>` element factory. |
| `FIELDSET` | `webcompy.elements.raw._tags:FIELDSET` | `FIELDSET = partial(create_element, 'fieldset')` | HTML `<fieldset>` element factory. |
| `FIGCAPTION` | `webcompy.elements.raw._tags:FIGCAPTION` | `FIGCAPTION = partial(create_element, 'figcaption')` | HTML `<figcaption>` element factory. |
| `FIGURE` | `webcompy.elements.raw._tags:FIGURE` | `FIGURE = partial(create_element, 'figure')` | HTML `<figure>` element factory. |
| `FOOTER` | `webcompy.elements.raw._tags:FOOTER` | `FOOTER = partial(create_element, 'footer')` | HTML `<footer>` element factory. |
| `FORM` | `webcompy.elements.raw._tags:FORM` | `FORM = partial(create_element, 'form')` | HTML `<form>` element factory. |
| `H1` | `webcompy.elements.raw._tags:H1` | `H1 = partial(create_element, 'h1')` | HTML `<h1>` element factory. |
| `H2` | `webcompy.elements.raw._tags:H2` | `H2 = partial(create_element, 'h2')` | HTML `<h2>` element factory. |
| `H3` | `webcompy.elements.raw._tags:H3` | `H3 = partial(create_element, 'h3')` | HTML `<h3>` element factory. |
| `H4` | `webcompy.elements.raw._tags:H4` | `H4 = partial(create_element, 'h4')` | HTML `<h4>` element factory. |
| `H5` | `webcompy.elements.raw._tags:H5` | `H5 = partial(create_element, 'h5')` | HTML `<h5>` element factory. |
| `H6` | `webcompy.elements.raw._tags:H6` | `H6 = partial(create_element, 'h6')` | HTML `<h6>` element factory. |
| `HEADER` | `webcompy.elements.raw._tags:HEADER` | `HEADER = partial(create_element, 'header')` | HTML `<header>` element factory. |
| `HR` | `webcompy.elements.raw._tags:HR` | `HR = partial(create_element, 'hr')` | HTML `<hr>` element factory. |
| `I` | `webcompy.elements.raw._tags:I` | `I = partial(create_element, 'i')` | HTML `<i>` element factory. |
| `IFRAME` | `webcompy.elements.raw._tags:IFRAME` | `IFRAME = partial(create_element, 'iframe')` | HTML `<iframe>` element factory. |
| `IMG` | `webcompy.elements.raw._tags:IMG` | `IMG = partial(create_element, 'img')` | HTML `<img>` element factory. |
| `INPUT` | `webcompy.elements.raw._tags:INPUT` | `INPUT = partial(create_element, 'input')` | HTML `<input>` element factory. |
| `INS` | `webcompy.elements.raw._tags:INS` | `INS = partial(create_element, 'ins')` | HTML `<ins>` element factory. |
| `KBD` | `webcompy.elements.raw._tags:KBD` | `KBD = partial(create_element, 'kbd')` | HTML `<kbd>` element factory. |
| `LABEL` | `webcompy.elements.raw._tags:LABEL` | `LABEL = partial(create_element, 'label')` | HTML `<label>` element factory. |
| `LEGEND` | `webcompy.elements.raw._tags:LEGEND` | `LEGEND = partial(create_element, 'legend')` | HTML `<legend>` element factory. |
| `LI` | `webcompy.elements.raw._tags:LI` | `LI = partial(create_element, 'li')` | HTML `<li>` element factory. |
| `MAIN` | `webcompy.elements.raw._tags:MAIN` | `MAIN = partial(create_element, 'main')` | HTML `<main>` element factory. |
| `MAP` | `webcompy.elements.raw._tags:MAP` | `MAP = partial(create_element, 'map')` | HTML `<map>` element factory. |
| `MARK` | `webcompy.elements.raw._tags:MARK` | `MARK = partial(create_element, 'mark')` | HTML `<mark>` element factory. |
| `MATH` | `webcompy.elements.raw._tags:MATH` | `MATH = partial(create_element, 'math')` | MathML `<math>` element factory. |
| `MENU` | `webcompy.elements.raw._tags:MENU` | `MENU = partial(create_element, 'menu')` | HTML `<menu>` element factory. |
| `METER` | `webcompy.elements.raw._tags:METER` | `METER = partial(create_element, 'meter')` | HTML `<meter>` element factory. |
| `NAV` | `webcompy.elements.raw._tags:NAV` | `NAV = partial(create_element, 'nav')` | HTML `<nav>` element factory. |
| `OBJECT` | `webcompy.elements.raw._tags:OBJECT` | `OBJECT = partial(create_element, 'object')` | HTML `<object>` element factory. |
| `OL` | `webcompy.elements.raw._tags:OL` | `OL = partial(create_element, 'ol')` | HTML `<ol>` element factory. |
| `OPTGROUP` | `webcompy.elements.raw._tags:OPTGROUP` | `OPTGROUP = partial(create_element, 'optgroup')` | HTML `<optgroup>` element factory. |
| `OPTION` | `webcompy.elements.raw._tags:OPTION` | `OPTION = partial(create_element, 'option')` | HTML `<option>` element factory. |
| `OUTPUT` | `webcompy.elements.raw._tags:OUTPUT` | `OUTPUT = partial(create_element, 'output')` | HTML `<output>` element factory. |
| `P` | `webcompy.elements.raw._tags:P` | `P = partial(create_element, 'p')` | HTML `<p>` element factory. |
| `PARAM` | `webcompy.elements.raw._tags:PARAM` | `PARAM = partial(create_element, 'param')` | HTML `<param>` element factory. |
| `PICTURE` | `webcompy.elements.raw._tags:PICTURE` | `PICTURE = partial(create_element, 'picture')` | HTML `<picture>` element factory. |
| `PORTAL` | `webcompy.elements.raw._tags:PORTAL` | `PORTAL = partial(create_element, 'portal')` | HTML `<portal>` element factory. |
| `PRE` | `webcompy.elements.raw._tags:PRE` | `PRE = partial(create_element, 'pre')` | HTML `<pre>` element factory. |
| `PROGRESS` | `webcompy.elements.raw._tags:PROGRESS` | `PROGRESS = partial(create_element, 'progress')` | HTML `<progress>` element factory. |
| `Q` | `webcompy.elements.raw._tags:Q` | `Q = partial(create_element, 'q')` | HTML `<q>` element factory. |
| `RP` | `webcompy.elements.raw._tags:RP` | `RP = partial(create_element, 'rp')` | HTML `<rp>` element factory. |
| `RT` | `webcompy.elements.raw._tags:RT` | `RT = partial(create_element, 'rt')` | HTML `<rt>` element factory. |
| `RUBY` | `webcompy.elements.raw._tags:RUBY` | `RUBY = partial(create_element, 'ruby')` | HTML `<ruby>` element factory. |
| `S` | `webcompy.elements.raw._tags:S` | `S = partial(create_element, 's')` | HTML `<s>` element factory. |
| `SAMP` | `webcompy.elements.raw._tags:SAMP` | `SAMP = partial(create_element, 'samp')` | HTML `<samp>` element factory. |
| `SECTION` | `webcompy.elements.raw._tags:SECTION` | `SECTION = partial(create_element, 'section')` | HTML `<section>` element factory. |
| `SELECT` | `webcompy.elements.raw._tags:SELECT` | `SELECT = partial(create_element, 'select')` | HTML `<select>` element factory. |
| `SMALL` | `webcompy.elements.raw._tags:SMALL` | `SMALL = partial(create_element, 'small')` | HTML `<small>` element factory. |
| `SOURCE` | `webcompy.elements.raw._tags:SOURCE` | `SOURCE = partial(create_element, 'source')` | HTML `<source>` element factory. |
| `SPAN` | `webcompy.elements.raw._tags:SPAN` | `SPAN = partial(create_element, 'span')` | HTML `<span>` element factory. |
| `STRONG` | `webcompy.elements.raw._tags:STRONG` | `STRONG = partial(create_element, 'strong')` | HTML `<strong>` element factory. |
| `SUB` | `webcompy.elements.raw._tags:SUB` | `SUB = partial(create_element, 'sub')` | HTML `<sub>` element factory. |
| `SUMMARY` | `webcompy.elements.raw._tags:SUMMARY` | `SUMMARY = partial(create_element, 'summary')` | HTML `<summary>` element factory. |
| `SUP` | `webcompy.elements.raw._tags:SUP` | `SUP = partial(create_element, 'sup')` | HTML `<sup>` element factory. |
| `SVG` | `webcompy.elements.raw._tags:SVG` | `SVG = partial(create_element, 'svg')` | SVG `<svg>` element factory. |
| `TABLE` | `webcompy.elements.raw._tags:TABLE` | `TABLE = partial(create_element, 'table')` | HTML `<table>` element factory. |
| `TBODY` | `webcompy.elements.raw._tags:TBODY` | `TBODY = partial(create_element, 'tbody')` | HTML `<tbody>` element factory. |
| `TD` | `webcompy.elements.raw._tags:TD` | `TD = partial(create_element, 'td')` | HTML `<td>` element factory. |
| `TEXTAREA` | `webcompy.elements.raw._tags:TEXTAREA` | `TEXTAREA = partial(create_element, 'textarea')` | HTML `<textarea>` element factory. |
| `TFOOT` | `webcompy.elements.raw._tags:TFOOT` | `TFOOT = partial(create_element, 'tfoot')` | HTML `<tfoot>` element factory. |
| `TH` | `webcompy.elements.raw._tags:TH` | `TH = partial(create_element, 'th')` | HTML `<th>` element factory. |
| `THEAD` | `webcompy.elements.raw._tags:THEAD` | `THEAD = partial(create_element, 'thead')` | HTML `<thead>` element factory. |
| `TIME` | `webcompy.elements.raw._tags:TIME` | `TIME = partial(create_element, 'time')` | HTML `<time>` element factory. |
| `TR` | `webcompy.elements.raw._tags:TR` | `TR = partial(create_element, 'tr')` | HTML `<tr>` element factory. |
| `TRACK` | `webcompy.elements.raw._tags:TRACK` | `TRACK = partial(create_element, 'track')` | HTML `<track>` element factory. |
| `U` | `webcompy.elements.raw._tags:U` | `U = partial(create_element, 'u')` | HTML `<u>` element factory. |
| `UL` | `webcompy.elements.raw._tags:UL` | `UL = partial(create_element, 'ul')` | HTML `<ul>` element factory. |
| `VAR` | `webcompy.elements.raw._tags:VAR` | `VAR = partial(create_element, 'var')` | HTML `<var>` element factory. |
| `VIDEO` | `webcompy.elements.raw._tags:VIDEO` | `VIDEO = partial(create_element, 'video')` | HTML `<video>` element factory. |
| `WBR` | `webcompy.elements.raw._tags:WBR` | `WBR = partial(create_element, 'wbr')` | HTML `<wbr>` element factory. |

<!-- generated:end -->

## Next steps

<!-- author:start:see-also -->
- Core guides: [Elements & Events](/documents/basic/elements-and-events), [Reactive View](/documents/basic/reactive-view), and [Routing](/documents/basic/routing).
- Advanced guides: [Programmatic & Low-Level Elements](/documents/advanced/programmatic-elements), [Routing Deep Dive](/documents/advanced/routing-deep-dive), [Dependency Injection Deep Dive](/documents/advanced/dependency-injection-deep-dive), [Transition](/documents/advanced/transition), [Teleport](/documents/advanced/teleport), and [Async Rendering & Boundaries](/documents/advanced/async-rendering-and-boundaries).
<!-- author:end:see-also -->
