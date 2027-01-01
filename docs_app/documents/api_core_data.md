---
title: Data, Forms & i18n API
description: API reference for webcompy.ajax, webcompy.aio, webcompy.forms, webcompy.storage, webcompy.events, webcompy.resources, webcompy.realtime, and webcompy.i18n.
---

# Data, Forms & i18n API

<!-- author:start:intro -->
API reference for data-layer modules: HTTP fetching (`webcompy.ajax`), async helpers and streams (`webcompy.aio`), embedded resources (`webcompy.resources`), forms and validators (`webcompy.forms`), browser storage (`webcompy.storage`), document events (`webcompy.events`), typed realtime (`webcompy.realtime`), Web Workers (`webcompy.worker`), and internationalization (`webcompy.i18n`).
<!-- author:end:intro -->

<!-- generated:start -->

## HTTP, Async & Resources

### AsyncResult

```python
class AsyncResult(Generic[T]):
    def __init__(
        self,
        func: Callable[[], Coroutine[Any, Any, T]],
        default: T | None = _MISSING,
    ) -> None
```

Key: `webcompy.aio._async_result:AsyncResult` · Exports: `from webcompy.aio import AsyncResult`

Reactive holder exposing the state and outcome of an async operation.

The operation function is not launched automatically: call `refetch` to run it. `state`, `data`, and `error` are signals tracking the outcome, and `is_pending`, `is_loading`, `is_success`, and `is_error` are `Computed[bool]` conveniences derived from `state`.

**Args:**

- `func`: Zero-argument coroutine factory producing the value.
- `default`: Initial value of `data` before the first successful run.

**Attributes:**

- `state`: `Signal[AsyncState]` holding the current lifecycle state.
- `data`: `Signal[T | None]` holding the latest successfully produced value, or `None` before the first success.
- `error`: `Signal[Exception | None]` holding the exception from the last failed run, or `None` after a success.
- `is_pending`: `Computed[bool]` — true while no run has started.
- `is_loading`: `Computed[bool]` — true while a run is in flight.
- `is_success`: `Computed[bool]` — true when the last run succeeded.
- `is_error`: `Computed[bool]` — true when the last run failed.

#### Members

**`data`** (property)

```python
@property
def data(self) -> Signal[T | None]
```

The latest successfully produced value.

**Returns:** A signal holding the value, or `None` before the first success.

**`error`** (property)

```python
@property
def error(self) -> Signal[Exception | None]
```

The exception from the last failed run.

**Returns:** A signal holding the exception, or `None` when the last run succeeded.

**`refetch`** (method)

```python
def refetch(self, *_: Any) -> None
```

Run the operation function and move `state` to `LOADING`.

**Args:**

- `*_`: Any positional arguments are ignored; the signature accepts them so this method can be wired directly to signal-driven callback sites.

**`state`** (property)

```python
@property
def state(self) -> Signal[AsyncState]
```

The current `AsyncState`.

**Returns:** A signal holding the current lifecycle state.

### AsyncState

```python
class AsyncState(Enum)
```

Key: `webcompy.aio._async_result:AsyncState` · Exports: `from webcompy.aio import AsyncState`

Lifecycle stages of an `AsyncResult`.

`PENDING` before the first run, `LOADING` while running, and `SUCCESS` or `ERROR` after the operation settles.

### AsyncWrapper

```python
class AsyncWrapper(Generic[T]):
    def __init__(
        self,
        resolver: Callable[[T], Any] | None = None,
        error: Callable[[Exception], Any] | None = _log_error,
    ) -> None
```

Key: `webcompy.aio._aio:AsyncWrapper` · Exports: `from webcompy.aio import AsyncWrapper`

Wrap an async callable to run fire-and-forget when invoked.

Calling the wrapped callable schedules the produced coroutine through `aio_run` and resolves it through the configured callbacks.

**Args:**

- `resolver`: Called with the resolved value on success.
- `error`: Called with the exception on failure. Defaults to logging the error.

**Attributes:**

- `resolver`: Success callback invoked with the resolved value, or `None` when no callback was supplied.
- `error`: Failure callback invoked with the raised exception.

### from_json

```python
def from_json(
    cls: type[T],
    data: Any,
    *,
    strict: bool = False,
    meta: Mapping[str, str] | None = None,
) -> T
```

Key: `webcompy.ajax._serde:from_json` · Exports: `from webcompy.ajax import from_json`

Deserialize `data` into an instance of the annotated type `cls`.

Converts plain JSON values into dataclass, enum, container, and scalar types declared by the target's annotations. `meta` carries transfer metadata (e.g. custom type tags) applied to `data` before conversion.

**Args:**

- `cls`: Target type, typically a dataclass.
- `data`: JSON-parsed value to convert.
- `strict`: When `True`, reject unknown fields instead of ignoring them.
- `meta`: Optional transfer metadata mapping applied to `data` beforehand.

**Returns:** An instance of `cls` produced from `data`.

### HttpClient

```python
class HttpClient
```

Key: `webcompy.ajax._fetch:HttpClient` · Exports: `from webcompy.ajax import HttpClient`

Static HTTP client whose requests are routed through the `FetchPort`.

All operations are classmethods returning a `Response`, or a typed value when `response_type` is given.

#### Members

**`delete`** (async_method)

```python
@classmethod
async def delete(
    cls,
    url: str,
    headers: dict[str, str] | None = None,
    query_params: dict[str, str] | None = None,
    json: dict[str, Any] | None = None,
    body_data: str | bytes | None = None,
    form_data: dict[str, str | bytes] | None = None,
    form_element: DomNodeRef | None = None,
    *,
    response_type: type[T] | None = None,
) -> Response | T
```

Send a DELETE request.

**Args:**

- `url`: Request URL.
- `headers`: Request headers as a `{name: value}` mapping.
- `query_params`: Query parameters appended to the URL.
- `json`: JSON object serialized as the request body.
- `body_data`: Raw `str` or `bytes` request body.
- `form_data`: Multipart form fields encoded and sent through the fetch port.
- `form_element`: A form DOM node whose fields are submitted (browser only).
- `response_type`: When given, deserialize the JSON response body as this type instead of returning a `Response`.

**Returns:** The `Response`, or the typed value when `response_type` is given.

**`get`** (async_method)

```python
@classmethod
async def get(
    cls,
    url: str,
    query_params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    *,
    response_type: type[T] | None = None,
) -> Response | T
```

Send a GET request.

**Args:**

- `url`: Request URL.
- `query_params`: Query parameters appended to the URL.
- `headers`: Request headers as a `{name: value}` mapping.
- `response_type`: When given, deserialize the JSON response body as this type instead of returning a `Response`.

**Returns:** The `Response`, or the typed value when `response_type` is given.

**`head`** (async_method)

```python
@classmethod
async def head(
    cls,
    url: str,
    query_params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    *,
    response_type: type[T] | None = None,
) -> Response | T
```

Send a HEAD request.

**Args:**

- `url`: Request URL.
- `query_params`: Query parameters appended to the URL.
- `headers`: Request headers as a `{name: value}` mapping.
- `response_type`: When given, deserialize the JSON response body as this type instead of returning a `Response`.

**Returns:** The `Response`, or the typed value when `response_type` is given.

**`options`** (async_method)

```python
@classmethod
async def options(
    cls,
    url: str,
    query_params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
    *,
    response_type: type[T] | None = None,
) -> Response | T
```

Send an OPTIONS request.

**Args:**

- `url`: Request URL.
- `query_params`: Query parameters appended to the URL.
- `headers`: Request headers as a `{name: value}` mapping.
- `response_type`: When given, deserialize the JSON response body as this type instead of returning a `Response`.

**Returns:** The `Response`, or the typed value when `response_type` is given.

**`patch`** (async_method)

```python
@classmethod
async def patch(
    cls,
    url: str,
    headers: dict[str, str] | None = None,
    query_params: dict[str, str] | None = None,
    json: dict[str, Any] | None = None,
    body_data: str | bytes | None = None,
    form_data: dict[str, str | bytes] | None = None,
    form_element: DomNodeRef | None = None,
    *,
    response_type: type[T] | None = None,
) -> Response | T
```

Send a PATCH request.

**Args:**

- `url`: Request URL.
- `headers`: Request headers as a `{name: value}` mapping.
- `query_params`: Query parameters appended to the URL.
- `json`: JSON object serialized as the request body.
- `body_data`: Raw `str` or `bytes` request body.
- `form_data`: Multipart form fields encoded and sent through the fetch port.
- `form_element`: A form DOM node whose fields are submitted (browser only).
- `response_type`: When given, deserialize the JSON response body as this type instead of returning a `Response`.

**Returns:** The `Response`, or the typed value when `response_type` is given.

**`post`** (async_method)

```python
@classmethod
async def post(
    cls,
    url: str,
    headers: dict[str, str] | None = None,
    query_params: dict[str, str] | None = None,
    json: dict[str, Any] | None = None,
    body_data: str | bytes | None = None,
    form_data: dict[str, str | bytes] | None = None,
    form_element: DomNodeRef | None = None,
    *,
    response_type: type[T] | None = None,
) -> Response | T
```

Send a POST request.

**Args:**

- `url`: Request URL.
- `headers`: Request headers as a `{name: value}` mapping.
- `query_params`: Query parameters appended to the URL.
- `json`: JSON object serialized as the request body.
- `body_data`: Raw `str` or `bytes` request body.
- `form_data`: Multipart form fields encoded and sent through the fetch port.
- `form_element`: A form DOM node whose fields are submitted (browser only).
- `response_type`: When given, deserialize the JSON response body as this type instead of returning a `Response`.

**Returns:** The `Response`, or the typed value when `response_type` is given.

**`put`** (async_method)

```python
@classmethod
async def put(
    cls,
    url: str,
    headers: dict[str, str] | None = None,
    query_params: dict[str, str] | None = None,
    json: dict[str, Any] | None = None,
    body_data: str | bytes | None = None,
    form_data: dict[str, str | bytes] | None = None,
    form_element: DomNodeRef | None = None,
    *,
    response_type: type[T] | None = None,
) -> Response | T
```

Send a PUT request.

**Args:**

- `url`: Request URL.
- `headers`: Request headers as a `{name: value}` mapping.
- `query_params`: Query parameters appended to the URL.
- `json`: JSON object serialized as the request body.
- `body_data`: Raw `str` or `bytes` request body.
- `form_data`: Multipart form fields encoded and sent through the fetch port.
- `form_element`: A form DOM node whose fields are submitted (browser only).
- `response_type`: When given, deserialize the JSON response body as this type instead of returning a `Response`.

**Returns:** The `Response`, or the typed value when `response_type` is given.

**`request`** (async_method)

```python
@classmethod
async def request(
    cls,
    method: Literal['GET', 'OPTIONS', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE'],
    url: str,
    headers: dict[str, str] | None = None,
    query_params: dict[str, str] | None = None,
    json: dict[str, Any] | None = None,
    body_data: str | bytes | None = None,
    form_data: dict[str, str | bytes] | None = None,
    form_element: DomNodeRef | None = None,
) -> Response
```

Send a raw HTTP request and return the response.

**Args:**

- `method`: HTTP method to use.
- `url`: Request URL.
- `headers`: Request headers as a `{name: value}` mapping. An explicit `Content-Type` always wins over the auto-generated value.
- `query_params`: Query parameters appended to the URL.
- `json`: JSON object serialized as the request body.
- `body_data`: Raw `str` or `bytes` request body.
- `form_data`: Multipart form fields encoded and sent through the fetch port. The body is always encoded with an auto-generated boundary; an explicit `multipart/form-data; boundary=...` header is passed through unchanged and therefore does not match the encoded body. Callers that need a custom boundary must build the body themselves and send it via `body_data`.
- `form_element`: A form DOM node whose fields are submitted (browser only).

**Returns:** The parsed `Response`.

**Raises:**

- `WebComPyHttpClientException`: If the request cannot be dispatched.

### load_bytes

```python
async def load_bytes(source: str | Path) -> bytes
```

Key: `webcompy.resources:load_bytes` · Exports: `from webcompy import load_bytes`

Load a binary resource from the app package.

Resolves `source` relative to the application package root and delegates to the active `ResourcePort`.

**Args:**

- `source`: Resource path as a string or relative `Path`; absolute paths and `..` segments are rejected.

**Returns:** The raw bytes of the resource.

**Raises:**

- `WebComPyException`: If `source` is absolute, contains `..`, has an unsupported type, or no `ResourcePort` is available in the current DI scope.

### load_text

```python
async def load_text(source: str | Path) -> str
```

Key: `webcompy.resources:load_text` · Exports: `from webcompy import load_text`

Load a text resource from the app package.

Resolves `source` relative to the application package root and delegates to the active `ResourcePort`.

**Args:**

- `source`: Resource path as a string or relative `Path`; absolute paths and `..` segments are rejected.

**Returns:** The decoded text content of the resource.

**Raises:**

- `WebComPyException`: If `source` is absolute, contains `..`, has an unsupported type, or no `ResourcePort` is available in the current DI scope.

### resolve_async

```python
def resolve_async(
    coroutine: Coroutine[Any, Any, T],
    on_done: Callable[[T], Any] | None = None,
    on_error: Callable[[Exception], Any] | None = _log_error,
)
```

Key: `webcompy.aio._aio:resolve_async` · Exports: `from webcompy.aio import resolve_async`

Schedule a coroutine and invoke callbacks when it settles.

**Args:**

- `coroutine`: Coroutine to run.
- `on_done`: Called with the resolved value when the coroutine succeeds.
- `on_error`: Called with the exception when the coroutine fails. Defaults to logging the error.

### resolve_static_asset_url

```python
def resolve_static_asset_url(path: str) -> str
```

Key: `webcompy.resources:resolve_static_asset_url` · Exports: `from webcompy import resolve_static_asset_url`, `from webcompy.app import resolve_static_asset_url`

Resolve a static asset path to its content-hashed serving URL when available.

Consults the active render context's `base_url` and the DI-provided `STATIC_ASSET_MANIFEST_KEY` mapping (populated during SSR and hydrated from `#wc-manifest` in the browser). External URIs, protocol-relative URLs, `data:` URIs, and fragment-only references are returned unchanged.

**Args:**

- `path`: Logical static asset path (for example `"/styles/site.css"` or `"styles/site.css"`), optionally with query/fragment suffixes.

**Returns:** Resolved URL pointing to the content-hashed asset path when present in the manifest, otherwise normalized relative to `base_url`.

### Response

```python
class Response:
    def __init__(
        self,
        text: str,
        headers: dict[str, str],
        status_code: int,
        reason: str,
        ok: bool,
        content: bytes = b'',
    ) -> None
```

Key: `webcompy.ajax._fetch:Response` · Exports: `from webcompy.ajax import Response`

An HTTP response returned by `HttpClient`.

**Args:**

- `text`: Response body as decoded text.
- `headers`: Response headers as a `{name: value}` mapping.
- `status_code`: HTTP status code.
- `reason`: Human-readable HTTP status text.
- `ok`: Whether the status code is in the success range.
- `content`: Raw response body bytes.

**Attributes:**

- `text`: Response body as decoded text.
- `headers`: Response headers as a `{name: value}` mapping.
- `status_code`: HTTP status code.
- `ok`: Whether the status code is in the success range.
- `content`: Raw response body bytes.

#### Members

**`content`** (property)

```python
@property
def content(self) -> bytes
```

The raw response body bytes.

**Returns:** The raw response payload as bytes.

**`headers`** (property)

```python
@property
def headers(self)
```

The response headers.

**Returns:** A `{name: value}` mapping of the response headers.

**`json`** (method)

```python
def json(self, **kwargs: Any) -> dict[str, Any]
```

Parse the response body as a JSON object.

**Args:**

- `**kwargs`: Keyword arguments forwarded to `json.loads`.

**Returns:** The parsed JSON value.

**`ok`** (property)

```python
@property
def ok(self)
```

Whether the status code is in the success range.

**Returns:** `True` when the HTTP status code is in the success range.

**`raise_for_status`** (method)

```python
def raise_for_status(self)
```

Raise an error when the response has a non-success status.

**Raises:**

- `WebComPyHttpClientException`: When `ok` is `False`.

**`status_code`** (property)

```python
@property
def status_code(self)
```

The HTTP status code.

**Returns:** The integer HTTP status code.

**`text`** (property)

```python
@property
def text(self)
```

The response body text.

**Returns:** The response body as decoded text.

### sleep

```python
async def sleep(delay: float) -> None
```

Key: `webcompy.aio._utils:sleep` · Exports: `from webcompy.aio import sleep`

Coroutine that completes after a given time (in seconds).

**Args:**

- `delay`: seconds to wait.

### StreamAsyncIterator

```python
class StreamAsyncIterator(Generic[T]):
    def __init__(self, generator: AsyncGenerator[T, None], dispose: Callable[[], None]) -> None
```

Key: `webcompy.aio._stream:StreamAsyncIterator` · Exports: `from webcompy.aio import StreamAsyncIterator`

An async iterator that disposes its generator source on close.

**Args:**

- `generator`: Async generator yielding the iterator's items.
- `dispose`: Cleanup callback invoked exactly once, when the iterator is closed or garbage collected.

#### Members

**`aclose`** (async_method)

```python
async def aclose(self) -> None
```

Dispose the source generator and close the iterator.

### StreamListResult

```python
class StreamListResult(Generic[T]):
    def __init__(self) -> None
```

Key: `webcompy.aio._stream:StreamListResult` · Exports: `from webcompy.aio import StreamListResult`

Signals tracking the accumulated items of a consumed source.

**Attributes:**

- `items`: Reactive list that grows as items arrive from the source.
- `error`: Signal holding the exception that terminated the source, or `None`.
- `finished`: Signal that becomes `True` when the source is exhausted (or failed).

#### Members

**`aclose`** (async_method)

```python
async def aclose(self) -> None
```

Cancel consumption of the source and detach the stream handle.

**`error`** (property)

```python
@property
def error(self) -> Signal[Exception | None]
```

The exception that terminated the source, if any.

**Returns:** A signal holding the exception, or `None`.

**`finished`** (property)

```python
@property
def finished(self) -> Signal[bool]
```

Whether the source finished successfully.

**Returns:** A signal that becomes `True` when the source is exhausted.

**`items`** (property)

```python
@property
def items(self) -> ReactiveList[T]
```

The items accumulated from the source so far.

**Returns:** A reactive list that grows as items arrive.

### StreamResult

```python
class StreamResult(Generic[T]):
    def __init__(self, initial: T) -> None
```

Key: `webcompy.aio._stream:StreamResult` · Exports: `from webcompy.aio import StreamResult`

Signals tracking the latest item of a consumed source.

**Args:**

- `initial`: Initial value of the `value` signal.

**Attributes:**

- `value`: Signal holding the latest item emitted by the source.
- `error`: Signal holding the exception that terminated the source, or `None`.
- `finished`: Signal that becomes `True` when the source is exhausted (or failed).

#### Members

**`aclose`** (async_method)

```python
async def aclose(self) -> None
```

Cancel consumption of the source and detach the stream handle.

**`error`** (property)

```python
@property
def error(self) -> Signal[Exception | None]
```

The exception that terminated the source, if any.

**Returns:** A signal holding the exception, or `None`.

**`finished`** (property)

```python
@property
def finished(self) -> Signal[bool]
```

Whether the source finished successfully.

**Returns:** A signal that becomes `True` when the source is exhausted.

**`value`** (property)

```python
@property
def value(self) -> Signal[T]
```

The latest item emitted by the source.

**Returns:** A signal holding the latest item.

### to_async_iter

```python
def to_async_iter(
    sig: Signal[T],
    *,
    emit_initial: bool = False,
    maxlen: int | None = None,
) -> StreamAsyncIterator[T]
```

Key: `webcompy.aio._stream:to_async_iter` · Exports: `from webcompy.aio import to_async_iter`

Convert the updates of a signal into an async iterator.

Yields each new value of `sig` as an occurrence. Queueing is drop-oldest: while the consumer falls behind, older values are dropped so the next yield is always the newest available value. The iterator stops when closed or when the surrounding component is destroyed.

**Args:**

- `sig`: The signal whose updated values are yielded.
- `emit_initial`: When `True`, yield the current value first.
- `maxlen`: Optional bound on the queue of pending values.

**Returns:** A `StreamAsyncIterator` yielding the signal's updated values.

### to_reactive_list

```python
def to_reactive_list(
    source: AsyncIterable[T] | Iterable[T],
    *,
    maxlen: int | None = None,
) -> StreamListResult[T]
```

Key: `webcompy.aio._stream:to_reactive_list` · Exports: `from webcompy.aio import to_reactive_list`

Append the items of an async or sync iterable to a reactive list.

Consumption starts immediately. Items are appended to `items` in arrival order until the source finishes; call `aclose()` to stop consuming.

**Args:**

- `source`: Async or sync iterable whose items are collected.
- `maxlen`: When given, drop the oldest items so the list never grows beyond this length.

**Returns:** A `StreamListResult` exposing the accumulated items.

### to_signal

```python
def to_signal(source: AsyncIterable[T] | Iterable[T], initial: T) -> StreamResult[T]
```

Key: `webcompy.aio._stream:to_signal` · Exports: `from webcompy.aio import to_signal`

Track the latest item of an async or sync iterable in a signal.

Consumption starts immediately. Update the returned `StreamResult`: `value` follows each emitted item, `error` records the terminating exception, and `finished` marks exhaustion. Call `aclose()` to stop consuming.

**Args:**

- `source`: Async or sync iterable whose items are tracked.
- `initial`: Initial value of the `value` signal.

**Returns:** A `StreamResult` exposing the tracked signals.

### TypedResponseError

```python
class TypedResponseError(Exception)
```

Key: `webcompy.ajax._serde:TypedResponseError` · Exports: `from webcompy.ajax import TypedResponseError`

Raised when a response body cannot be converted to the requested schema.

### WebComPyHttpClientException

```python
class WebComPyHttpClientException(WebComPyException)
```

Key: `webcompy.ajax._fetch:WebComPyHttpClientException` · Exports: `from webcompy.ajax import WebComPyHttpClientException`

Raised when an HTTP request fails or a response status is not OK.

## Forms & Validation

### email

```python
def email(message: str = 'Invalid email address') -> Validator[Any]
```

Key: `webcompy.forms._validators:email` · Exports: `from webcompy.forms import email`

Build a validator for email addresses.

Uses a simple pattern that requires a `user@domain.tld` shape.

**Args:**

- `message`: Error message returned for non-matching values.

**Returns:** A `Validator` rejecting values that do not look like email addresses.

### Field

```python
class Field(Generic[T]):
    def __init__(
        self,
        signal: Signal[T],
        validators: Iterable[Validator[T]] = (),
        name: str | None = None,
    ) -> None
```

Key: `webcompy.forms._field:Field` · Exports: `from webcompy.forms import Field`

Reactive form state bound to a single `Signal` value.

Tracks the value, touched/dirty flags, and validation errors as signals so form UI reacts to changes. `errors` is a `Computed` list produced by running the validators on each read, and `valid` and `invalid` are computed booleans derived from it.

**Args:**

- `signal`: Reactive value the field wraps.
- `validators`: Iterable of `Validator` callables run on read.
- `name`: Optional field name, exposed for form aggregation.

**Attributes:**

- `name`: Field name used for form aggregation, or `None`.
- `value`: The wrapped `Signal[T]` holding the current value.
- `touched`: `Signal[bool]` — set to true on the field's `blur` event when bound through `:bind`.
- `dirty`: `Signal[bool]` — set to true on each user-input write-back attempt through `:bind`, including unparseable or empty numeric edits that record a transient parse error without mutating `value`.
- `errors`: `Computed[list[str]]` — validation messages produced by running the validators on the current value, merged with any transient parse error recorded on the field.
- `valid`: `Computed[bool]` — true when `errors` is empty.
- `invalid`: `Computed[bool]` — negation of `valid`.

#### Members

**`reset`** (method)

```python
def reset(self) -> None
```

Reset the value to the initial value and clear interaction state.

### Form

```python
class Form:
    def __init__(self, fields: dict[str, Field[Any]]) -> None
```

Key: `webcompy.forms._form:Form` · Exports: `from webcompy.forms import Form`

Reactive aggregation of named `Field` instances.

Derives computed `valid`/`invalid`/`touched`/`dirty` state from the member fields. `submit()` builds an event handler that validates the form, runs an async-capable handler with the current values, and records submission state in `submitting` and `submit_error`.

**Args:**

- `fields`: `Field` instances keyed by name.

**Attributes:**

- `fields`: Member `Field` instances keyed by name.
- `valid`: `Computed[bool]` — true when every member field is valid.
- `invalid`: `Computed[bool]` — negation of `valid`.
- `touched`: `Computed[bool]` — true when any member field is touched.
- `dirty`: `Computed[bool]` — true when any member field is dirty.
- `submitting`: `Signal[bool]` — true while an async submit handler is running.
- `submit_error`: `Signal` holding the exception raised by the last failed submission, or `None`.

#### Members

**`reset`** (method)

```python
def reset(self) -> None
```

Reset every member field to its initial state.

**`submit`** (method)

```python
def submit(self, handler: Callable[[dict[str, Any]], Any]) -> Callable[[DOMEvent], None]
```

Build a submit event handler that validates and runs `handler`.

**Args:**

- `handler`: Callable receiving the field values dict. May be synchronous or async.

**Returns:** A `DOMEvent` handler suitable for a form `submit` event.

**`touch_all`** (method)

```python
def touch_all(self) -> None
```

Mark every member field as touched.

**`values`** (method)

```python
def values(self) -> dict[str, Any]
```

Return a snapshot of the values of all member fields.

**Returns:** Dict mapping field names to their current values.

### max_length

```python
def max_length(n: int, message: str | None = None) -> Validator[Any]
```

Key: `webcompy.forms._validators:max_length` · Exports: `from webcompy.forms import max_length`

Build a validator requiring values of length at most `n`.

**Args:**

- `n`: Maximum acceptable length.
- `message`: Error message returned for longer values. Defaults to a message derived from `n`.

**Returns:** A `Validator` returning the message when `len(value) > n`.

### max_value

```python
def max_value(n: float, message: str | None = None) -> Validator[Any]
```

Key: `webcompy.forms._validators:max_value` · Exports: `from webcompy.forms import max_value`

Build a validator requiring values of at most `n`.

**Args:**

- `n`: Maximum acceptable value.
- `message`: Error message returned for larger values. Defaults to a message derived from `n`.

**Returns:** A `Validator` returning the message when `value > n`.

### min_length

```python
def min_length(n: int, message: str | None = None) -> Validator[Any]
```

Key: `webcompy.forms._validators:min_length` · Exports: `from webcompy.forms import min_length`

Build a validator requiring values of length at least `n`.

**Args:**

- `n`: Minimum acceptable length.
- `message`: Error message returned for shorter values. Defaults to a message derived from `n`.

**Returns:** A `Validator` returning the message when `len(value) < n`.

### min_value

```python
def min_value(n: float, message: str | None = None) -> Validator[Any]
```

Key: `webcompy.forms._validators:min_value` · Exports: `from webcompy.forms import min_value`

Build a validator requiring values of at least `n`.

**Args:**

- `n`: Minimum acceptable value.
- `message`: Error message returned for smaller values. Defaults to a message derived from `n`.

**Returns:** A `Validator` returning the message when `value < n`.

### pattern

```python
def pattern(regex: str, message: str = 'Invalid format') -> Validator[Any]
```

Key: `webcompy.forms._validators:pattern` · Exports: `from webcompy.forms import pattern`

Build a validator requiring string values to match a regex.

**Args:**

- `regex`: Regular expression searched against the value.
- `message`: Error message returned when the value does not match.

**Returns:** A `Validator` returning the message when `regex` does not match the value.

### required

```python
def required(message: str = 'This field is required') -> Validator[Any]
```

Key: `webcompy.forms._validators:required` · Exports: `from webcompy.forms import required`

Build a validator rejecting `None`, `False`, and blank strings.

Falsy but listed values such as `0` or `[]` pass validation; only `None`, `False`, and strings that are empty or whitespace fail.

**Args:**

- `message`: Error message returned for failing values.

**Returns:** A `Validator` applying the rejection rule.

### use_field

```python
def use_field(
    signal: Signal[T],
    *,
    validators: Iterable[Validator[T]] = (),
    name: str | None = None,
) -> Field[T]
```

Key: `webcompy.forms._field:use_field` · Exports: `from webcompy.forms import use_field`

Create a `Field` bound to a reactive value.

**Args:**

- `signal`: Reactive value the field wraps.
- `validators`: Iterable of `Validator` callables run on read.
- `name`: Optional field name, exposed for form aggregation.

**Returns:** A `Field` wrapping `signal`.

### use_form

```python
def use_form(**fields: Field[Any]) -> Form
```

Key: `webcompy.forms._form:use_form` · Exports: `from webcompy.forms import use_form`

Create a `Form` aggregating the given keyword fields.

**Args:**

- `**fields`: `Field` instances keyed by name.

**Returns:** A `Form` over the given fields.

### Validator

```python
Validator: TypeAlias = Callable[[T], str | None]
```

Key: `webcompy.forms._validators:Validator` · Exports: `from webcompy.forms import Validator`

Callable that validates a value and returns an error message, or `None` when the value is valid.

## Files, Blobs & Downloads

### BufferLike

```python
BufferLike: TypeAlias = bytes | bytearray | memoryview
```

Key: `webcompy.files._local_file:BufferLike` · Exports: `from webcompy.files import BufferLike`

Binary buffer accepted by file, blob, and download APIs.

### download_bytes

```python
def download_bytes(
    data: BufferLike,
    filename: str,
    *,
    mime_type: str = 'application/octet-stream',
) -> None
```

Key: `webcompy.files._helpers:download_bytes` · Exports: `from webcompy import download_bytes`, `from webcompy.files import download_bytes`

Trigger a client-side download for binary data.

Delegates to the active `DownloadPort`. Acts as a safe no-op during SSR/SSG or when no non-noop `DownloadPort` is provisioned.

**Args:**

- `data`: Binary payload (`bytes`, `bytearray`, or `memoryview`).
- `filename`: Suggested download filename.
- `mime_type`: MIME media type assigned to the downloaded file.

### download_text

```python
def download_text(
    text: str,
    filename: str,
    *,
    mime_type: str = 'text/plain;charset=utf-8',
) -> None
```

Key: `webcompy.files._helpers:download_text` · Exports: `from webcompy import download_text`, `from webcompy.files import download_text`

Trigger a client-side download for a text string.

Delegates to the active `DownloadPort` (which encodes the string as UTF-8). Acts as a safe no-op during SSR/SSG or when no non-noop `DownloadPort` is provisioned.

**Args:**

- `text`: Text content to save.
- `filename`: Suggested download filename.
- `mime_type`: MIME media type assigned to the downloaded file.

### extract_files

```python
def extract_files(event: DOMEvent) -> list[LocalFile]
```

Key: `webcompy.files._helpers:extract_files` · Exports: `from webcompy import extract_files`, `from webcompy.files import extract_files`

Extract local files from a DOM `change` or `drop` event.

Delegates to the active `FilePort`. Returns `[]` during SSR/SSG or when no non-noop `FilePort` is provisioned.

**Args:**

- `event`: DOM event received from an `<input type="file">` or drop target.

**Returns:** List of wrapped `LocalFile` instances.

### LocalFile

```python
class LocalFile(ABC)
```

Key: `webcompy.files._local_file:LocalFile` · Exports: `from webcompy import LocalFile`, `from webcompy.files import LocalFile`

Abstract handle representing a user-selected or in-memory local file.

Exposes synchronous metadata properties alongside asynchronous whole-file and chunked streaming readers so application code works identically across main-thread Pyodide and browserless unit tests.

**Attributes:**

- `name`: Base filename reported by the host (for example `"data.csv"`).
- `size`: File length in bytes.
- `mime_type`: MIME media type string (may be empty if unknown).
- `last_modified`: Last modification timestamp in epoch milliseconds.

#### Members

**`from_bytes`** (method)

```python
@classmethod
def from_bytes(
    cls,
    name: str,
    data: BufferLike,
    *,
    mime_type: str = 'application/octet-stream',
    last_modified: int = 0,
) -> LocalFile
```

Construct an in-memory `LocalFile` backed by binary data.

**Args:**

- `name`: Filename exposed via `name`.
- `data`: Binary payload copied into immutable `bytes`.
- `mime_type`: MIME type exposed via `mime_type`.
- `last_modified`: Last modification timestamp in epoch milliseconds.

**Returns:** An in-memory `LocalFile` instance.

**`from_text`** (method)

```python
@classmethod
def from_text(
    cls,
    name: str,
    text: str,
    *,
    mime_type: str = 'text/plain;charset=utf-8',
    encoding: str = 'utf-8',
    last_modified: int = 0,
) -> LocalFile
```

Construct an in-memory `LocalFile` encoded from a string.

**Args:**

- `name`: Filename exposed via `name`.
- `text`: Text content to encode into bytes.
- `mime_type`: MIME type exposed via `mime_type`.
- `encoding`: Encoding used to convert `text` into bytes.
- `last_modified`: Last modification timestamp in epoch milliseconds.

**Returns:** An in-memory `LocalFile` instance.

**`last_modified`** (property)

```python
@property
def last_modified(self) -> int
```

Return the last modification time in epoch milliseconds.

**`mime_type`** (property)

```python
@property
def mime_type(self) -> str
```

Return the MIME type string (empty string if unspecified).

**`name`** (property)

```python
@property
def name(self) -> str
```

Return the base filename.

**`read_bytes`** (async_method)

```python
async def read_bytes(self) -> bytes
```

Read and return the complete file contents as `bytes`.

**Returns:** Complete binary contents of the file.

**`read_chunks`** (method)

```python
def read_chunks(self, chunk_size: int = 1024 * 1024) -> AsyncIterator[bytes]
```

Stream the file contents in bounded chunks of at most `chunk_size` bytes.

**Args:**

- `chunk_size`: Maximum number of bytes yielded per chunk (must be `> 0`).

**Returns:** An asynchronous iterator yielding consecutive `bytes` chunks.

**Raises:**

- `ValueError`: If `chunk_size` is less than or equal to `0`.

**`read_text`** (async_method)

```python
async def read_text(self, encoding: str = 'utf-8', errors: str = 'strict') -> str
```

Read and decode the complete file contents as text.

**Args:**

- `encoding`: Character encoding used to decode the raw bytes.
- `errors`: Error handling scheme passed to `bytes.decode`.

**Returns:** Decoded string contents of the file.

**`size`** (property)

```python
@property
def size(self) -> int
```

Return the file size in bytes.

### matches_accept

```python
def matches_accept(file: LocalFile, accept: str) -> bool
```

Key: `webcompy.files._helpers:matches_accept` · Exports: `from webcompy import matches_accept`, `from webcompy.files import matches_accept`

Return whether `file` satisfies an HTML `accept` attribute specifier.

Evaluates comma-separated file extensions (`.csv`), wildcard MIME types (`image/*`), and exact MIME types (`application/pdf`) case-insensitively, stripping MIME parameters such as `;charset=utf-8`. Empty or whitespace-only `accept` strings match all files per the HTML specification.

**Args:**

- `file`: Local file whose `name` and `mime_type` are checked.
- `accept`: HTML `accept` attribute string.

**Returns:** `True` if `file` matches at least one token (or `accept` is blank), otherwise `False`.

### use_blob_url

```python
def use_blob_url(
    source: SignalBase[B],
    mime_type: str = 'application/octet-stream',
) -> ReadonlySignal[str | None]
```

Key: `webcompy.files._blob_url:use_blob_url` · Exports: `from webcompy import use_blob_url`, `from webcompy.files import use_blob_url`

Create a reactive `blob:` Object URL managed for the owning component lifecycle.

Mints a fresh `blob:` URL whenever `source.value` changes to a binary buffer (including empty `b""`), updates the returned `ReadonlySignal` synchronously, and defers revocation of any superseded URL by one macro-task so in-flight DOM paints never flash broken images. On component teardown (`on_before_destroy`), the listener on `source` is detached and both the active URL and any pending unrevoked URLs are revoked synchronously.

During SSR/SSG (when `BlobUrlPort.noop` is `True`), when no `BlobUrlPort` is provisioned, or when called outside component setup (which emits a `UserWarning`), the returned signal remains `None` and never participates in hydration state transfer.

**Args:**

- `source`: Reactive signal holding a binary buffer (`bytes`, `bytearray`, or `memoryview`) or `None`.
- `mime_type`: MIME media type assigned to the created `Blob`.

**Returns:** A `ReadonlySignal` holding the active `blob:` URL string, or `None` when `source.value` is `None` or during SSR/SSG.

## Storage & Browser Events

### get_indexed_db_port

```python
def get_indexed_db_port() -> IndexedDBPort
```

Key: `webcompy.storage._indexed_db:get_indexed_db_port` · Exports: `from webcompy import get_indexed_db_port`, `from webcompy.storage import get_indexed_db_port`

Resolve the active `webcompy.ports.IndexedDBPort` from DI.

**Returns:** The `webcompy.ports.IndexedDBPort` bound to the active `DIScope` (main thread, Compute Worker, server, or test).

**Raises:**

- `WebComPyException`: If no DI scope is active or no `IndexedDBPort` is registered in the active scope hierarchy.

### IndexedDBState

```python
class IndexedDBState(Generic[T]):
    def __init__(
        self,
        *,
        value: Signal[T],
        ready: ReadonlySignal[bool],
        saving: ReadonlySignal[bool],
        error: ReadonlySignal[Exception | None],
        save_fn: Callable[[], Coroutine[Any, Any, None]],
        remove_fn: Callable[[], Coroutine[Any, Any, None]],
        reload_fn: Callable[[], Coroutine[Any, Any, None]],
    ) -> None
```

Key: `webcompy.storage._indexed_db:IndexedDBState` · Exports: `from webcompy import IndexedDBState`, `from webcompy.storage import IndexedDBState`

Reactive handle managing an IndexedDB-backed value and its I/O state.

**Args:**

- `value`: Writable `webcompy.signal.Signal` holding the current in-memory value.
- `ready`: Read-only signal tracking whether the initial load has completed.
- `saving`: Read-only signal tracking whether a persistence write is in flight.
- `error`: Read-only signal holding the most recent storage or codec exception, or `None` when healthy.
- `save_fn`: Coroutine factory persisting the current value immediately.
- `remove_fn`: Coroutine factory deleting the stored key and resetting to the default value.
- `reload_fn`: Coroutine factory re-reading the stored key from IndexedDB.

**Attributes:**

- `value`: Writable `webcompy.signal.Signal` holding the current in-memory value.
- `ready`: Read-only signal indicating whether the initial load has completed (always `False` during SSR/no-op renders).
- `saving`: Read-only signal indicating whether a persistence write is currently in flight.
- `error`: Read-only signal holding the most recent storage or codec exception, or `None` when healthy.

#### Members

**`reload`** (async_method)

```python
async def reload(self) -> None
```

Re-read the stored entry from IndexedDB and update `value`.

**`remove`** (async_method)

```python
async def remove(self) -> None
```

Delete the stored entry from IndexedDB and reset `value` to `default`.

**`save`** (async_method)

```python
async def save(self) -> None
```

Persist the current `value` to IndexedDB immediately.

### use_document_event

```python
def use_document_event(
    event_type: str,
    initial: T,
    *,
    transform: Callable[[Any], T] | None = None,
) -> tuple[ReadonlySignal[T], Callable[[T], T]]
```

Key: `webcompy.events._composable:use_document_event` · Exports: `from webcompy import use_document_event`, `from webcompy.events import use_document_event`

Bridge a document state event into a read-only signal.

Same semantics as `use_window_event` but the listener is attached via `DOMPort.add_document_event_listener`.

**Args:**

- `event_type`: DOM event type name to listen for (e.g. `"visibilitychange"`).
- `initial`: Signal value used before any event fires (and whenever no listener could be attached).
- `transform`: Optional callable converting each raw event object into the stored value. When `None`, the raw event object itself is stored.

**Returns:** A `(view, update)` pair where `view` is a `ReadonlySignal[T]` fed by the event listener and `update` is the internal setter.

### use_indexed_db

```python
def use_indexed_db(
    key: str,
    default: T | Callable[[], T],
    *,
    auto_save: bool = True,
    encode: Callable[[T], bytes] | None = None,
    decode: Callable[[bytes], T] | None = None,
) -> IndexedDBState[T]
```

Key: `webcompy.storage._indexed_db:use_indexed_db` · Exports: `from webcompy import use_indexed_db`, `from webcompy.storage import use_indexed_db`

Create a race-safe reactive state handle backed by IndexedDB.

Resolves `webcompy.ports.IndexedDBPort` from the active DI scope and schedules background reads/writes with `render=False` on `webcompy.ports.AsyncSchedulerPort` so SSR/hydration reveal is never blocked.

**Args:**

- `key`: Storage key name in the IndexedDB ObjectStore.
- `default`: Initial value used when `key` is absent or during SSR, or a zero-argument factory producing it.
- `auto_save`: When `True`, mutations to `state.value.value` are coalesced and persisted automatically in a serialized write loop.
- `encode`: Optional custom serializer `(value) -> bytes`. Must be paired with `decode`.
- `decode`: Optional custom deserializer `(bytes) -> value`. Must be paired with `encode`.

**Returns:** An `IndexedDBState` handle exposing `value`, `ready`, `saving`, `error`, `save()`, `remove()`, and `reload()`.

**Raises:**

- `ValueError`: If only one of `encode` or `decode` is supplied.

### use_local_storage

```python
def use_local_storage(
    key: str,
    default: T | Callable[[], T],
    *,
    sync_tabs: bool = False,
) -> Signal[T]
```

Key: `webcompy.storage._composable:use_local_storage` · Exports: `from webcompy import use_local_storage`, `from webcompy.storage import use_local_storage`

Create a `Signal` persisted to `localStorage`.

Resolves the active `webcompy.ports.StoragePort` via DI when running inside a `RenderContext` or test harness, falling back to direct browser `localStorage` when invoked outside a context in main-thread Pyodide. In server/no-op contexts (`StoragePort.noop`) or non-browser environments without an active port, no storage API is accessed and `Signal(default)` is returned.

When `sync_tabs=True` and an active writable `StoragePort` (or browser app scope) is present, the signal additionally reacts to `storage` events fired by other tabs of the same origin: a write of `key` updates the signal to the incoming JSON-decoded value, and a removal (`removeItem` or `clear()`) resets it to `default`. Concurrent writes follow last-writer-wins; applying a remote value never re-broadcasts.

The value type is inferred from `default`. To declare a wider type (for example an optional value), annotate the variable:

```python
theme: Signal[str | None] = use_local_storage("theme", None)
```

**Args:**

- `key`: Storage key read at creation time and written back on every subsequent signal update.
- `default`: Initial value used when `key` is absent, or a zero-argument factory producing it.
- `sync_tabs`: When `True`, the signal also reacts to cross-tab `storage` events fired for `key`.

**Returns:** A `Signal[T]` backed by `localStorage` when available; otherwise a plain signal seeded with `default`.

### use_session_storage

```python
def use_session_storage(key: str, default: T | Callable[[], T]) -> Signal[T]
```

Key: `webcompy.storage._composable:use_session_storage` · Exports: `from webcompy import use_session_storage`, `from webcompy.storage import use_session_storage`

Create a `Signal` persisted to `sessionStorage`.

Same semantics as `use_local_storage` but backed by `sessionStorage` (per-tab lifetime).

**Args:**

- `key`: Storage key read at creation time and written back on every subsequent signal update.
- `default`: Initial value used when `key` is absent, or a zero-argument factory producing it.

**Returns:** A `Signal[T]` backed by `sessionStorage` when available; otherwise a plain signal seeded with `default`.

### use_window_event

```python
def use_window_event(
    event_type: str,
    initial: T,
    *,
    transform: Callable[[Any], T] | None = None,
) -> tuple[ReadonlySignal[T], Callable[[T], T]]
```

Key: `webcompy.events._composable:use_window_event` · Exports: `from webcompy import use_window_event`, `from webcompy.events import use_window_event`

Bridge a window state event into a read-only signal.

Inside component setup with a resolvable `HostPort`, a listener is attached via `HostPort.add_window_event_listener` and removed on component destroy. Outside component setup a `UserWarning` is emitted and nothing is attached; a missing port (or the server `ServerHostPort` no-op) keeps the signal at `initial`.

**Args:**

- `event_type`: DOM event type name to listen for (e.g. `"resize"`).
- `initial`: Signal value used before any event fires (and whenever no listener could be attached).
- `transform`: Optional callable converting each raw event object into the stored value. When `None`, the raw event object itself is stored.

**Returns:** A `(view, update)` pair where `view` is a `ReadonlySignal[T]` fed by the event listener and `update` is the internal setter.

## Realtime (SSE & WebSocket)

### CloseInfo

```python
class CloseInfo:
    code: int
    reason: str
    was_clean: bool
```

Key: `webcompy.realtime._registry:CloseInfo` · Exports: `from webcompy import CloseInfo`, `from webcompy.realtime import CloseInfo`

Information about a WebSocket close event.

**Args:**

- `code`: The close code reported by the browser.
- `reason`: The close reason text.
- `was_clean`: Whether the close was a clean, protocol-level close.

**Attributes:**

- `code`: The close code reported by the browser.
- `reason`: The close reason text.
- `was_clean`: Whether the close was a clean, protocol-level close.

### ConnectionState

```python
class ConnectionState(Enum)
```

Key: `webcompy.realtime._registry:ConnectionState` · Exports: `from webcompy import ConnectionState`, `from webcompy.realtime import ConnectionState`

Lifecycle stages of a realtime connection.

`CONNECTING` while establishing, `OPEN` while active, `RECONNECTING` while re-establishing after a drop, and `CLOSED` after termination.

### EventSourceHandle

```python
class EventSourceHandle:
    def __init__(
        self,
        state: Signal[ConnectionState],
        queue: _StreamQueue[Any],
        detach: Callable[[], None],
    ) -> None
```

Key: `webcompy.realtime._sse:EventSourceHandle` · Exports: `from webcompy.realtime import EventSourceHandle`

Async iterator and connection handle for a Server-Sent Events subscription.

Iterating yields `SSEvent` occurrences in arrival order. `close()` detaches only this handle's subscription.

**Args:**

- `state`: Signal exposing the shared connection state.
- `queue`: Per-subscription queue of parsed events.
- `detach`: Callback releasing this handle's subscription.

**Attributes:**

- `state`: Signal exposing the `ConnectionState` of the shared connection.

#### Members

**`close`** (method)

```python
def close(self) -> None
```

Detach this subscription and stop iteration.

**`state`** (property)

```python
@property
def state(self) -> Signal[ConnectionState]
```

The state of the underlying connection.

**Returns:** A signal exposing `ConnectionState`.

### register_realtime_type_handler

```python
def register_realtime_type_handler(
    cls: type,
    encoder: Callable[[Any], Any],
    decoder: Callable[[Any], Any],
) -> None
```

Key: `webcompy.realtime._typed:register_realtime_type_handler` · Exports: `from webcompy import register_realtime_type_handler`, `from webcompy.realtime import register_realtime_type_handler`

Register a custom type for typed realtime messages in the app DI scope.

The encoder converts an instance to a JSON-serializable value and the decoder restores it. Tags use the qualified type name; only builtin tags and registered tags are accepted on receive. Outside an app DI scope the registration is a no-op and a `UserWarning` is emitted.

**Args:**

- `cls`: Custom type handled by this codec.
- `encoder`: Converts an instance of `cls` to a JSON-serializable value.
- `decoder`: Restores an instance of `cls` from the encoded value.

### SSEvent

```python
class SSEvent:
    event: str
    data: str
    last_event_id: str
```

Key: `webcompy.realtime._sse:SSEvent` · Exports: `from webcompy import SSEvent`, `from webcompy.realtime import SSEvent`

A parsed Server-Sent Event.

**Args:**

- `event`: The event type (defaults to `"message"`).
- `data`: The event payload.
- `last_event_id`: The `id` value persisted by the stream.

**Attributes:**

- `event`: The event type (defaults to `"message"`).
- `data`: The event payload.
- `last_event_id`: The `id` value persisted by the stream.

### TypedWebSocketHandle

```python
class TypedWebSocketHandle(Generic[T]):
    def __init__(
        self,
        raw: WebSocketHandle,
        message_type: type[T],
        *,
        strict: bool,
        registry: _RealtimeTypeRegistry | None,
    ) -> None
```

Key: `webcompy.realtime._typed:TypedWebSocketHandle` · Exports: `from webcompy import TypedWebSocketHandle`, `from webcompy.realtime import TypedWebSocketHandle`

Async iterator and typed messaging facade over a `WebSocketHandle`.

Iterating yields received messages decoded into instances of `T`; frames that fail decoding are skipped and surfaced on `last_error`. `send()` encodes `T` instances with attached transfer metadata.

**Args:**

- `raw`: The underlying text-message handle.
- `message_type`: Dataclass type messages are decoded as.
- `strict`: When `True`, reject unknown or missing fields on decode.
- `registry`: Optional app-scoped registry of custom type handlers.

**Attributes:**

- `state`: Signal exposing the `ConnectionState` of the underlying connection.
- `last_close`: Signal with the most recent close information, or `None` before the first close.
- `last_error`: Signal holding the most recent decode error, or `None` when every received frame decoded successfully.

#### Members

**`close`** (method)

```python
def close(self) -> None
```

Close the underlying connection for this subscription.

**`force_close`** (method)

```python
def force_close(self, code: int = 4000, reason: str = '') -> None
```

Force an abnormal close of the underlying connection.

**Args:**

- `code`: Close code to report. Defaults to `4000`.
- `reason`: Close reason text.

**`last_close`** (property)

```python
@property
def last_close(self) -> Signal[CloseInfo | None]
```

Information about the most recent close event.

**Returns:** The underlying handle's close information signal.

**`last_error`** (property)

```python
@property
def last_error(self) -> Signal[Exception | None]
```

The most recent decode error, if any.

**Returns:** A signal holding the last error, or `None`.

**`send`** (method)

```python
def send(self, message: T) -> None
```

Encode and send a typed message.

**Args:**

- `message`: An instance of the configured `message_type`.

**`state`** (property)

```python
@property
def state(self) -> Signal[ConnectionState]
```

The state of the underlying connection.

**Returns:** A signal exposing `ConnectionState`.

### use_event_source

```python
def use_event_source(
    url: str,
    *,
    events: tuple[str, ...] = ('message',),
    max_queue: int | None = None,
    method: str = 'GET',
    body: str | None = None,
    headers: dict[str, str] | None = None,
) -> EventSourceHandle
```

Key: `webcompy.realtime._sse:use_event_source` · Exports: `from webcompy import use_event_source`, `from webcompy.realtime import use_event_source`

Open a Server-Sent Events connection and return its connection handle.

The handle is an `AsyncIterator[SSEvent]` yielding every received event in arrival order (occurrence semantics). `.state` is a signal exposing `ConnectionState`; `.close()` detaches only the caller's own subscription. Subscriptions with the same URL inside one app DI scope share a single underlying connection; a later subscriber requesting event types not yet registered reopens the shared connection with the union of types.

With the default `method="GET"` the connection is opened through the browser-native `EventSource` API. Any other non-empty `method` opens a fetch-based connection through the framework's streaming fetch capability, sending `body` as the request body and `headers` as request headers. Fetch-based connections are keyed by `(url, method, body, normalized headers)` and filter event types per subscriber without reopening.

Outside live-client contexts, a connection is opened only when the resolved `EventSourcePort` (GET) or `FetchPort` (non-GET) is a real implementation (e.g., a testing fake); with the server no-op port (or no port at all) an immediately-finished empty handle with `state == CLOSED` is returned and a warning is emitted.

**Args:**

- `url`: Endpoint URL of the event stream.
- `events`: Event types to subscribe to. Defaults to `("message",)`.
- `max_queue`: Optional bound on the per-subscription event queue.
- `method`: HTTP method used to open the connection; anything other than `"GET"` selects the fetch-based transport.
- `body`: Request body for fetch-based connections.
- `headers`: Request headers for fetch-based connections.

**Returns:** An `EventSourceHandle` yielding received events.

**Raises:**

- `TypeError`: If `events`, `max_queue`, or `method` has an invalid type, or if an event type is empty.
- `ValueError`: If `events` is empty, `max_queue` is less than 1, or `body`/`headers` are supplied with `method="GET"`.

### use_websocket

```python
def use_websocket(
    url: str,
    *,
    protocols: tuple[str, ...] | None = None,
    max_queue: int | None = None,
    reconnect: bool = True,
    reconnect_base_delay: float = 1.0,
    reconnect_max_delay: float = 30.0,
    reconnect_max_attempts: int | None = None,
    buffer_while_disconnected: bool = False,
    message_type: type[T] | None = None,
    strict: bool = True,
) -> WebSocketHandle | TypedWebSocketHandle[T]
```

Key: `webcompy.realtime._ws:use_websocket` · Exports: `from webcompy import use_websocket`, `from webcompy.realtime import use_websocket`

Open a WebSocket connection and return its connection handle.

The handle is an `AsyncIterator[str]` yielding every received text message in arrival order (occurrence semantics). `.state` is a signal exposing `ConnectionState` (including `RECONNECTING` while a dropped connection is being re-established); `.last_close` is a signal holding a `CloseInfo` for the most recent close event. `.send(data)` sends one text frame; while disconnected it warns and discards by default, or buffers FIFO (flushed on reopen) when `buffer_while_disconnected=True`. `.close()` detaches only the caller's own subscription.

Subscriptions with the same URL and subprotocols inside one app DI scope share a single underlying connection. The first subscriber's reconnection parameters apply to the shared connection.

Outside live-client contexts, a connection is opened only when the resolved `WebSocketPort` is a real implementation (e.g., a testing fake); with the server no-op port (or no port at all) an immediately-finished empty handle with `state == CLOSED` is returned and a warning is emitted.

When `message_type` is a dataclass type, the handle becomes an `AsyncIterator[T]` and `.send()` accepts instances of `T`: each text frame is a JSON object carrying the payload fields plus the `__webcompy_transfer_meta__` member (typed-response body wire mode), and metadata-typed fields are restored on receive. Frames that fail JSON parsing, type-tag validation, or schema reconstruction are skipped and surfaced on `.last_error` (a `Signal[Exception | None]`) with a warning; the subscription and connection survive. Reconstruction uses `strict=True` by default (rejecting unknown or missing fields), or `strict=False` for lenient coercion. Custom types can be registered via `register_realtime_type_handler` within the app DI scope.

**Args:**

- `url`: Endpoint URL of the WebSocket.
- `protocols`: Optional subprotocols offered during the handshake.
- `max_queue`: Optional bound on the per-subscription message queue.
- `reconnect`: When `True` (default), reconnect after a drop.
- `reconnect_base_delay`: Base delay in seconds before reconnecting. Defaults to 1.
- `reconnect_max_delay`: Maximum delay in seconds before reconnecting. Defaults to 30.
- `reconnect_max_attempts`: Optional bound on reconnection attempts.
- `buffer_while_disconnected`: When `True`, buffer sends while disconnected and flush them on reopening.
- `message_type`: When a dataclass type is given, exchange typed messages of that type instead of raw text.
- `strict`: For typed messaging, reject unknown or missing fields when `True` (default).

**Returns:** A `WebSocketHandle`, or a typed `TypedWebSocketHandle[T]` when `message_type` is given.

**Raises:**

- `TypeError`: If `message_type` is not a dataclass type, or another parameter has an invalid type.
- `ValueError`: If a numeric reconnection parameter is not positive.

### WebSocketHandle

```python
class WebSocketHandle:
    def __init__(
        self,
        state: Signal[ConnectionState],
        last_close: Signal[CloseInfo | None],
        queue: _StreamQueue[Any],
        detach: Callable[[], None],
        send: Callable[[str], None],
        force_close: Callable[[int, str], None] | None = None,
    ) -> None
```

Key: `webcompy.realtime._ws:WebSocketHandle` · Exports: `from webcompy.realtime import WebSocketHandle`

Async iterator and connection handle for a WebSocket subscription.

Iterating yields received text messages in arrival order. `close()` detaches only this handle's subscription.

**Args:**

- `state`: Signal exposing the shared connection state.
- `last_close`: Signal exposing the most recent close information.
- `queue`: Per-subscription queue of received messages.
- `detach`: Callback releasing this handle's subscription.
- `send`: Callback forwarding text messages to the shared connection.
- `force_close`: Optional callback forcing an abnormal close.

**Attributes:**

- `state`: Signal exposing the `ConnectionState` of the shared connection.
- `last_close`: Signal exposing the most recent close information, or `None` before the first close.

#### Members

**`close`** (method)

```python
def close(self) -> None
```

Detach this subscription and stop iteration.

**`force_close`** (method)

```python
def force_close(self, code: int = 4000, reason: str = '') -> None
```

Force an abnormal close so the reconnect loop engages.

**Args:**

- `code`: Close code to report. Defaults to `4000`.
- `reason`: Close reason text.

**`last_close`** (property)

```python
@property
def last_close(self) -> Signal[CloseInfo | None]
```

Information about the most recent close event.

**Returns:** A signal holding a `CloseInfo`, or `None` before the first close.

**`send`** (method)

```python
def send(self, data: str) -> None
```

Send a text message over the shared connection.

**Args:**

- `data`: The message to send.

**`state`** (property)

```python
@property
def state(self) -> Signal[ConnectionState]
```

The state of the underlying connection.

**Returns:** A signal exposing `ConnectionState`.

## Web Workers

### as_completed

```python
def as_completed(
    fs: Iterable[WorkerFuture[T]],
    *,
    timeout: float | None = None,
) -> AsyncIterator[WorkerFuture[T]]
```

Key: `webcompy.worker._executor:as_completed` · Exports: `from webcompy import as_completed`, `from webcompy.worker import as_completed`

Yield `WorkerFuture` instances as each completes.

**Args:**

- `fs`: Iterable of futures to observe. Duplicate futures are yielded once.
- `timeout`: Optional total wall-clock timeout in seconds across the full iteration. Raises `TimeoutError` when exceeded.

**Returns:** An asynchronous iterator yielding each `WorkerFuture` upon completion.

**Raises:**

- `ValueError`: If `timeout` is negative, non-finite, or a boolean.

### inject_worker_peer

```python
def inject_worker_peer(target: str | WebWorker, *, shared: bool = True) -> WorkerClient
```

Key: `webcompy.worker._peer:inject_worker_peer` · Exports: `from webcompy import inject_worker_peer`, `from webcompy.worker import inject_worker_peer`

Resolve a `WorkerClient` to a sibling worker from the active DI scope.

Inside a Web Worker runtime (a `WorkerServer` DI scope), establishes a host-brokered direct peer-to-peer `MessageChannel` to `target` on first RPC transmission and pools `shared=True` channels for the worker's lifetime. Outside worker runtimes inside a `RenderContext` or test render scope, resolves through `WORKER_PORT_KEY` (degrading to a closed SSR handle when the port is a non-live no-op port).

Design peer dependencies as a directed acyclic graph (DAG): direct self-targeting fails immediately, and callers should avoid synchronous round-trip RPC wait cycles between mutually dependent workers.

**Args:**

- `target`: Target worker name or `WebWorker` declaration.
- `shared`: When `True` (default), share a pooled peer connection per target name for the caller worker's lifetime; when `False`, allocate a dedicated target session released on `close()` or per-call `AsyncExitStack` exit.

**Returns:** A lazy-connecting `WorkerClient` connected to `target`.

**Raises:**

- `TypeError`: If `target` is not a `str` or `WebWorker`, or if `shared` is not a `bool`.
- `ValueError`: If `target` is an empty or whitespace-only string, or conflicts with an existing pooled declaration for the same name.
- `WebComPyException`: If worker code attempts to target itself.
- `InjectionError`: If called outside any active DI scope.

### leaf_worker_guard

```python
def leaf_worker_guard(reason: str = 'leaf worker') -> Generator[None]
```

Key: `webcompy.worker._executor:leaf_worker_guard` · Exports: `from webcompy.worker import leaf_worker_guard`

Mark the active execution context as a terminal leaf worker.

While this context manager is active, instantiating or submitting work to `WorkerPoolExecutor` (including via `use_worker_executor`) raises `RuntimeError` immediately to prevent cyclic worker-pool deadlocks.

**Args:**

- `reason`: Human-readable label identifying the active leaf worker in diagnostic error messages. Defaults to `"leaf worker"`.

### run_worker

```python
def run_worker(worker: WebWorker, *, parent_scope: DIScope | None = None) -> WorkerServer
```

Key: `webcompy.worker._runtime:run_worker` · Exports: `from webcompy import run_worker`, `from webcompy.worker import run_worker`

Bind `worker` to the active browser Web Worker `MessageChannel` loop.

Must be invoked inside a browser Web Worker runtime (`IS_WORKER == True`). When booted by WebComPy's TypeScript worker host (`globalThis.__webcompy_worker_host__`), attaches directly to its `controlPort` and posts `{"type": "__webcompy_ready__"}`. Otherwise falls back to listening on `polyscript.xworker.onmessage` for legacy `"wc_init"` handshakes.

**Args:**

- `worker`: `WebWorker` instance declaring bound handlers.
- `parent_scope`: Optional parent `webcompy.di.DIScope` inherited by `server.di_scope`.

**Returns:** Active `WorkerServer` serving inbound messages on attached channels.

**Raises:**

- `WebComPyException`: If called outside a browser Web Worker environment.
- `TypeError`: If `parent_scope` is neither `None` nor a `DIScope`.

### use_worker

```python
def use_worker(worker: WebWorker, *, shared: bool = True) -> WorkerClient
```

Key: `webcompy.worker._composable:use_worker` · Exports: `from webcompy import use_worker`, `from webcompy.worker import use_worker`

Acquire a `WorkerClient` scoped to the active component lifecycle.

Inside a live-client context (or under an in-process test port), resolves `WORKER_PORT_KEY` from the active `RenderContext`. When `shared=True` (default), sibling components in the same `RenderContext` share a single reference-counted worker connection until the last handle closes or the render context disposes. When `shared=False`, a dedicated worker connection is opened for the caller and closed on component destruction. Outside live-client contexts with a no-op port (such as SSR), returns a closed non-spawning client handle.

**Args:**

- `worker`: `WebWorker` declaration to connect to.
- `shared`: Whether to share a pooled worker connection per `RenderContext` (default `True`).

**Returns:** A `WorkerClient` transport bound to the worker.

**Raises:**

- `ValueError`: If another `WebWorker` declaration with conflicting `script` or `entrypoint` is already pooled under the same name in this `RenderContext`.

### use_worker_executor

```python
def use_worker_executor(
    *,
    max_workers: int | None = None,
    min_workers: int = 0,
    idle_timeout: float | None = 60.0,
    serializer: Literal['codec', 'pickle'] = 'codec',
    shared: bool = True,
) -> WorkerPoolExecutor
```

Key: `webcompy.worker._composable:use_worker_executor` · Exports: `from webcompy import use_worker_executor`, `from webcompy.worker import use_worker_executor`

Acquire a `WorkerPoolExecutor` bound to the active component lifecycle.

Inside a live-client context (or under an in-process test port), resolves `WORKER_PORT_KEY` from the active `RenderContext`. When `shared=True` (default), sibling components in the same `RenderContext` share a reference-counted pool configured by the first active caller's `max_workers`, `min_workers`, and `idle_timeout` settings, whose lease releases on unmount and closes once every caller unmounts or when `RenderContext.dispose()` runs. When `shared=False`, a dedicated pool is created for the caller and shut down synchronously on component destruction. Outside live-client contexts with a no-op port (such as SSR), warns and returns a closed non-spawning handle.

**Args:**

- `max_workers`: Maximum concurrent dedicated worker slots. Defaults to `max(1, min(4, hardwareConcurrency - 1))`, falling back to `2`.
- `min_workers`: Minimum idle worker slots retained after idle reclamation. Defaults to `0`.
- `idle_timeout`: Seconds before excess idle slots are closed, or `None` to disable idle reclamation. Defaults to `60.0`.
- `serializer`: Payload transport mode, `"codec"` (default) or `"pickle"`.
- `shared`: Whether to share a ref-counted pool across components in the same `RenderContext` (default `True`).

**Returns:** A `WorkerPoolExecutor` handle bound to the component lifecycle.

**Raises:**

- `RuntimeError`: If invoked inside an active `leaf_worker_guard`.
- `ValueError`: If pool sizing or `serializer` parameters are invalid, or if another active `shared=True` handle in this `RenderContext` uses a different `serializer`.

### WebWorker

```python
class WebWorker:
    def __init__(
        self,
        name: str,
        *,
        script: str | None = None,
        entrypoint: str = '',
        config: Mapping[str, Any] | None = None,
        inherit_config: bool = True,
    ) -> None
```

Key: `webcompy.worker._definition:WebWorker` · Exports: `from webcompy import WebWorker`, `from webcompy.worker import WebWorker`

Declaration and local RPC contract registry for a dedicated Web Worker.

A `WebWorker` identifies a logical background worker by unique `name`, tracks optional worker entry configuration (`script`, `entrypoint`, `config`, `inherit_config`), and owns a dedicated `ProcedureRegistry` where `Procedure` and `StreamingProcedure` contracts are bound.

**Args:**

- `name`: Logical non-empty unique identifier for this worker.
- `script`: Worker entry script URL or path loaded in browser runtimes.
- `entrypoint`: Dotted import specification of the worker handler module.
- `config`: Optional Pyodide worker configuration mapping.
- `inherit_config`: Whether to merge inherited base runtime configuration and page worker config metadata underneath `config` (`True`), or replace inherited configuration completely (`False`).

**Attributes:**

- `name`: Logical unique identifier of the worker.
- `script`: Configured worker script URL or `None`.
- `entrypoint`: Dotted import specification of the worker handler module.
- `config`: Optional Pyodide worker configuration mapping or `None`.
- `inherit_config`: Whether inherited runtime and metadata configuration is merged underneath `config`.
- `rpc`: Dedicated `ProcedureRegistry` holding bound contracts.

**Raises:**

- `ValueError`: If `name` is not a non-empty string.
- `TypeError`: If `inherit_config` is not a `bool`.

#### Members

**`bind`** (method)

```python
def bind(self, contract: Any, impl: Callable[..., Any] | None = None) -> Any
```

Bind an RPC implementation to a contract on this worker.

**Args:**

- `contract`: RPC contract declaration to bind.
- `impl`: Implementation function or generator, or `None` to act as a decorator factory.

**Returns:** `None` when bound directly, or a decorator when `impl` is omitted.

**Raises:**

- `TypeError`: If `contract` is not a valid RPC contract type.
- `WebComPyException`: If `contract` is a `Subscription` or fails contract signature validation.

**`config`** (property)

```python
@property
def config(self) -> Mapping[str, Any] | None
```

Return a copy of the optional Pyodide configuration mapping, or `None`.

**`entrypoint`** (property)

```python
@property
def entrypoint(self) -> str
```

Return the dotted worker handler entrypoint specification.

**`inherit_config`** (property)

```python
@property
def inherit_config(self) -> bool
```

Return whether inherited runtime and metadata configuration is merged.

**`name`** (property)

```python
@property
def name(self) -> str
```

Return the logical unique name of this worker.

**`rpc`** (property)

```python
@property
def rpc(self) -> ProcedureRegistry
```

Return the `ProcedureRegistry` scoped to this worker.

**`script`** (property)

```python
@property
def script(self) -> str | None
```

Return the configured worker script URL or `None`.

### WorkerClient

```python
class WorkerClient:
    def __init__(
        self,
        connection: WorkerConnection,
        *,
        registry: ProcedureRegistry | None = None,
    ) -> None
```

Key: `webcompy.worker._client:WorkerClient` · Exports: `from webcompy import WorkerClient`, `from webcompy.worker import WorkerClient`

Typed JSON-RPC transport backed by a `WorkerConnection`.

Supports unary `Procedure` calls, `StreamingProcedure` streams (including early cancellation), `batch`, and `notify` calls with automatic zero-copy transferable offloading for binary leaves. Calling `subscribe` raises `RpcError`.

**Args:**

- `connection`: Active `WorkerConnection` communicating with a worker.
- `registry`: Optional `ProcedureRegistry` supplying custom metadata type encoders/decoders.

**Attributes:**

- `closed`: Whether this client handle has been closed or represents an SSR no-op placeholder.

#### Members

**`call`** (async_method)

```python
async def call(self, method: str, params: Any = None, *, result_type: Any = None) -> Any
```

Execute a unary request/response JSON-RPC call in the worker.

**Args:**

- `method`: RPC method name.
- `params`: Parameters dataclass or mapping for the procedure.
- `result_type`: Optional target type used to deserialize the result.

**Returns:** Decoded RPC response value.

**Raises:**

- `RpcError`: If the client is closed, the worker fails, or decoding fails.

**`close`** (async_method)

```python
async def close(self) -> None
```

Close this client handle and release its underlying session lease.

**`closed`** (property)

```python
@property
def closed(self) -> bool
```

Whether this client handle is closed or in SSR no-op mode.

**`connect`** (async_method)

```python
async def connect(self) -> None
```

Ensure the underlying worker connection is spawned and ready.

**Raises:**

- `RpcError`: If this client is closed, running in SSR no-op mode, or worker spawning fails.

**`notify`** (async_method)

```python
async def notify(self, method: str, params: Any = None) -> None
```

Send a fire-and-forget notification frame to the worker.

**Args:**

- `method`: RPC method name.
- `params`: Parameters dataclass or mapping for the procedure.

**Raises:**

- `RpcError`: If the client is closed or sending fails.

**`stream`** (method)

```python
def stream(
    self,
    method: str,
    params: Any = None,
    *,
    result_type: Any = None,
) -> RpcStream[Any]
```

Invoke a streaming RPC procedure in the worker.

**Args:**

- `method`: RPC method name.
- `params`: Parameters dataclass or mapping for the procedure.
- `result_type`: Optional element type used to decode yielded items.

**Returns:** An `RpcStream` yielding decoded items from the worker (already closed under SSR no-op mode).

**Raises:**

- `RpcError`: If invoked on a closed non-SSR client handle.

**`subscribe`** (method)

```python
def subscribe(self, method: str, params: Any = None, *, event_type: Any = None) -> Any
```

Reject subscription attempts cleanly with `RpcError`.

**Args:**

- `method`: Unused subscription method name.
- `params`: Unused subscription parameters.
- `event_type`: Unused event schema type.

**Returns:** Never returns; always raises `RpcError`.

**Raises:**

- `RpcError`: Always raised because subscriptions are not supported over worker transports.

### WorkerExecutionError

```python
class WorkerExecutionError(RpcError):
    def __init__(
        self,
        remote_type: str,
        remote_message: str,
        remote_traceback: str = '',
    ) -> None
```

Key: `webcompy.worker._executor:WorkerExecutionError` · Exports: `from webcompy import WorkerExecutionError`, `from webcompy.worker import WorkerExecutionError`

Error raised when a callable executing inside the executor worker fails.

**Args:**

- `remote_type`: Qualified class name of the exception raised in the worker.
- `remote_message`: String representation of the remote exception.
- `remote_traceback`: Formatted traceback captured inside the worker.

**Attributes:**

- `remote_type`: Qualified class name of the remote exception.
- `remote_message`: String representation of the remote exception.
- `remote_traceback`: Formatted traceback captured inside the worker.

### WorkerFuture

```python
class WorkerFuture(Generic[T]):
    def __init__(self, *, _loop: asyncio.AbstractEventLoop | None = None) -> None
```

Key: `webcompy.worker._executor:WorkerFuture` · Exports: `from webcompy import WorkerFuture`, `from webcompy.worker import WorkerFuture`

Awaitable handle representing an asynchronous computation submitted to `WorkerPoolExecutor`.

Supports `await future`, `await future.result(timeout=...)`, `await future.exception(timeout=...)`, queue cancellation via `cancel(force=False)`, hard worker termination via `cancel(force=True)`, and completion callbacks via `add_done_callback`.

#### Members

**`add_done_callback`** (method)

```python
def add_done_callback(self, fn: Callable[[WorkerFuture[T]], Any]) -> None
```

Register a callback invoked with this future when execution completes.

**Args:**

- `fn`: Callback accepting this `WorkerFuture` instance.

**`cancel`** (method)

```python
def cancel(self, force: bool = False) -> bool
```

Attempt to cancel execution of the submitted callable.

**Args:**

- `force`: Whether to forcibly terminate an actively running worker slot instead of only cancelling queued tasks.

**Returns:** `True` if the future transitioned to cancelled, `False` otherwise.

**`cancelled`** (method)

```python
def cancelled(self) -> bool
```

Return `True` if the future was cancelled.

**`done`** (method)

```python
def done(self) -> bool
```

Return `True` if the future finished with a result, error, or cancellation.

**`exception`** (async_method)

```python
async def exception(self, timeout: float | None = None) -> BaseException | None
```

Await completion and return the raised exception, or `None` on success.

**Args:**

- `timeout`: Optional maximum wait duration in seconds.

**Returns:** The exception raised by the computation, or `None` if it succeeded.

**Raises:**

- `TimeoutError`: If `timeout` expires before the future completes.
- `asyncio.CancelledError`: If the future or waiter was cancelled.

**`result`** (async_method)

```python
async def result(self, timeout: float | None = None) -> T
```

Await and return the computation result, optionally bounded by `timeout`.

**Args:**

- `timeout`: Optional maximum wait duration in seconds.

**Returns:** The decoded return value of the submitted callable.

**Raises:**

- `TimeoutError`: If `timeout` expires before completion.
- `asyncio.CancelledError`: If the future or waiter was cancelled.
- `WorkerExecutionError`: If the callable raises an exception in the worker.
- `RpcError`: If worker startup, transport, or shutdown fails before completion.

**`running`** (method)

```python
def running(self) -> bool
```

Return `True` while the task is actively running on a worker slot.

### WorkerPoolExecutor

```python
class WorkerPoolExecutor:
    def __init__(
        self,
        max_workers: int | None = None,
        *,
        min_workers: int = 0,
        idle_timeout: float | None = 60.0,
        serializer: SerializerMode = 'codec',
        port: WorkerPort | None = None,
    ) -> None
```

Key: `webcompy.worker._executor:WorkerPoolExecutor` · Exports: `from webcompy import WorkerPoolExecutor`, `from webcompy.worker import WorkerPoolExecutor`

Async multi-worker pool executor running module-importable Python callables.

Executes top-level functions, staticmethods, classmethods, and `functools.partial` callables across dedicated workers running the same application code and dependencies as the calling runtime. Supports zero-copy Transferable binary transport in `"codec"` (default) and `"pickle"` serialization modes, lazy scale-up, idle worker reclamation, crash recovery, and `cancel(force=True)` worker termination.

**Args:**

- `max_workers`: Maximum concurrent worker slots. Defaults to `max(1, min(4, hardwareConcurrency - 1))`, falling back to `2` when `navigator.hardwareConcurrency` is unavailable.
- `min_workers`: Minimum number of idle worker slots retained after idle reclamation. Defaults to `0`.
- `idle_timeout`: Seconds before idle slots above `min_workers` are terminated, or `None` to disable idle reclamation. Defaults to `60.0`.
- `serializer`: Payload transport mode, `"codec"` (default) or `"pickle"`.
- `port`: Optional explicit `webcompy.ports.WorkerPort` overriding ambient DI injection.

**Attributes:**

- `max_workers`: Maximum concurrent dedicated worker slots configured for this pool.
- `min_workers`: Minimum idle worker slots retained after idle reclamation.
- `idle_timeout`: Idle timeout in seconds before excess slots are closed, or `None`.
- `serializer`: Payload serialization mode (`"codec"` or `"pickle"`).
- `closed`: Whether this executor handle or backing pool has been shut down.

**Raises:**

- `RuntimeError`: If invoked inside an active `leaf_worker_guard`.
- `ValueError`: If `max_workers`, `min_workers`, `idle_timeout`, or `serializer` are invalid.

#### Members

**`as_completed`** (method)

```python
def as_completed(
    self,
    fs: Iterable[WorkerFuture[U]],
    *,
    timeout: float | None = None,
) -> AsyncIterator[WorkerFuture[U]]
```

Yield futures from `fs` as each finishes.

**Args:**

- `fs`: Iterable of futures to await in completion order.
- `timeout`: Optional total timeout in seconds across iteration.

**Returns:** An asynchronous iterator yielding each `WorkerFuture` upon completion.

**Raises:**

- `ValueError`: If `timeout` is negative, non-finite, or a boolean.

**`closed`** (property)

```python
@property
def closed(self) -> bool
```

Return `True` if this executor handle or backing pool has been shut down.

**`idle_timeout`** (property)

```python
@property
def idle_timeout(self) -> float | None
```

Idle reclamation timeout in seconds, or `None` if disabled.

**`map`** (method)

```python
def map(
    self,
    fn: Callable[..., T],
    *iterables: Iterable[Any],
    timeout: float | None = None,
    ordered: bool = True,
    max_in_flight: int | None = None,
) -> AsyncIterator[T]
```

Map a callable over one or more iterables asynchronously across the pool.

**Args:**

- `fn`: Top-level module callable valid for `submit`.
- `*iterables`: One or more iterables zipped as positional arguments to `fn`.
- `timeout`: Optional overall deadline in seconds across the map iteration.
- `ordered`: If `True` (default), yield results in input order; if `False`, yield results as tasks finish.
- `max_in_flight`: Maximum number of concurrent submitted tasks buffered ahead of consumption. Defaults to `max(max_workers * 2, 1)`.

**Returns:** An asynchronous iterator yielding decoded results from `fn`.

**Raises:**

- `RuntimeError`: If invoked inside an active `leaf_worker_guard`.
- `RpcError`: If the executor has been shut down.
- `TypeError`: If `fn` is not a module-importable callable valid for `submit`.
- `ValueError`: If `iterables` is empty or `max_in_flight` / `timeout` are invalid.

**`max_workers`** (property)

```python
@property
def max_workers(self) -> int
```

Maximum concurrent worker slots configured for this executor.

**`min_workers`** (property)

```python
@property
def min_workers(self) -> int
```

Minimum idle worker slots retained by this executor.

**`serializer`** (property)

```python
@property
def serializer(self) -> SerializerMode
```

Serialization mode used for arguments and return values.

**`shutdown`** (async_method)

```python
async def shutdown(self, *, wait: bool = True, cancel_futures: bool = False) -> None
```

Shut down the executor or release this shared handle.

**Args:**

- `wait`: Wait for running and queued tasks to finish when `cancel_futures` is `False`.
- `cancel_futures`: Cancel pending and in-flight tasks immediately and terminate active slots.

**`shutdown_sync`** (method)

```python
def shutdown_sync(self, *, cancel_futures: bool = True) -> None
```

Synchronously close worker leases or release this shared lease.

**Args:**

- `cancel_futures`: Cancel unfinished tasks instead of failing them.

**`submit`** (method)

```python
def submit(self, fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> WorkerFuture[T]
```

Schedule a callable to run on an exclusive dedicated worker slot.

**Args:**

- `fn`: Top-level module function, staticmethod, classmethod, or nested `functools.partial` wrapping one.
- `*args`: Positional arguments forwarded to `fn`.
- `**kwargs`: Keyword arguments forwarded to `fn`.

**Returns:** A `WorkerFuture` resolving to the callable's return value.

**Raises:**

- `RpcError`: If the executor has been shut down or has no live port.
- `RuntimeError`: If invoked inside an active `leaf_worker_guard`.
- `TypeError`: If `fn` is not a module-importable callable or an argument cannot be encoded under `serializer="codec"`.

**`warm_up`** (async_method)

```python
async def warm_up(self, count: int | None = None) -> int
```

Pre-spawn dedicated worker slots before tasks arrive.

**Args:**

- `count`: Number of worker slots to warm up, capped at `max_workers`. Defaults to `max_workers`.

**Returns:** Total number of active slots in the pool after warming up.

**Raises:**

- `RuntimeError`: If invoked inside an active `leaf_worker_guard`.
- `RpcError`: If the executor has been shut down.
- `ValueError`: If `count` is negative or not an integer.

### WorkerRegistry

```python
class WorkerRegistry:
    def __init__(self) -> None
```

Key: `webcompy.worker._definition:WorkerRegistry` · Exports: `from webcompy import WorkerRegistry`, `from webcompy.worker import WorkerRegistry`

Registry storing unique `WebWorker` declarations per application.

#### Members

**`get`** (method)

```python
def get(self, name: str) -> WebWorker | None
```

Return the registered worker for `name`, or `None` if absent.

**Args:**

- `name`: Logical name of the worker to resolve.

**Returns:** The matching `WebWorker`, or `None`.

**`names`** (method)

```python
def names(self) -> tuple[str, ...]
```

Return registered worker names in registration order.

**Returns:** Tuple of registered worker names.

**`register`** (method)

```python
def register(self, worker: WebWorker) -> WebWorker
```

Register a `WebWorker` instance under its unique name.

**Args:**

- `worker`: Worker declaration to register.

**Returns:** The registered `WebWorker`.

**Raises:**

- `ValueError`: If the worker name is empty, reserved, or already registered.

### WorkerServer

```python
class WorkerServer:
    def __init__(
        self,
        worker: WebWorker,
        send: Callable[[str, tuple[bytes, ...]], None] | None = None,
        *,
        task_runner: TaskRunner | None = None,
        parent_scope: DIScope | None = None,
    ) -> None
```

Key: `webcompy.worker._runtime:WorkerServer` · Exports: `from webcompy import WorkerServer`, `from webcompy.worker import WorkerServer`

In-worker JSON-RPC dispatcher driving unary, batch, notify, and stream calls.

Owns a worker-lifetime `webcompy.di.DIScope`, supports multiple multiplexed logical channels via `attach_channel` and `detach_channel`, and executes each inbound RPC dispatch or stream inside an isolated per-call child scope providing `contextlib.AsyncExitStack`.

**Args:**

- `worker`: `WebWorker` declaration owning the bound procedures.
- `send`: Optional callback invoked with `(serialized_frame, binary_buffers)` for channel `0`. When omitted, attach channels with `attach_channel`.
- `task_runner`: Optional coroutine scheduler used to run asynchronous dispatch and stream tasks. Defaults to the worker task scheduler.
- `parent_scope`: Optional parent `webcompy.di.DIScope` inherited by this server's worker-lifetime scope.

**Raises:**

- `TypeError`: If `parent_scope` is neither `None` nor a `DIScope`.

#### Members

**`attach_channel`** (method)

```python
def attach_channel(self, send: Callable[[str, tuple[bytes, ...]], None]) -> int
```

Attach an outbound channel sender and return its unique channel ID.

**Args:**

- `send`: Callback invoked with `(serialized_frame, binary_buffers)` to transmit responses back over the attached channel.

**Returns:** Unique integer identifier assigned to the attached channel.

**Raises:**

- `WebComPyException`: If the server has already closed.

**`close`** (method)

```python
def close(self) -> None
```

Close all attached channels, cancel active tasks, and dispose the worker DI scope.

**`detach_channel`** (method)

```python
def detach_channel(self, channel_id: int) -> None
```

Detach a channel and cancel active streams owned by that channel.

**Args:**

- `channel_id`: Channel identifier previously returned by `attach_channel` or `0` for the primary channel.

**`di_scope`** (property)

```python
@property
def di_scope(self) -> DIScope
```

Worker-lifetime dependency injection scope for this server.

**`handle_message`** (method)

```python
def handle_message(
    self,
    raw_frame: str,
    buffers: Sequence[bytes] = (),
    *,
    channel_id: int = 0,
) -> None
```

Decode and dispatch an inbound frame arriving on `channel_id`.

**Args:**

- `raw_frame`: JSON-serialized outer frame carrying `"rpc"` and optional `"bin"` pointers.
- `buffers`: Ordered sequence of transferred binary buffers.
- `channel_id`: Logical channel identifier that received the frame.

## Internationalization (i18n)

### I18N_KEY

```python
I18N_KEY: InjectKey[object] = InjectKey[object]('webcompy-i18n')
```

Key: `webcompy.i18n._types:I18N_KEY` · Exports: `from webcompy.i18n import I18N_KEY`

DI key under which an application provides its `I18nManager`.

### I18nController

```python
class I18nController:
    def __init__(self, manager: I18nManager) -> None
```

Key: `webcompy.i18n._controller:I18nController` · Exports: `from webcompy.i18n import I18nController`

User-facing controls over the active locale returned by `use_i18n`.

**Args:**

- `manager`: I18n manager the controller operates on.

#### Members

**`locale`** (property)

```python
@property
def locale(self) -> str
```

Currently active locale.

**`set`** (method)

```python
def set(self, locale: str) -> None
```

Set the active locale.

**Args:**

- `locale`: Locale to activate.

### I18nManager

```python
class I18nManager:
    def __init__(
        self,
        catalogs: Mapping[str, Mapping[str, object]],
        *,
        default_locale: str,
        fallback_locale: str | None = None,
        supported_locales: Iterable[str] | None = None,
        initial_locale: str | None = None,
        persist: bool = True,
    ) -> None
```

Key: `webcompy.i18n._manager:I18nManager` · Exports: `from webcompy.i18n import I18nManager`

Reactive locale state holding a `Signal[str]` and message catalogs.

The manager resolves the active locale at construction (an explicit `initial_locale`, then the locale cookie, then `default_locale`) and exposes the translation function `t`, whose reads of the locale signal make template interpolations reactive. `set_locale` updates the signal and persists the choice to the locale cookie.

**Args:**

- `catalogs`: Locale-to-catalog mapping; keys resolve by dot path through nested dictionaries.
- `default_locale`: Locale used when nothing else determines the active locale.
- `fallback_locale`: Locale consulted after the exact locale and its language during message lookup; defaults to `default_locale`.
- `supported_locales`: Locales the application can render; defaults to the catalog keys. Governs normalization and resolution.
- `initial_locale`: Externally seeded locale that takes priority over the cookie/default resolution.
- `persist`: Whether `set_locale` writes the locale cookie.

**Attributes:**

- `locale`: Reactive signal holding the current locale.

#### Members

**`default_locale`** (property)

```python
@property
def default_locale(self) -> str
```

Locale used when nothing else determines the active locale.

**`fallback_locale`** (property)

```python
@property
def fallback_locale(self) -> str
```

Locale consulted after the exact locale and its language.

**`locale`** (property)

```python
@property
def locale(self) -> Signal[str]
```

Reactive signal holding the current locale.

**`set_locale`** (method)

```python
def set_locale(self, locale: str) -> None
```

Set the active locale, persisting it when persistence is enabled.

**Args:**

- `locale`: Locale to activate.

**`t`** (method)

```python
def t(self, key: str, *, count: int | float | None = None, **params: Any) -> str
```

Translate `key` against the current locale.

**Args:**

- `key`: Dot-path message key.
- `count`: Count driving plural selection; interpolated as `{count}` when provided.
- `**params`: Interpolation parameters.

**Returns:** The translated string, or the key when it is missing along the fallback chain.

**`value`** (property)

```python
@property
def value(self) -> str
```

Current locale.

### read_locale_from_cookie

```python
def read_locale_from_cookie(
    headers: Mapping[str, str] | Sequence[tuple[str, str]] | None,
) -> str | None
```

Key: `webcompy.i18n._server:read_locale_from_cookie` · Exports: `from webcompy.i18n import read_locale_from_cookie`

Extract the locale from the Cookie header.

**Args:**

- `headers`: Request headers as a mapping or a sequence of `(name, value)` pairs.

**Returns:** The requested locale, or `None` when the cookie is absent or empty.

### register_plural_rule

```python
def register_plural_rule(locale: str, rule: PluralRule, *, override: bool = False) -> None
```

Key: `webcompy.i18n._plural:register_plural_rule` · Exports: `from webcompy.i18n import register_plural_rule`

Register a plural-rule selector for a locale.

Locales are matched by their language part (`"de-AT"` falls back to `"de"`). The built-in table registers at registration time, so the Babel adapter or application code can replace or extend entries.

**Args:**

- `locale`: Locale tag the rule applies to.
- `rule`: Selector mapping a count to a CLDR category name.
- `override`: Replace an existing registration under the same locale.

**Raises:**

- `ValueError`: If the locale is already registered while `override` is `False`.

### resolve_locale

```python
def resolve_locale(
    headers: Mapping[str, str] | Sequence[tuple[str, str]] | None,
    supported_locales: Iterable[str],
    default_locale: str,
) -> str
```

Key: `webcompy.i18n._server:resolve_locale` · Exports: `from webcompy.i18n import resolve_locale`

Resolve the locale for a request from its headers.

Resolution order: the locale cookie if it matches a supported locale (exact tag or language part, selected deterministically in sorted candidate order), otherwise `default_locale`. The `Accept-Language` header is deliberately not consulted: server-side negotiation without an app-scoped transfer of the resolved value breaks first-render/ hydration agreement with the browser.

**Args:**

- `headers`: Request headers as a mapping or a sequence of `(name, value)` pairs.
- `supported_locales`: Locales the application can render.
- `default_locale`: Fallback locale when no supported cookie exists.

**Returns:** The resolved locale, always one of `supported_locales` or `default_locale`.

### use_i18n

```python
def use_i18n() -> tuple[Signal[str], Callable[..., str], I18nController]
```

Key: `webcompy.i18n._composable:use_i18n` · Exports: `from webcompy.i18n import use_i18n`

Resolve the reactive locale signal, translator, and controller from DI.

Requires an `I18nManager` to have been provided under `I18N_KEY` in the active DI scope.

**Returns:** A `(locale, t, controller)` triple: the reactive `Signal[str]` holding the locale, the translation function, and an `I18nController` bound to the same manager.

**Raises:**

- `LookupError`: If no i18n manager is registered in the active DI scope.
- `TypeError`: If the injected value is not an `I18nManager`.

<!-- generated:end -->

## Next steps

<!-- author:start:see-also -->
- Core guides: [HTTP & Async](/documents/basic/http-and-async), [Forms](/documents/basic/forms), and [Storage](/documents/basic/storage).
- Advanced guides: [Typed API Deep Dive](/documents/advanced/typed-api-deep-dive), [Persistence Patterns](/documents/advanced/persistence-patterns), [Typed Realtime](/documents/advanced/typed-realtime), [Signals and Streams](/documents/advanced/signal-stream), and [Internationalization](/documents/advanced/i18n).
<!-- author:end:see-also -->
