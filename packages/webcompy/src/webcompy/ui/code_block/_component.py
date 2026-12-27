"""``CodeBlock`` component rendering syntax-highlighted code as token spans."""

from __future__ import annotations

import asyncio
from typing import Any, TypedDict

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import inject
from webcompy.elements import ClassValue, DomNodeRef, repeat
from webcompy.elements.raw import create_element
from webcompy.elements.types._element import Element
from webcompy.elements.types._static import _StaticChildrenSpec, next_static_spec_id
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import SignalBase, use_computed
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props
from webcompy.ui.code_block._highlight import (
    _get_static_token_spec,
    _token_span_classes,
    _tokenize_with_fallback,
)
from webcompy.ui.code_block._tokens import Token

_COPY_BUTTON_LABEL_SPEC = _StaticChildrenSpec(
    spec_id=next_static_spec_id(),
    html_unscoped="Copy",
    html_scoped_factory=None,
    single_text="Copy",
    plain_text="Copy",
    subtree_tags=frozenset(),
    materialize_children=lambda: ["Copy"],
)


class CodeBlockProps(TypedDict, total=False):
    code: str | SignalBase[str]
    lang: str
    copyable: bool
    cls: ClassValue
    cls_pre: ClassValue
    cls_copy: ClassValue


def _token_span(token: Token) -> Any:
    return create_element("span", {"class": _token_span_classes(token.type)}, token.value)


@define_component()
def CodeBlock(context: ComponentContext[CodeBlockProps]) -> Any:
    """Render source code with syntax highlighting inside ``pre``/``code``.

    Tokenizes the code with the lexer registered for ``lang`` and renders
    one ``<span>`` per token as a direct child of the ``<code>`` element.
    When the language is unknown or tokenization produces no tokens, the
    whole code is rendered as a single ``tok-ident`` span. Empty code
    renders no token spans. When ``code`` is a ``Signal``, the spans
    re-render from a reactive token list whenever the signal value changes.
    When ``copyable`` is ``True``, the block is wrapped in a container
    with a copy-to-clipboard button alongside the ``<pre>`` element.

    Args:
        context: Component context carrying the ``code``, ``lang``,
            optional ``copyable``, and ``cls`` / ``cls_pre`` / ``cls_copy``
            styling props.

    Returns:
        The rendered element tree: a ``pre.code-block`` wrapping a
        ``code.language-{lang}`` element whose direct children are the
        token spans, or a ``div.code-block-container`` containing a copy
        button and ``pre.code-block`` when ``copyable`` is ``True``.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    initial_code = props.get("code", "")
    lang = props.get("lang", "text")
    copyable = bool(props.get("copyable", False))
    root_cls = props.get("cls", None)
    cls_pre = props.get("cls_pre", None)
    cls_copy = props.get("cls_copy", None)
    pre_class = cls_attr("code-block", cls_pre, root_cls if not copyable else None)

    if not isinstance(initial_code, SignalBase):
        token_spec = _get_static_token_spec(_resolve_static(initial_code), lang)
        if token_spec is not None:
            code_el = Element._with_static_children("code", {"class": f"language-{lang}"}, {}, None, token_spec)
        else:
            code_el = create_element("code", {"class": f"language-{lang}"})
        pre_el = create_element("pre", {"class": pre_class}, code_el)
    else:
        code_signal: SignalBase[str] = initial_code
        reactive_tokens = use_computed(lambda: list(_tokenize_with_fallback(_resolve_code(code_signal), lang)))
        pre_el = create_element(
            "pre",
            {"class": pre_class},
            create_element(
                "code",
                {"class": f"language-{lang}"},
                repeat(reactive_tokens, _token_span),
            ),
        )

    if not copyable:
        return pre_el

    btn_ref = DomNodeRef()
    destroyed = [False]
    reset_gen = [0]

    def _on_destroy() -> None:
        destroyed[0] = True

    _register_before_destroy_chained(_on_destroy)

    def _set_copied_state(is_copied: bool, target_node: Any = None, dom_port: Any = None) -> None:
        btn_node = btn_ref._node if btn_ref._node is not None else target_node
        if btn_node is None or destroyed[0]:
            return
        if is_copied:
            btn_node.setAttribute("aria-label", "Copied to clipboard")
            btn_node.setAttribute("data-copied", "true")
            btn_node.textContent = "Copied"
        else:
            btn_node.setAttribute("aria-label", "Copy code")
            btn_node.setAttribute("data-copied", "false")
            btn_node.textContent = "Copy"
        if dom_port is not None and hasattr(dom_port, "flush"):
            dom_port.flush()

    async def _finalize(promise: Any, gen: int, target_node: Any, dom_port: Any) -> None:
        if promise is not None and hasattr(promise, "__await__"):
            try:
                await promise
            except Exception:
                if not destroyed[0] and reset_gen[0] == gen:
                    _set_copied_state(False, target_node, dom_port)
                return
        await asyncio.sleep(1.5)
        if not destroyed[0] and reset_gen[0] == gen:
            _set_copied_state(False, target_node, dom_port)

    def _on_copy(ev: Any) -> None:
        code_text = (
            _resolve_code(initial_code) if isinstance(initial_code, SignalBase) else _resolve_static(initial_code)
        )
        host = inject(HOST_PORT_KEY, default=None)
        if host is None:
            return
        nav = host.create_js_global_getter("navigator")()
        clipboard = getattr(nav, "clipboard", None)
        write_text = getattr(clipboard, "writeText", None)
        if not callable(write_text):
            return
        try:
            promise = write_text(code_text)
        except Exception:
            return
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
        if scheduler is None:
            return
        from webcompy.ports._keys import DOM_PORT_KEY

        dom_port = inject(DOM_PORT_KEY, default=None)
        target_node = getattr(ev, "currentTarget", None)
        _set_copied_state(True, target_node, dom_port)
        reset_gen[0] += 1
        gen = reset_gen[0]
        scheduler.schedule(_finalize(promise, gen, target_node, dom_port), render=False)

    copy_btn = Element._with_static_children(
        "button",
        {
            "type": "button",
            "class": cls_attr("code-block-copy", cls_copy),
            "aria-label": "Copy code",
            "data-copied": "false",
        },
        {"click": _on_copy},
        btn_ref,
        _COPY_BUTTON_LABEL_SPEC,
    )
    return create_element("div", {"class": cls_attr("code-block-container", root_cls)}, copy_btn, pre_el)


def _resolve_static(code: str | object) -> str:
    if isinstance(code, str):
        return code
    return str(code)


def _resolve_code(code_signal: SignalBase[str]) -> str:
    value = code_signal.value
    if isinstance(value, str):
        return value
    return str(value)
