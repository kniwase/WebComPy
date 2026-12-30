"""Browser DOM port backed by native ``document`` and ``window`` proxies."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable
from importlib import import_module
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._dom import BoundingClientRect, DOMEvent, DOMNode, DOMPort
from webcompy.utils._environment import IS_BROWSER_MAIN

_STATIC_TEMPLATE_CACHE_MAX_SIZE = 2048
_STATIC_TEMPLATE_MAX_HTML_CHARS = 65_536
_SVG_NAMESPACE = "http://www.w3.org/2000/svg"
_SVG_TAGS: frozenset[str] = frozenset(
    {
        "svg",
        "g",
        "path",
        "circle",
        "ellipse",
        "rect",
        "line",
        "polyline",
        "polygon",
        "defs",
        "use",
        "symbol",
        "clipPath",
        "linearGradient",
        "radialGradient",
        "stop",
        "tspan",
        "textPath",
        "foreignObject",
        "marker",
        "mask",
        "pattern",
        "view",
        "desc",
    }
)
_MATHML_NAMESPACE = "http://www.w3.org/1998/Math/MathML"
_MATHML_TAGS: frozenset[str] = frozenset(
    {
        "math",
        "mi",
        "mn",
        "mo",
        "ms",
        "mspace",
        "mtext",
        "mrow",
        "mfrac",
        "msqrt",
        "mroot",
        "mstyle",
        "merror",
        "mpadded",
        "mphantom",
        "msub",
        "msup",
        "msubsup",
        "munder",
        "mover",
        "munderover",
        "mtable",
        "mtr",
        "mtd",
        "semantics",
        "annotation",
    }
)


def _apply_static_attrs(node: DOMNode, attrs: dict[str, str | None]) -> None:
    for name, value in attrs.items():
        if value is not None:
            node.setAttribute(name, value)


class BrowserDOMPort(DOMPort):
    def __init__(self) -> None:
        if not IS_BROWSER_MAIN:
            raise WebComPyException("BrowserDOMPort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser
        self._static_template_cache: OrderedDict[tuple[int, str], Any] = OrderedDict()

    def _create_static_element(
        self,
        tag: str,
        attrs: dict[str, str | None],
        *,
        static_spec: Any,
        belonging_component: str = "",
    ) -> DOMNode | None:
        single_text = static_spec.single_text
        if single_text is not None:
            node = self.create_element(tag)
            _apply_static_attrs(node, attrs)
            if single_text:
                node.textContent = single_text
            return node
        is_svg_subroot = tag in _SVG_TAGS and tag != "svg"
        is_mathml_subroot = tag in _MATHML_TAGS and tag != "math"
        is_namespaced_subroot = is_svg_subroot or is_mathml_subroot
        cache_key = (
            static_spec.spec_id,
            "svg" if is_svg_subroot else "mathml" if is_mathml_subroot else "",
        )
        tpl = self._static_template_cache.get(cache_key)
        if tpl is not None:
            self._static_template_cache.move_to_end(cache_key)
        else:
            inner_html = static_spec.render_inner_html("")
            full_html = f"<{tag}>{inner_html}</{tag}>"
            tpl_html = (
                f"<svg>{full_html}</svg>"
                if is_svg_subroot
                else f"<math>{full_html}</math>"
                if is_mathml_subroot
                else full_html
            )
            tpl = self._browser.document.createElement("template")
            tpl.innerHTML = tpl_html
            if len(tpl_html) <= _STATIC_TEMPLATE_MAX_HTML_CHARS:
                self._static_template_cache[cache_key] = tpl
                if len(self._static_template_cache) > _STATIC_TEMPLATE_CACHE_MAX_SIZE:
                    self._static_template_cache.popitem(last=False)
        parsed_root = tpl.content.firstChild.firstChild if is_namespaced_subroot else tpl.content.firstChild
        node = parsed_root.cloneNode(True)
        for name, value in attrs.items():
            if value is not None:
                node.setAttribute(name, value)
        return node

    def create_element(self, tag: str) -> DOMNode:
        if tag in _SVG_TAGS:
            return self._browser.document.createElementNS(_SVG_NAMESPACE, tag)
        if tag in _MATHML_TAGS:
            return self._browser.document.createElementNS(_MATHML_NAMESPACE, tag)
        return self._browser.document.createElement(tag)

    def create_element_ns(self, namespace: str, tag: str) -> DOMNode:
        """Create an element in the given namespace.

        Args:
            namespace: Namespace URI for the new element.
            tag: Tag name for the new element.

        Returns:
            A new DOM element in the given namespace.

        """
        return self._browser.document.createElementNS(namespace, tag)

    def create_text_node(self, text: str) -> DOMNode:
        return self._browser.document.createTextNode(text)

    def create_comment(self, data: str) -> DOMNode:
        return self._browser.document.createComment(data)

    def query_selector(self, selector: str) -> DOMNode | None:
        return self._browser.document.querySelector(selector) or None

    def query_selector_all(
        self,
        selector: str,
        *,
        root: DOMNode | None = None,
    ) -> list[DOMNode]:
        scope = root if root is not None else self._browser.document
        return list(scope.querySelectorAll(selector))

    def get_element_by_id(self, element_id: str) -> DOMNode | None:
        return self._browser.document.getElementById(element_id) or None

    def set_title(self, title: str) -> None:
        self._browser.document.title = title

    def add_document_event_listener(
        self, event_type: str, handler: Any, *, capture: bool = False
    ) -> Callable[[], None]:
        proxy = import_module("pyodide.ffi").create_proxy(handler)
        self._browser.document.addEventListener(event_type, proxy, capture)

        def _remove() -> None:
            self._browser.document.removeEventListener(event_type, proxy, capture)
            if hasattr(proxy, "destroy"):
                proxy.destroy()

        return _remove

    def create_event(
        self,
        event_type: str,
        *,
        bubbles: bool = False,
        cancelable: bool = False,
    ) -> DOMEvent:
        return self._browser.window.Event.new(event_type, {"bubbles": bubbles, "cancelable": cancelable})

    async def query_bounding_client_rect(self, node: DOMNode) -> BoundingClientRect:
        """Query the live viewport-relative bounding rectangle of ``node``.

        Args:
            node: Mounted browser DOM element.

        Returns:
            :class:`BoundingClientRect` dictionary containing float pixel metrics.

        """
        raw = getattr(node, "_raw", node)
        rect = raw.getBoundingClientRect()
        return {
            "x": float(rect.x),
            "y": float(rect.y),
            "width": float(rect.width),
            "height": float(rect.height),
            "top": float(rect.top),
            "right": float(rect.right),
            "bottom": float(rect.bottom),
            "left": float(rect.left),
        }
