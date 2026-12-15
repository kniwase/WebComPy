---
title: Files & Blobs
description: Render binary bytes via leak-free blob: Object URLs with use_blob_url(), read local files and chunks via LocalFile and extract_files(), and trigger browser-safe downloads with download_bytes() and download_text().
---

# Files & Blobs

`webcompy.files` provides first-party, dual-environment primitives for local-first binary I/O in WebComPy:

- **`use_blob_url()`**: Turn a reactive `Signal` of `bytes`, `bytearray`, or `memoryview` into a `ReadonlySignal[str | None]` holding a `blob:` Object URL with deferred macro-task revocation and deterministic cleanup on unmount.
- **`LocalFile` & `extract_files()`**: Read local user files from `<input type="file">` `change` events or drag-and-drop `drop` events asynchronously (`read_bytes()`, `read_text()`, and `File.slice()`-based `read_chunks()`), plus `matches_accept()` for HTML `accept` validation.
- **`download_bytes()` & `download_text()`**: Trigger browser-safe client downloads with delayed Object URL cleanup (compatible with Chromium, Firefox, and Safari).

All six runtime helpers (`LocalFile`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, `download_text`) are also lazily re-exported from top-level `webcompy`.

## Zero-Base64 Object URLs with `use_blob_url()`

When a [Web Worker](/documents/advanced/web-workers) returns binary image bytes (such as a Matplotlib PNG), pass the reactive bytes signal directly to `use_blob_url()` instead of encoding a `data:image/png;base64,...` string:

```python
from webcompy import download_bytes, use_blob_url, use_computed, use_state
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html


@define_component()
def ChartViewer(_: ComponentContext[None]):
    png_bytes = use_state(lambda: None)
    image_url = use_blob_url(png_bytes, mime_type="image/png")

    return html.DIV(
        {},
        html.IMG(
            {
                "alt": "Generated chart",
                "src": use_computed(lambda: image_url.value or ""),
                "style": use_computed(lambda: "" if image_url.value else "display: none;"),
            }
        ),
        html.BUTTON(
            {
                "type": "button",
                "@click": lambda _ev: download_bytes(
                    png_bytes.value, "chart.png", mime_type="image/png"
                )
                if png_bytes.value is not None
                else None,
            },
            "Download PNG",
        ),
    )
```

Key guarantees:

- **Empty bytes (`b""`) vs `None`**: `None` yields `None` (no URL minted); `b""` mints a valid 0-byte `Blob` URL.
- **No flicker, no leaks**: Superseded URLs are revoked on the next macro-task after the new URL is published, and component teardown (`on_before_destroy`) detaches the listener and synchronously revokes the active URL plus any pending URLs.
- **No SSR hydration payload bloat**: `use_blob_url()` wraps `use_readonly_signal(None)` and degrades to `None` under `ServerRenderContext`.

## Reading Local Files & Streaming Chunks

Use `extract_files(event)` in `<input type="file">` `@change` or `@drop` handlers, validate with `matches_accept(file, accept)`, and read either all at once or in bounded chunks:

```python
from webcompy.aio import AsyncWrapper
from webcompy.components import ComponentContext, define_component
from webcompy.elements import DOMEvent, html
from webcompy.files import extract_files, matches_accept
from webcompy.signal import use_state


@define_component()
def CsvLoader(_: ComponentContext[None]):
    summary = use_state(lambda: "Select a CSV file")

    @AsyncWrapper()
    async def _on_change(ev: DOMEvent) -> None:
        files = extract_files(ev)
        if not files:
            return
        file = files[0]
        if not matches_accept(file, ".csv, text/csv"):
            summary.value = f"Unsupported file: {file.name}"
            return
        total = 0
        async for chunk in file.read_chunks(chunk_size=256 * 1024):
            total += len(chunk)
        summary.value = f"Streamed {file.name} ({total:,} bytes)"

    return html.DIV(
        {},
        html.INPUT({"type": "file", "accept": ".csv,text/csv", "@change": _on_change}),
        html.P({}, summary),
    )
```

> **Note**: In `micropython-worker` mode, registering `@dragover` or `@drop` automatically requests synchronous `preventDefault()` on the host thread. In default main-thread `pyodide` mode, browser drag-and-drop requires an explicit `@dragover` handler calling `ev.preventDefault()` so `@drop` fires instead of navigating to the dropped file.

## Client Downloads (`download_bytes()` & `download_text()`)

- `download_bytes(data, filename, *, mime_type="application/octet-stream")` saves binary buffers (`bytes`, `bytearray`, `memoryview`).
- `download_text(text, filename, *, mime_type="text/plain;charset=utf-8")` encodes text as UTF-8 and triggers a download.

## Dual-Environment & Testing Ports

`webcompy.files` is backed by three narrow, lazily-provisioned ports (`BLOB_URL_PORT_KEY`, `FILE_PORT_KEY`, `DOWNLOAD_PORT_KEY`):

| Context | `BlobUrlPort` | `FilePort` | `DownloadPort` |
|---|---|---|---|
| Browser (`pyodide`) | `BrowserBlobUrlPort` | `BrowserFilePort` | `BrowserDownloadPort` |
| Hybrid (`micropython-worker`) | `BrowserBlobUrlPort` | `BrowserFilePort` | `RemoteDownloadPort` |
| Server (SSR / SSG) | `ServerBlobUrlPort` (`noop=True`) | `ServerFilePort` (`noop=True`) | `ServerDownloadPort` (`noop=True`) |
| Testing (`TestRenderer`) | `FakeBlobUrlPort` | `FakeFilePort` | `FakeDownloadPort` |

In browserless unit tests, construct in-memory files with `LocalFile.from_bytes()` / `LocalFile.from_text()`, dispatch drops with `FakeFilePort.create_drop_event()`, and assert on `result.blob_url_port.active_urls` and `result.download_port.downloads`.

## Next steps

- See `use_blob_url()` and `download_bytes()` running live in [Matplotlib in Worker](/documents/examples/worker-matplotlib).
- Review the full signatures in the [Data, Forms & i18n API](/documents/api/data).
