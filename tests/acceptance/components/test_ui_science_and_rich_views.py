"""Acceptance tests for Figure, Math, Markdown, JsonViewer, and StatusBox."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from typing import Any

import pytest

import webcompy.ui as ui
import webcompy.ui.components as ui_components
import webcompy.ui.headless as ui_headless
from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope, InjectKey, inject, provide
from webcompy.elements import raw as html
from webcompy.elements import switch
from webcompy.elements.types import ElementAbstract
from webcompy.exception import WebComPyException
from webcompy.ports import (
    ASYNC_SCHEDULER_PORT_KEY,
    BLOB_URL_PORT_KEY,
    CLIPBOARD_PORT_KEY,
    DOM_PORT_KEY,
    DOWNLOAD_PORT_KEY,
    HOST_PORT_KEY,
)
from webcompy.signal import Signal, use_computed
from webcompy.ui.math import MATH_RENDERER_KEY, MathRenderer
from webcompy_testing import (
    FakeBlobUrlPort,
    FakeBrowserHostPort,
    FakeClipboardPort,
    FakeDownloadPort,
    TestRenderer,
    VirtualDOMEvent,
    create_test_app,
    render_app_html,
    run_sync,
)

_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR-acc-png"
_PNG_BYTES_NEXT = b"\x89PNG\r\n\x1a\nacc-png-next"
_SVG_BYTES = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>'
_SVG_BYTES_NEXT = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><rect width="20" height="20"/></svg>'
_REJECTED_TAGS = ("script", "style", "iframe", "noembed", "noframes", "xmp")
_SCIENCE_KEBAB = {
    "Figure": "figure",
    "Math": "math",
    "Markdown": "markdown",
    "JsonViewer": "json-viewer",
    "StatusBox": "status-box",
}

_page_counter = [0]


def _next_name(prefix: str) -> str:
    _page_counter[0] += 1
    return f"{prefix}-{_page_counter[0]}"


class _QueuingHostPort(FakeBrowserHostPort):
    """Fake host port that defers macro tasks until flushed."""

    def __init__(self) -> None:
        super().__init__()
        self.tasks: list[Any] = []

    def schedule_macro_task(self, callback: Any) -> None:
        self.tasks.append(callback)

    def flush(self) -> None:
        while self.tasks:
            callback = self.tasks.pop(0)
            callback()


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if current is None:
            continue
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                child = children[i]
                if child is not None:
                    stack.append(child)
    return found


def _attr(node: Any, name: str) -> str | None:
    getter = getattr(node, "getAttribute", None)
    if not callable(getter):
        return None
    value = getter(name)
    return None if value is None else str(value)


def _by_tag(root: Any, tag: str) -> list[Any]:
    upper = tag.upper()
    return _find_all(root, lambda n: (getattr(n, "nodeName", "") or "").upper() == upper)


def _by_role(root: Any, role: str) -> list[Any]:
    return _find_all(root, lambda n: _attr(n, "role") == role)


def _by_class_token(root: Any, token: str) -> list[Any]:
    return _find_all(root, lambda n: token in (_attr(n, "class") or "").split())


def _first_by_class_token(root: Any, token: str) -> Any:
    nodes = _by_class_token(root, token)
    return nodes[0] if nodes else None


def _button_by_label(root: Any, label: str) -> Any:
    needle = label.lower()
    for node in _by_tag(root, "button"):
        text = (getattr(node, "textContent", "") or "").strip().lower()
        aria_label = (_attr(node, "aria-label") or "").lower()
        title = (_attr(node, "title") or "").lower()
        if needle in text or needle in aria_label or needle in title:
            return node
    raise AssertionError(f"expected a button labelled {label!r}")


def _click(node: Any) -> None:
    node.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))


def _flush_scheduler(holder: dict[str, Any]) -> None:
    scheduler = holder.get("scheduler")
    if scheduler is not None:
        run_sync(scheduler.drain())


def _render_ssr(page: Any) -> str:
    app = create_test_app(root_component=page, base_url="/")
    return render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )


def _page_for(
    component: Any,
    props: Any,
    *,
    slots: dict[str, Any] | None = None,
    holder: dict[str, Any] | None = None,
    host: _QueuingHostPort | None = None,
) -> Any:
    @define_component(custom_element_name=_next_name("acc-uisci"))
    def Page(
        _context: ComponentContext[None],
        _component: Any = component,
        _props: Any = props,
        _slots: Any = slots,
        _holder: Any = holder,
        _host: Any = host,
    ) -> Any:
        if _host is not None:
            provide(HOST_PORT_KEY, _host)
        if _holder is not None:
            _holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
            _holder["dom"] = inject(DOM_PORT_KEY)
        if _slots is not None:
            return _component(_props, slots=_slots)
        return _component(_props)

    return Page


def _assert_legacy_rejected(component: Any, props: dict[str, Any], slots: dict[str, Any] | None) -> None:
    for legacy_key in ("class_name", "class_legacy"):
        bad_props = {**props, legacy_key: "legacy"}
        page = _page_for(component, bad_props, slots=slots)
        with pytest.raises(TypeError, match=legacy_key), TestRenderer.render(page):
            pass


@pytest.mark.spec("TEST-UISCI-001")
def test_figure_blob_lifecycle_loading_zoom_ssr_and_download(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)
    svg_signal: Signal[bytes] = Signal(_SVG_BYTES)
    loading_signal: Signal[bool] = Signal(True)
    show_signal: Signal[bool] = Signal(True)
    blob_port = FakeBlobUrlPort()
    download_port = FakeDownloadPort()
    host = _QueuingHostPort()
    holder: dict[str, Any] = {}

    scope = DIScope()
    scope.provide(BLOB_URL_PORT_KEY, blob_port)
    scope.provide(DOWNLOAD_PORT_KEY, download_port)

    @define_component(custom_element_name=_next_name("acc-uisci-fig-host"))
    def HostedFigure(_context: ComponentContext[None]) -> Any:
        provide(HOST_PORT_KEY, host)
        return ui.Figure(
            {
                "src": svg_signal,
                "alt": "Plot",
                "loading": loading_signal,
                "zoomable": True,
                "downloadable": True,
            }
        )

    @define_component(custom_element_name=_next_name("acc-uisci-fig"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        holder["dom"] = inject(DOM_PORT_KEY)
        return switch(
            {"case": show_signal, "generator": lambda: HostedFigure(None)},
            default=lambda: html.DIV({}),
        )

    with TestRenderer.render(Page, parent_scope=scope) as result:
        body = result.body_node
        assert body is not None
        assert _by_tag(body, "svg") == []
        assert _by_role(body, "status")
        imgs = _by_tag(body, "img")
        assert len(imgs) == 1
        first_url = _attr(imgs[0], "src")
        assert first_url is not None and first_url.startswith("blob:")
        assert _attr(imgs[0], "alt") == "Plot"

        loading_signal.value = False
        _flush_scheduler(holder)
        assert _by_role(body, "status") == []

        svg_signal.value = _SVG_BYTES_NEXT
        _flush_scheduler(holder)
        updated_url = _attr(_by_tag(body, "img")[0], "src")
        assert updated_url != first_url
        assert first_url in blob_port.active_urls
        assert first_url not in blob_port.revoked_urls

        host.flush()
        assert first_url in blob_port.revoked_urls
        assert updated_url in blob_port.active_urls

        _click(_button_by_label(body, "zoom"))
        _flush_scheduler(holder)
        assert len(_by_role(body, "dialog")) == 1

        holder["dom"].dispatch_document_event("keydown", {"key": "Escape"})
        _flush_scheduler(holder)
        assert _by_role(body, "dialog") == []

        _click(_button_by_label(body, "download"))
        _flush_scheduler(holder)
        assert len(download_port.downloads) == 1
        svg_record = download_port.downloads[0]
        assert svg_record.data == _SVG_BYTES_NEXT
        assert svg_record.filename.endswith(".svg")
        assert svg_record.mime_type == "image/svg+xml"

        show_signal.value = False
        _flush_scheduler(holder)
        assert updated_url in blob_port.revoked_urls
        assert blob_port.active_urls == set()

    png_downloads = FakeDownloadPort()
    png_blob = FakeBlobUrlPort()
    png_scope = DIScope()
    png_scope.provide(BLOB_URL_PORT_KEY, png_blob)
    png_scope.provide(DOWNLOAD_PORT_KEY, png_downloads)
    png_holder: dict[str, Any] = {}
    png_page = _page_for(
        ui.Figure,
        {"src": _PNG_BYTES, "alt": "Raster plot", "downloadable": True},
        holder=png_holder,
    )
    with TestRenderer.render(png_page, parent_scope=png_scope) as png_result:
        png_body = png_result.body_node
        assert png_body is not None
        _click(_button_by_label(png_body, "download"))
        _flush_scheduler(png_holder)
        assert len(png_downloads.downloads) == 1
        png_record = png_downloads.downloads[0]
        assert png_record.data == _PNG_BYTES
        assert png_record.filename.endswith(".png")
        assert png_record.mime_type == "image/png"

    png_sig: Signal[bytes] = Signal(_PNG_BYTES_NEXT)
    ssr_html = _render_ssr(_page_for(ui.Figure, {"src": png_sig, "alt": "SSR plot"}))
    assert 'src="None"' not in ssr_html
    assert "<svg" not in ssr_html.lower()


@pytest.mark.spec("TEST-UISCI-002")
def test_math_mathml_core_compilation_recursion_and_escaping() -> None:
    expr = (
        r"\frac{x^2 + 1}{\sqrt{y}} + \sum_{i=1}^{n} \prod_{j=1}^{m} \int_{0}^{1} "
        r"\alpha \beta \left(\begin{pmatrix} a & b \\ c & d \end{pmatrix}\right) "
        r"\text{ok} + \mathbf{v}_k"
    )
    with TestRenderer.render(_page_for(ui.Math, {"latex": expr, "display": True})) as result:
        html_text = result.to_html()
        assert 'xmlns="http://www.w3.org/1998/Math/MathML"' in html_text
        assert 'display="block"' in html_text
        for tag in ("<mfrac", "<msup", "<msqrt", "<msub", "<mtable"):
            assert tag in html_text
        assert "\u03b1" in html_text
        assert "\u03b2" in html_text
        assert 'mathvariant="bold"' in html_text

    with TestRenderer.render(_page_for(ui.Math, {"latex": r"x < y", "display": False})) as inline_result:
        inline_html = inline_result.to_html()
        assert 'display="inline"' in inline_html
        assert "&lt;" in inline_html

    deep_latex = "{" * 120 + "x" + "}" * 120
    for payload in (
        deep_latex,
        r"\frac{x",
        r"\text{<script>alert(1)</script>}",
        r"\href{javascript:alert(1)}{click}",
        r"\url{data:text/html,<script>alert(1)</script>}",
        r"\text{vbscript:msgbox(1)}",
        r'<img src=x onerror="alert(1)">',
    ):
        with TestRenderer.render(_page_for(ui.Math, {"latex": payload})) as bad_result:
            bad_html = bad_result.to_html()
            lowered = bad_html.lower()
            assert "<script" not in lowered
            assert "<img" not in lowered
            assert "<a " not in lowered and "<a>" not in lowered
            assert "<math" not in lowered
            tags = re.findall(r"<[^>]+>", lowered)
            for tag in tags:
                assert "href=" not in tag
                assert "onerror=" not in tag
                assert "javascript:" not in tag
                assert "data:text/html" not in tag
                assert "vbscript:" not in tag
            assert 'data-state="fallback"' in bad_html


@pytest.mark.spec("TEST-UISCI-003")
def test_math_renderer_lazy_import_and_di_override() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys, webcompy.ui; "
                "assert 'webcompy.ui.math' not in sys.modules; "
                "from webcompy.ui import math as m; "
                "assert 'webcompy.ui.math' in sys.modules; "
                "assert hasattr(m, 'MathRenderer') and hasattr(m, 'MATH_RENDERER_KEY')"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert isinstance(MATH_RENDERER_KEY, InjectKey)
    assert isinstance(MathRenderer, type)

    calls: list[tuple[str, bool]] = []

    class CustomRenderer:
        def render(self, latex: str, *, display: bool) -> ElementAbstract:
            calls.append((latex, display))
            return html.SPAN({"class": "custom-math-out"}, f"{latex}:{display}")

    scope = DIScope()
    scope.provide(MATH_RENDERER_KEY, CustomRenderer())
    with TestRenderer.render(
        _page_for(ui.Math, {"latex": "E = mc^2", "display": False}),
        parent_scope=scope,
    ) as result:
        html_text = result.to_html()
        assert calls == [("E = mc^2", False)]
        assert "custom-math-out" in html_text
        assert "E = mc^2:False" in html_text

    with TestRenderer.render(_page_for(ui.Math, {"latex": "E = mc^2", "display": False})) as default_result:
        assert "<math" in default_result.to_html()


@pytest.mark.spec("TEST-UISCI-004")
def test_markdown_reactive_presanitization_and_code_literals() -> None:
    source: Signal[str] = Signal("# One")
    holder: dict[str, Any] = {}

    @define_component(custom_element_name=_next_name("acc-uisci-md"))
    def Page(_context: ComponentContext[None]) -> Any:
        holder["scheduler"] = inject(ASYNC_SCHEDULER_PORT_KEY)
        computed = use_computed(lambda: source.value)
        return ui.Markdown(computed)

    with TestRenderer.render(Page) as result:
        initial_html = result.to_html()
        assert "prose" in initial_html
        assert "<h1" in initial_html
        assert "One" in initial_html

        rejected_markup = " ".join(f"<{tag}>bad-{tag}</{tag}>" for tag in _REJECTED_TAGS)
        try:
            source.value = (
                "## Two\n\n"
                f"{rejected_markup}\n\n"
                '<img src="java\tscript:alert(1)" onerror="alert(2)">\n\n'
                "[link1](JaVaScRiPt:alert(3))\n\n"
                "[link2](data:text/html,<script>alert(4)</script>)\n\n"
                "[link3](vbscript:msgbox(5))\n\n"
                "{{ expr }} {% if true %}x{% endif %}\n\n"
                "<unknown-el>hi</unknown-el>\n\n"
                "<div><span>unclosed\n\n"
                "Inline literal `<script>` stays visible."
            )
            _flush_scheduler(holder)
        except WebComPyException as exc:
            pytest.fail(f"ui.Markdown raised WebComPyException on hostile content: {exc}")

        rendered = result.to_html()
        lowered = rendered.lower()
        assert "<h2" in lowered
        assert "two" in lowered
        for tag in _REJECTED_TAGS:
            assert f"<{tag}" not in lowered
        assert "onerror=" not in lowered
        assert "javascript:" not in lowered
        assert "data:text/html" not in lowered
        assert "vbscript:" not in lowered
        assert "<unknown-el" not in lowered
        assert "&lt;script&gt;" in lowered
        assert "<code" in lowered

    with TestRenderer.render(_page_for(ui.Markdown, {"content": "Plain **bold**"})) as direct_result:
        assert "<strong>bold</strong>" in direct_result.to_html()


@pytest.mark.spec("TEST-UISCI-005")
def test_json_viewer_depth_toggle_escaping_cycles_and_safe_copy() -> None:
    holder: dict[str, Any] = {}
    clipboard = FakeClipboardPort()
    scope = DIScope()
    scope.provide(CLIPBOARD_PORT_KEY, clipboard)

    with TestRenderer.render(
        _page_for(
            ui.JsonViewer,
            {"data": {"a": {"b": 1}, "xss": "<script>alert(1)</script>"}, "expand_depth": 1},
            holder=holder,
        ),
        parent_scope=scope,
    ) as result:
        body = result.body_node
        assert body is not None
        html_before = result.to_html()
        text_before = getattr(body, "textContent", "") or ""
        assert re.search(r"\ba\b", text_before) is not None
        assert re.search(r"\bb\b", text_before) is None
        assert "<script>" not in html_before.lower()
        assert "&lt;script&gt;" in html_before

        a_toggle = next(
            btn
            for btn in _by_class_token(body, "webcompy-headless-json-viewer-toggle")
            if re.search(r"\ba\b", _attr(btn, "aria-label") or "")
        )
        _click(a_toggle)
        _flush_scheduler(holder)
        text_after = getattr(body, "textContent", "") or ""
        assert re.search(r"\bb\b", text_after) is not None

        _click(_button_by_label(body, "copy"))
        _flush_scheduler(holder)
        assert len(clipboard.written) == 1
        assert json.loads(clipboard.written[0]) == {"a": {"b": 1}, "xss": "<script>alert(1)</script>"}

    failing_clipboard = FakeClipboardPort(fail_with=RuntimeError("clipboard denied"))
    failing_scope = DIScope()
    failing_scope.provide(CLIPBOARD_PORT_KEY, failing_clipboard)
    fail_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(ui.JsonViewer, {"data": {"ok": True}}, holder=fail_holder),
        parent_scope=failing_scope,
    ) as fail_result:
        fail_body = fail_result.body_node
        assert fail_body is not None
        _click(_button_by_label(fail_body, "copy"))
        _flush_scheduler(fail_holder)

    circular: dict[str, Any] = {"name": "root"}
    circular["self"] = circular

    class Opaque:
        pass

    with TestRenderer.render(
        _page_for(ui.JsonViewer, {"data": {"cycle": circular, "obj": Opaque()}, "expand_depth": 4})
    ) as fallback_result:
        fallback_html = fallback_result.to_html().lower()
        assert "circular" in fallback_html
        assert "non-json" in fallback_html


@pytest.mark.spec("TEST-UISCI-006")
def test_status_box_state_transitions_and_manual_override() -> None:
    state: Signal[str] = Signal("running")
    holder: dict[str, Any] = {}

    with TestRenderer.render(
        _page_for(
            ui.StatusBox,
            {"label": "Pipeline", "state": state, "steps": ["Prepare", "Execute"]},
            holder=holder,
            slots={"default": lambda: html.DIV({}, "Log body")},
        )
    ) as result:
        body = result.body_node
        assert body is not None

        def root_node() -> Any:
            node = _first_by_class_token(body, "webcompy-headless-status-box")
            assert node is not None
            return node

        def header_node() -> Any:
            node = _first_by_class_token(body, "webcompy-headless-status-box-header")
            assert node is not None
            return node

        assert _attr(root_node(), "data-state") == "running"
        assert _attr(header_node(), "aria-expanded") == "true"

        state.value = "complete"
        _flush_scheduler(holder)
        assert _attr(root_node(), "data-state") == "complete"
        assert _attr(header_node(), "aria-expanded") == "false"

        state.value = "running"
        _flush_scheduler(holder)
        assert _attr(root_node(), "data-state") == "running"
        assert _attr(header_node(), "aria-expanded") == "true"

        state.value = "error"
        _flush_scheduler(holder)
        assert _attr(root_node(), "data-state") == "error"
        assert _attr(header_node(), "aria-expanded") == "true"

    override_state: Signal[str] = Signal("running")
    override_holder: dict[str, Any] = {}
    with TestRenderer.render(
        _page_for(
            ui.StatusBox,
            {"label": "Manual", "state": override_state},
            holder=override_holder,
            slots={"default": lambda: html.DIV({}, "Details")},
        )
    ) as override_result:
        override_body = override_result.body_node
        assert override_body is not None
        header = _first_by_class_token(override_body, "webcompy-headless-status-box-header")
        assert header is not None
        _click(header)
        _flush_scheduler(override_holder)
        assert _attr(header, "aria-expanded") == "false"
        _click(header)
        _flush_scheduler(override_holder)
        assert _attr(header, "aria-expanded") == "true"

        override_state.value = "complete"
        _flush_scheduler(override_holder)
        assert _attr(header, "aria-expanded") == "true"


@pytest.mark.spec("TEST-UISCI-007")
def test_science_components_cls_legacy_and_three_namespace_parity() -> None:
    for name, kebab_name in _SCIENCE_KEBAB.items():
        assert getattr(ui, name) is getattr(ui_components, name), name
        assert getattr(ui, name) is not getattr(ui_headless, name), name
        assert getattr(ui_headless, name).custom_element_name == f"headless-{kebab_name}", name
        assert getattr(ui_components, name).custom_element_name == f"webcompy-{kebab_name}", name
        assert getattr(ui, name).custom_element_name == f"webcompy-{kebab_name}", name
        for module in (ui, ui_components, ui_headless):
            assert name in module.__all__, name
            assert f"{name}Props" in module.__all__, name

    minimal: dict[str, tuple[dict[str, Any], dict[str, Any] | None]] = {
        "Figure": ({"src": "https://example.com/plot.png", "alt": "Plot"}, None),
        "Math": ({"latex": "x+1"}, None),
        "Markdown": ({"content": "Hello"}, None),
        "JsonViewer": ({"data": {"k": "v"}}, None),
        "StatusBox": ({"label": "Job", "state": "running"}, None),
    }
    for name in _SCIENCE_KEBAB:
        props, slots = minimal[name]
        for module in (ui_headless, ui_components):
            _assert_legacy_rejected(getattr(module, name), props, slots)

    def assert_node_class_order(body: Any, base_token: str, expected_tokens: list[str]) -> None:
        node = _first_by_class_token(body, base_token)
        assert node is not None, f"missing node with class {base_token!r}"
        raw_class = _attr(node, "class") or ""
        classes: list[str] = list(raw_class.split())
        positions = [classes.index(token) for token in expected_tokens]
        assert positions == sorted(positions), (expected_tokens, classes)

    cases: list[tuple[str, dict[str, Any], dict[str, str]]] = [
        (
            "Figure",
            {"src": "https://example.com/plot.png", "alt": "Plot", "caption": "Cap", "loading": True},
            {"img": "cls_img", "caption": "cls_caption", "overlay": "cls_overlay", "actions": "cls_actions"},
        ),
        ("Math", {"latex": r"\frac{x"}, {"fallback": "cls_fallback"}),
        ("Markdown", {"content": "Hello"}, {}),
        (
            "JsonViewer",
            {"data": {"a": {"b": 1}}, "expand_depth": 1},
            {"node": "cls_node", "key": "cls_key", "value": "cls_value", "toggle": "cls_toggle", "copy": "cls_copy"},
        ),
        (
            "StatusBox",
            {"label": "Run", "state": "running", "steps": ["one"]},
            {
                "header": "cls_header",
                "indicator": "cls_indicator",
                "label": "cls_label",
                "content": "cls_content",
                "step": "cls_step",
            },
        ),
    ]
    for name, base_props, parts in cases:
        kebab_name = _SCIENCE_KEBAB[name]
        slug = name.lower()
        for module in (ui_headless, ui):
            props = dict(base_props)
            props["cls"] = f"user-{slug}-root"
            for suffix, cls_prop in parts.items():
                props[cls_prop] = f"user-{slug}-{suffix}"
            with TestRenderer.render(_page_for(getattr(module, name), props)) as result:
                body = result.body_node
                assert body is not None
                headless_root = f"webcompy-headless-{kebab_name}"
                themed_root = f"webcompy-{kebab_name}"
                if module is ui:
                    assert_node_class_order(body, headless_root, [headless_root, themed_root, f"user-{slug}-root"])
                else:
                    assert_node_class_order(body, headless_root, [headless_root, f"user-{slug}-root"])
                for suffix in parts:
                    headless_part = f"webcompy-headless-{kebab_name}-{suffix}"
                    themed_part = f"webcompy-{kebab_name}-{suffix}"
                    user_token = f"user-{slug}-{suffix}"
                    if module is ui:
                        assert_node_class_order(body, headless_part, [headless_part, themed_part, user_token])
                    else:
                        assert_node_class_order(body, headless_part, [headless_part, user_token])
