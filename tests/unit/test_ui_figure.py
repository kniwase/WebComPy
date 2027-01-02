"""Unit tests for Figure blob URL lifecycle, zoom, download, and styling hooks."""

from __future__ import annotations

import re
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope, provide
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, BLOB_URL_PORT_KEY, DOM_PORT_KEY, HOST_PORT_KEY
from webcompy.signal import Signal
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import (
    DownloadRecord,
    FakeBlobUrlPort,
    FakeBrowserHostPort,
    TestRenderer,
    create_test_app,
    render_app_html,
    run_sync,
)

_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR-fake-png"
_PNG_BYTES_2 = b"\x89PNG\r\n\x1a\nsecond-png-payload"
_SVG_BYTES = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="red"/></svg>'
)
_SVG_BYTES_2 = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><rect width="20" height="20" fill="blue"/></svg>'
)

_page_counter = 0


def _next_page_name(prefix: str) -> str:
    global _page_counter
    _page_counter += 1
    return f"{prefix}-{_page_counter}"


class _QueuingHostPort(FakeBrowserHostPort):
    """Fake host port queuing macro tasks until explicitly flushed."""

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
                stack.append(children[i])
    return found


def _attr(node: Any, name: str) -> Any:
    getter = getattr(node, "getAttribute", None)
    if not callable(getter):
        return None
    return getter(name)


def _classes(node: Any) -> list[str]:
    return cast("list[str]", (_attr(node, "class") or "").split())


def _search_root(result: Any) -> Any:
    body = result.body_node
    if body is not None:
        return body
    return result._root_node


def _find_by_class_fragment(root: Any, fragment: str) -> Any:
    matches = _find_all(root, lambda n: fragment in (_attr(n, "class") or ""))
    assert matches, f"no element carries class fragment {fragment!r}"
    return matches[0]


def _find_first(root: Any, predicate: Any) -> Any:
    matches = _find_all(root, predicate)
    return matches[0] if matches else None


def _figure_components() -> list[tuple[str, Any]]:
    import webcompy.ui as ui_ns
    import webcompy.ui.headless as headless_ns

    return [("headless", headless_ns.Figure), ("themed", ui_ns.Figure)]


def _render(
    component: Any,
    props: dict[str, Any],
    parent_scope: Any = None,
    queued_host: _QueuingHostPort | None = None,
) -> Any:
    @define_component(custom_element_name=_next_page_name("test-ui-figure-page"))
    def Page(
        ctx: ComponentContext[Any],
        _component: Any = component,
        _props: Any = props,
        _host: Any = queued_host,
    ) -> Any:
        if _host is not None:
            provide(HOST_PORT_KEY, _host)
        return _component(dict(_props))

    return TestRenderer.render(Page, parent_scope=parent_scope)


def _blob_scope(fake_blob: FakeBlobUrlPort) -> DIScope:
    scope = DIScope()
    scope.provide(BLOB_URL_PORT_KEY, fake_blob)
    return scope


def _drain(result: Any) -> None:
    scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    if scheduler is not None:
        run_sync(scheduler.drain())


def _click(node: Any) -> None:
    node.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))


def _img(result: Any) -> Any:
    img = result.query_selector("img")
    assert img is not None, "expected an <img> element"
    return img


def _button_by_label(result: Any, fragment: str, root: Any = None) -> Any:
    search_root = root if root is not None else _search_root(result)
    needle = fragment.lower()

    def _is_matching_button(node: Any) -> bool:
        if getattr(node, "nodeName", "").upper() != "BUTTON":
            return False
        haystack = " ".join(str(_attr(node, attr) or "") for attr in ("aria-label", "title"))
        haystack += " " + (getattr(node, "textContent", "") or "")
        haystack += (
            " " + (getattr(node, "innerHTML", "") or "") if isinstance(getattr(node, "innerHTML", None), str) else ""
        )
        return needle in haystack.lower()

    button = _find_first(search_root, _is_matching_button)
    assert button is not None, f"expected a button containing {fragment!r}"
    return button


def _open_dialog(result: Any) -> Any:
    def _is_open_dialog(node: Any) -> bool:
        if _attr(node, "role") != "dialog":
            return False
        if _attr(node, "data-state") == "closed":
            return False
        return _attr(node, "hidden") is None

    return _find_first(_search_root(result), _is_open_dialog)


def _open_zoom(result: Any) -> Any:
    zoom_button = _button_by_label(result, "zoom")
    _click(zoom_button)
    _drain(result)
    dialog = _open_dialog(result)
    assert dialog is not None, "expected zoom Modal dialog to open"
    return dialog


def _enable_teleport(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)


@pytest.mark.spec("TEST-UISCI-001")
class TestFigureRendering:
    """Figure renders bytes and URLs exclusively through img elements."""

    def test_static_png_bytes_render_img_with_alt_and_blob_url(self) -> None:
        for _name, component in _figure_components():
            fake_blob = FakeBlobUrlPort()
            with _render(
                component,
                {"src": _PNG_BYTES, "alt": "Plot"},
                parent_scope=_blob_scope(fake_blob),
            ) as result:
                _drain(result)
                assert result.query_selector("figure") is not None
                img = _img(result)
                assert img.getAttribute("alt") == "Plot"
                src = img.getAttribute("src")
                assert isinstance(src, str) and src.startswith("blob:")
                assert fake_blob.blobs[src] == (_PNG_BYTES, "image/png")
                assert src in fake_blob.active_urls

    def test_static_svg_bytes_render_via_img_blob_not_inline_svg(self) -> None:
        for _name, component in _figure_components():
            fake_blob = FakeBlobUrlPort()
            with _render(
                component,
                {"src": _SVG_BYTES, "alt": "Plot"},
                parent_scope=_blob_scope(fake_blob),
            ) as result:
                _drain(result)
                img = _img(result)
                assert img.getAttribute("alt") == "Plot"
                src = img.getAttribute("src")
                assert isinstance(src, str) and src.startswith("blob:")
                assert fake_blob.blobs[src] == (_SVG_BYTES, "image/svg+xml")
                assert result.query_selector("svg") is None
                assert "<svg" not in result.to_html().lower()

    def test_url_string_src_renders_directly_without_blob_url(self) -> None:
        for _name, component in _figure_components():
            fake_blob = FakeBlobUrlPort()
            url = "https://example.com/plot.png"
            with _render(
                component,
                {"src": url, "alt": "Plot"},
                parent_scope=_blob_scope(fake_blob),
            ) as result:
                _drain(result)
                img = _img(result)
                assert img.getAttribute("src") == url
                assert img.getAttribute("alt") == "Plot"
                assert fake_blob.blobs == {}
                assert fake_blob.active_urls == set()
                assert result.query_selector("svg") is None

    def test_reactive_signal_alt_updates_img_alt(self) -> None:
        for _name, component in _figure_components():
            alt_sig: Signal[str] = Signal("First")
            with _render(component, {"src": _PNG_BYTES, "alt": alt_sig}) as result:
                _drain(result)
                assert _img(result).getAttribute("alt") == "First"
                alt_sig.value = "Second"
                _drain(result)
                assert _img(result).getAttribute("alt") == "Second"

    def test_loading_true_renders_status_overlay(self) -> None:
        for _name, component in _figure_components():
            with _render(component, {"src": _PNG_BYTES, "alt": "Plot", "loading": True}) as result:
                _drain(result)
                root = _search_root(result)
                status = _find_first(root, lambda n: _attr(n, "role") == "status")
                assert status is not None, "expected a role=status loading overlay"
                assert status.getAttribute("aria-busy") == "true"
                assert 'aria-busy="true"' in result.to_html()

    def test_loading_signal_toggle_shows_and_hides_overlay(self) -> None:
        for _name, component in _figure_components():
            loading_sig: Signal[bool] = Signal(False)
            with _render(
                component,
                {"src": _PNG_BYTES, "alt": "Plot", "loading": loading_sig},
            ) as result:
                _drain(result)
                root = _search_root(result)
                assert _find_first(root, lambda n: _attr(n, "role") == "status") is None
                loading_sig.value = True
                _drain(result)
                status = _find_first(root, lambda n: _attr(n, "role") == "status")
                assert status is not None
                assert status.getAttribute("aria-busy") == "true"

    def test_optional_caption_renders_figcaption(self) -> None:
        for _name, component in _figure_components():
            with _render(
                component,
                {"src": _PNG_BYTES, "alt": "Plot", "caption": "Figure 1: Results"},
            ) as result:
                _drain(result)
                caption = result.query_selector("figcaption")
                assert caption is not None
                assert (caption.textContent or "").strip() == "Figure 1: Results"
            with _render(component, {"src": _PNG_BYTES, "alt": "Plot"}) as result:
                _drain(result)
                assert result.query_selector("figcaption") is None


@pytest.mark.spec("TEST-UISCI-001")
class TestFigureBlobLifecycle:
    """Figure revokes replaced Blob URLs via macro-task and synchronously on unmount."""

    def test_signal_update_defers_revocation_until_macro_task_flush(self) -> None:
        for _name, component in _figure_components():
            fake_blob = FakeBlobUrlPort()
            queued_host = _QueuingHostPort()
            data_sig: Signal[bytes] = Signal(_PNG_BYTES)
            with _render(
                component,
                {"src": data_sig, "alt": "Plot"},
                parent_scope=_blob_scope(fake_blob),
                queued_host=queued_host,
            ) as result:
                _drain(result)
                first_url = _img(result).getAttribute("src")
                assert isinstance(first_url, str) and first_url.startswith("blob:")
                assert fake_blob.blobs[first_url] == (_PNG_BYTES, "image/png")

                data_sig.value = _PNG_BYTES_2
                _drain(result)

                second_url = _img(result).getAttribute("src")
                assert isinstance(second_url, str) and second_url.startswith("blob:")
                assert second_url != first_url
                assert fake_blob.blobs[second_url] == (_PNG_BYTES_2, "image/png")
                assert first_url in fake_blob.active_urls
                assert first_url not in fake_blob.revoked_urls
                assert queued_host.tasks, "expected a queued macro-task for old URL revocation"

                queued_host.flush()

                assert first_url in fake_blob.revoked_urls
                assert first_url not in fake_blob.active_urls
                assert second_url in fake_blob.active_urls

    def test_unmount_revokes_active_blob_url_synchronously(self) -> None:
        for _name, component in _figure_components():
            fake_blob = FakeBlobUrlPort()
            queued_host = _QueuingHostPort()
            with _render(
                component,
                {"src": _SVG_BYTES, "alt": "Plot"},
                parent_scope=_blob_scope(fake_blob),
                queued_host=queued_host,
            ) as result:
                _drain(result)
                active_url = _img(result).getAttribute("src")
                assert isinstance(active_url, str) and active_url.startswith("blob:")
                assert active_url in fake_blob.active_urls

                result._instance._remove_element()

                assert active_url in fake_blob.revoked_urls
                assert fake_blob.active_urls == set()

                queued_host.flush()
                assert fake_blob.revoked_urls.count(active_url) == 1
                assert fake_blob.active_urls == set()

    def test_ssr_noop_omits_img_src_none(self) -> None:
        for _name, component in _figure_components():

            @define_component(custom_element_name=_next_page_name("test-ui-figure-ssr-page"))
            def Page(
                ctx: ComponentContext[Any],
                _component: Any = component,
            ) -> Any:
                return _component({"src": _PNG_BYTES, "alt": "Plot"})

            app = create_test_app(root_component=Page)
            html_text = render_app_html(
                app,
                app_package_name="test_pkg",
                dev_mode=False,
                prerender=True,
                wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            )
            assert 'src="None"' not in html_text
            assert "src='None'" not in html_text
            assert 'src="none"' not in html_text.lower()
            img_match = re.search(r"<img\b[^>]*>", html_text, flags=re.IGNORECASE)
            if img_match is not None:
                assert 'src="None"' not in img_match.group(0)


@pytest.mark.spec("TEST-UISCI-001")
class TestFigureZoomAndDownload:
    """Figure zoom Modal and MIME-aware downloads."""

    def test_zoom_modal_opens_and_closes_on_escape(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _enable_teleport(monkeypatch)
        for _name, component in _figure_components():
            with _render(
                component,
                {"src": _PNG_BYTES, "alt": "Plot", "zoomable": True},
            ) as result:
                _drain(result)
                assert _open_dialog(result) is None

                dialog = _open_zoom(result)
                dialog_img = _find_first(dialog, lambda n: getattr(n, "nodeName", "").upper() == "IMG")
                assert dialog_img is not None

                dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
                assert dom_port is not None
                dom_port.dispatch_document_event("keydown", {"key": "Escape"})
                _drain(result)

                assert _open_dialog(result) is None

    def test_zoom_modal_closes_on_close_button(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _enable_teleport(monkeypatch)
        for _name, component in _figure_components():
            with _render(
                component,
                {"src": _PNG_BYTES, "alt": "Plot", "zoomable": True},
            ) as result:
                _drain(result)
                dialog = _open_zoom(result)
                close_button = _button_by_label(result, "close", root=dialog)
                _click(close_button)
                _drain(result)
                assert _open_dialog(result) is None

    def test_download_png_records_explicit_mime_and_png_filename(self) -> None:
        for _name, component in _figure_components():
            with _render(
                component,
                {
                    "src": _PNG_BYTES,
                    "alt": "Plot",
                    "downloadable": True,
                    "filename": "plot.png",
                },
            ) as result:
                _drain(result)
                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                assert result.download_port.downloads == [
                    DownloadRecord(filename="plot.png", data=_PNG_BYTES, mime_type="image/png")
                ]

    def test_download_svg_records_explicit_mime_and_svg_filename(self) -> None:
        for _name, component in _figure_components():
            with _render(
                component,
                {
                    "src": _SVG_BYTES,
                    "alt": "Plot",
                    "downloadable": True,
                    "filename": "plot.svg",
                },
            ) as result:
                _drain(result)
                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                assert result.download_port.downloads == [
                    DownloadRecord(filename="plot.svg", data=_SVG_BYTES, mime_type="image/svg+xml")
                ]

    def test_download_default_filename_uses_mime_extension(self) -> None:
        for _name, component in _figure_components():
            with _render(
                component,
                {"src": _PNG_BYTES, "alt": "Plot", "downloadable": True},
            ) as result:
                _drain(result)
                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                downloads = result.download_port.downloads
                assert len(downloads) == 1
                assert downloads[0].mime_type == "image/png"
                assert downloads[0].filename.endswith(".png")
                assert downloads[0].data == _PNG_BYTES
            with _render(
                component,
                {"src": _SVG_BYTES, "alt": "Plot", "downloadable": True},
            ) as result:
                _drain(result)
                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                downloads = result.download_port.downloads
                assert len(downloads) == 1
                assert downloads[0].mime_type == "image/svg+xml"
                assert downloads[0].filename.endswith(".svg")
                assert downloads[0].data == _SVG_BYTES

    def test_download_uses_current_signal_bytes(self) -> None:
        for _name, component in _figure_components():
            data_sig: Signal[bytes] = Signal(_PNG_BYTES)
            with _render(
                component,
                {"src": data_sig, "alt": "Plot", "downloadable": True, "filename": "plot.png"},
            ) as result:
                _drain(result)
                data_sig.value = _PNG_BYTES_2
                _drain(result)
                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                assert result.download_port.downloads == [
                    DownloadRecord(filename="plot.png", data=_PNG_BYTES_2, mime_type="image/png")
                ]


@pytest.mark.spec("TEST-UISCI-001")
class TestFigureStylingAndParity:
    """Figure cls hooks, legacy class rejection, and three-namespace parity."""

    def test_cls_and_cls_part_hooks_append_after_framework_defaults(self) -> None:
        for _name, component in _figure_components():
            with _render(
                component,
                {
                    "src": _PNG_BYTES,
                    "alt": "Plot",
                    "caption": "Figure 1: Results",
                    "loading": True,
                    "zoomable": True,
                    "downloadable": True,
                    "cls": "user-figure-cls",
                    "cls_img": "user-figure-img",
                    "cls_caption": "user-figure-caption",
                    "cls_overlay": "user-figure-overlay",
                    "cls_actions": "user-figure-actions",
                },
            ) as result:
                _drain(result)
                root = _search_root(result)

                root_node = _find_by_class_fragment(root, "user-figure-cls")
                root_classes = _classes(root_node)
                assert root_classes[-1] == "user-figure-cls"
                assert root_classes[0].startswith("webcompy-")
                assert root_classes.index(root_classes[0]) < root_classes.index("user-figure-cls")

                img_node = _find_by_class_fragment(root, "user-figure-img")
                img_classes = _classes(img_node)
                assert img_classes[-1] == "user-figure-img"
                assert img_classes[0].startswith("webcompy-")

                caption_node = _find_by_class_fragment(root, "user-figure-caption")
                caption_classes = _classes(caption_node)
                assert caption_classes[-1] == "user-figure-caption"
                assert caption_classes[0].startswith("webcompy-")

                overlay_node = _find_by_class_fragment(root, "user-figure-overlay")
                overlay_classes = _classes(overlay_node)
                assert overlay_classes[-1] == "user-figure-overlay"
                assert overlay_classes[0].startswith("webcompy-")
                assert (
                    _attr(overlay_node, "role") == "status"
                    or _find_first(overlay_node, lambda n: _attr(n, "role") == "status") is not None
                    or _find_first(
                        root,
                        lambda n: (
                            "user-figure-overlay" in (_attr(n, "class") or "") and _attr(n, "aria-busy") == "true"
                        ),
                    )
                    is not None
                )

                actions_node = _find_by_class_fragment(root, "user-figure-actions")
                actions_classes = _classes(actions_node)
                assert actions_classes[-1] == "user-figure-actions"
                assert actions_classes[0].startswith("webcompy-")

    def test_cls_modal_hooks_append_after_framework_defaults(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _enable_teleport(monkeypatch)
        for _name, component in _figure_components():
            with _render(
                component,
                {
                    "src": _PNG_BYTES,
                    "alt": "Plot",
                    "zoomable": True,
                    "cls_modal": "user-figure-modal",
                    "cls_modal_backdrop": "user-figure-modal-backdrop",
                    "cls_modal_panel": "user-figure-modal-panel",
                },
            ) as result:
                _drain(result)
                _open_zoom(result)
                root = _search_root(result)
                for user_class in (
                    "user-figure-modal",
                    "user-figure-modal-backdrop",
                    "user-figure-modal-panel",
                ):
                    node = _find_by_class_fragment(root, user_class)
                    classes = _classes(node)
                    assert classes[-1] == user_class, user_class
                    assert classes[0].startswith("webcompy-"), user_class

    @pytest.mark.parametrize(
        "legacy_key",
        [
            "class_name",
            "class_img",
            "class_caption",
            "class_overlay",
            "class_actions",
            "class_modal",
            "class_modal_backdrop",
            "class_modal_panel",
        ],
    )
    def test_legacy_class_props_raise_type_error(self, legacy_key: str) -> None:
        for _name, component in _figure_components():
            props = {"src": _PNG_BYTES, "alt": "Plot", legacy_key: "legacy"}
            with pytest.raises(TypeError, match=re.escape(legacy_key)), _render(component, props):
                pass

    def test_three_namespace_identity_and_custom_element_names(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        assert ui_ns.Figure is components_ns.Figure
        assert ui_ns.Figure is not headless_ns.Figure
        assert headless_ns.Figure.custom_element_name == "headless-figure"
        assert components_ns.Figure.custom_element_name == "webcompy-figure"
        assert ui_ns.Figure.custom_element_name == "webcompy-figure"
        assert ui_ns.FigureProps is components_ns.FigureProps
        assert ui_ns.FigureProps is not headless_ns.FigureProps
        for namespace in (ui_ns, components_ns, headless_ns):
            assert "Figure" in namespace.__all__
            assert "FigureProps" in namespace.__all__

        from webcompy.ui.components._figure import ThemedFigureProps

        assert ui_ns.FigureProps is ThemedFigureProps
        assert components_ns.FigureProps is ThemedFigureProps

    def test_signal_src_transitions_bytes_to_url_to_bytes_without_type_error(self) -> None:
        from webcompy.ui import Figure

        blob_port = FakeBlobUrlPort()
        src_sig: Signal[Any] = Signal(_PNG_BYTES)
        parent = DIScope()
        parent.provide(BLOB_URL_PORT_KEY, blob_port)
        with _render(Figure, {"src": src_sig, "alt": "Plot"}, parent_scope=parent) as result:
            _drain(result)
            img = result.query_selector("img")
            assert img is not None
            first_blob = img.getAttribute("src")
            assert first_blob and first_blob.startswith("blob:")
            src_sig.value = "https://example.com/plot.png"
            _drain(result)
            img_url = result.query_selector("img")
            assert img_url is not None
            assert img_url.getAttribute("src") == "https://example.com/plot.png"
            src_sig.value = _SVG_BYTES
            _drain(result)
            img_back = result.query_selector("img")
            assert img_back is not None
            assert (img_back.getAttribute("src") or "").startswith("blob:")
        parent.dispose()

    def test_caption_slot_accepts_tuple_in_headless_and_themed(self) -> None:
        for _name, component in _figure_components():

            @define_component(custom_element_name=_next_page_name("test-fig-tuple-cap"))
            def Page(ctx: ComponentContext[Any], _comp: Any = component) -> Any:
                return _comp(
                    {"src": _PNG_BYTES, "alt": "Plot"},
                    slots={"caption": lambda: ("Part A ", "Part B")},
                )

            with TestRenderer.render(Page) as result:
                _drain(result)
                figcap = result.query_selector("figcaption")
                assert figcap is not None
                assert "Part A" in (figcap.textContent or "")
                assert "Part B" in (figcap.textContent or "")


_SCI_FIGURE_PNG_V1 = b"\x89PNG\r\n\x1a\nsci-figure-v1-payload"
_SCI_FIGURE_PNG_V2 = b"\x89PNG\r\n\x1a\nsci-figure-v2-payload"
_SCI_FIGURE_SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3 3"><rect width="3" height="3"/></svg>'
_SCI_PIL_PNG = b"\x89PNG\r\n\x1a\nsci-pil-image-payload"


class _FakeMatplotlibFigure:
    """Fake Matplotlib Figure recording every savefig call."""

    def __init__(self, png_payload: bytes = _SCI_FIGURE_PNG_V1, svg_payload: bytes = _SCI_FIGURE_SVG) -> None:
        self._png_payload = png_payload
        self._svg_payload = svg_payload
        self.savefig_calls: list[dict[str, Any]] = []

    def savefig(
        self,
        buf: Any = None,
        format: str | None = None,
        dpi: int | None = None,
        bbox_inches: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Record the call and write PNG or SVG bytes to the buffer."""
        self.savefig_calls.append({"format": format, "dpi": dpi, "bbox_inches": bbox_inches, **kwargs})
        payload = self._svg_payload if (format or "").lower() == "svg" else self._png_payload
        if buf is not None and hasattr(buf, "write"):
            buf.write(payload)


class _FakeMatplotlibAxes:
    """Fake Matplotlib Axes exposing its owning figure."""

    def __init__(self, figure: _FakeMatplotlibFigure) -> None:
        self.figure = figure


class _FakePilImage:
    """Fake PIL Image recording every save call."""

    def __init__(self, payload: bytes = _SCI_PIL_PNG, size: tuple[int, int] = (2, 2), mode: str = "RGB") -> None:
        self._payload = payload
        self.size = size
        self.mode = mode
        self.save_calls: list[dict[str, Any]] = []

    def save(self, buf: Any = None, format: str | None = None, **kwargs: Any) -> None:
        """Record the call and write PNG bytes to the buffer."""
        self.save_calls.append({"format": format, **kwargs})
        if buf is not None and hasattr(buf, "write"):
            buf.write(self._payload)


def _sci_figure_state(result: Any) -> Any:
    node = result.query_selector("figure")
    assert node is not None
    return node.getAttribute("data-state")


def _install_fake_pyplot(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    import sys
    import types

    close_calls: list[Any] = []

    def _close(fig: Any) -> None:
        close_calls.append(fig)

    fake_pyplot = types.ModuleType("matplotlib.pyplot")
    cast("Any", fake_pyplot).close = _close
    monkeypatch.setitem(sys.modules, "matplotlib.pyplot", fake_pyplot)
    return close_calls


@pytest.mark.spec("REQ-UISCI-008")
class TestFigureScientificCoercion:
    """Figure coerces Matplotlib and PIL sources in a single pass."""

    def test_matplotlib_figure_single_pass_render_blob_and_download(self) -> None:
        for _name, component in _figure_components():
            fake_blob = FakeBlobUrlPort()
            fig = _FakeMatplotlibFigure(png_payload=_SCI_FIGURE_PNG_V1)
            with _render(
                component,
                {"src": fig, "alt": "Plot"},
                parent_scope=_blob_scope(fake_blob),
            ) as result:
                _drain(result)
                assert len(fig.savefig_calls) == 1
                assert fig.savefig_calls[0]["format"] == "png"
                assert _sci_figure_state(result) == "ready"
                img = _img(result)
                src = img.getAttribute("src")
                assert isinstance(src, str) and src.startswith("blob:")
                assert fake_blob.blobs[src] == (_SCI_FIGURE_PNG_V1, "image/png")
                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                downloads = result.download_port.downloads
                assert len(downloads) == 1
                assert downloads[0].data == _SCI_FIGURE_PNG_V1
                assert downloads[0].mime_type == "image/png"
                assert downloads[0].filename.endswith(".png")
                assert len(fig.savefig_calls) == 1

    def test_matplotlib_axes_single_pass_render_blob_and_download(self) -> None:
        for _name, component in _figure_components():
            fake_blob = FakeBlobUrlPort()
            fig = _FakeMatplotlibFigure(png_payload=_SCI_FIGURE_PNG_V1)
            axes = _FakeMatplotlibAxes(fig)
            with _render(
                component,
                {"src": axes, "alt": "Plot"},
                parent_scope=_blob_scope(fake_blob),
            ) as result:
                _drain(result)
                assert len(fig.savefig_calls) == 1
                assert fig.savefig_calls[0]["format"] == "png"
                assert _sci_figure_state(result) == "ready"
                img = _img(result)
                src = img.getAttribute("src")
                assert isinstance(src, str) and src.startswith("blob:")
                assert fake_blob.blobs[src] == (_SCI_FIGURE_PNG_V1, "image/png")
                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                downloads = result.download_port.downloads
                assert len(downloads) == 1
                assert downloads[0].data == _SCI_FIGURE_PNG_V1
                assert downloads[0].mime_type == "image/png"
                assert downloads[0].filename.endswith(".png")
                assert len(fig.savefig_calls) == 1

    def test_pil_image_single_pass_render_blob_and_download(self) -> None:
        for _name, component in _figure_components():
            fake_blob = FakeBlobUrlPort()
            image = _FakePilImage()
            assert image.size == (2, 2)
            assert image.mode == "RGB"
            with _render(
                component,
                {"src": image, "alt": "Plot"},
                parent_scope=_blob_scope(fake_blob),
            ) as result:
                _drain(result)
                assert len(image.save_calls) == 1
                assert str(image.save_calls[0]["format"] or "").upper() == "PNG"
                assert _sci_figure_state(result) == "ready"
                img = _img(result)
                src = img.getAttribute("src")
                assert isinstance(src, str) and src.startswith("blob:")
                assert fake_blob.blobs[src] == (_SCI_PIL_PNG, "image/png")
                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                downloads = result.download_port.downloads
                assert len(downloads) == 1
                assert downloads[0].data == _SCI_PIL_PNG
                assert downloads[0].mime_type == "image/png"
                assert downloads[0].filename.endswith(".png")
                assert len(image.save_calls) == 1

    def test_coerced_sources_default_downloadable_when_omitted(self) -> None:
        for _name, component in _figure_components():
            fig = _FakeMatplotlibFigure()
            axes_fig = _FakeMatplotlibFigure()
            axes = _FakeMatplotlibAxes(axes_fig)
            image = _FakePilImage()
            for source in (fig, axes, image):
                with _render(component, {"src": source, "alt": "Plot"}) as result:
                    _drain(result)
                    _button_by_label(result, "download")

    def test_matplotlib_figure_svg_mime_type_calls_savefig_svg_and_downloads_svg(self) -> None:
        for _name, component in _figure_components():
            fake_blob = FakeBlobUrlPort()
            fig = _FakeMatplotlibFigure(svg_payload=_SCI_FIGURE_SVG)
            with _render(
                component,
                {"src": fig, "alt": "Plot", "mime_type": "image/svg+xml"},
                parent_scope=_blob_scope(fake_blob),
            ) as result:
                _drain(result)
                assert len(fig.savefig_calls) == 1
                assert fig.savefig_calls[0]["format"] == "svg"
                assert _sci_figure_state(result) == "ready"
                img = _img(result)
                src = img.getAttribute("src")
                assert isinstance(src, str) and src.startswith("blob:")
                assert fake_blob.blobs[src] == (_SCI_FIGURE_SVG, "image/svg+xml")
                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                downloads = result.download_port.downloads
                assert len(downloads) == 1
                assert downloads[0].data == _SCI_FIGURE_SVG
                assert downloads[0].mime_type == "image/svg+xml"
                assert downloads[0].filename.endswith(".svg")
                assert len(fig.savefig_calls) == 1

    def test_matplotlib_figure_dpi_forwarded_to_savefig(self) -> None:
        for _name, component in _figure_components():
            fig = _FakeMatplotlibFigure()
            with _render(component, {"src": fig, "alt": "Plot", "dpi": 150}) as result:
                _drain(result)
                assert len(fig.savefig_calls) == 1
                assert fig.savefig_calls[0]["dpi"] == 150
                assert fig.savefig_calls[0]["format"] == "png"
                assert "bbox_inches" in fig.savefig_calls[0]
                assert _sci_figure_state(result) == "ready"

    def test_close_figure_true_without_pyplot_loaded_does_not_import_pyplot(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import sys

        monkeypatch.delitem(sys.modules, "matplotlib.pyplot", raising=False)
        for _name, component in _figure_components():
            fig = _FakeMatplotlibFigure()
            with _render(
                component,
                {"src": fig, "alt": "Plot", "close_figure": True},
            ) as result:
                _drain(result)
                assert "matplotlib.pyplot" not in sys.modules
                assert len(fig.savefig_calls) == 1
                assert _sci_figure_state(result) == "ready"

    def test_close_figure_true_with_loaded_pyplot_closes_figure_once(self, monkeypatch: pytest.MonkeyPatch) -> None:
        for _name, component in _figure_components():
            close_calls = _install_fake_pyplot(monkeypatch)
            fig = _FakeMatplotlibFigure()
            with _render(
                component,
                {"src": fig, "alt": "Plot", "close_figure": True},
            ) as result:
                _drain(result)
                assert len(fig.savefig_calls) == 1
                assert close_calls == [fig]
                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                assert len(fig.savefig_calls) == 1
                assert close_calls == [fig]

    def test_close_figure_false_with_loaded_pyplot_does_not_close(self, monkeypatch: pytest.MonkeyPatch) -> None:
        for _name, component in _figure_components():
            close_calls = _install_fake_pyplot(monkeypatch)
            fig = _FakeMatplotlibFigure()
            with _render(
                component,
                {"src": fig, "alt": "Plot", "close_figure": False},
            ) as result:
                _drain(result)
                assert len(fig.savefig_calls) == 1
                assert close_calls == []

    def test_signal_figure_replacement_coerces_each_assignment_once_and_none_clears(self) -> None:
        for _name, component in _figure_components():
            fake_blob = FakeBlobUrlPort()
            fig_v1 = _FakeMatplotlibFigure(png_payload=_SCI_FIGURE_PNG_V1)
            fig_v2 = _FakeMatplotlibFigure(png_payload=_SCI_FIGURE_PNG_V2)
            src_sig: Signal[Any] = Signal(fig_v1)
            with _render(
                component,
                {"src": src_sig, "alt": "Plot"},
                parent_scope=_blob_scope(fake_blob),
            ) as result:
                _drain(result)
                assert len(fig_v1.savefig_calls) == 1
                assert _sci_figure_state(result) == "ready"
                first_src = _img(result).getAttribute("src")
                assert isinstance(first_src, str) and first_src.startswith("blob:")
                assert fake_blob.blobs[first_src] == (_SCI_FIGURE_PNG_V1, "image/png")

                src_sig.value = fig_v2
                _drain(result)
                assert len(fig_v1.savefig_calls) == 1
                assert len(fig_v2.savefig_calls) == 1
                assert _sci_figure_state(result) == "ready"
                second_src = _img(result).getAttribute("src")
                assert isinstance(second_src, str) and second_src.startswith("blob:")
                assert fake_blob.blobs[second_src] == (_SCI_FIGURE_PNG_V2, "image/png")

                assert result.download_port is not None
                _click(_button_by_label(result, "download"))
                _drain(result)
                downloads = result.download_port.downloads
                assert len(downloads) == 1
                assert downloads[0].data == _SCI_FIGURE_PNG_V2
                assert downloads[0].mime_type == "image/png"
                assert len(fig_v1.savefig_calls) == 1
                assert len(fig_v2.savefig_calls) == 1

                src_sig.value = None
                _drain(result)
                assert _sci_figure_state(result) == "empty"
                assert len(fig_v1.savefig_calls) == 1
                assert len(fig_v2.savefig_calls) == 1

    def test_themed_figure_forwards_dpi_and_close_figure(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import webcompy.ui as ui_ns

        close_calls = _install_fake_pyplot(monkeypatch)
        fig = _FakeMatplotlibFigure()
        with _render(
            ui_ns.Figure,
            {"src": fig, "alt": "Plot", "dpi": 150, "close_figure": True},
        ) as result:
            _drain(result)
            assert len(fig.savefig_calls) == 1
            assert fig.savefig_calls[0]["dpi"] == 150
            assert fig.savefig_calls[0]["format"] == "png"
            assert close_calls == [fig]
            assert _sci_figure_state(result) == "ready"
            assert result.download_port is not None
            _click(_button_by_label(result, "download"))
            _drain(result)
            assert len(fig.savefig_calls) == 1
            assert close_calls == [fig]

    def test_figure_fixed_mime_matches_encoded_png_fallback(self) -> None:
        from webcompy.ui.headless import Figure

        fig = _FakeMatplotlibFigure()
        with _render(Figure, {"src": fig, "alt": "Plot", "mime_type": "image/jpeg"}) as result:
            _drain(result)
            assert result.download_port is not None
            _click(_button_by_label(result, "download"))
            _drain(result)
            downloads = result.download_port.downloads
            assert len(downloads) == 1
            assert downloads[0].mime_type == "image/png"
            assert downloads[0].filename.endswith(".png")

        pil = _FakePilImage()
        with _render(Figure, {"src": pil, "alt": "Image", "mime_type": "image/svg+xml"}) as result:
            _drain(result)
            assert result.download_port is not None
            _click(_button_by_label(result, "download"))
            _drain(result)
            downloads = result.download_port.downloads
            assert len(downloads) == 1
            assert downloads[0].mime_type == "image/png"
            assert downloads[0].filename.endswith(".png")
