import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from webcompy.ajax import HttpClient
from webcompy.di import DIScope
from webcompy.ports import FETCH_PORT_KEY, Response
from webcompy_server.ports import ServerFetchPort
from webcompy_testing import FakeFetchPort


def _make_port() -> FakeFetchPort:
    return FakeFetchPort(
        responses={("POST", "/submit"): Response(text="{}", headers={}, status_code=200, status_text="OK", ok=True)}
    )


def _content_type(port: FakeFetchPort) -> str:
    request = port.requests[0]
    return next(v for k, v in request.headers.items() if k.lower() == "content-type")


def _body_bytes(port: FakeFetchPort) -> bytes:
    body = port.requests[0].body
    assert isinstance(body, bytes)
    return body


async def _submit(form_data) -> FakeFetchPort:
    port = _make_port()
    scope = DIScope()
    scope.provide(FETCH_PORT_KEY, port)
    with scope:
        await HttpClient.post("/submit", form_data=form_data)
    return port


class TestMultipartFormData:
    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-JRPC-009")
    async def test_content_type_media_type_and_boundary(self):
        port = await _submit({"a": "1"})
        content_type = _content_type(port)
        assert content_type.startswith("multipart/form-data; boundary=")
        boundary = content_type.rsplit("=", 1)[1]
        assert boundary.isalnum()
        assert len(boundary) == 32

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-001")
    async def test_boundaries_are_unique(self):
        first_port = await _submit({"a": "1"})
        second_port = await _submit({"a": "1"})
        assert _content_type(first_port) != _content_type(second_port)

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-JRPC-006")
    async def test_text_field_framing(self):
        port = await _submit({"a": "1"})
        boundary = _content_type(port).rsplit("=", 1)[1]
        body = port.requests[0].body
        assert body == (
            f'--{boundary}\r\nContent-Disposition: form-data; name="a"\r\n\r\n1\r\n'.encode()
            + f"--{boundary}--\r\n".encode()
        )

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-JRPC-004")
    async def test_bytes_field_passes_through_verbatim(self):
        port = await _submit({"blob": b"\x00\x01\xff"})
        assert b"\x00\x01\xff" in _body_bytes(port)

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-JRPC-007")
    async def test_multiple_fields_preserve_order(self):
        port = await _submit({"a": "1", "b": "2", "c": "3"})
        body = _body_bytes(port)
        positions = [body.index(f'name="{name}"'.encode()) for name in ("a", "b", "c")]
        assert positions == sorted(positions)
        assert b'name="a"\r\n\r\n1\r\n' in body
        assert b'name="b"\r\n\r\n2\r\n' in body
        assert b'name="c"\r\n\r\n3\r\n' in body

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-001")
    async def test_terminator_present(self):
        port = await _submit({})
        boundary = _content_type(port).rsplit("=", 1)[1]
        assert port.requests[0].body == f"--{boundary}--\r\n".encode()

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-TAPI-008")
    async def test_multibyte_text_values_are_utf8_encoded(self):
        port = await _submit({"greeting": "こんにちは"})
        assert "こんにちは".encode() in _body_bytes(port)

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-TAPI-001")
    async def test_field_name_with_quote_or_crlf_raises(self):
        port = _make_port()
        scope = DIScope()
        scope.provide(FETCH_PORT_KEY, port)
        with scope:
            with pytest.raises(ValueError, match="form field name"):
                await HttpClient.post("/submit", form_data={'"bad"': "1"})
            with pytest.raises(ValueError, match="form field name"):
                await HttpClient.post("/submit", form_data={"a\r\nb": "1"})
        assert port.requests == []


class TestMultipartServerFetchPort:
    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-006")
    async def test_server_port_routes_multipart_body_to_asgi(self):
        received: dict[str, object] = {}

        async def handler(request):
            received["content_type"] = request.headers.get("content-type", "")
            received["body"] = await request.body()
            return JSONResponse({"ok": True})

        app = Starlette(routes=[Route("/submit", endpoint=handler, methods=["POST"])])
        server_port = ServerFetchPort()
        server_port.configure(app, blocked_paths=[])
        scope = DIScope()
        scope.provide(FETCH_PORT_KEY, server_port)
        with scope:
            response = await HttpClient.post("/submit", form_data={"a": "1"})
        assert response.ok is True
        content_type = str(received["content_type"])
        assert content_type.startswith("multipart/form-data; boundary=")
        boundary = content_type.rsplit("=", 1)[1]
        assert received["body"] == (
            f'--{boundary}\r\nContent-Disposition: form-data; name="a"\r\n\r\n1\r\n'.encode()
            + f"--{boundary}--\r\n".encode()
        )
