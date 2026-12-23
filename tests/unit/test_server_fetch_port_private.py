"""Private-internals tests for ServerFetchPort clone/client sharing.

Extracted from tests/acceptance/contracts/test_server_fetch_port.py: these
assertions target ``_clone_for_context`` / ``_prototype`` / ``_external_client``
identity, which has no observable public equivalent.
"""

from __future__ import annotations

import httpx
import pytest

from webcompy_server.ports import ServerFetchPort


class TestServerFetchPortClonePrivate:
    @pytest.mark.asyncio
    async def test_clone_propagates_unallocated_client(self):
        port = ServerFetchPort()
        clone = port._clone_for_context()
        assert clone._external_client is None

    @pytest.mark.asyncio
    async def test_clone_shares_lazily_created_client(self, monkeypatch):
        class _FakeClient:
            def __init__(self):
                self.closed = False

            async def request(self, method, url, *, headers=None, content=None):
                return httpx.Response(200, json={})

            async def aclose(self) -> None:
                self.closed = True

        fake = _FakeClient()
        monkeypatch.setattr("httpx.AsyncClient", lambda *args, **kwargs: fake)

        port = ServerFetchPort()
        await port.fetch("https://api.example.com/data")
        clone = port._clone_for_context()

        assert clone._external_client is fake

    @pytest.mark.asyncio
    async def test_clone_external_fetch_shares_prototype_client(self, monkeypatch):
        class _FakeClient:
            def __init__(self):
                self.requested_urls: list[str] = []

            async def request(self, method, url, *, headers=None, content=None):
                self.requested_urls.append(url)
                return httpx.Response(200, json={"ok": True})

            async def aclose(self) -> None:
                pass

        creations: list[str] = []
        fake = _FakeClient()
        monkeypatch.setattr(
            "httpx.AsyncClient",
            lambda *args, **kwargs: creations.append("client") or fake,
        )

        prototype = ServerFetchPort()
        clone = prototype._clone_for_context()

        response = await clone.fetch("https://api.example.com/data")

        assert response.ok is True
        assert prototype._external_client is fake, "the client must be created on the prototype so all clones share it"
        assert clone._external_client is None
        assert creations == ["client"]
        assert fake.requested_urls == ["https://api.example.com/data"]

    @pytest.mark.asyncio
    async def test_two_clones_share_single_external_client(self, monkeypatch):
        class _FakeClient:
            async def request(self, method, url, *, headers=None, content=None):
                return httpx.Response(200, json={"ok": True})

            async def aclose(self) -> None:
                pass

        creations: list[str] = []
        fake = _FakeClient()
        monkeypatch.setattr(
            "httpx.AsyncClient",
            lambda *args, **kwargs: creations.append("client") or fake,
        )

        prototype = ServerFetchPort()
        clone1 = prototype._clone_for_context()
        clone2 = prototype._clone_for_context()

        await clone1.fetch("https://api.example.com/one")
        await clone2.fetch("https://api.example.com/two")

        assert creations == ["client"], "a single external client must be shared across clones"
        assert prototype._external_client is fake
        assert clone1._prototype is prototype
        assert clone2._prototype is prototype
