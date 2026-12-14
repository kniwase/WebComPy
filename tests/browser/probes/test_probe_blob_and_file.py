"""PyScript browser probes for Blob Object URLs and ``File.slice()`` chunked reading."""

from __future__ import annotations


async def test_browser_blob_url_port_create_fetch_and_revoke(app) -> None:
    import js

    from webcompy.ports._browser._blob_url import BrowserBlobUrlPort

    port = BrowserBlobUrlPort()
    payload = b"\x89PNG\r\n\x1a\nwebcompy-blob-probe"
    url = port.create_object_url(payload, "image/png")
    empty_url = port.create_object_url(b"", "application/octet-stream")
    try:
        assert url.startswith("blob:")
        assert empty_url.startswith("blob:")

        resp = await js.fetch(url)
        assert bool(resp.ok)
        fetched = bytes(js.Uint8Array.new(await resp.arrayBuffer()).to_bytes())
        assert fetched == payload

        empty_resp = await js.fetch(empty_url)
        assert bool(empty_resp.ok)
        empty_fetched = bytes(js.Uint8Array.new(await empty_resp.arrayBuffer()).to_bytes())
        assert empty_fetched == b""
    finally:
        port.revoke_object_url(url)
        port.revoke_object_url(empty_url)

    revoked_failed = False
    try:
        await js.fetch(url)
    except Exception:
        revoked_failed = True
    assert revoked_failed


async def test_browser_local_file_slice_read_chunks(app) -> None:
    import js
    from pyodide.ffi import to_js

    from webcompy.ports._browser._file import _BrowserLocalFile

    raw = b"0123456789abcdef"
    opts = to_js(
        {"type": "application/octet-stream", "lastModified": 1700000000000},
        dict_converter=js.Object.fromEntries,
    )
    js_file = js.File.new([to_js(raw)], "sample.bin", opts)
    local_file = _BrowserLocalFile(js_file)

    assert local_file.name == "sample.bin"
    assert local_file.size == len(raw)
    assert local_file.mime_type == "application/octet-stream"
    assert local_file.last_modified == 1700000000000
    assert await local_file.read_bytes() == raw

    chunks = [chunk async for chunk in local_file.read_chunks(chunk_size=5)]
    assert chunks == [b"01234", b"56789", b"abcde", b"f"]

    empty_js_file = js.File.new([], "empty.bin")
    empty_local = _BrowserLocalFile(empty_js_file)
    assert empty_local.size == 0
    assert [chunk async for chunk in empty_local.read_chunks(chunk_size=4)] == []

    raised_value_error = False
    try:
        _ = [chunk async for chunk in local_file.read_chunks(chunk_size=0)]
    except ValueError:
        raised_value_error = True
    assert raised_value_error
