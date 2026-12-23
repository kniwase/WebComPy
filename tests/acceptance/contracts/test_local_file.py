"""Unit tests for LocalFile, BufferLike, and BlobUrlPort/FilePort/DownloadPort ABCs."""

from __future__ import annotations

import asyncio
import sys

import pytest

from webcompy.files import LocalFile
from webcompy.ports import (
    BLOB_URL_PORT_KEY,
    DOWNLOAD_PORT_KEY,
    FILE_PORT_KEY,
    BlobUrlPort,
    DownloadPort,
    FilePort,
)


@pytest.mark.spec("TEST-FILEIO-001")
def test_local_file_from_bytes_and_chunk_boundaries() -> None:
    f = LocalFile.from_bytes(
        "sample.bin",
        b"abcdefghij",
        mime_type="application/octet-stream",
        last_modified=1700000000000,
    )
    assert f.name == "sample.bin"
    assert f.size == 10
    assert f.mime_type == "application/octet-stream"
    assert f.last_modified == 1700000000000

    async def _run() -> None:
        assert await f.read_bytes() == b"abcdefghij"
        chunks = [chunk async for chunk in f.read_chunks(chunk_size=4)]
        assert chunks == [b"abcd", b"efgh", b"ij"]
        exact = [chunk async for chunk in f.read_chunks(chunk_size=5)]
        assert exact == [b"abcde", b"fghij"]
        single = [chunk async for chunk in f.read_chunks(chunk_size=1024)]
        assert single == [b"abcdefghij"]

    asyncio.run(_run())


@pytest.mark.spec("TEST-FILEIO-001")
def test_local_file_from_bytes_accepts_bytearray_and_memoryview() -> None:
    ba = bytearray(b"hello")
    f1 = LocalFile.from_bytes("a.bin", ba)
    ba[0] = ord("X")
    f2 = LocalFile.from_bytes("b.bin", memoryview(b"world"))

    async def _run() -> None:
        assert await f1.read_bytes() == b"hello"
        assert await f2.read_bytes() == b"world"

    asyncio.run(_run())


@pytest.mark.spec("TEST-FILEIO-001")
def test_local_file_zero_byte_file() -> None:
    f = LocalFile.from_bytes("empty.bin", b"")
    assert f.size == 0

    async def _run() -> None:
        assert await f.read_bytes() == b""
        assert await f.read_text() == ""
        chunks = [chunk async for chunk in f.read_chunks(chunk_size=4)]
        assert chunks == []

    asyncio.run(_run())


@pytest.mark.parametrize("bad_size", [0, -1, -1024])
@pytest.mark.spec("TEST-FILEIO-001")
def test_local_file_invalid_chunk_size_raises(bad_size: int) -> None:
    f = LocalFile.from_bytes("sample.bin", b"abc")

    async def _run() -> None:
        with pytest.raises(ValueError, match="chunk_size"):
            _ = [chunk async for chunk in f.read_chunks(chunk_size=bad_size)]

    asyncio.run(_run())


@pytest.mark.spec("TEST-FILEIO-001")
def test_local_file_from_text_and_multibyte_utf8() -> None:
    text = "こんにちは 🌍 WebComPy\nline2"
    f = LocalFile.from_text("greeting.txt", text, last_modified=42)
    assert f.name == "greeting.txt"
    assert f.mime_type == "text/plain;charset=utf-8"
    assert f.size == len(text.encode("utf-8"))
    assert f.last_modified == 42

    async def _run() -> None:
        assert await f.read_text() == text
        reassembled = b"".join([chunk async for chunk in f.read_chunks(chunk_size=3)])
        assert reassembled.decode("utf-8") == text

    asyncio.run(_run())


@pytest.mark.spec("TEST-FILEIO-002")
def test_port_abcs_cannot_be_instantiated_directly() -> None:
    with pytest.raises(TypeError):
        BlobUrlPort()  # type: ignore[abstract]
    with pytest.raises(TypeError):
        FilePort()  # type: ignore[abstract]
    with pytest.raises(TypeError):
        DownloadPort()  # type: ignore[abstract]


@pytest.mark.spec("TEST-FILEIO-002")
def test_port_keys_and_lazy_import_boundary() -> None:
    assert BLOB_URL_PORT_KEY.name == "webcompy-port-blob-url"
    assert FILE_PORT_KEY.name == "webcompy-port-file"
    assert DOWNLOAD_PORT_KEY.name == "webcompy-port-download"
    assert BlobUrlPort.noop is False
    assert FilePort.noop is False
    assert DownloadPort.noop is False
    assert "webcompy.files" in sys.modules
