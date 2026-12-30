"""Shared internal helpers for the headless media player components."""

from __future__ import annotations

import contextlib
import math
import mimetypes
from collections.abc import Callable
from decimal import Decimal
from pathlib import PurePosixPath
from typing import Any, cast

from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.elements.raw import create_element, event
from webcompy.files._blob_url import use_blob_url
from webcompy.files._local_file import BufferLike
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui.headless._url_utils import validate_url

__all__ = [
    "_MEDIA_ALLOWED_SCHEMES",
    "_apply_start_fragment",
    "_download_filename",
    "_is_buffer_like",
    "_make_download_button",
    "_optional_attr",
    "_prepare_media_src",
    "_resolve_mime_type",
    "_validate_filename",
    "_validate_preload",
    "_validate_start_time_fragment",
]

_MEDIA_ALLOWED_SCHEMES = frozenset({"http", "https", "blob"})


def _is_buffer_like(value: Any) -> bool:
    """Report whether a value is a binary buffer.

    Args:
        value: Candidate value.

    Returns:
        True for ``bytes``, ``bytearray``, or ``memoryview`` values.

    """
    return isinstance(value, (bytes, bytearray, memoryview))


def _resolve_mime_type(raw_mime_type: Any, default_mime_type: str) -> tuple[str, str]:
    """Resolve the full and base MIME types fixed at setup time.

    Args:
        raw_mime_type: Raw ``mime_type`` prop (or ``None`` when omitted).
        default_mime_type: MIME type used when the raw value is absent or has
            no media type before any ``;`` parameters.

    Returns:
        A pair holding the full unmodified MIME type for blob-player
        playback and the lowercased base MIME type stripped of parameters.

    Raises:
        ValueError: If ``raw_mime_type`` is not ``None`` and not a string.

    """
    if raw_mime_type is not None and not isinstance(raw_mime_type, str):
        raise ValueError("mime_type must be a string or None")
    if raw_mime_type is None or not raw_mime_type.split(";", 1)[0].strip():
        full_mime_type = default_mime_type
    else:
        full_mime_type = raw_mime_type
    base_mime_type = full_mime_type.split(";", 1)[0].strip().lower()
    return full_mime_type, base_mime_type


def _validate_start_time_fragment(raw_start_time: Any) -> str | None:
    """Validate ``start_time`` and return its media fragment content.

    Args:
        raw_start_time: Raw ``start_time`` prop (or ``None`` when omitted).

    Returns:
        The ``t=<seconds>`` fragment content for positive values, or
        ``None`` when ``start_time`` is ``None`` or zero.

    Raises:
        ValueError: If ``raw_start_time`` is a ``bool``, is not an
            ``int``/``float``, is negative, is not finite, or cannot be
            converted to a finite float.

    """
    if raw_start_time is None:
        return None
    if isinstance(raw_start_time, bool) or not isinstance(raw_start_time, (int, float)):
        raise ValueError("start_time must be a non-negative finite number or None")
    try:
        finite = math.isfinite(raw_start_time)
    except OverflowError as err:
        raise ValueError("start_time must be a non-negative finite number or None") from err
    if not finite or raw_start_time < 0:
        raise ValueError("start_time must be a non-negative finite number or None")
    if raw_start_time > 0:
        formatted = format(Decimal(str(raw_start_time)), "f")
        if "." in formatted:
            formatted = formatted.rstrip("0").rstrip(".")
        return f"t={formatted}"
    return None


def _validate_preload(raw_preload: Any) -> Any:
    """Validate the ``preload`` prop and return its attribute value.

    Args:
        raw_preload: Raw ``preload`` prop (or ``None`` when omitted).

    Returns:
        The validated preload string, or ``False`` to omit the attribute.

    Raises:
        ValueError: If ``raw_preload`` is not one of ``"none"``,
            ``"metadata"``, ``"auto"``, ``""``, or ``None``.

    """
    if raw_preload is not None and raw_preload not in ("none", "metadata", "auto", ""):
        raise ValueError("preload must be 'none', 'metadata', 'auto', '', or None")
    return raw_preload if raw_preload is not None else False


def _validate_filename(raw_filename: Any, default_filename: str) -> str:
    """Validate the download ``filename`` prop unconditionally.

    Args:
        raw_filename: Raw ``filename`` prop (or ``None`` when omitted).
        default_filename: Filename used when the prop is omitted or ``None``.

    Returns:
        The validated filename or the default filename.

    Raises:
        ValueError: If ``raw_filename`` is a non-``str``, blank,
            whitespace-only, or dot/space-only value.

    """
    if raw_filename is not None:
        if (
            not isinstance(raw_filename, str)
            or not raw_filename.strip()
            or all(char == "." or char.isspace() for char in raw_filename)
        ):
            raise ValueError("filename must be a non-blank string")
        return raw_filename
    return default_filename


def _download_filename(base_filename: str, base_mime_type: str) -> str:
    """Return the download filename with the correct extension appended.

    Args:
        base_filename: Validated base filename.
        base_mime_type: Lowercased base MIME type stripped of parameters.

    Returns:
        The filename with trailing dots trimmed and, when needed, the
        MIME-type extension appended.

    """
    extensions: dict[str, str] = {
        "audio/mpeg": ".mp3",
        "audio/wav": ".wav",
        "audio/ogg": ".ogg",
        "video/mp4": ".mp4",
        "video/webm": ".webm",
    }
    ext = extensions.get(base_mime_type)
    if ext is None:
        ext = mimetypes.guess_extension(base_mime_type)
    trimmed = base_filename.rstrip(".")
    if ext is None:
        return trimmed
    if PurePosixPath(trimmed).suffix or PurePosixPath(trimmed).name.lower() == ext.lower():
        return trimmed
    return f"{trimmed}{ext}"


def _apply_start_fragment(url: str, fragment: str | None) -> str:
    """Replace any existing URL fragment with the start-time fragment.

    Args:
        url: Resolved base URL.
        fragment: Media fragment content such as ``t=12.5``, or ``None``.

    Returns:
        The URL unchanged when ``fragment`` is ``None``, otherwise the
        URL with its fragment replaced by ``fragment``.

    """
    if fragment is None:
        return url
    return url.partition("#")[0] + f"#{fragment}"


def _optional_attr(value: Any) -> Any:
    """Return an attribute value or ``False`` when it should be omitted.

    Args:
        value: Optional attribute value.

    Returns:
        ``value`` unchanged, or ``False`` when ``value`` is ``None``.

    """
    return value if value is not None else False


def _prepare_media_src(
    src_raw: Any,
    full_mime_type: str,
    fragment: str | None,
) -> tuple[Signal[BufferLike | None], Any, Any]:
    """Validate ``src`` and prepare its rendered attribute values.

    String sources are validated against the media URL allowlist (invalid
    URLs raise ``ValueError``), while binary and signal sources are
    mirrored into an internal validated buffer signal backing the blob
    URL lifecycle. Live signal mutations
    to invalid values clear the validated buffer before raising
    ``TypeError`` so no object URL is minted for them.

    Args:
        src_raw: Raw ``src`` prop: a URL string, a binary buffer, a
            signal holding a binary buffer or ``None``, or ``None``.
        full_mime_type: Full MIME type fixed at setup time for blob URLs.
        fragment: Media fragment content such as ``t=12.5``, or ``None``.

    Returns:
        A tuple holding the validated buffer signal, the resolved ``src``
        attribute value (``False`` when no URL is available), and the
        download button ``disabled`` attribute value.

    Raises:
        TypeError: If the initial ``src`` type or a signal's initial
            value is unsupported, or a live signal mutation is invalid.

    """
    consumers: list[Any] = []
    computeds: list[Any] = []
    validated_buf: Signal[BufferLike | None]
    static_url: str | None = None

    if isinstance(src_raw, SignalBase):
        initial_value = src_raw.value
        if initial_value is not None and not _is_buffer_like(initial_value):
            raise TypeError(
                f"src signal must hold bytes, bytearray, memoryview, or None, got {type(initial_value).__name__}"
            )
        validated_buf = Signal(cast("BufferLike | None", initial_value))

        def _observe_source(new_value: Any) -> None:
            """Mirror a valid live source value or clear the buffer first.

            Args:
                new_value: New source value reported by the signal.

            Raises:
                TypeError: If the new value is neither a binary buffer
                    nor ``None``; the validated buffer is cleared to
                    ``None`` before raising.

            """
            if new_value is None or _is_buffer_like(new_value):
                validated_buf.value = cast("BufferLike | None", new_value)
            else:
                validated_buf.value = None
                raise TypeError(
                    f"src signal must hold bytes, bytearray, memoryview, or None, got {type(new_value).__name__}"
                )

        consumers.append(src_raw.on_after_updating(_observe_source))
    elif isinstance(src_raw, str):
        static_url = validate_url(src_raw, allowed_schemes=_MEDIA_ALLOWED_SCHEMES)
        validated_buf = Signal(cast("BufferLike | None", None))
    elif src_raw is None or _is_buffer_like(src_raw):
        validated_buf = Signal(cast("BufferLike | None", src_raw))
    else:
        raise TypeError(
            "src must be a string, bytes, bytearray, memoryview, a signal holding "
            f"bytes/bytearray/memoryview/None, or None, got {type(src_raw).__name__}"
        )

    if static_url is not None:
        resolved_src: Any = _apply_start_fragment(static_url, fragment)
        disabled_attr: Any = True
    else:
        blob_url = use_blob_url(validated_buf, full_mime_type)

        def _resolve_blob_url() -> str | bool:
            """Resolve the current blob URL with any start fragment.

            Returns:
                The blob URL string, or ``False`` when unavailable.

            """
            resolved_blob = blob_url.value
            if not resolved_blob:
                return False
            return _apply_start_fragment(resolved_blob, fragment)

        resolved_computed = use_computed(_resolve_blob_url)
        computeds.append(resolved_computed)
        resolved_src = resolved_computed
        disabled_computed = use_computed(lambda: validated_buf.value is None)
        computeds.append(disabled_computed)
        disabled_attr = disabled_computed

    def _cleanup_media_source() -> None:
        """Destroy the source observer and computeds owned by this player."""
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        for computed in computeds:
            with contextlib.suppress(Exception):
                consumer_destroy(computed)

    _register_before_destroy_chained(_cleanup_media_source)
    return validated_buf, resolved_src, disabled_attr


def _make_download_button(
    label: str,
    disabled_attr: Any,
    handler: Callable[[Any], None],
    button_class: str,
) -> Any:
    """Build the download button element for a media player.

    Args:
        label: Visible button label.
        disabled_attr: ``disabled`` attribute value (``True`` or a
            reactive computed) for the button.
        handler: Click handler invoked on activation.
        button_class: Framework class applied to the button.

    Returns:
        The rendered download button element.

    """
    return create_element(
        "button",
        {
            "type": "button",
            "class": button_class,
            "disabled": disabled_attr,
            event("click"): handler,
        },
        label,
    )
