from __future__ import annotations

import asyncio
import base64
from typing import Any

import pytest

from webcompy.di._keys import RESOURCE_DATA_KEY
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.exception import WebComPyException
from webcompy.ports import ResourceNotFoundError
from webcompy.ports._browser._resource import BrowserResourcePort
from webcompy.ports._fetch import Response
from webcompy.ports._keys import FETCH_PORT_KEY


@pytest.fixture(autouse=True)
def _patch_environment(monkeypatch):
    monkeypatch.setattr("webcompy.utils._environment.ENVIRONMENT", "pyscript")
    monkeypatch.setattr("webcompy.ports._browser._resource.is_live_client", lambda: True)


def _make_response(
    text: str,
    status_code: int = 200,
    ok: bool | None = None,
    content: bytes | None = None,
) -> Response:
    return Response(
        text=text,
        content=content if content is not None else text.encode("utf-8"),
        headers={"content-type": "text/plain"},
        status_code=status_code,
        status_text="OK" if status_code < 400 else "Error",
        ok=ok if ok is not None else status_code < 400,
    )


class FakeFetchPort:
    """Simple test double for ``FetchPort``."""

    def __init__(
        self,
        response: Response | None = None,
        side_effect: BaseException | None = None,
    ) -> None:
        self.response = response
        self.side_effect = side_effect
        self.calls: list[Any] = []

    async def fetch(self, url: str, **_kwargs: Any) -> Response:
        self.calls.append(url)
        if self.side_effect is not None:
            raise self.side_effect
        assert self.response is not None
        return self.response


@pytest.fixture
def scope_with_payload():
    scope = DIScope()
    encoded = base64.b64encode(b"hello world").decode("ascii")
    scope.provide(RESOURCE_DATA_KEY, {"a.html": encoded})
    token = _active_di_scope.set(scope)
    yield scope
    _active_di_scope.reset(token)


@pytest.fixture
def scope_with_fake_fetch():
    scope = DIScope()
    scope.provide(RESOURCE_DATA_KEY, {})
    fetch_port = FakeFetchPort(response=_make_response("from network"))
    scope.provide(FETCH_PORT_KEY, fetch_port)
    token = _active_di_scope.set(scope)
    yield scope, fetch_port
    _active_di_scope.reset(token)


@pytest.fixture
def scope_with_empty_fetch():
    """Scope with RESOURCE_DATA_KEY but no FetchPort."""
    scope = DIScope()
    scope.provide(RESOURCE_DATA_KEY, {})
    token = _active_di_scope.set(scope)
    yield scope
    _active_di_scope.reset(token)


class TestBrowserResourcePortEnvironment:
    def test_raises_when_not_pyscript(self, monkeypatch):
        monkeypatch.setattr("webcompy.ports._browser._resource.is_live_client", lambda: False)
        with pytest.raises(WebComPyException, match="browser environment"):
            BrowserResourcePort(base_url="/")

    def test_constructed_when_pyscript(self):
        port = BrowserResourcePort(base_url="/")
        assert port is not None


class TestBrowserResourcePortValidation:
    def test_empty_path_rejected(self):
        port = BrowserResourcePort(base_url="/")
        with pytest.raises(ResourceNotFoundError, match="empty path"):
            port._validate("")

    def test_absolute_path_rejected(self):
        port = BrowserResourcePort(base_url="/")
        with pytest.raises(ResourceNotFoundError, match="path must be relative"):
            port._validate("/etc/passwd")

    def test_traversal_rejected(self):
        port = BrowserResourcePort(base_url="/")
        with pytest.raises(ResourceNotFoundError, match=r"\.\."):
            port._validate("../escape.txt")

    def test_nested_traversal_rejected(self):
        port = BrowserResourcePort(base_url="/")
        with pytest.raises(ResourceNotFoundError, match=r"\.\."):
            port._validate("a/../../b.html")

    def test_valid_path_accepted(self):
        port = BrowserResourcePort(base_url="/")
        port._validate("templates/card.html")


class TestBrowserResourcePortPayloadLookup:
    @pytest.mark.asyncio
    async def test_load_text_from_payload(self, scope_with_payload):
        port = BrowserResourcePort(base_url="/")
        text = await port.load_text("a.html")
        assert text == "hello world"

    @pytest.mark.asyncio
    async def test_load_bytes_from_payload(self, scope_with_payload):
        port = BrowserResourcePort(base_url="/")
        content = await port.load_bytes("a.html")
        assert content == b"hello world"


class TestBrowserResourcePortFetchFallback:
    @pytest.mark.asyncio
    async def test_fetch_triggered_for_payload_miss(self, scope_with_fake_fetch):
        _, fetch_port = scope_with_fake_fetch
        port = BrowserResourcePort(base_url="/")
        text = await port.load_text("late.html")
        assert text == "from network"
        assert len(fetch_port.calls) == 1
        assert fetch_port.calls[0] == "/_webcompy-resource/late.html"

    @pytest.mark.asyncio
    async def test_fetch_caches_result_for_subsequent_loads(self, scope_with_fake_fetch):
        _, fetch_port = scope_with_fake_fetch
        port = BrowserResourcePort(base_url="/")
        first = await port.load_text("late.html")
        second = await port.load_text("late.html")
        assert first == "from network"
        assert second == "from network"
        assert len(fetch_port.calls) == 1

    @pytest.mark.asyncio
    async def test_fetch_url_uses_configured_base_url(self, scope_with_fake_fetch):
        _, fetch_port = scope_with_fake_fetch
        port = BrowserResourcePort(base_url="/myapp")
        await port.load_text("late.html")
        assert fetch_port.calls[0] == "/myapp/_webcompy-resource/late.html"

    @pytest.mark.asyncio
    async def test_base_url_strips_trailing_slash(self, scope_with_fake_fetch):
        _, fetch_port = scope_with_fake_fetch
        port = BrowserResourcePort(base_url="/myapp/")
        await port.load_text("late.html")
        url = fetch_port.calls[0]
        assert url == "/myapp/_webcompy-resource/late.html"
        # No double slash between base_url and the prefix
        assert "//" not in url.replace("://", "")

    @pytest.mark.asyncio
    async def test_load_bytes_via_fetch_uses_response_content(self, scope_with_fake_fetch):
        """``load_bytes`` returns ``response.content`` directly, not a UTF-8
        roundtrip through ``response.text``.
        """
        _ = scope_with_fake_fetch
        port = BrowserResourcePort(base_url="/")
        content = await port.load_bytes("late.html")
        assert content == b"from network"

    @pytest.mark.asyncio
    async def test_load_bytes_preserves_binary_content(self):
        """Binary content fetched via ``load_bytes`` must survive the
        text→bytes roundtrip intact. Set up a fake fetch that returns
        binary data in ``content`` that differs from ``text.encode()``.
        """
        raw = b"\x89PNG\x0d\x0a\x1a\x0a"  # PNG header
        scope = DIScope()
        scope.provide(RESOURCE_DATA_KEY, {})
        fetch_port = FakeFetchPort(response=_make_response("text fallback", content=raw))
        scope.provide(FETCH_PORT_KEY, fetch_port)
        token = _active_di_scope.set(scope)
        try:
            port = BrowserResourcePort(base_url="/")
            result = await port.load_bytes("img.png")
            assert result == raw
            assert result != b"text fallback"
        finally:
            _active_di_scope.reset(token)


class TestBrowserResourcePortFetchFailures:
    @pytest.mark.asyncio
    async def test_404_raises_resource_not_found(self):
        scope = DIScope()
        scope.provide(RESOURCE_DATA_KEY, {})
        fetch_port = FakeFetchPort(response=_make_response("Not Found", status_code=404, ok=False))
        scope.provide(FETCH_PORT_KEY, fetch_port)
        token = _active_di_scope.set(scope)
        try:
            port = BrowserResourcePort(base_url="/")
            with pytest.raises(ResourceNotFoundError, match=r"late\.html"):
                await port.load_text("late.html")
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_error_message_mentions_payload_miss_and_fetch(self):
        scope = DIScope()
        scope.provide(RESOURCE_DATA_KEY, {})
        fetch_port = FakeFetchPort(response=_make_response("Not Found", status_code=404, ok=False))
        scope.provide(FETCH_PORT_KEY, fetch_port)
        token = _active_di_scope.set(scope)
        try:
            port = BrowserResourcePort(base_url="/")
            with pytest.raises(ResourceNotFoundError) as excinfo:
                await port.load_text("late.html")
            message = str(excinfo.value)
            assert "payload miss" in message
            assert "fetch" in message.lower()
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_fetch_exception_raises_resource_not_found(self):
        scope = DIScope()
        scope.provide(RESOURCE_DATA_KEY, {})
        fetch_port = FakeFetchPort(side_effect=Exception("network down"))
        scope.provide(FETCH_PORT_KEY, fetch_port)
        token = _active_di_scope.set(scope)
        try:
            port = BrowserResourcePort(base_url="/")
            with pytest.raises(ResourceNotFoundError):
                await port.load_text("late.html")
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_missing_fetch_port_raises(self, scope_with_empty_fetch):
        _ = scope_with_empty_fetch
        port = BrowserResourcePort(base_url="/")
        with pytest.raises(ResourceNotFoundError):
            await port.load_text("late.html")


class _GatedFetchPort:
    def __init__(self, responses: list[Response] | None = None, side_effect: BaseException | None = None) -> None:
        self.responses = list(responses or [])
        self.side_effect = side_effect
        self.calls: list[str] = []
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def fetch(self, url: str, **_kwargs: Any) -> Response:
        self.calls.append(url)
        response = self.responses.pop(0) if self.responses else None
        self.started.set()
        await self.release.wait()
        if self.side_effect is not None:
            raise self.side_effect
        assert response is not None
        return response


class TestBrowserResourcePortVersioning:
    @pytest.mark.asyncio
    async def test_resource_version_appended_to_url(self, scope_with_fake_fetch):
        _, fetch_port = scope_with_fake_fetch
        port = BrowserResourcePort(base_url="/myapp/", resource_version="a1b2c3d4")
        text = await port.load_text("documents/guide.md")
        assert text == "from network"
        assert fetch_port.calls == ["/myapp/_webcompy-resource/documents/guide.md?v=a1b2c3d4"]

    @pytest.mark.asyncio
    async def test_blank_resource_version_omits_query(self, scope_with_fake_fetch):
        _, fetch_port = scope_with_fake_fetch
        port = BrowserResourcePort(base_url="/", resource_version="   ")
        await port.load_text("documents/guide.md")
        assert fetch_port.calls == ["/_webcompy-resource/documents/guide.md"]

    @pytest.mark.asyncio
    async def test_resource_version_is_url_encoded(self, scope_with_fake_fetch):
        _, fetch_port = scope_with_fake_fetch
        port = BrowserResourcePort(base_url="/", resource_version="v1+a&b=c")
        await port.load_text("documents/guide.md")
        assert fetch_port.calls == ["/_webcompy-resource/documents/guide.md?v=v1%2Ba%26b%3Dc"]


class TestBrowserResourcePortDeduplication:
    @pytest.mark.asyncio
    async def test_concurrent_preload_and_load_coalesce_into_one_fetch(self):
        scope = DIScope()
        scope.provide(RESOURCE_DATA_KEY, {})
        fetch_port = _GatedFetchPort(responses=[_make_response("prefetched body")])
        scope.provide(FETCH_PORT_KEY, fetch_port)
        token = _active_di_scope.set(scope)
        try:
            port = BrowserResourcePort(base_url="/", resource_version="deadbeef")
            preload_task = asyncio.create_task(port.preload(["documents/a.md"]))
            await fetch_port.started.wait()
            load_task = asyncio.create_task(port.load_text("documents/a.md"))
            await asyncio.sleep(0)
            assert len(fetch_port.calls) == 1
            fetch_port.release.set()
            preload_res, loaded = await asyncio.gather(preload_task, load_task)
            assert preload_res is None
            assert loaded == "prefetched body"
            assert fetch_port.calls == ["/_webcompy-resource/documents/a.md?v=deadbeef"]
            assert port._inflight == {}
            assert port._preloaded["documents/a.md"] == b"prefetched body"
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_concurrent_load_text_and_load_bytes_share_single_fetch(self):
        scope = DIScope()
        scope.provide(RESOURCE_DATA_KEY, {})
        fetch_port = _GatedFetchPort(responses=[_make_response("shared bytes")])
        scope.provide(FETCH_PORT_KEY, fetch_port)
        token = _active_di_scope.set(scope)
        try:
            port = BrowserResourcePort(base_url="/")
            t1 = asyncio.create_task(port.load_text("shared.txt"))
            await fetch_port.started.wait()
            t2 = asyncio.create_task(port.load_bytes("shared.txt"))
            await asyncio.sleep(0)
            assert len(fetch_port.calls) == 1
            fetch_port.release.set()
            res_text, res_bytes = await asyncio.gather(t1, t2)
            assert res_text == "shared bytes"
            assert res_bytes == b"shared bytes"
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_preload_failure_is_non_fatal_and_clears_inflight(self):
        scope = DIScope()
        scope.provide(RESOURCE_DATA_KEY, {})
        fetch_port = FakeFetchPort(response=_make_response("Not Found", status_code=404, ok=False))
        scope.provide(FETCH_PORT_KEY, fetch_port)
        token = _active_di_scope.set(scope)
        try:
            port = BrowserResourcePort(base_url="/")
            await port.preload(["missing.md"])
            assert port._inflight == {}
            assert "missing.md" not in port._preloaded
            with pytest.raises(ResourceNotFoundError):
                await port.load_text("missing.md")
            assert len(fetch_port.calls) == 2
            assert port._inflight == {}
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_cancelling_follower_keeps_leader_priming_cache(self):
        scope = DIScope()
        scope.provide(RESOURCE_DATA_KEY, {})
        fetch_port = _GatedFetchPort(responses=[_make_response("completed body")])
        scope.provide(FETCH_PORT_KEY, fetch_port)
        token = _active_di_scope.set(scope)
        try:
            port = BrowserResourcePort(base_url="/")
            preload_task = asyncio.create_task(port.preload(["doc.md"]))
            await fetch_port.started.wait()
            follower = asyncio.create_task(port.load_text("doc.md"))
            await asyncio.sleep(0)
            follower.cancel()
            with pytest.raises(asyncio.CancelledError):
                await follower
            fetch_port.release.set()
            await preload_task
            assert port._preloaded["doc.md"] == b"completed body"
            assert port._inflight == {}
            assert await port.load_text("doc.md") == "completed body"
            assert len(fetch_port.calls) == 1
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_cancelling_leader_lets_follower_retry_cleanly(self):
        scope = DIScope()
        scope.provide(RESOURCE_DATA_KEY, {})
        fetch_port = _GatedFetchPort(
            responses=[_make_response("unused"), _make_response("recovered body")],
        )
        scope.provide(FETCH_PORT_KEY, fetch_port)
        token = _active_di_scope.set(scope)
        try:
            port = BrowserResourcePort(base_url="/")
            leader = asyncio.create_task(port.load_text("doc.md"))
            await fetch_port.started.wait()
            follower = asyncio.create_task(port.load_text("doc.md"))
            await asyncio.sleep(0)
            leader.cancel()
            with pytest.raises(asyncio.CancelledError):
                await leader
            fetch_port.release.set()
            assert await follower == "recovered body"
            assert port._inflight == {}
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_concurrent_leader_failure_propagates_to_follower_and_clears_inflight(self):
        scope = DIScope()
        scope.provide(RESOURCE_DATA_KEY, {})
        fetch_port = _GatedFetchPort(responses=[_make_response("Not Found", status_code=404, ok=False)])
        scope.provide(FETCH_PORT_KEY, fetch_port)
        token = _active_di_scope.set(scope)
        try:
            port = BrowserResourcePort(base_url="/")
            leader = asyncio.create_task(port.load_text("missing.md"))
            await fetch_port.started.wait()
            follower = asyncio.create_task(port.load_text("missing.md"))
            await asyncio.sleep(0)
            assert len(fetch_port.calls) == 1
            fetch_port.release.set()
            results = await asyncio.gather(leader, follower, return_exceptions=True)
            assert all(isinstance(r, ResourceNotFoundError) for r in results)
            assert port._inflight == {}
        finally:
            _active_di_scope.reset(token)
