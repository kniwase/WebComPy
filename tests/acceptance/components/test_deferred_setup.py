"""Acceptance tests for deferred single component setup."""

from __future__ import annotations

import html
import json
import re
from typing import Any

import pytest

from webcompy.components import ComponentContext, WebComPyComponentException, define_component
from webcompy.di import InjectKey, inject, provide
from webcompy.elements import suspense
from webcompy.html import div, p, span
from webcompy.signal import use_state
from webcompy_testing import TestRenderer, create_test_app, render_app_html

_SCOPE_KEY: InjectKey[str] = InjectKey("deferred-setup-test-scope")


@pytest.mark.spec("TEST-COMP-036")
def test_setup_is_deferred_until_materialization_and_runs_once() -> None:
    calls: list[str] = []

    @define_component()
    def CountedPanel(context: ComponentContext[Any]):
        calls.append("setup")
        return div[p["panel"]]

    @define_component()
    def HostComp(context: ComponentContext[None]):
        return div[CountedPanel(None)]

    unmounted = CountedPanel(None)
    assert calls == []
    assert unmounted is not None

    with TestRenderer.render(HostComp) as result:
        assert calls == ["setup"]
        assert "panel" in result.to_html()


@pytest.mark.spec("TEST-COMP-036")
def test_root_component_setup_runs_once() -> None:
    calls: list[str] = []

    @define_component()
    def RootCounted(context: ComponentContext[None]):
        calls.append("root")
        return div["root-ok"]

    with TestRenderer.render(RootCounted) as result:
        assert calls == ["root"]
        assert "root-ok" in result.to_html()


@pytest.mark.spec("TEST-COMP-036")
def test_deferred_setup_captures_call_site_di_scope() -> None:
    captured: list[str] = []

    @define_component()
    def LeafConsumer(context: ComponentContext[None]):
        val = inject(_SCOPE_KEY)
        captured.append(val)
        return span[val]

    @define_component()
    def OuterProvider(context: ComponentContext[None]):
        provide(_SCOPE_KEY, "from-outer")
        child = LeafConsumer(None)
        assert captured == []
        return div[child]

    with TestRenderer.render(OuterProvider) as result:
        assert captured == ["from-outer"]
        assert "from-outer" in result.to_html()


@pytest.mark.spec("TEST-COMP-036")
def test_deferred_async_component_and_ssr_transfer_id_determinism() -> None:
    setup_calls: list[str] = []

    @define_component()
    async def AsyncCounter(context: ComponentContext[Any]):
        setup_calls.append("async")
        count = use_state(lambda: 7)
        return div[span[count]]

    @define_component()
    def AsyncRoot(context: ComponentContext[None]):
        return div[suspense(fallback=lambda: span["loading"], children=lambda: AsyncCounter(None))]

    app = create_test_app(root_component=AsyncRoot)
    html_text = render_app_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
    )
    assert setup_calls == ["async"]
    match = re.search(
        r'<script[^>]*id="__webcompy_data__"[^>]*>(.*?)</script>',
        html_text,
        re.DOTALL,
    )
    assert match is not None
    payload = json.loads(html.unescape(match.group(1)))
    assert payload["signals"]
    transfer_keys = list(payload["signals"].keys())
    assert any("#0" in key for key in transfer_keys)


@pytest.mark.spec("TEST-COMP-036")
def test_subscripting_already_set_up_component_raises() -> None:
    @define_component()
    def MountedComp(context: ComponentContext[None]):
        return div["mounted"]

    instance = MountedComp(None)

    @define_component()
    def HostComp(context: ComponentContext[None]):
        return div[instance]

    with TestRenderer.render(HostComp), pytest.raises(WebComPyComponentException):
        _ = instance[p["Late"]]
