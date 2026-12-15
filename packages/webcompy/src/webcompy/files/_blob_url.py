"""Reactive ``blob:`` Object URL composable with leak-free deferred revocation."""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING, cast

from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.files._local_file import BufferLike
from webcompy.ports._keys import BLOB_URL_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import ReadonlySignal, use_readonly_signal
from webcompy.signal._composable import _get_active_component_context
from webcompy.signal._graph import consumer_destroy

if TYPE_CHECKING:
    from webcompy.signal import SignalBase


def use_blob_url[B: BufferLike | None](
    source: SignalBase[B],
    mime_type: str = "application/octet-stream",
) -> ReadonlySignal[str | None]:
    """Create a reactive ``blob:`` Object URL managed for the owning component lifecycle.

    Mints a fresh ``blob:`` URL whenever ``source.value`` changes to a binary
    buffer (including empty ``b""``), updates the returned :class:`ReadonlySignal`
    synchronously, and defers revocation of any superseded URL by one macro-task
    so in-flight DOM paints never flash broken images. On component teardown
    (``on_before_destroy``), the listener on ``source`` is detached and both the
    active URL and any pending unrevoked URLs are revoked synchronously.

    During SSR/SSG (when ``BlobUrlPort.noop`` is ``True``), when no
    ``BlobUrlPort`` is provisioned, or when called outside component setup
    (which emits a ``UserWarning``), the returned signal remains ``None`` and
    never participates in hydration state transfer.

    Args:
        source: Reactive signal holding a binary buffer (``bytes``, ``bytearray``,
            or ``memoryview``) or ``None``.
        mime_type: MIME media type assigned to the created ``Blob``.

    Returns:
        A :class:`ReadonlySignal` holding the active ``blob:`` URL string, or
        ``None`` when ``source.value`` is ``None`` or during SSR/SSG.

    """
    url_signal, set_url = use_readonly_signal(cast("str | None", None))
    if _get_active_component_context() is None:
        warnings.warn(
            "webcompy files: use_blob_url() called outside component setup; no Object URL minted",
            UserWarning,
            stacklevel=2,
        )
        return url_signal
    blob_port = inject(BLOB_URL_PORT_KEY, default=None)
    if blob_port is None or blob_port.noop:
        return url_signal

    host_port = inject(HOST_PORT_KEY, default=None)
    current_url: str | None = None
    pending_revokes: set[str] = set()
    destroyed = False

    def _schedule_revoke(old_url: str) -> None:
        def _do_revoke() -> None:
            if old_url in pending_revokes:
                pending_revokes.discard(old_url)
                blob_port.revoke_object_url(old_url)

        if host_port is not None:
            host_port.schedule_macro_task(_do_revoke)
        else:
            _do_revoke()

    def _apply(data: BufferLike | None) -> None:
        nonlocal current_url
        if destroyed:
            return
        old_url = current_url
        new_url = None if data is None else blob_port.create_object_url(data, mime_type)
        current_url = new_url
        if old_url is not None:
            pending_revokes.add(old_url)
        set_url(new_url)
        if old_url is not None and not destroyed:
            _schedule_revoke(old_url)

    _apply(source.value)
    consumer = source.on_after_updating(_apply)

    def _cleanup() -> None:
        nonlocal current_url, destroyed
        if destroyed:
            return
        destroyed = True
        consumer_destroy(consumer)
        if current_url is not None:
            active = current_url
            current_url = None
            pending_revokes.discard(active)
            blob_port.revoke_object_url(active)
        if pending_revokes:
            remaining = list(pending_revokes)
            pending_revokes.clear()
            for stale_url in remaining:
                blob_port.revoke_object_url(stale_url)

    _register_before_destroy_chained(_cleanup)
    return url_signal
