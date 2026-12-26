"""Unit tests for webcompy.files public API: use_blob_url, helpers, and lazy exports."""

from __future__ import annotations

import asyncio
import subprocess
import sys
from typing import Any

import pytest

import webcompy
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope
from webcompy.elements import raw as html
from webcompy.files import (
    LocalFile,
    download_bytes,
    download_text,
    extract_files,
    matches_accept,
    use_blob_url,
)
from webcompy.ports import BLOB_URL_PORT_KEY, DOWNLOAD_PORT_KEY, FILE_PORT_KEY
from webcompy.signal import Signal, use_state
from webcompy_server import ServerRenderContext
from webcompy_server.ports import ServerBlobUrlPort, ServerDownloadPort, ServerFilePort, VirtualDOMEvent
from webcompy_testing import DownloadRecord, FakeBlobUrlPort, FakeFilePort, TestRenderer


@pytest.mark.spec("TEST-FILEIO-002")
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


@pytest.mark.spec("TEST-FILEIO-002")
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


@pytest.mark.spec("TEST-FILEIO-004")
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


@pytest.mark.spec("TEST-FILEIO-003")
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


@pytest.mark.spec("TEST-UIFILE-003")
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
    assert not hasattr(webcompy, "_nonexistent_files_attr_")
