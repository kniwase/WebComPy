from __future__ import annotations

import json

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from webcompy_server.ports import ServerFetchPort


class TestServerFetchCache:
    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-002")
    async def test_cache_population_on_self_site_get(self):
        async def handler(request):
            return JSONResponse({"data": "cached"})

        app = Starlette(routes=[Route("/api/data", endpoint=handler)])
        port = ServerFetchPort()
        port.configure(app, blocked_paths=[])

        response1 = await port.fetch("/api/data")
        assert response1.status_code == 200

        transfer_data = port.get_transfer_data()
        assert "/api/data" in transfer_data
        cached = transfer_data["/api/data"]
        assert cached.status_code == 200
        assert json.loads(cached.body) == {"data": "cached"}

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-007")
    async def test_cache_hit_returns_cached_response(self):
        call_count = 0

        async def handler(request):
            nonlocal call_count
            call_count += 1
            return JSONResponse({"call": call_count})

        app = Starlette(routes=[Route("/api/data", endpoint=handler)])
        port = ServerFetchPort()
        port.configure(app, blocked_paths=[])

        response1 = await port.fetch("/api/data")
        assert response1.json() == {"call": 1}
        assert call_count == 1

        response2 = await port.fetch("/api/data")
        assert response2.json() == {"call": 1}
        assert call_count == 1

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-010")
    async def test_cache_miss_makes_network_request(self):
        call_count = 0

        async def handler1(request):
            nonlocal call_count
            call_count += 1
            return JSONResponse({"data": "first"})

        async def handler2(request):
            nonlocal call_count
            call_count += 1
            return JSONResponse({"data": "second"})

        app = Starlette(
            routes=[
                Route("/api/data", endpoint=handler1),
                Route("/api/other", endpoint=handler2),
            ]
        )
        port = ServerFetchPort()
        port.configure(app, blocked_paths=[])

        await port.fetch("/api/data")
        assert call_count == 1
        assert "/api/data" in port.get_transfer_data()

        await port.fetch("/api/other")
        assert call_count == 2
        transfer_data = port.get_transfer_data()
        assert "/api/other" in transfer_data
        assert json.loads(transfer_data["/api/other"].body) == {"data": "second"}

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-008")
    async def test_non_get_cache_key_includes_method_and_body(self):
        posted_data = None

        async def post_handler(request):
            nonlocal posted_data
            posted_data = await request.json()
            return JSONResponse({"received": posted_data})

        app = Starlette(routes=[Route("/api/data", endpoint=post_handler, methods=["POST"])])
        port = ServerFetchPort()
        port.configure(app, blocked_paths=[])

        await port.fetch("/api/data", method="POST", body='{"key": "value1"}')
        post_cache_key = 'POST:/api/data:{"key": "value1"}'
        assert post_cache_key in port.get_transfer_data()

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-008")
    async def test_get_transfer_data_returns_correct_format(self):
        async def handler(request):
            return JSONResponse({"data": "ok"})

        app = Starlette(routes=[Route("/api/data", endpoint=handler)])
        port = ServerFetchPort()
        port.configure(app, blocked_paths=[])

        await port.fetch("/api/data")

        transfer_data = port.get_transfer_data()
        assert "/api/data" in transfer_data
        entry = transfer_data["/api/data"]
        assert entry.status_code == 200
        assert isinstance(entry.headers, dict)
        assert entry.body is not None

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-001")
    async def test_clear_cache_empties_the_cache(self):
        call_count = 0

        async def handler(request):
            nonlocal call_count
            call_count += 1
            return JSONResponse({"data": "ok", "call": call_count})

        app = Starlette(routes=[Route("/api/data", endpoint=handler)])
        port = ServerFetchPort()
        port.configure(app, blocked_paths=[])

        await port.fetch("/api/data")
        assert len(port.get_transfer_data()) > 0

        port.clear_cache()
        assert port.get_transfer_data() == {}

        response = await port.fetch("/api/data")
        assert call_count == 2
        assert response.json() == {"data": "ok", "call": 2}

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-003")
    async def test_external_urls_not_cached(self):
        async def handler(request):
            return JSONResponse({"data": "ok"})

        app = Starlette(routes=[Route("/api/data", endpoint=handler)])
        port = ServerFetchPort()
        port.configure(app, blocked_paths=[])

        await port.fetch("/api/data")
        assert len(port.get_transfer_data()) == 1
        assert "/api/data" in port.get_transfer_data()

        assert port.is_self_site_url("https://example.com/api") is False

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-008")
    async def test_get_transfer_data_excludes_external(self, monkeypatch):
        import httpx

        async def self_handler(request):
            return JSONResponse({"data": "self"})

        class _FakeClient:
            async def request(self, method, url, *, headers=None, content=None):
                return httpx.Response(200, json={"data": "ext"})

            async def aclose(self) -> None:
                pass

        fake = _FakeClient()
        monkeypatch.setattr("httpx.AsyncClient", lambda *args, **kwargs: fake)

        port = ServerFetchPort()
        app = Starlette(routes=[Route("/self/api", endpoint=self_handler)])
        port.configure(app, blocked_paths=[])

        await port.fetch("/self/api")
        await port.fetch("https://external.com/api")

        data = port.get_transfer_data()
        assert "/self/api" in data
        assert "https://external.com/api" not in data

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-SFETCH-008")
    async def test_get_transfer_data_includes_non_get(self):
        posted_data = None

        async def post_handler(request):
            nonlocal posted_data
            posted_data = await request.json()
            return JSONResponse({"received": posted_data})

        app = Starlette(routes=[Route("/api/data", endpoint=post_handler, methods=["POST"])])
        port = ServerFetchPort()
        port.configure(app, blocked_paths=[])

        await port.fetch("/api/data", method="POST", body='{"key": "val"}')

        data = port.get_transfer_data()
        post_key = 'POST:/api/data:{"key": "val"}'
        assert post_key in data
        assert data[post_key].status_code == 200
