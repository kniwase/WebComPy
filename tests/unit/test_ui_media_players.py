"""Unit tests for media URL validation and the SSR media-player lifecycle."""

from __future__ import annotations

from typing import Any

import pytest

import webcompy.ui.headless as ui_headless
from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope, inject
from webcompy.elements import div
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY, BLOB_URL_PORT_KEY
from webcompy.signal import Signal
from webcompy.ui.headless._url_utils import validate_url
from webcompy_server.ports import ServerBlobUrlPort
from webcompy_testing import TestRenderer, create_test_app, run_sync

_MEDIA_SCHEMES = frozenset({"http", "https", "blob"})
_LINK_SCHEMES = frozenset({"http", "https", "mailto"})
_page_counter = [0]


def _next_name(prefix: str) -> str:
    _page_counter[0] += 1
    return f"{prefix}-{_page_counter[0]}"


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                stack.append(children[i])
    return found


def _by_tag(body: Any, tag: str) -> list[Any]:
    lowered = tag.lower()
    return _find_all(body, lambda n: getattr(n, "nodeName", "").lower() == lowered)


def _flush(holder: Any, result: Any) -> None:
    scheduler = holder.get("scheduler") if isinstance(holder, dict) else None
    if scheduler is not None:
        run_sync(scheduler.drain())
    transition_port = result.transition_port
    if transition_port is not None:
        transition_port.flush_frame()


class _CountingNoopBlobPort(ServerBlobUrlPort):
    """SSR no-op blob port counting ``create_object_url`` calls."""

    def __init__(self) -> None:
        super().__init__()
        self.create_calls = 0

    def create_object_url(
        self,
        data: bytes | bytearray | memoryview,
        mime_type: str = "application/octet-stream",
    ) -> str:
        """Count the call and delegate to the no-op server port."""
        self.create_calls += 1
        return super().create_object_url(data, mime_type)


def test_validate_url_returns_valid_urls_unmutated() -> None:
    valid_media_urls = [
        "/media/my song.mp3",
        "https://example.com/my song.mp3",
        "HTTPS://example.com/a.mp3",
        "blob:https://example.com/uuid",
        "blob:null/123",
        "blob:fake://id",
        "http://example.com/a.mp3",
        "/media/clip.mp3#t=3",
        "relative/clip.mp3",
    ]
    for url in valid_media_urls:
        assert validate_url(url, allowed_schemes=_MEDIA_SCHEMES) == url

    for url in ("mailto:a@b.com", "mailto:"):
        assert validate_url(url, allowed_schemes=_LINK_SCHEMES) == url


def test_validate_url_rejects_non_string_values() -> None:
    bad_values: list[Any] = [None, 123, b"x"]
    for value in bad_values:
        with pytest.raises(ValueError):
            validate_url(value, allowed_schemes=_MEDIA_SCHEMES)


def test_validate_url_rejects_invalid_media_urls() -> None:
    invalid_urls = [
        "",
        "   ",
        " https://example.com",
        "//evil.example/x",
        r" /\evil.example/x",
        r"/ \evil.example/x",
        r" \evil.example/x",
        r"\evil.example/x",
        r"\\evil.example/x",
        r"/\evil.example/x",
        r"\/evil.example/x",
        "ht tp://example.com/a.mp3",
        "java script:1",
        "http:foo",
        "https:foo",
        "http://",
        "https://",
        "http: //evil.com",
        "https: //evil.com",
        "http:/ /evil.com",
        "https:/ /evil.com",
        "https: / /evil.com",
        "http://\u00a0evil.com",
        "http://evil .com",
        "blob:",
        "blob: ",
        "blob://",
        "blob:// ",
        "blob://\u00a0",
        "blob:// /",
        "blob: /",
        "blob:///",
        "blob:?",
        "blob:#",
        "blob:\u00a0",
        "java\tscript:1",
        "/media/clip\x00.mp3",
        "https://example.com/a\nb",
        "\x7fjavascript:1",
        "vbscript:1",
        "data:text/html,x",
        "file:///etc/passwd",
        "javascript:alert(1)",
    ]
    for url in invalid_urls:
        with pytest.raises(ValueError):
            validate_url(url, allowed_schemes=_MEDIA_SCHEMES)


def test_validate_url_rejects_blob_when_scheme_not_allowed() -> None:
    for url in ("blob:x", "blob:https://example.com/uuid"):
        with pytest.raises(ValueError):
            validate_url(url, allowed_schemes=_LINK_SCHEMES)


def test_live_invalid_audio_src_in_ssr_noop_context_clears_src_and_reports_type_error() -> None:
    src_signal: Signal[Any] = Signal(b"x")
    holder: dict[str, Any] = {}
    counting_port = _CountingNoopBlobPort()
    errors: list[Exception] = []

    @define_component(custom_element_name=_next_name("unit-uimedia-ssr"))
    def Page(
        _context: ComponentContext[None],
        _signal: Any = src_signal,
        _holder: Any = holder,
    ) -> Any:
        _holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        return ui_headless.AudioPlayer({"src": _signal, "downloadable": True})

    @define_component(custom_element_name=_next_name("unit-uimedia-empty-root"))
    def EmptyRoot(_context: ComponentContext[None]) -> Any:
        return div()

    app = create_test_app(root_component=EmptyRoot, on_error=errors.append)
    ctx = app.create_render_context("/")
    parent_scope = DIScope(parent=ctx.di_scope)
    parent_scope.provide(BLOB_URL_PORT_KEY, counting_port)
    try:
        with TestRenderer.render(Page, parent_scope=parent_scope) as result:
            body = result.body_node
            assert body is not None
            audios = _by_tag(body, "audio")
            assert len(audios) == 1
            assert audios[0].getAttribute("src") is None
            buttons = _by_tag(body, "button")
            assert len(buttons) == 1
            assert buttons[0].getAttribute("disabled") is None

            errors.clear()
            create_calls_before = counting_port.create_calls
            src_signal.value = "bad"
            _flush(holder, result)

            type_errors = [error for error in errors if isinstance(error, TypeError)]
            assert len(type_errors) == 1
            audios = _by_tag(body, "audio")
            assert len(audios) == 1
            assert audios[0].getAttribute("src") is None
            buttons = _by_tag(body, "button")
            assert len(buttons) == 1
            assert buttons[0].getAttribute("disabled") is not None
            assert counting_port.create_calls == create_calls_before
    finally:
        ctx.dispose()


def test_video_player_invalid_poster_or_track_validates_before_creating_blob_or_observer() -> None:
    src_signal: Signal[bytes | None] = Signal(b"video-data")
    counting_port = _CountingNoopBlobPort()
    errors: list[Exception] = []

    @define_component(custom_element_name=_next_name("unit-video-early-validate-root"))
    def EmptyRoot(_context: ComponentContext[None]) -> Any:
        return div()

    app = create_test_app(root_component=EmptyRoot, on_error=errors.append)
    ctx = app.create_render_context("/")
    parent_scope = DIScope(parent=ctx.di_scope)
    parent_scope.provide(BLOB_URL_PORT_KEY, counting_port)

    @define_component(custom_element_name=_next_name("unit-video-bad-poster"))
    def BadPosterPage(_context: ComponentContext[None]) -> Any:
        return ui_headless.VideoPlayer({"src": src_signal, "poster": "javascript:alert(1)"})

    @define_component(custom_element_name=_next_name("unit-video-bad-track"))
    def BadTrackPage(_context: ComponentContext[None]) -> Any:
        return ui_headless.VideoPlayer({"src": src_signal, "tracks": [{"src": "javascript:alert(1)"}]})

    try:
        assert src_signal.consumers is None
        for page in (BadPosterPage, BadTrackPage):
            with pytest.raises(ValueError), TestRenderer.render(page, parent_scope=parent_scope):
                pass
        assert counting_port.create_calls == 0
        assert src_signal.consumers is None
    finally:
        ctx.dispose()
