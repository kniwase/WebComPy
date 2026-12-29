"""Headless Markdown component rendering pre-sanitized Markdown strings."""

from __future__ import annotations

import contextlib
from collections.abc import Generator, Mapping
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.elements import ClassValue, repeat
from webcompy.elements.raw import create_element
from webcompy.exception import WebComPyException
from webcompy.ports._keys import MARKDOWN_PORT_KEY
from webcompy.signal import Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.template import render_markdown
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.headless._markdown_sanitize import sanitize_markdown_source

__all__ = ["Markdown", "MarkdownProps"]


class MarkdownProps(TypedDict, total=False):
    """Props accepted by the headless ``Markdown`` component."""

    content: str | SignalBase[str] | None
    heading_ids: bool
    code_blocks: bool
    copyable_code_blocks: bool
    cls: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-markdown"


def _read_content(raw: Any) -> str:
    """Read Markdown content as a string.

    Args:
        raw: Plain content or signal holding the content.

    Returns:
        The content string, or an empty string when missing.

    """
    value = raw.value if isinstance(raw, SignalBase) else raw
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


@contextlib.contextmanager
def _with_markdown_port() -> Generator[None]:
    """Ensure a Markdown parser is visible without mutating active DI scopes.

    Yields:
        None: Control while ``MARKDOWN_PORT_KEY`` resolves in scope.

    """
    try:
        markdown_port = inject(MARKDOWN_PORT_KEY, default=None)
    except Exception:
        markdown_port = None
    if markdown_port is not None:
        yield
    else:
        from webcompy.template._markdown_default import DefaultMarkdownParser

        parent = _active_di_scope.get()
        temp_scope = DIScope(parent=parent)
        temp_scope.provide(MARKDOWN_PORT_KEY, DefaultMarkdownParser())
        token = _active_di_scope.set(temp_scope)
        try:
            yield
        finally:
            _active_di_scope.reset(token)
            temp_scope.dispose()


def _render_content(raw: Any, heading_ids: bool, code_blocks: bool, copyable_code_blocks: bool) -> Any:
    """Sanitize and render Markdown content defensively.

    Args:
        raw: Plain content or signal holding the content.
        heading_ids: Whether headings receive slug ids.
        code_blocks: Whether fenced code becomes code blocks.
        copyable_code_blocks: Whether code blocks are copyable.

    Returns:
        The rendered Markdown element, or a plain paragraph fallback
        when rendering raises.

    """
    source = _read_content(raw)
    try:
        sanitized = sanitize_markdown_source(source)
        with _with_markdown_port():
            return render_markdown(
                sanitized,
                context=None,
                heading_ids=heading_ids,
                code_blocks=code_blocks,
                copyable_code_blocks=copyable_code_blocks,
            )
    except WebComPyException:
        return create_element("p", {}, source)
    except Exception:
        return create_element("p", {}, source)


@define_component(custom_element_name="headless-markdown")
def Markdown(context: ComponentContext[MarkdownProps | str | SignalBase[str] | None]) -> Any:
    """Render a pre-sanitized Markdown string reactively.

    Content is accepted as a props mapping with a ``content`` value,
    as a direct string, as a signal or computed via the props
    mapping, or passed directly as a signal or computed. Prose is
    sanitized outside code spans and fenced blocks before rendering.
    Signal-backed content re-renders through a monotonic version
    key. Legacy ``class_name``/``class_*`` props raise ``TypeError``.

    Args:
        context: Component context carrying the Markdown props or a
            direct content value.

    Returns:
        The rendered headless Markdown element.

    """
    raw_props: Any = context.props
    if isinstance(raw_props, Mapping):
        reject_legacy_class_props(raw_props)
        content_raw: Any = raw_props.get("content", "")
        heading_ids = bool(raw_props.get("heading_ids", False))
        code_blocks = bool(raw_props.get("code_blocks", False))
        copyable_code_blocks = bool(raw_props.get("copyable_code_blocks", False))
        cls_value: Any = raw_props.get("cls", None)
    else:
        content_raw = raw_props
        heading_ids = False
        code_blocks = False
        copyable_code_blocks = False
        cls_value = None
    root_class = cls_attr(_FRAMEWORK_CLASS, cls_value)
    if not isinstance(content_raw, SignalBase):
        return create_element(
            "div",
            {"class": root_class},
            _render_content(content_raw, heading_ids, code_blocks, copyable_code_blocks),
        )
    version_state: Signal[int] = Signal(0)
    version_counter = [0]
    consumers: list[Any] = []

    def _bump(_value: Any = None) -> None:
        """Advance the monotonic render version.

        Args:
            _value: New value reported by the content signal.

        """
        del _value
        version_counter[0] += 1
        version_state.value = version_counter[0]

    consumers.append(content_raw.on_after_updating(_bump))
    versions = use_computed(lambda: [version_state.value])

    def _on_destroy() -> None:
        """Destroy signal observers and computeds owned by this component."""
        with contextlib.suppress(Exception):
            consumer_destroy(versions)
        for consumer in consumers:
            with contextlib.suppress(Exception):
                consumer_destroy(consumer)

    _register_before_destroy_chained(_on_destroy)

    def _make_content(_version: Any = None, _key: Any = None) -> Any:
        """Build Markdown content for one render version.

        Args:
            _version: Monotonic render version supplied by ``repeat``.
            _key: Repeat key supplied alongside the version.

        Returns:
            The rendered Markdown element for the current content.

        """
        del _version, _key
        return _render_content(content_raw, heading_ids, code_blocks, copyable_code_blocks)

    return create_element(
        "div",
        {"class": root_class},
        repeat(versions, _make_content, key=lambda version: version),
    )
