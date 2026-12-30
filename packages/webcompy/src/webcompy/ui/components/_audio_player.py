"""Themed AudioPlayer component rendering a styled native audio player."""

from __future__ import annotations

from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue
from webcompy.signal._base import SignalBase
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._audio_player import AudioPlayer as HeadlessAudioPlayer
from webcompy.ui.headless._audio_player import AudioPlayerProps as HeadlessAudioPlayerProps

__all__ = ["AudioPlayer", "AudioPlayerProps", "ThemedAudioPlayerProps"]


class ThemedAudioPlayerProps(TypedDict, total=False):
    """Props accepted by the themed ``AudioPlayer`` component."""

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
    cls: ClassValue


AudioPlayerProps = ThemedAudioPlayerProps

_FRAMEWORK_CLASS = "webcompy-audio-player"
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
)


@define_component(custom_element_name="webcompy-audio-player")
def AudioPlayer(context: ComponentContext[ThemedAudioPlayerProps]) -> Any:
    """Render a styled native audio player.

    Composes the headless ``AudioPlayer`` with the
    ``webcompy-audio-player`` class placed before any user ``cls``
    value. URL validation, blob URL lifecycle, playback attributes,
    and downloads follow the headless component contract. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the audio player props.

    Returns:
        The rendered themed audio player element.

    """
    props: dict[str, Any] = dict(context.props or {})
    reject_legacy_class_props(props)
    headless_props: HeadlessAudioPlayerProps = {
        "cls": cls_attr(_FRAMEWORK_CLASS, props.get("cls")),
    }
    for key in _FORWARDED_KEYS:
        if key in props:
            headless_props[key] = props[key]  # type: ignore[literal-required]
    return HeadlessAudioPlayer(headless_props)
