"""Unit tests for webcompy.files public API: use_blob_url, helpers, and lazy exports."""

from __future__ import annotations

from typing import Any

from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope
from webcompy.elements import raw as html
from webcompy.files import (
    use_blob_url,
)
from webcompy.ports._host import HostPort
from webcompy.ports._keys import BLOB_URL_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import Signal
from webcompy_testing import FakeBlobUrlPort, TestRenderer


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
