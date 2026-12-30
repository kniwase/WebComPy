"""Unit tests for Feedback/LinkButton stubs, URL validation, parse-error clearing, and teardown."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.components._component import _active_app_context
from webcompy.exception import WebComPyException
from webcompy.forms import use_field
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Computed, ReactiveList, Signal, readonly
from webcompy.ui.headless._url_utils import validate_url
from webcompy_testing import TestRenderer, VirtualDOMEvent, run_sync

_ALLOWED_SCHEMES = frozenset({"http", "https", "mailto"})

_page_counter = [0]


class _FakeAppCtx:
    """Minimal app context capturing unhandled errors via ``on_error``."""

    def __init__(self) -> None:
        from webcompy.components._libs import generate_id

        self._generate_id = generate_id
        self._counters: dict[str, int] = {}
        self._defer_depth = 0
        self._deferred_callbacks: list[Any] = []
        self._hydration_payload_closed = False
        self.errors: list[Exception] = []
        self._config = SimpleNamespace(on_error=self.errors.append)

    def _next_transfer_id(self, name: str) -> str:
        ordinal = self._counters.get(name, 0)
        self._counters[name] = ordinal + 1
        return f"{self._generate_id(name)}#{ordinal}"


def _next_name(prefix: str) -> str:
    _page_counter[0] += 1
    return f"{prefix}-{_page_counter[0]}"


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


def _by_tag(root: Any, tag: str) -> list[Any]:
    lowered = tag.lower()
    return _find_all(root, lambda n: getattr(n, "nodeName", "").lower() == lowered)


def _element(component: Any, props: dict[str, Any]) -> Any:
    return lambda: component(cast("Any", dict(props)))


def _page(factory: Any) -> Any:
    @define_component(custom_element_name=_next_name("test-feedback-actions-page"))
    def Page(_ctx: ComponentContext[Any], _factory: Any = factory) -> Any:
        return _factory()

    return Page


def _render(factory: Any) -> Any:
    return TestRenderer.render(_page(factory))


def _dispatch(node: Any, event_type: str) -> None:
    node.dispatchEvent(VirtualDOMEvent(event_type, bubbles=True, cancelable=True))


def _click(node: Any) -> None:
    _dispatch(node, "click")


def _flush(result: Any) -> None:
    run_sync(result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())


def _anchor(body: Any) -> Any:
    anchors = _by_tag(body, "a")
    assert len(anchors) == 1
    return anchors[0]


@pytest.mark.parametrize(
    "url",
    [
        "mailto:a@b.com?subject=hi there",
        "https://example.com/my page",
        "https://example.com",
        "http://example.com/docs",
        "mailto:a@b.com",
        "mailto:",
        "/docs/guide",
        "docs/guide",
        "../up",
        "#section",
    ],
)
def test_validate_url_allows_valid_urls_and_preserves_spaces(url: str) -> None:
    assert validate_url(url, allowed_schemes=_ALLOWED_SCHEMES) == url


@pytest.mark.parametrize(
    "url",
    [
        "",
        " https://example.com",
        "//evil.example",
        r" /\evil.example/x",
        r"/ \evil.example/x",
        r" \evil.example/x",
        r"\evil.example",
        r"\\evil.example",
        r"/\evil.example",
        r"\/evil.example",
        "blob:x",
        "javascript:1",
        "data:text/html;base64,x",
        "vbscript:1",
        "ht tp://example.com",
        "java script:1",
        "http:foo",
        "http://",
        "http: //evil.com",
        "https: //evil.com",
        "http:/ /evil.com",
        "https:/ /evil.com",
        "https: / /evil.com",
        "http://\u00a0evil.com",
        "http://evil .com",
        "java\tscript:1",
        "/a\x00b",
        "https://example.com/a\nb",
        "\x7fjavascript:1",
    ],
)
def test_validate_url_rejects_unsafe_urls(url: str) -> None:
    with pytest.raises(ValueError):
        validate_url(url, allowed_schemes=_ALLOWED_SCHEMES)


@pytest.mark.parametrize("url", [123, None, b"https://example.com", 1.5])
def test_validate_url_rejects_non_string_values(url: Any) -> None:
    with pytest.raises(ValueError):
        validate_url(url, allowed_schemes=_ALLOWED_SCHEMES)


def test_feedback_and_link_button_namespace_tags_and_props_shape() -> None:
    import webcompy.ui as ui_ns
    import webcompy.ui.components as components_ns
    import webcompy.ui.headless as headless_ns

    for namespace in (ui_ns, components_ns, headless_ns):
        for name in ("Feedback", "FeedbackProps", "LinkButton", "LinkButtonProps"):
            assert name in namespace.__all__

    assert ui_ns.Feedback is components_ns.Feedback
    assert ui_ns.Feedback is not headless_ns.Feedback
    assert ui_ns.FeedbackProps is components_ns.FeedbackProps
    assert ui_ns.LinkButton is components_ns.LinkButton
    assert ui_ns.LinkButton is not headless_ns.LinkButton
    assert ui_ns.LinkButtonProps is components_ns.LinkButtonProps

    assert headless_ns.Feedback.custom_element_name == "headless-feedback"
    assert components_ns.Feedback.custom_element_name == "webcompy-feedback"
    assert ui_ns.Feedback.custom_element_name == "webcompy-feedback"
    assert headless_ns.LinkButton.custom_element_name == "headless-link-button"
    assert components_ns.LinkButton.custom_element_name == "webcompy-link-button"
    assert ui_ns.LinkButton.custom_element_name == "webcompy-link-button"

    feedback_annotations = getattr(headless_ns.FeedbackProps, "__annotations__", {})
    assert set(feedback_annotations) == {
        "field",
        "value",
        "on_change",
        "variant",
        "clearable",
        "id",
        "aria_label",
        "disabled",
        "required",
        "cls",
        "cls_option",
    }
    link_annotations = getattr(headless_ns.LinkButtonProps, "__annotations__", {})
    assert set(link_annotations) == {
        "href",
        "external",
        "target",
        "rel",
        "disabled",
        "aria_label",
        "id",
        "cls",
    }


def test_feedback_non_writable_value_raises_webcompy_exception() -> None:
    import webcompy.ui as ui_ns
    from webcompy.ui.headless import Feedback

    backing: Signal[Any] = Signal(1)
    computed = Computed(lambda: backing.value)
    readonly_sig = readonly(Signal(1))
    reactive_list = ReactiveList([1])
    for component in (Feedback, ui_ns.Feedback):
        for bad_value in (computed, readonly_sig, reactive_list):
            with pytest.raises(WebComPyException), _render(_element(component, {"value": bad_value})):
                pass


def test_feedback_selection_clears_field_parse_error() -> None:
    from webcompy.ui.headless import Feedback

    backing: Signal[Any] = Signal(0)
    field = use_field(backing)
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(Feedback, {"field": field})) as result:
            body = result.body_node
            assert body is not None
            buttons = _by_tag(body, "button")
            assert len(buttons) == 2

            field._set_parse_error("stale parse error")
            assert field._parse_error.value is not None

            _click(buttons[1])

            assert backing.value == 1
            assert field.dirty.value is True
            assert field._parse_error.value is None
    finally:
        _active_app_context.reset(token)


def test_feedback_unmount_via_remove_element_detaches_observers() -> None:
    from webcompy.ui.headless import Feedback

    backing: Signal[Any] = Signal(0)
    field = use_field(backing)
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(Feedback, {"field": field})) as result:
            assert result.body_node is not None
            result._instance._remove_element()
            app_ctx.errors.clear()

            backing.value = cast("Any", "bad")
            field._parse_error.value = "after unmount"
            _flush(result)

            assert [e for e in app_ctx.errors if isinstance(e, TypeError)] == []
            assert backing.value == "bad"
            assert field._parse_error.value == "after unmount"
    finally:
        _active_app_context.reset(token)


def test_link_button_unsafe_reactive_href_omits_href_and_reports_value_error() -> None:
    from webcompy.ui.headless import LinkButton

    href: Signal[Any] = Signal("https://example.com")
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(LinkButton, {"href": href})) as result:
            body = result.body_node
            assert body is not None
            anchor = _anchor(body)
            assert anchor.getAttribute("href") == "https://example.com"
            assert anchor.getAttribute("role") is None
            assert anchor.getAttribute("aria-disabled") is None

            app_ctx.errors.clear()
            href.value = "javascript:1"
            _flush(result)

            value_errors = [e for e in app_ctx.errors if isinstance(e, ValueError)]
            assert len(value_errors) == 1
            assert anchor.getAttribute("href") is None
            assert anchor.getAttribute("role") == "link"

            href.value = "https://example.com/next"
            _flush(result)
            assert anchor.getAttribute("href") == "https://example.com/next"
            assert anchor.getAttribute("role") is None
    finally:
        _active_app_context.reset(token)


def test_link_button_non_string_reactive_href_omits_href_and_reports_value_error() -> None:
    from webcompy.ui.headless import LinkButton

    href: Signal[Any] = Signal("https://example.com")
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(LinkButton, {"href": href})) as result:
            body = result.body_node
            assert body is not None
            anchor = _anchor(body)
            assert anchor.getAttribute("href") == "https://example.com"

            app_ctx.errors.clear()
            href.value = cast("Any", 123)
            _flush(result)

            value_errors = [e for e in app_ctx.errors if isinstance(e, ValueError)]
            assert len(value_errors) == 1
            assert anchor.getAttribute("href") is None
            assert anchor.getAttribute("role") == "link"
    finally:
        _active_app_context.reset(token)


def test_link_button_unsafe_reactive_href_while_disabled_stays_omitted_after_reenable() -> None:
    from webcompy.ui.headless import LinkButton

    href: Signal[Any] = Signal("https://example.com")
    disabled: Signal[Any] = Signal(True)
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(LinkButton, {"href": href, "disabled": disabled, "external": True})) as result:
            body = result.body_node
            assert body is not None
            anchor = _anchor(body)
            assert anchor.getAttribute("href") is None
            assert anchor.getAttribute("target") is None
            assert anchor.getAttribute("rel") is None
            assert anchor.getAttribute("role") == "link"
            assert anchor.getAttribute("aria-disabled") == "true"

            app_ctx.errors.clear()
            href.value = "javascript:1"
            _flush(result)

            value_errors = [e for e in app_ctx.errors if isinstance(e, ValueError)]
            assert len(value_errors) == 1
            assert anchor.getAttribute("href") is None

            disabled.value = False
            _flush(result)
            assert anchor.getAttribute("href") is None
            assert anchor.getAttribute("role") == "link"
            assert anchor.getAttribute("aria-disabled") is None
            assert anchor.getAttribute("target") == "_blank"
            assert "noopener" in (anchor.getAttribute("rel") or "").split()
            assert "noreferrer" in (anchor.getAttribute("rel") or "").split()

            href.value = "https://example.com/ok"
            _flush(result)
            assert anchor.getAttribute("href") == "https://example.com/ok"
            assert anchor.getAttribute("role") is None
    finally:
        _active_app_context.reset(token)


def test_link_button_unmount_via_remove_element_detaches_observers() -> None:
    from webcompy.ui.headless import LinkButton

    href: Signal[Any] = Signal("https://example.com")
    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_element(LinkButton, {"href": href})) as result:
            assert result.body_node is not None
            result._instance._remove_element()
            app_ctx.errors.clear()

            href.value = "javascript:1"
            _flush(result)

            assert [e for e in app_ctx.errors if isinstance(e, ValueError)] == []
            assert href.value == "javascript:1"
    finally:
        _active_app_context.reset(token)


class _MenuRecordingDOMPort:
    """DOM port wrapper recording document listener registrations."""

    def __init__(self, delegate: Any) -> None:
        self.delegate = delegate
        self.document_listeners: list[dict[str, Any]] = []

    def add_document_event_listener(self, event_type: str, handler: Any, *, capture: bool = False) -> Any:
        record: dict[str, Any] = {
            "event_type": event_type,
            "handler": handler,
            "capture": capture,
            "active": True,
        }
        self.document_listeners.append(record)
        remove = self.delegate.add_document_event_listener(event_type, handler, capture=capture)

        def _remove() -> None:
            if record["active"]:
                record["active"] = False
                remove()

        return _remove

    def __getattr__(self, name: str) -> Any:
        delegate = object.__getattribute__(self, "delegate")
        return getattr(delegate, name)


def _menu_triggers(body: Any) -> list[Any]:
    return [node for node in _by_tag(body, "button") if node.getAttribute("aria-haspopup") == "menu"]


def _open_menus(body: Any) -> list[Any]:
    return [
        node
        for node in _find_all(body, lambda n: getattr(n, "getAttribute", lambda _name: None)("role") == "menu")
        if node.getAttribute("data-state") == "open"
    ]


def test_menu_button_namespace_tags_items_and_props_shape() -> None:
    import webcompy.ui as ui_ns
    import webcompy.ui.components as components_ns
    import webcompy.ui.headless as headless_ns

    for namespace in (ui_ns, components_ns, headless_ns):
        for name in ("MenuButton", "MenuButtonProps", "MenuItem"):
            assert name in namespace.__all__

    assert ui_ns.MenuButton is components_ns.MenuButton
    assert ui_ns.MenuButton is not headless_ns.MenuButton
    assert ui_ns.MenuButtonProps is components_ns.MenuButtonProps
    assert ui_ns.MenuItem is components_ns.MenuItem is headless_ns.MenuItem

    assert headless_ns.MenuButton.custom_element_name == "headless-menu-button"
    assert components_ns.MenuButton.custom_element_name == "webcompy-menu-button"
    assert ui_ns.MenuButton.custom_element_name == "webcompy-menu-button"

    assert headless_ns.MenuItem.__total__ is True
    assert set(getattr(headless_ns.MenuItem, "__annotations__", {})) == {"label", "on_select", "disabled"}
    assert set(getattr(headless_ns.MenuButtonProps, "__annotations__", {})) == {
        "label",
        "items",
        "placement",
        "align",
        "positioning",
        "id",
        "aria_label",
        "disabled",
        "cls",
        "cls_trigger",
        "cls_menu",
        "cls_item",
    }


def test_menu_button_same_class_multi_instance_auto_ids_are_unique(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

    from webcompy.elements import raw as html
    from webcompy.ui.headless import MenuButton

    selected: list[str] = []

    def _factory() -> Any:
        return html.DIV(
            {},
            MenuButton(
                {
                    "label": "Alpha",
                    "items": [{"label": "Alpha edit", "on_select": lambda: selected.append("alpha")}],
                }
            ),
            MenuButton(
                {
                    "label": "Beta",
                    "items": [{"label": "Beta edit", "on_select": lambda: selected.append("beta")}],
                }
            ),
        )

    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with _render(_factory) as result:
            body = result.body_node
            assert body is not None
            triggers = _menu_triggers(body)
            assert len(triggers) == 2
            trigger_ids = [trigger.getAttribute("id") for trigger in triggers]
            assert all(trigger_ids)
            assert trigger_ids[0] != trigger_ids[1]

            _click(triggers[0])
            _flush(result)
            triggers = _menu_triggers(body)
            first_controls = triggers[0].getAttribute("aria-controls")
            assert first_controls
            first_menus = _open_menus(body)
            assert [menu.getAttribute("id") for menu in first_menus] == [first_controls]

            _click(triggers[1])
            _flush(result)
            triggers = _menu_triggers(body)
            controls = [trigger.getAttribute("aria-controls") for trigger in triggers]
            assert all(controls)
            assert controls[0] != controls[1]
            menus = _open_menus(body)
            assert {menu.getAttribute("id") for menu in menus} == set(controls)
            assert selected == []
    finally:
        _active_app_context.reset(token)


def test_menu_button_registers_capture_document_listeners(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

    from webcompy.di import provide
    from webcompy.ports._keys import DOM_PORT_KEY
    from webcompy.ui.headless import MenuButton

    holder: dict[str, Any] = {}

    @define_component(custom_element_name=_next_name("test-menu-button-capture"))
    def Page(_context: ComponentContext[Any]) -> Any:
        from webcompy.di import inject

        root_dom_port = inject(DOM_PORT_KEY)
        recording = _MenuRecordingDOMPort(root_dom_port)
        holder["recording"] = recording
        provide(DOM_PORT_KEY, recording)
        return MenuButton(
            {
                "label": "Actions",
                "items": [{"label": "Edit", "on_select": lambda: None}],
            }
        )

    app_ctx = _FakeAppCtx()
    token = _active_app_context.set(cast("Any", app_ctx))
    try:
        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            triggers = _menu_triggers(body)
            assert len(triggers) == 1
            _click(triggers[0])
            _flush(result)
            assert len(_open_menus(body)) == 1

            recording = holder["recording"]
            click_records = [
                record
                for record in recording.document_listeners
                if record["event_type"] == "click" and record["capture"] is True and record["active"]
            ]
            keydown_records = [
                record
                for record in recording.document_listeners
                if record["event_type"] == "keydown" and record["capture"] is True and record["active"]
            ]
            assert click_records
            assert keydown_records
    finally:
        _active_app_context.reset(token)


def test_feedback_does_not_conflate_bool_with_int_ratings() -> None:
    from webcompy.ui.headless import Feedback

    false_sig: Signal[Any] = Signal(False)
    with _render(_element(Feedback, {"value": false_sig, "variant": "thumbs"})) as result:
        body = result.body_node
        assert body is not None
        buttons = _by_tag(body, "button")
        assert buttons[0].getAttribute("aria-checked") == "false"
        assert buttons[1].getAttribute("aria-checked") == "false"
        _click(buttons[1])
        _flush(result)
        assert false_sig.value == 1
        assert type(false_sig.value) is int
        assert buttons[1].getAttribute("aria-checked") == "true"
        _click(buttons[0])
        _flush(result)
        assert false_sig.value == 0
        assert type(false_sig.value) is int
        assert buttons[0].getAttribute("aria-checked") == "true"
        _click(buttons[0])
        _flush(result)
        assert false_sig.value is None

    true_sig: Signal[Any] = Signal(True)
    with _render(_element(Feedback, {"value": true_sig, "variant": "thumbs"})) as result:
        body = result.body_node
        assert body is not None
        buttons = _by_tag(body, "button")
        assert buttons[0].getAttribute("aria-checked") == "false"
        assert buttons[1].getAttribute("aria-checked") == "false"
