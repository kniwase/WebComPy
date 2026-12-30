"""Headless Figure component rendering images from bytes or URLs."""

from __future__ import annotations

import contextlib
import html as html_module
import re
from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.elements import ClassValue, switch
from webcompy.elements.raw import create_element, event
from webcompy.files._blob_url import use_blob_url
from webcompy.files._helpers import download_bytes
from webcompy.files._local_file import BufferLike
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._modal import Modal as HeadlessModal
from webcompy.ui.headless._modal import ModalProps as HeadlessModalProps

__all__ = ["Figure", "FigureProps"]


class FigureProps(TypedDict, total=False):
    """Props accepted by the headless ``Figure`` component."""

    src: str | bytes | bytearray | memoryview | SignalBase[Any] | None
    alt: str | SignalBase[str]
    mime_type: str | None
    caption: str | SignalBase[str] | None
    loading: bool | SignalBase[bool]
    zoomable: bool
    downloadable: bool
    filename: str
    cls: ClassValue
    cls_img: ClassValue
    cls_caption: ClassValue
    cls_overlay: ClassValue
    cls_actions: ClassValue
    cls_modal: ClassValue
    cls_modal_backdrop: ClassValue
    cls_modal_panel: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-figure"
_IMG_CLASS = "webcompy-headless-figure-img"
_CAPTION_CLASS = "webcompy-headless-figure-caption"
_OVERLAY_CLASS = "webcompy-headless-figure-overlay"
_ACTIONS_CLASS = "webcompy-headless-figure-actions"
_MODAL_CLASS = "webcompy-headless-figure-modal"
_MODAL_BACKDROP_CLASS = "webcompy-headless-figure-modal-backdrop"
_MODAL_PANEL_CLASS = "webcompy-headless-figure-modal-panel"
_BUTTON_CLASS = "webcompy-headless-figure-button"
_DANGEROUS_SCHEMES = ("javascript:", "data:", "vbscript:")
_MIME_EXTENSIONS = {
    "image/png": ".png",
    "image/svg+xml": ".svg",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


def _is_buffer_like(value: Any) -> bool:
    """Report whether a value is a binary buffer.

    Args:
        value: Candidate value.

    Returns:
        True for ``bytes``, ``bytearray``, or ``memoryview`` values.

    """
    return isinstance(value, (bytes, bytearray, memoryview))


def _read_value(raw: Any) -> Any:
    """Read a plain value or signal value.

    Args:
        raw: Plain value or ``SignalBase``.

    Returns:
        The current unwrapped value.

    """
    if isinstance(raw, SignalBase):
        return raw.value
    return raw


def _read_bool(raw: Any) -> bool:
    """Read a plain boolean or signal boolean.

    Args:
        raw: Plain value or ``SignalBase`` holding the boolean.

    Returns:
        The boolean value.

    """
    return bool(_read_value(raw))


def _infer_mime_type(data: Any) -> str:
    """Infer an image MIME type from initial bytes.

    Args:
        data: Initial source value.

    Returns:
        The inferred MIME type, defaulting to ``image/png``.

    """
    if not _is_buffer_like(data):
        return "image/png"
    raw = bytes(data)
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    head = raw
    if head.startswith(b"\xef\xbb\xbf"):
        head = head[3:]
    head = head.lstrip(b" \t\r\n")
    lowered = head.lower()
    if lowered.startswith(b"<svg"):
        return "image/svg+xml"
    if lowered.startswith(b"<?xml"):
        svg_index = lowered.find(b"<svg", 0, 4096)
        if svg_index != -1:
            after = lowered[svg_index + 4 : svg_index + 5]
            if after in (b"", b">", b" ", b"\t", b"\r", b"\n", b"/"):
                return "image/svg+xml"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    if raw.startswith(b"GIF87a") or raw.startswith(b"GIF89a"):
        return "image/gif"
    return "image/png"


def _extension_for_mime(mime_type: str) -> str:
    """Return the file extension matching a MIME type.

    Args:
        mime_type: MIME media type.

    Returns:
        The dotted file extension.

    """
    known = _MIME_EXTENSIONS.get(mime_type)
    if known is not None:
        return known
    base = mime_type.split(";", 1)[0].strip().lower()
    if "/" in base:
        subtype = base.split("/", 1)[1].strip()
        cleaned = re.sub(r"[^a-z0-9]", "", subtype)
        if cleaned:
            return "." + cleaned
    return ".bin"


def _is_dangerous_url(raw: str) -> bool:
    """Report whether a URL string uses a dangerous scheme.

    Args:
        raw: URL string to inspect.

    Returns:
        True when the unescaped value with ASCII whitespace and
        control characters removed lowercases to a value starting
        with ``javascript:``, ``data:``, or ``vbscript:``.

    """
    decoded = raw
    for _ in range(3):
        unescaped = html_module.unescape(decoded)
        if unescaped == decoded:
            break
        decoded = unescaped
    normalized = re.sub(r"[\x00-\x20\x7f\\]+", "", decoded).lower()
    return normalized.startswith(_DANGEROUS_SCHEMES)


@define_component(custom_element_name="headless-figure")
def Figure(context: ComponentContext[FigureProps]) -> Any:
    """Render an image from bytes or a URL inside a figure element.

    Binary ``src`` values render through a reactive ``blob:`` URL
    minted by ``use_blob_url`` with a MIME type fixed at setup time
    from the ``mime_type`` prop or the initial bytes, and always
    render via ``<img>`` with the ``alt`` text, never as inline
    ``<svg>``. String URLs render directly after rejecting
    ``javascript:``, ``data:``, and ``vbscript:`` schemes. The root
    carries a ``data-state`` of ``loading``, ``ready``, or ``empty``;
    a truthy ``loading`` shows a ``role="status"`` overlay. An
    optional caption renders from the ``caption`` prop or the
    ``caption`` slot. When ``zoomable`` is true (the default) a zoom
    button and image click open a zoom ``Modal`` that closes on
    Escape, backdrop click, or its close button. When ``downloadable``
    is omitted, it defaults at setup time from the initial ``src``
    (enabled for bytes, disabled for URL-only or ``None``; pass
    ``downloadable=True`` when a signal starts non-binary and later
    receives bytes). Downloads call ``download_bytes`` with the fixed
    MIME type and derive the default filename extension from that
    MIME type. Legacy
    ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the figure props and the
            optional ``caption`` slot.

    Returns:
        The rendered headless figure element.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    src_raw: Any = props.get("src", None)
    is_src_signal = isinstance(src_raw, SignalBase)
    initial = src_raw.value if is_src_signal else src_raw
    explicit_mime = props.get("mime_type")
    fixed_mime_type = explicit_mime if isinstance(explicit_mime, str) and explicit_mime else _infer_mime_type(initial)
    zoomable = bool(props.get("zoomable", True))
    if "downloadable" in props and props.get("downloadable") is not None:
        downloadable = bool(props.get("downloadable"))
    else:
        downloadable = _is_buffer_like(initial)
    filename_prop = props.get("filename")

    consumers: list[Any] = []
    computeds: list[Any] = []

    if is_src_signal:
        local_buf: Signal[BufferLike | None] = Signal(
            cast("BufferLike | None", initial) if _is_buffer_like(initial) else None
        )

        def _mirror_to_buf(value: Any) -> None:
            """Mirror a signalled source into the local buffer signal.

            Args:
                value: New source value reported by the signal.

            """
            local_buf.value = cast("BufferLike | None", value) if _is_buffer_like(value) else None

        consumers.append(src_raw.on_after_updating(_mirror_to_buf))
        buf_sig: SignalBase[BufferLike | None] = local_buf
    elif _is_buffer_like(initial):
        buf_sig = Signal(cast("BufferLike", initial))
    else:
        buf_sig = Signal(cast("BufferLike | None", None))
    blob_url = use_blob_url(buf_sig, fixed_mime_type)

    def _resolve_url() -> str | bool:
        """Resolve the current image URL or False when unavailable.

        Returns:
            The blob or direct URL string, or False when no safe URL
            is available.

        """
        current = _read_value(src_raw)
        if _is_buffer_like(current):
            resolved_blob = blob_url.value
            return resolved_blob if resolved_blob else False
        if isinstance(current, str):
            if not current or _is_dangerous_url(current):
                return False
            return current
        return False

    resolved_url = use_computed(_resolve_url)
    computeds.append(resolved_url)

    alt_raw: Any = props.get("alt", "")
    if isinstance(alt_raw, SignalBase):
        alt_value: Any = use_computed(lambda: "" if alt_raw.value is None else str(alt_raw.value))
        computeds.append(alt_value)
    elif alt_raw is None:
        alt_value = ""
    else:
        alt_value = alt_raw if isinstance(alt_raw, str) else str(alt_raw)

    loading_raw: Any = props.get("loading", False)
    loading_computed = use_computed(lambda: _read_bool(loading_raw))
    computeds.append(loading_computed)

    def _data_state() -> str:
        """Compute the root data-state value.

        Returns:
            ``loading``, ``ready``, or ``empty``.

        """
        if _read_bool(loading_raw):
            return "loading"
        current = _read_value(src_raw)
        if _is_buffer_like(current):
            return "ready"
        if isinstance(current, str) and current and not _is_dangerous_url(current):
            return "ready"
        return "empty"

    data_state = use_computed(_data_state)
    computeds.append(data_state)

    zoom_open: Signal[bool] = Signal(False)

    def _open_zoom(_event_obj: Any = None) -> None:
        """Open the zoom modal.

        Args:
            _event_obj: DOM event passed by the click handler.

        """
        if zoomable:
            zoom_open.value = True

    def _close_zoom() -> None:
        """Close the zoom modal."""
        zoom_open.value = False

    def _handle_download(_event_obj: Any = None) -> None:
        """Download the current bytes with the fixed MIME type.

        Args:
            _event_obj: DOM event passed by the click handler.

        """
        del _event_obj
        current = _read_value(src_raw)
        if not _is_buffer_like(current):
            return
        if isinstance(filename_prop, str) and filename_prop:
            resolved_filename = filename_prop
        else:
            resolved_filename = "figure" + _extension_for_mime(fixed_mime_type)
        download_bytes(current, resolved_filename, mime_type=fixed_mime_type)

    def _on_destroy() -> None:
        """Destroy signal observers and computeds owned by this component."""
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)
        for computed in computeds:
            with contextlib.suppress(Exception):
                consumer_destroy(computed)

    _register_before_destroy_chained(_on_destroy)

    img_attrs: dict[str, Any] = {
        "src": resolved_url,
        "alt": alt_value,
        "class": cls_attr(_IMG_CLASS, props.get("cls_img", None)),
    }
    if zoomable:
        img_attrs[event("click")] = _open_zoom
    main_img = create_element("img", img_attrs)

    def _make_overlay() -> Any:
        """Build the loading overlay element.

        Returns:
            The overlay element with status semantics.

        """
        return create_element(
            "div",
            {
                "role": "status",
                "aria-busy": "true",
                "class": cls_attr(_OVERLAY_CLASS, props.get("cls_overlay", None)),
            },
            "Loading",
        )

    children: list[Any] = [main_img, switch({"case": loading_computed, "generator": _make_overlay})]

    action_children: list[Any] = []
    if zoomable:
        action_children.append(
            create_element(
                "button",
                {
                    "type": "button",
                    "aria-label": "Zoom",
                    "class": cls_attr(_BUTTON_CLASS, None),
                    event("click"): _open_zoom,
                },
                "Zoom",
            )
        )
    if downloadable:
        action_children.append(
            create_element(
                "button",
                {
                    "type": "button",
                    "aria-label": "Download",
                    "class": cls_attr(_BUTTON_CLASS, None),
                    event("click"): _handle_download,
                },
                "Download",
            )
        )
    if action_children:
        children.append(
            create_element(
                "div",
                {"class": cls_attr(_ACTIONS_CLASS, props.get("cls_actions", None))},
                *action_children,
            )
        )

    caption_element: Any = None
    caption_slot = context.slots("caption", fallback=lambda: None)
    if caption_slot is not None:
        slot_children = list(caption_slot) if isinstance(caption_slot, (list, tuple)) else [caption_slot]
        caption_element = create_element(
            "figcaption",
            {"class": cls_attr(_CAPTION_CLASS, props.get("cls_caption", None))},
            *slot_children,
        )
    else:
        caption_raw: Any = props.get("caption", None)
        if isinstance(caption_raw, SignalBase):
            caption_computed = use_computed(lambda: "" if caption_raw.value is None else str(caption_raw.value))
            computeds.append(caption_computed)
            caption_element = create_element(
                "figcaption",
                {"class": cls_attr(_CAPTION_CLASS, props.get("cls_caption", None))},
                caption_computed,
            )
        elif caption_raw:
            caption_element = create_element(
                "figcaption",
                {"class": cls_attr(_CAPTION_CLASS, props.get("cls_caption", None))},
                caption_raw if isinstance(caption_raw, str) else str(caption_raw),
            )
    if caption_element is not None:
        children.append(caption_element)

    if zoomable:

        def _make_zoom_content() -> Any:
            """Build fresh zoom modal content.

            Returns:
                A wrapper element holding the zoomed image and close
                button elements.

            """
            zoom_img = create_element(
                "img",
                {
                    "src": resolved_url,
                    "alt": alt_value,
                    "class": cls_attr(_IMG_CLASS, props.get("cls_img", None)),
                },
            )
            close_button = create_element(
                "button",
                {
                    "type": "button",
                    "aria-label": "Close",
                    "class": cls_attr(_BUTTON_CLASS, None),
                    event("click"): lambda _event_obj=None: _close_zoom(),
                },
                "Close",
            )
            return create_element("div", {}, zoom_img, close_button)

        def _make_modal_element() -> Any:
            """Build the zoom modal element.

            Returns:
                The headless modal bound to the local open signal.

            """
            modal_props: HeadlessModalProps = {
                "open": zoom_open,
                "on_close": _close_zoom,
                "aria_label": "Zoomed image",
                "close_on_backdrop": True,
                "close_on_escape": True,
                "cls": cls_attr(_MODAL_CLASS, props.get("cls_modal", None)),
                "cls_backdrop": cls_attr(_MODAL_BACKDROP_CLASS, props.get("cls_modal_backdrop", None)),
                "cls_panel": cls_attr(_MODAL_PANEL_CLASS, props.get("cls_modal_panel", None)),
            }
            return HeadlessModal(modal_props, slots={"default": _make_zoom_content})

        children.append(switch({"case": zoom_open, "generator": _make_modal_element}))

    return create_element(
        "figure",
        {
            "class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None)),
            "data-state": data_state,
        },
        *children,
    )
