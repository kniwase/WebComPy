"""Unit tests for fake and server blob, file, download ports and FakeDOMNode.click."""

from __future__ import annotations

from typing import TYPE_CHECKING

from webcompy.components import ComponentContext, define_component
from webcompy.elements import html
from webcompy.files._local_file import LocalFile
from webcompy.ports._keys import BLOB_URL_PORT_KEY, DOWNLOAD_PORT_KEY, FILE_PORT_KEY
from webcompy_server.ports import (
    ServerBlobUrlPort,
    ServerDownloadPort,
    ServerFilePort,
    VirtualDOMEvent,
)
from webcompy_testing import (
    DownloadRecord,
    FakeBlobUrlPort,
    FakeDOMNode,
    FakeDownloadPort,
    FakeFilePort,
    TestRenderer,
)

if TYPE_CHECKING:
    import pytest


def test_server_ports_are_marked_noop() -> None:
    blob_port = ServerBlobUrlPort()
    assert blob_port.noop is True
    assert blob_port.create_object_url(b"abc", "image/png") == ""
    blob_port.revoke_object_url("blob:x")

    file_port = ServerFilePort()
    assert file_port.noop is True
    ev = VirtualDOMEvent("change")
    assert file_port.extract_files(ev) == []
    assert file_port.has_file_payload(ev) is False

    download_port = ServerDownloadPort()
    assert download_port.noop is True
    download_port.trigger_download(b"abc", "out.bin")
    download_port.trigger_download("hello", "out.txt", "text/plain")


def test_fake_blob_url_port_tracks_urls_and_payloads() -> None:
    port = FakeBlobUrlPort()
    url1 = port.create_object_url(b"png-bytes", "image/png")
    url2 = port.create_object_url(b"", "application/octet-stream")
    assert url1 == "blob:fake://1"
    assert url2 == "blob:fake://2"
    assert port.active_urls == {url1, url2}
    assert port.blobs[url1] == (b"png-bytes", "image/png")
    assert port.blobs[url2] == (b"", "application/octet-stream")

    port.revoke_object_url(url1)
    assert port.active_urls == {url2}
    assert port.revoked_urls == [url1]


def test_fake_file_port_extracts_from_drop_input_and_staged_queue() -> None:
    port = FakeFilePort()
    f1 = LocalFile.from_text("a.csv", "a,b\n1,2")
    f2 = LocalFile.from_bytes("b.bin", b"\x00\x01")

    drop_ev = FakeFilePort.create_drop_event([f1, f2])
    assert port.has_file_payload(drop_ev) is True
    assert port.extract_files(drop_ev) == [f1, f2]

    input_node = FakeDOMNode("input")
    input_node.files = [f1]
    captured: list[VirtualDOMEvent] = []
    input_node.addEventListener("change", lambda ev: captured.append(ev))
    input_node.dispatchEvent(VirtualDOMEvent("change"))
    change_ev = captured[0]
    assert port.has_file_payload(change_ev) is True
    assert port.extract_files(change_ev) == [f1]

    port.stage_files([f2])
    empty_ev = VirtualDOMEvent("change")
    assert port.has_file_payload(empty_ev) is True
    assert port.extract_files(empty_ev) == [f2]
    assert port.has_file_payload(empty_ev) is False
    assert port.extract_files(empty_ev) == []
    assert len(port.extracted_events) == 4


def test_fake_download_port_records_bytes_and_utf8_text() -> None:
    port = FakeDownloadPort()
    port.trigger_download(b"\x89PNG", "chart.png", "image/png")
    port.trigger_download("col1,col2\n1,2", "out.csv", "text/csv")
    assert port.downloads == [
        DownloadRecord(filename="chart.png", data=b"\x89PNG", mime_type="image/png"),
        DownloadRecord(filename="out.csv", data=b"col1,col2\n1,2", mime_type="text/csv"),
    ]


def test_fake_dom_node_click_increments_counter_and_dispatches_event() -> None:
    fired: list[str] = []
    node = FakeDOMNode("input")
    node.addEventListener("click", lambda ev: fired.append(ev.type))
    assert node.click_count == 0
    node.click()
    assert node.click_count == 1
    assert fired == ["click"]


def test_test_renderer_provisions_fake_ports() -> None:
    @define_component()
    def DummyPanel(_: ComponentContext[None]):
        return html.DIV({}, "ok")

    with TestRenderer.render(DummyPanel) as result:
        assert isinstance(result.blob_url_port, FakeBlobUrlPort)
        assert isinstance(result.file_port, FakeFilePort)
        assert isinstance(result.download_port, FakeDownloadPort)
        assert result._scope.inject(BLOB_URL_PORT_KEY) is result.blob_url_port
        assert result._scope.inject(FILE_PORT_KEY) is result.file_port
        assert result._scope.inject(DOWNLOAD_PORT_KEY) is result.download_port


def test_browser_file_port_extraction_priority_and_has_file_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    import webcompy.ports._browser._file as browser_file_mod
    from webcompy.ports._browser._file import BrowserFilePort, _BrowserLocalFile

    class _FakeJsNull:
        def __bool__(self) -> bool:
            return False

        def __getattr__(self, name: str) -> object:
            raise TypeError(f"Cannot read properties of null (reading '{name}')")

    js_null = _FakeJsNull()
    monkeypatch.setattr(
        browser_file_mod,
        "_resolve_web_globals",
        lambda *_a, **_kw: SimpleNamespace(
            pyscript=SimpleNamespace(ffi=SimpleNamespace(is_none=lambda v: v is None or v is js_null))
        ),
    )

    port = BrowserFilePort()

    fake_js_2 = SimpleNamespace(name="drop.png", size=34, type="image/png", lastModified=200)
    fake_js_3 = SimpleNamespace(name="input.txt", size=5, type="text/plain", lastModified=300)

    # 1. Native dataTransfer.files and dataTransfer.types
    dt_ev = SimpleNamespace(
        dataTransfer=SimpleNamespace(files=[fake_js_2], types=["text/plain", "Files"]),
        target=SimpleNamespace(files=[fake_js_3]),
    )
    assert port.has_file_payload(dt_ev) is True  # type: ignore[arg-type]
    dt_files = port.extract_files(dt_ev)  # type: ignore[arg-type]
    assert len(dt_files) == 1
    assert isinstance(dt_files[0], _BrowserLocalFile)
    assert [f.name for f in dt_files] == ["drop.png"]

    text_drag_ev = SimpleNamespace(
        dataTransfer=SimpleNamespace(files=[], types=["text/plain"]),
        target=None,
    )
    assert port.has_file_payload(text_drag_ev) is False  # type: ignore[arg-type]

    # 2. Native target.files / currentTarget.files fallback (with JS null dataTransfer)
    input_ev = SimpleNamespace(
        dataTransfer=js_null,
        target=SimpleNamespace(files=[fake_js_3]),
        currentTarget=js_null,
    )
    assert port.has_file_payload(input_ev) is True  # type: ignore[arg-type]
    assert [f.name for f in port.extract_files(input_ev)] == ["input.txt"]  # type: ignore[arg-type]

    ct_ev = SimpleNamespace(
        dataTransfer=None,
        target=SimpleNamespace(files=[]),
        currentTarget=SimpleNamespace(files=[fake_js_3]),
    )
    assert port.has_file_payload(ct_ev) is True  # type: ignore[arg-type]
    assert [f.name for f in port.extract_files(ct_ev)] == ["input.txt"]  # type: ignore[arg-type]
