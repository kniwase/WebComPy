"""Headless VideoPlayer component rendering a native video player."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, NotRequired, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.elements.raw import create_element
from webcompy.files._helpers import download_bytes
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._media_utils import (
    _MEDIA_ALLOWED_SCHEMES,
    _download_filename,
    _make_download_button,
    _optional_attr,
    _prepare_media_src,
    _resolve_mime_type,
    _validate_filename,
    _validate_preload,
    _validate_start_time_fragment,
)
from webcompy.ui.headless._url_utils import validate_url

__all__ = ["MediaTrack", "VideoPlayer", "VideoPlayerProps"]


class MediaTrack(TypedDict):
    """Metadata describing a single timed text track for a video player."""

    src: str
    kind: NotRequired[str]
    srclang: NotRequired[str]
    label: NotRequired[str]
    default: NotRequired[bool]


class VideoPlayerProps(TypedDict, total=False):
    """Props accepted by the headless ``VideoPlayer`` component."""

    src: str | bytes | bytearray | memoryview | SignalBase[Any] | None
    mime_type: str | None
    controls: bool
    autoplay: bool
    loop: bool
    muted: bool
    preload: str | None
    start_time: int | float | None
    downloadable: bool
    filename: str | None
    aria_label: str | None
    poster: str | None
    tracks: Sequence[MediaTrack] | None
    cls: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-video-player"
_BUTTON_CLASS = "webcompy-headless-video-player-download"


@define_component(custom_element_name="headless-video-player")
def VideoPlayer(context: ComponentContext[VideoPlayerProps]) -> Any:
    """Render a native video player.

    Valid URL strings render directly, while binary payloads render
    through a reactive object URL minted with the MIME type fixed at
    setup time. An absent source omits ``src`` entirely in both client
    and server rendering, and a validated ``poster`` plus ordered
    ``tracks`` render when supplied. A positive ``start_time``
    replaces any URL fragment with a decimal ``#t=<seconds>`` media
    fragment. The ``downloadable`` prop adds a download button for the
    current binary payload. Legacy ``class_name``/``class_*`` props
    raise ``TypeError``.

    Args:
        context: Component context carrying the video player props.

    Returns:
        The rendered headless video player element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    full_mime_type, base_mime_type = _resolve_mime_type(props.get("mime_type"), "video/mp4")
    fragment = _validate_start_time_fragment(props.get("start_time"))
    preload_attr = _validate_preload(props.get("preload"))
    base_filename = _validate_filename(props.get("filename"), "video")
    resolved_filename = _download_filename(base_filename, base_mime_type)
    validated_buf, resolved_src, disabled_attr = _prepare_media_src(
        props.get("src", None),
        full_mime_type,
        fragment,
    )

    def _handle_download(_event_obj: Any = None) -> None:
        """Download the current binary payload.

        Args:
            _event_obj: DOM event passed by the click handler.

        """
        del _event_obj
        payload = validated_buf.value
        if payload is None:
            return
        download_bytes(payload, resolved_filename, mime_type=base_mime_type)

    poster_raw = props.get("poster")
    poster_attr: Any = False if poster_raw is None else validate_url(poster_raw, allowed_schemes=_MEDIA_ALLOWED_SCHEMES)

    track_elements: list[Any] = []
    tracks_raw = props.get("tracks")
    if tracks_raw is not None:
        for track in tracks_raw:
            track_src = validate_url(track["src"], allowed_schemes=_MEDIA_ALLOWED_SCHEMES)
            track_attrs: dict[str, Any] = {
                "src": track_src,
                "kind": _optional_attr(track.get("kind")),
                "srclang": _optional_attr(track.get("srclang")),
                "label": _optional_attr(track.get("label")),
                "default": bool(track.get("default", False)),
            }
            track_elements.append(create_element("track", track_attrs))

    video_attrs: dict[str, Any] = {
        "src": resolved_src,
        "controls": bool(props.get("controls", True)),
        "autoplay": bool(props.get("autoplay", False)),
        "loop": bool(props.get("loop", False)),
        "muted": bool(props.get("muted", False)),
        "preload": preload_attr,
        "aria-label": _optional_attr(props.get("aria_label")),
        "poster": poster_attr,
    }
    children: list[Any] = [create_element("video", video_attrs, *track_elements)]
    if bool(props.get("downloadable", False)):
        children.append(
            _make_download_button(
                "Download video",
                disabled_attr,
                _handle_download,
                _BUTTON_CLASS,
            )
        )
    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        *children,
    )
