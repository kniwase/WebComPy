"""App-level ``<head>`` management element: title, metas, links, scripts, and styles."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from webcompy.elements._dom_objs import DOMNode
from webcompy.elements.types._base import ElementWithChildren
from webcompy.signal import Computed
from webcompy.utils._environment import is_live_client

if TYPE_CHECKING:
    from collections.abc import Callable

    from webcompy.app._root_component import Head
    from webcompy.app.styles import PrePaintStyle
    from webcompy.components._component import HeadPropsStore
    from webcompy.signal._base import CallbackConsumerNode

_WEBCOMPY_COMPONENT_DEFAULT_ID = "webcompy-component-defaults"
_WEBCOMPY_COMPONENT_DEFAULT_CSS = "@layer components { [webcompy-component] { display: contents; } }"


def _first_component_style_index(head_el: DOMNode) -> int:
    for i in range(head_el.childNodes.length):
        child = head_el.childNodes[i]
        if child.nodeName != "STYLE":
            continue
        attr = child.getAttribute("data-webcompy-cid")
        attr_rx = child.getAttribute("data-webcompy-cid-rx")
        if attr is not None or attr_rx is not None:
            return i
    return -1


_CLOSING_STYLE_RE = re.compile(r"</(style)", re.IGNORECASE)
_CLOSING_SCRIPT_RE = re.compile(r"</(script)", re.IGNORECASE)


def _escape_style_text(css: str) -> str:
    return _CLOSING_STYLE_RE.sub(lambda m: f"<\\/{m.group(1)}", css)


def _escape_script_text(script: str) -> str:
    return _CLOSING_SCRIPT_RE.sub(lambda m: f"<\\/{m.group(1)}", script)


def _resolve_content(content: str | Computed[str]) -> str:
    if isinstance(content, Computed):
        return content.value
    return content


class HeadElement(ElementWithChildren):
    """Virtual element collecting document head content for an app.

    Aggregates the title, meta tags, links, scripts, and styles declared
    by the application and components, then renders them into the document
    ``<head>`` in a live-client context or as HTML strings during server
    rendering. Supported for direct configuration or via ``app.head(...)``.

    Args:
        head_props: Store shared by the owning app holding the current
            title and meta state.

    Attributes:
        head_data: Collected head configuration: reactive ``title`` and
            ``meta`` entries plus accumulated ``link`` and ``script``
            lists.
        html_attrs: Attribute name-to-value mapping currently set on the
            ``<html>`` element, with reactive values resolved.

    """

    __parent: ElementWithChildren

    def __init__(self, head_props: HeadPropsStore) -> None:
        super().__init__()
        self._head_props = head_props
        self._links: list[dict[str, str]] = []
        self._scripts_head: list[tuple[dict[str, str], str | None]] = []
        self._pre_paint_scripts: list[tuple[dict[str, str], str | None]] = []
        self._styles: list[str | Computed[str]] = []
        self._style_callbacks: dict[int, CallbackConsumerNode] = {}
        self._pre_paint_bindings: dict[int, tuple[PrePaintStyle, str]] = {}
        self._pre_paint_callbacks: dict[int, CallbackConsumerNode] = {}
        self._html_attrs: dict[str, str | Computed[str]] = {}
        self._callback_consumers: dict[str, CallbackConsumerNode] = {}
        self._app_meta_id = uuid4()

        if is_live_client():
            from webcompy.di import inject
            from webcompy.ports._keys import DOM_PORT_KEY

            def updte_title(title: str | None):
                if title is not None:
                    inject(DOM_PORT_KEY).set_title(title)

            consumer = head_props.title.on_after_updating(updte_title)
            self._callback_consumers["__title__"] = consumer

    def _init_node(self) -> DOMNode:
        raise NotImplementedError("HeadElement manages <head> directly and has no single DOM node")

    def _create_node(self) -> DOMNode:
        raise NotImplementedError("HeadElement manages <head> directly and has no single DOM node")

    @property
    def _node_count(self) -> int:
        return 0

    def _get_node(self) -> DOMNode:
        return self.__parent._get_node()

    @property
    def _parent(self) -> ElementWithChildren:
        return self.__parent

    @_parent.setter
    def _parent(self, parent: ElementWithChildren):
        if self._belonging_component_cache is not None:
            self._invalidate_belonging_component_cache()
        self.__parent = parent

    def set_title(self, title: str):
        """Set the document title.

        Args:
            title: New title text.

        """
        if self._head_props is not None:
            self._head_props._app_title = title

    def set_meta(self, key: str, attributes: dict[str, str]):
        """Set the attributes of a meta element registered under ``key``.

        Args:
            key: Registry key identifying the meta element.
            attributes: Attribute name-to-value mapping for the meta tag.

        """
        if self._head_props is not None:
            meta = self._head_props.head_metas.get(self._app_meta_id, {})
            meta[key] = attributes
            self._head_props.head_metas[self._app_meta_id] = meta

    def append_link(self, attributes: dict[str, str]):
        """Append a ``<link>`` element with the given attributes.

        Args:
            attributes: Attribute name-to-value mapping for the link tag.

        """
        self._links.append(attributes)

    def append_script(
        self,
        attributes: dict[str, str],
        script: str | None = None,
        pre_paint: bool = False,
    ):
        """Append a ``<script>`` element.

        Args:
            attributes: Attribute name-to-value mapping for the script tag.
            script: Inline script source, or ``None`` for an external script.
            pre_paint: Whether to schedule the script in the ``<head>``
                pre-paint slot before stylesheets.

        """
        if pre_paint:
            self._pre_paint_scripts.append((attributes, script))
        else:
            self._scripts_head.append((attributes, script))

    def _attach_pre_paint_binding(self, idx: int, spec: PrePaintStyle, ssr_variant: str) -> None:
        self._pre_paint_bindings[idx] = (spec, ssr_variant)

    def _attach_pre_paint_binding_for_style(
        self,
        target_style: str | Computed[str],
        spec: PrePaintStyle,
        ssr_variant: str,
    ) -> None:
        for idx in range(len(self._styles) - 1, -1, -1):
            if self._styles[idx] is target_style:
                self._attach_pre_paint_binding(idx, spec, ssr_variant)
                return

    def append_style(self, content: str | Computed[str] | PrePaintStyle) -> None:
        """Append a ``<style>`` element to the head.

        Args:
            content: Style sheet content (static CSS, reactive
                ``Computed``, or declarative ``PrePaintStyle``).

        """
        from webcompy.app.styles import PrePaintStyle, _register_pre_paint_style

        if isinstance(content, PrePaintStyle):
            for bound_spec, _ in self._pre_paint_bindings.values():
                if bound_spec == content:
                    return
            idx = len(self._styles)
            computed_css, ssr_variant, write_consumer = _register_pre_paint_style(content, idx)
            self._attach_pre_paint_binding(idx, content, ssr_variant)
            if write_consumer is not None:
                self._pre_paint_callbacks[idx] = write_consumer
            content = computed_css

        idx = len(self._styles)
        self._styles.append(content)
        if isinstance(content, Computed) and is_live_client():
            from webcompy.di import inject
            from webcompy.ports._keys import DOM_PORT_KEY

            _dom = inject(DOM_PORT_KEY)

            def _subscribe_callback(v: str, _dom: Any = _dom, _idx: int = idx) -> None:
                head_el = _dom.query_selector("head")
                if head_el is None:
                    return
                el = _dom.query_selector(f'style[data-webcompy-dynamic="{_idx}"]')
                if el is None:
                    return
                if el.textContent != v:
                    el.textContent = v

            self._style_callbacks[idx] = content.on_after_updating(_subscribe_callback)

    def set_head(self, head: Head) -> None:
        """Set title, links, scripts, and replace-or-add meta entries.

        The ``head`` mapping holds optional ``title``, ``meta``,
        ``link``, and ``script`` keys. ``meta`` entries are merged by key
        into the current configuration (existing keys not listed are
        kept); ``title``, ``link``, and ``script`` replace the current
        configuration entirely, and an omitted ``title`` resets it to an
        empty string.

        Args:
            head: Mapping with optional ``title`` (str), ``meta``
                (name-to-content mapping), ``link`` (attribute mappings),
                and ``script`` ( ``(attributes, source)`` pairs ) entries.

        """
        self.set_title(head.get("title", ""))
        for key, value in head.get("meta", {}).items():
            self.set_meta(key, value)
        self._links.clear()
        self._links.extend(head.get("link", []))
        self._scripts_head.clear()
        self._scripts_head.extend(head.get("script", []))

    def update_head(self, head: Head) -> None:
        """Merge the given head configuration into the current one.

        The ``head`` mapping holds optional ``title``, ``meta``, ``link``,
        and ``script`` keys appended on top of the current configuration.

        Args:
            head: Mapping with optional ``title`` (str), ``meta``
                (name-to-content mapping), ``link`` (attribute mappings),
                and ``script`` ( ``(attributes, source)`` pairs ) entries;
                absent keys leave the current configuration untouched.

        """
        if "title" in head:
            self.set_title(head["title"])
        for key, meta in head.get("meta", {}).items():
            self.set_meta(key, meta)
        for link in head.get("link", []):
            self.append_link(link)
        for attrs, script in head.get("script", []):
            self.append_script(attrs, script)

    @property
    def head_data(self) -> dict:
        """Return the collected head configuration.

        Returns:
            Mapping holding the reactive ``title`` and ``meta`` entries
            plus the accumulated ``link`` and ``script`` lists.

        """
        assert self._head_props is not None
        return {
            "title": self._head_props.title,
            "meta": self._head_props.head_meta,
            "link": self._links,
            "script": self._scripts_head,
        }

    async def _render(self):
        from webcompy.di import inject
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.ports._keys import DOM_PORT_KEY

        if not is_live_client():
            return

        _dom = inject(DOM_PORT_KEY)
        head_el = _dom.query_selector("head")
        if not head_el:
            return

        if not _dom.get_element_by_id("webcompy-scoped-styles"):
            style_el = _dom.create_element("style")
            style_el.setAttribute("id", "webcompy-scoped-styles")
            style_el.textContent = "*[hidden]{display: none;}"
            head_el.appendChild(style_el)

        if not _dom.get_element_by_id(_WEBCOMPY_COMPONENT_DEFAULT_ID):
            default_el = _dom.create_element("style")
            default_el.setAttribute("id", _WEBCOMPY_COMPONENT_DEFAULT_ID)
            default_el.textContent = _WEBCOMPY_COMPONENT_DEFAULT_CSS
            ref_index = _first_component_style_index(head_el)
            if ref_index < 0:
                head_el.appendChild(default_el)
            else:
                head_el.insertBefore(default_el, head_el.childNodes[ref_index])

        store = inject(_COMPONENT_STORE_KEY)
        for gen in store.components.values():
            cid = gen._id
            css = gen.scoped_style
            if css and not _dom.query_selector(f'style[data-webcompy-cid="{cid}"]'):
                el = _dom.create_element("style")
                el.setAttribute("data-webcompy-cid", cid)
                el.textContent = css
                head_el.appendChild(el)

            for idx, rx_style in enumerate(getattr(gen, "_reactive_styles", [])):
                if getattr(rx_style, "is_removed", False):
                    continue
                attr_value = f"{cid}-{idx}"
                selector_attr = f'style[data-webcompy-cid-rx="{attr_value}"]'
                existing = _dom.query_selector(selector_attr)
                if existing is None:
                    el = _dom.create_element("style")
                    el.setAttribute("data-webcompy-cid-rx", attr_value)
                    el.textContent = rx_style.render_css(cid)
                    head_el.appendChild(el)
                else:
                    existing.textContent = rx_style.render_css(cid)

        for idx, content in enumerate(self._styles):
            selector_attr = f'style[data-webcompy-dynamic="{idx}"]'
            existing = _dom.query_selector(selector_attr)
            resolved = _resolve_content(content)
            if existing is None:
                el = _dom.create_element("style")
                el.setAttribute("data-webcompy-dynamic", str(idx))
                binding = self._pre_paint_bindings.get(idx)
                if binding is not None:
                    el.setAttribute("data-webcompy-ssr-variant", binding[1])
                el.textContent = resolved
                head_el.appendChild(el)
            elif existing.textContent != resolved:
                existing.textContent = resolved

        self._reconcile_html_attrs(_dom)

    def _reconcile_html_attrs(self, _dom):
        html_el = _dom.query_selector("html")
        for key, value in self._html_attrs.items():
            current = html_el.getAttribute(key) if html_el else None
            expected = value.value if isinstance(value, Computed) else value
            if current != expected and html_el:
                html_el.setAttribute(key, expected)

    def set_html_attr(self, key: str, value: str | Computed[str]):
        """Set an attribute on the document ``<html>`` element.

        Args:
            key: Attribute name.
            value: Attribute value, either static or reactive.

        """
        from webcompy.signal._graph import consumer_destroy

        if key in self._callback_consumers:
            consumer_destroy(self._callback_consumers[key])
            del self._callback_consumers[key]
        self._html_attrs[key] = value
        live = is_live_client()
        if isinstance(value, Computed) and live:
            from webcompy.di import inject
            from webcompy.ports._keys import DOM_PORT_KEY

            consumer = value.on_after_updating(
                lambda v, k=key: el.setAttribute(k, v) if (el := inject(DOM_PORT_KEY).query_selector("html")) else None
            )
            self._callback_consumers[key] = consumer
        if live:
            from webcompy.di import inject
            from webcompy.ports._keys import DOM_PORT_KEY

            _dom = inject(DOM_PORT_KEY)
            html_el = _dom.query_selector("html")
            if html_el:
                html_el.setAttribute(key, value.value if isinstance(value, Computed) else value)

    def remove_html_attr(self, key: str):
        """Remove a previously set attribute from the ``<html>`` element.

        Args:
            key: Attribute name.

        """
        from webcompy.signal._graph import consumer_destroy

        if key in self._callback_consumers:
            consumer_destroy(self._callback_consumers[key])
            del self._callback_consumers[key]
        if key in self._html_attrs:
            del self._html_attrs[key]
        if is_live_client():
            from webcompy.di import inject
            from webcompy.ports._keys import DOM_PORT_KEY

            _dom = inject(DOM_PORT_KEY)
            html_el = _dom.query_selector("html")
            if html_el:
                html_el.removeAttribute(key)

    def _cleanup_consumers(self):
        from webcompy.signal._graph import consumer_destroy

        if is_live_client():
            for consumer in self._callback_consumers.values():
                consumer_destroy(consumer)
            self._callback_consumers.clear()
            for consumer in self._style_callbacks.values():
                consumer_destroy(consumer)
            self._style_callbacks.clear()
            self._remove_emitted_style_elements()

        for idx, consumer in self._pre_paint_callbacks.items():
            consumer_destroy(consumer)
            if idx < len(self._styles):
                style_item = self._styles[idx]
                if isinstance(style_item, Computed):
                    consumer_destroy(style_item)
        self._pre_paint_callbacks.clear()

    def _remove_emitted_style_elements(self) -> None:
        """Remove all <style data-webcompy-cid> and <style data-webcompy-cid-rx> elements that this head element emitted into the document <head>. Called on render-context disposal to prevent orphaned style elements from accumulating across app lifecycle events (re-render, navigation, etc.)."""
        from webcompy.di import inject
        from webcompy.ports._keys import DOM_PORT_KEY

        _dom = inject(DOM_PORT_KEY, default=None)
        if _dom is None:
            return
        head_el = _dom.query_selector("head")
        if head_el is None:
            return

        to_remove: list[DOMNode] = []
        for i in range(head_el.childNodes.length):
            child = head_el.childNodes[i]
            if child.nodeName != "STYLE":
                continue
            attr = child.getAttribute("data-webcompy-cid")
            attr_rx = child.getAttribute("data-webcompy-cid-rx")
            if attr is not None or attr_rx is not None:
                to_remove.append(child)
        for el in to_remove:
            el.remove()

    @property
    def html_attrs(self) -> dict[str, str]:
        """Return resolved attributes currently set on the ``<html>`` element.

        Returns:
            Attribute name-to-value mapping with reactive values resolved.

        """
        return {k: (v.value if isinstance(v, Computed) else v) for k, v in self._html_attrs.items()}

    def get_head_content_html(
        self,
        extra_pre_paint_html: str = "",
        script_attr_rewriter: Callable[[dict[str, str]], dict[str, str]] | None = None,
        pre_paint_script_src: str | None = None,
    ) -> str:
        """Render the collected head content as HTML.

        Args:
            extra_pre_paint_html: Pre-rendered HTML fragment for external
                pre-paint scripts injected right before head link tags.
            script_attr_rewriter: Optional callback rewriting pre-paint
                script attributes (for example, asset cache-busting).
            pre_paint_script_src: URL of the synchronous external pre-paint
                script bundle executed immediately after ``#wc-pre-paint``.

        Returns:
            Multi-line HTML string with the title, meta tags, default
            styles, dynamic styles, ``#wc-pre-paint`` manifest, synchronous
            pre-paint script, and link elements.

        """
        from webcompy.di import inject
        from webcompy.ports._keys import DOM_PORT_KEY

        port = inject(DOM_PORT_KEY)
        parts: list[str] = []

        title = self._head_props.title.value
        if title:
            el = port.create_element("title")
            el.textContent = str(title)
            parts.append(port.render_html(el))

        for _key, attrs in sorted(self._head_props.head_meta.value.items()):
            el = port.create_element("meta")
            for k, v in attrs.items():
                el.setAttribute(k, v)
            parts.append(port.render_html(el))

        el = port.create_element("style")
        el.setAttribute("id", "webcompy-scoped-styles")
        el.textContent = "*[hidden]{display: none;}"
        parts.append(port.render_html(el))

        for idx, content in enumerate(self._styles):
            el = port.create_element("style")
            el.setAttribute("data-webcompy-dynamic", str(idx))
            binding = self._pre_paint_bindings.get(idx)
            if binding is not None:
                el.setAttribute("data-webcompy-ssr-variant", binding[1])
            el.textContent = _escape_style_text(_resolve_content(content))
            parts.append(port.render_html(el))

        if self._pre_paint_bindings:
            from webcompy.app.styles import _build_pre_paint_manifest_json

            manifest_el = port.create_element("script")
            manifest_el.setAttribute("type", "application/json")
            manifest_el.setAttribute("id", "wc-pre-paint")
            manifest_el.textContent = _build_pre_paint_manifest_json(self._pre_paint_bindings)
            parts.append(port.render_html(manifest_el))
            if pre_paint_script_src:
                script_el = port.create_element("script")
                script_el.setAttribute("src", pre_paint_script_src)
                parts.append(port.render_html(script_el))

        for attrs, script in self._pre_paint_scripts:
            final_attrs = script_attr_rewriter(attrs) if script_attr_rewriter is not None else attrs
            el = port.create_element("script")
            for k, v in final_attrs.items():
                el.setAttribute(k, v)
            if script is not None:
                el.textContent = _escape_script_text(script)
            parts.append(port.render_html(el))

        if extra_pre_paint_html:
            parts.append(extra_pre_paint_html)

        for attrs in sorted(self._links, key=lambda a: a.get("href", "")):
            el = port.create_element("link")
            for k, v in attrs.items():
                el.setAttribute(k, v)
            parts.append(port.render_html(el))

        return "\n".join(parts)

    def get_scoped_styles_html(self) -> str:
        """Render the scoped component style sheets as HTML.

        Returns:
            Multi-line HTML string with the component default style plus
            one ``<style>`` element per registered component style.

        """
        from webcompy.di import inject
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.ports._keys import DOM_PORT_KEY

        port = inject(DOM_PORT_KEY)
        parts: list[str] = []

        default_el = port.create_element("style")
        default_el.setAttribute("id", _WEBCOMPY_COMPONENT_DEFAULT_ID)
        default_el.textContent = _WEBCOMPY_COMPONENT_DEFAULT_CSS
        parts.append(port.render_html(default_el))

        store = inject(_COMPONENT_STORE_KEY)
        for _name in sorted(store.components.keys()):
            gen = store.components[_name]
            cid = gen._id
            css = gen.scoped_style
            if css:
                el = port.create_element("style")
                el.setAttribute("data-webcompy-cid", cid)
                el.textContent = _escape_style_text(css)
                parts.append(port.render_html(el))

            for idx, rx_style in enumerate(getattr(gen, "_reactive_styles", [])):
                if getattr(rx_style, "is_removed", False):
                    continue
                attr_value = f"{cid}-{idx}"
                el = port.create_element("style")
                el.setAttribute("data-webcompy-cid-rx", attr_value)
                el.textContent = _escape_style_text(rx_style.render_css(cid))
                parts.append(port.render_html(el))

        return "\n".join(parts)
