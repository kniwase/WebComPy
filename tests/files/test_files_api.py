"""Unit tests for webcompy.files public API: use_blob_url, helpers, and lazy exports."""

from __future__ import annotations

import asyncio
import subprocess
import sys
from typing import Any

import pytest

import webcompy
from webcompy.app import WebComPyApp
from webcompy.app._worker_context import WorkerAppRenderContext
from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope
from webcompy.elements import html
from webcompy.files import (
    LocalFile,
    download_bytes,
    download_text,
    extract_files,
    matches_accept,
    use_blob_url,
)
from webcompy.ports._host import HostPort
from webcompy.ports._keys import BLOB_URL_PORT_KEY, DOWNLOAD_PORT_KEY, FILE_PORT_KEY, HOST_PORT_KEY
from webcompy.ports._remote._transport import InMemoryRemoteTransport
from webcompy.signal import Signal, use_state
from webcompy_server._context import ServerRenderContext
from webcompy_server.ports import ServerBlobUrlPort, ServerDownloadPort, ServerFilePort, VirtualDOMEvent
from webcompy_testing import DownloadRecord, FakeBlobUrlPort, FakeFilePort, TestRenderer


class _QueuedHostPort(HostPort):
    def __init__(self) -> None:
        self.tasks: list[Any] = []

    def schedule_macro_task(self, callback: Any) -> None:
        self.tasks.append(callback)

    def add_window_event_listener(self, event_type: str, handler: Any) -> Any:
        return lambda: None

    def create_js_global_getter(self, name: str, *, wrapper: Any = None, default: Any = None) -> Any:
        return lambda: wrapper(None) if wrapper is not None else default

    def drain(self) -> None:
        while self.tasks:
            cb = self.tasks.pop(0)
            cb()


def test_use_blob_url_lifecycle_deferred_revocation_and_no_leaks() -> None:
    data_sig: Signal[bytes | None] = Signal(None)
    captured_url: list[Any] = []
    fake_blob = FakeBlobUrlPort()

    @define_component()
    def BlobPreviewPanel(_: ComponentContext[None]):
        url = use_blob_url(data_sig, "image/png")
        captured_url.append(url)
        return html.IMG({"src": url})

    parent_scope = DIScope()
    parent_scope.provide(BLOB_URL_PORT_KEY, fake_blob)

    with TestRenderer.render(BlobPreviewPanel, parent_scope=parent_scope) as result:
        url_sig = captured_url[0]
        assert url_sig.value is None
        assert fake_blob.active_urls == set()

        # Empty bytes b"" is a valid 0-byte Blob distinct from None
        data_sig.value = b""
        url_empty = url_sig.value
        assert url_empty is not None and url_empty.startswith("blob:fake://")
        assert fake_blob.blobs[url_empty] == (b"", "image/png")

        # Update to img1 then img2
        data_sig.value = b"img1"
        url1 = url_sig.value
        assert url1 is not None and url1 != url_empty

        data_sig.value = b"img2"
        url2 = url_sig.value
        assert url2 is not None and url2 != url1
        assert url_empty in fake_blob.revoked_urls
        assert url1 in fake_blob.revoked_urls
        assert fake_blob.active_urls == {url2}

        # Destroy component: active URL revoked synchronously and listener detached
        result._instance._remove_element()  # type: ignore[attr-defined]
        assert fake_blob.active_urls == set()
        assert url2 in fake_blob.revoked_urls

        revoked_before = len(fake_blob.revoked_urls)
        blobs_before = len(fake_blob.blobs)
        data_sig.value = b"img3"
        assert len(fake_blob.blobs) == blobs_before
        assert fake_blob.active_urls == set()
        assert len(fake_blob.revoked_urls) == revoked_before


def test_use_blob_url_deferred_macrotask_ordering_and_destroy_flushes_pending() -> None:
    from webcompy.di import provide

    data_sig: Signal[bytes | None] = Signal(b"first")
    queued_host = _QueuedHostPort()
    fake_blob = FakeBlobUrlPort()
    captured: list[Any] = []

    @define_component()
    def DeferredBlobPanel(_: ComponentContext[None]):
        provide(HOST_PORT_KEY, queued_host)
        url = use_blob_url(data_sig, "image/png")
        captured.append(url)
        return html.DIV({}, url)

    parent_scope = DIScope()
    parent_scope.provide(BLOB_URL_PORT_KEY, fake_blob)

    with TestRenderer.render(DeferredBlobPanel, parent_scope=parent_scope) as result:
        url_sig = captured[0]
        url1 = url_sig.value
        assert url1 is not None
        assert fake_blob.active_urls == {url1}

        data_sig.value = b"second"
        url2 = url_sig.value
        assert url2 is not None and url2 != url1
        # Before macro-task runs, url1 is still active (no broken-image flicker race)
        assert url1 in fake_blob.active_urls
        assert len(queued_host.tasks) == 1

        data_sig.value = b"third"
        url3 = url_sig.value
        assert url3 is not None and url3 != url2
        assert len(queued_host.tasks) == 2

        # Destroying the component synchronously flushes active AND pending revokes
        result._instance._remove_element()  # type: ignore[attr-defined]
        assert fake_blob.active_urls == set()
        assert set(fake_blob.revoked_urls) == {url1, url2, url3}
        revoked_count_after_destroy = len(fake_blob.revoked_urls)

        # Late macro-tasks draining after destroy are idempotent no-ops
        queued_host.drain()
        assert len(fake_blob.revoked_urls) == revoked_count_after_destroy
        assert fake_blob.active_urls == set()


def test_use_blob_url_outside_component_setup_warns_and_does_not_leak() -> None:
    data_sig: Signal[bytes | None] = Signal(b"outside")
    fake_blob = FakeBlobUrlPort()
    scope = DIScope()
    scope.provide(BLOB_URL_PORT_KEY, fake_blob)

    with scope, pytest.warns(UserWarning, match="outside component setup"):
        url_sig = use_blob_url(data_sig, "image/png")

    assert url_sig.value is None
    assert fake_blob.active_urls == set()
    data_sig.value = b"updated"
    assert url_sig.value is None
    assert fake_blob.active_urls == set()


def test_use_blob_url_and_helpers_ssr_noop() -> None:
    observed: dict[str, Any] = {}

    @define_component()
    def SsrFilePanel(_: ComponentContext[None]):
        data_sig = use_state(lambda: b"ssr-bytes")
        url = use_blob_url(data_sig, "image/png")
        observed["url"] = url.value
        observed["files"] = extract_files(VirtualDOMEvent("change"))
        download_bytes(b"123", "ssr.bin")
        download_text("hello", "ssr.txt")
        return html.DIV({}, "ssr-ok")

    app = WebComPyApp(root_component=SsrFilePanel)
    ctx = ServerRenderContext(app)
    try:
        rendered = asyncio.run(
            ctx.render_html(
                app_package_name="test_app",
                dev_mode=False,
                prerender=True,
                wheel_filename="webcompy.whl",
            )
        )
        assert "ssr-ok" in rendered
        assert observed["url"] is None
        assert observed["files"] == []
        assert isinstance(ctx.di_scope.inject(BLOB_URL_PORT_KEY), ServerBlobUrlPort)
        assert isinstance(ctx.di_scope.inject(FILE_PORT_KEY), ServerFilePort)
        assert isinstance(ctx.di_scope.inject(DOWNLOAD_PORT_KEY), ServerDownloadPort)
    finally:
        ctx.dispose()


def test_matches_accept_cases() -> None:
    csv_upper = LocalFile.from_text("DATA.CSV", "a,b", mime_type="")
    png = LocalFile.from_bytes("chart.png", b"\x89PNG", mime_type="image/png")
    pdf_param = LocalFile.from_bytes("doc.bin", b"%PDF", mime_type="application/pdf; charset=binary")
    txt = LocalFile.from_text("notes.txt", "hi", mime_type="text/plain")

    spec = ".CSV, image/*, application/pdf"
    assert matches_accept(csv_upper, spec) is True
    assert matches_accept(png, spec) is True
    assert matches_accept(pdf_param, spec) is True
    assert matches_accept(txt, spec) is False

    assert matches_accept(txt, "") is True
    assert matches_accept(txt, "   ,  ") is True
    assert matches_accept(txt, "*/*") is True
    assert matches_accept(txt, "text/plain; charset=utf-8") is True


def test_extract_files_and_download_helpers_in_test_renderer() -> None:
    extracted: list[LocalFile] = []

    @define_component()
    def FileActionPanel(_: ComponentContext[None]):
        def _on_drop(ev: Any) -> None:
            extracted.extend(extract_files(ev))

        def _on_dl_bytes(_ev: Any) -> None:
            download_bytes(b"\x89PNG", "plot.png", mime_type="image/png")

        def _on_dl_text(_ev: Any) -> None:
            download_text("a,b\n1,2", "data.csv", mime_type="text/csv")

        return html.DIV(
            {"@drop": _on_drop},
            html.BUTTON({"class": "dl-bytes", "@click": _on_dl_bytes}, "PNG"),
            html.BUTTON({"class": "dl-text", "@click": _on_dl_text}, "CSV"),
        )

    with TestRenderer.render(FileActionPanel) as result:
        f = LocalFile.from_text("input.csv", "x\n1", mime_type="text/csv")
        drop_ev = FakeFilePort.create_drop_event([f])
        div = result.query_selector("div")
        assert div is not None
        div.dispatchEvent(drop_ev)
        assert extracted == [f]

        buttons = result.query_selector_all("button")
        buttons[0].dispatchEvent(VirtualDOMEvent("click"))
        buttons[1].dispatchEvent(VirtualDOMEvent("click"))
        assert result.download_port is not None
        assert result.download_port.downloads == [
            DownloadRecord(filename="plot.png", data=b"\x89PNG", mime_type="image/png"),
            DownloadRecord(filename="data.csv", data=b"a,b\n1,2", mime_type="text/csv"),
        ]


def test_worker_app_render_context_lazy_ports_and_remote_download() -> None:
    @define_component()
    def WorkerDownloadPanel(_: ComponentContext[None]):
        return html.DIV({}, "worker-ok")

    app = WebComPyApp(root_component=WorkerDownloadPanel)
    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(app, transport)
    try:
        # Lazy factories remain uninstantiated until injected
        assert callable(ctx.di_scope._providers[BLOB_URL_PORT_KEY])
        assert callable(ctx.di_scope._providers[FILE_PORT_KEY])
        assert callable(ctx.di_scope._providers[DOWNLOAD_PORT_KEY])

        with ctx._activate():
            download_text("hello worker", "worker.txt", mime_type="text/plain")
        dl_msgs = [m for m in transport.sent_messages if m.get("type") == "download"]
        assert len(dl_msgs) == 1
        assert dl_msgs[0]["filename"] == "worker.txt"
        assert dl_msgs[0]["mime_type"] == "text/plain"
        assert dl_msgs[0]["buffer"] == b"hello worker"
    finally:
        ctx.dispose()


def test_top_level_lazy_reexports_keep_webcompy_files_unloaded() -> None:
    code = (
        "import sys, webcompy; "
        "assert 'webcompy.files' not in sys.modules; "
        "fn = webcompy.use_blob_url; "
        "assert 'webcompy.files' in sys.modules; "
        "assert webcompy.LocalFile is webcompy.files.LocalFile; "
        "assert webcompy.extract_files is webcompy.files.extract_files; "
        "assert webcompy.matches_accept is webcompy.files.matches_accept; "
        "assert webcompy.download_bytes is webcompy.files.download_bytes; "
        "assert webcompy.download_text is webcompy.files.download_text"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert hasattr(webcompy, "use_blob_url")
    assert hasattr(webcompy, "LocalFile")
    with pytest.raises(AttributeError):
        _ = webcompy._nonexistent_files_attr_  # type: ignore[attr-defined]
