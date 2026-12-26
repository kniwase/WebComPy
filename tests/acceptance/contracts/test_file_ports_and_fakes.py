"""Unit tests for fake and server blob, file, download ports and FakeDOMNode.click."""

from __future__ import annotations

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.files import LocalFile
from webcompy.ports import BLOB_URL_PORT_KEY, DOWNLOAD_PORT_KEY, FILE_PORT_KEY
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


@pytest.mark.spec("TEST-FILEIO-003")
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


@pytest.mark.spec("TEST-FILEIO-002")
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


@pytest.mark.spec("TEST-FILEIO-003")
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


@pytest.mark.spec("TEST-FILEIO-005")
def test_fake_download_port_records_bytes_and_utf8_text() -> None:
    port = FakeDownloadPort()
    port.trigger_download(b"\x89PNG", "chart.png", "image/png")
    port.trigger_download("col1,col2\n1,2", "out.csv", "text/csv")
    assert port.downloads == [
        DownloadRecord(filename="chart.png", data=b"\x89PNG", mime_type="image/png"),
        DownloadRecord(filename="out.csv", data=b"col1,col2\n1,2", mime_type="text/csv"),
    ]


@pytest.mark.spec("TEST-TESTMOD-001")
def test_fake_dom_node_click_increments_counter_and_dispatches_event() -> None:
    fired: list[str] = []
    node = FakeDOMNode("input")
    node.addEventListener("click", lambda ev: fired.append(ev.type))
    assert node.click_count == 0
    node.click()
    assert node.click_count == 1
    assert fired == ["click"]


@pytest.mark.spec("TEST-FILEIO-002")
def test_test_renderer_provisions_fake_ports() -> None:
    from webcompy.di import inject

    captured: dict[str, object] = {}

    @define_component()
    def DummyPanel(_: ComponentContext[None]):
        captured["blob"] = inject(BLOB_URL_PORT_KEY)
        captured["file"] = inject(FILE_PORT_KEY)
        captured["download"] = inject(DOWNLOAD_PORT_KEY)
        return html.DIV({}, "ok")

    with TestRenderer.render(DummyPanel) as result:
        assert isinstance(result.blob_url_port, FakeBlobUrlPort)
        assert isinstance(result.file_port, FakeFilePort)
        assert isinstance(result.download_port, FakeDownloadPort)
        assert captured["blob"] is result.blob_url_port
        assert captured["file"] is result.file_port
        assert captured["download"] is result.download_port
