"""Themed VideoPlayer component rendering a styled native video player."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._video_player import MediaTrack
from webcompy.ui.headless._video_player import VideoPlayer as HeadlessVideoPlayer
from webcompy.ui.headless._video_player import VideoPlayerProps as HeadlessVideoPlayerProps

__all__ = ["MediaTrack", "ThemedVideoPlayerProps", "VideoPlayer", "VideoPlayerProps"]


class ThemedVideoPlayerProps(TypedDict, total=False):
    """Props accepted by the themed ``VideoPlayer`` component."""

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


VideoPlayerProps = ThemedVideoPlayerProps

_FRAMEWORK_CLASS = "webcompy-video-player"
_FORWARDED_KEYS = (
    "src",
    "mime_type",
    "controls",
    "autoplay",
    "loop",
    "muted",
    "preload",
    "start_time",
    "downloadable",
    "filename",
    "aria_label",
    "poster",
    "tracks",
)


@define_component(custom_element_name="webcompy-video-player")
def VideoPlayer(context: ComponentContext[ThemedVideoPlayerProps]) -> Any:
    """Render a styled native video player.

    Composes the headless ``VideoPlayer`` with the
    ``webcompy-video-player`` class placed before any user ``cls``
    value. URL validation, blob URL lifecycle, playback attributes,
    poster, tracks, and downloads follow the headless component
    contract. Legacy ``class_name``/``class_*`` props raise
    ``TypeError``.

    Args:
        context: Component context carrying the video player props.

    Returns:
        The rendered themed video player element.

    """
    props: dict[str, Any] = dict(context.props or {})
    reject_legacy_class_props(props)
    headless_props: HeadlessVideoPlayerProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls")),
    }
    for key in _FORWARDED_KEYS:
        if key in props:
            headless_props[key] = props[key]  # type: ignore[literal-required]
    return HeadlessVideoPlayer(headless_props)
