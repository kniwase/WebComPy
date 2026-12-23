import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from webcompy.ports import Response
from webcompy_server.ports import ServerFetchPort
from webcompy_testing import FakeFetchPort, RecordedRequest


def _response() -> Response:
    return Response(text="", headers={}, status_code=200, status_text="OK", ok=True)


class TestFakeFetchPortRecording:
    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-PORT-023")
    async def test_binary_body_passes_through_unchanged(self):
        port = FakeFetchPort(responses={("POST", "/api"): _response()})
        await port.fetch("/api", method="POST", body=b"\x00\x01\xff")
        assert port.requests[0].body == b"\x00\x01\xff"

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-PORT-011")
    async def test_requests_recorded_in_order(self):
        port = FakeFetchPort(responses={("GET", "/a"): _response(), ("POST", "/b"): _response()})
        await port.fetch("/a")
        await port.fetch("/b", method="POST", body="hello", headers={"x": "1"})
        assert [r.url for r in port.requests] == ["/a", "/b"]
        assert isinstance(port.requests[0], RecordedRequest)
        assert port.requests[1].body == "hello"
        assert port.requests[1].headers == {"x": "1"}

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-PORT-023")
    async def test_stream_records_request(self):
        port = FakeFetchPort(responses={("GET", "/s"): _response()}, streams={("GET", "/s"): ["chunk"]})
        stream = await port.stream("/s")
        async for _ in stream:
            pass
        assert len(port.requests) == 1
        assert port.requests[0].url == "/s"


class TestServerCacheKeyDeterminism:
    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-PORT-024")
    async def test_server_cache_key_deterministic_for_bytes(self):
        call_count = 0

        async def handler(request):
            nonlocal call_count
            call_count += 1
            return JSONResponse({"call": call_count})

        app = Starlette(routes=[Route("/api", endpoint=handler, methods=["POST"])])
        port = ServerFetchPort()
        port.configure(app, blocked_paths=[])

        body_ff = b"\xff" * 64
        first = await port.fetch("/api", method="POST", body=body_ff)
        second = await port.fetch("/api", method="POST", body=b"\xff" * 64)

        assert first.json() == {"call": 1}
        assert second.json() == {"call": 1}
        assert call_count == 1

        transfer_data = port.get_transfer_data()
        assert len(transfer_data) == 1
        cache_key = next(iter(transfer_data))
        assert str(body_ff) not in cache_key
