import logging
from typing import Any, cast

import pytest

from webcompy.components._generator import define_component
from webcompy_testing import create_test_app, render_app_html


@define_component()
def LoadingRoot(context):
    from webcompy.elements import raw as html

    return html.DIV({}, "test")


def _make_app(**config_kwargs):
    return create_test_app(root_component=LoadingRoot, **config_kwargs)


def _generate_html(app, prerender=False, **kwargs):
    return render_app_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=prerender,
        wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        **kwargs,
    )


class TestLoadingScreenMarkup:
    def test_loading_element_present_with_role(self):
        html_str = _generate_html(_make_app())
        assert 'id="webcompy-loading"' in html_str
        assert 'role="status"' in html_str

    def test_default_fade_attr(self):
        html_str = _generate_html(_make_app())
        assert 'data-wc-fade="250"' in html_str

    def test_fade_attr_serialized_from_config(self):
        app = _make_app(loading={"fade_out_ms": 400})
        html_str = _generate_html(app)
        assert 'data-wc-fade="400"' in html_str

    def test_style_vars_emitted(self):
        app = _make_app(loading={"reveal_delay_ms": 500, "fade_out_ms": 300})
        html_str = _generate_html(app)
        assert "--wc-delay:500ms" in html_str
        assert "--wc-fade:300ms" in html_str

    def test_compact_spinner_markup(self):
        html_str = _generate_html(_make_app())
        assert 'class="wc-loader"' in html_str
        assert "width:40px" in html_str
        assert "height:40px" in html_str
        assert "0.8s linear infinite" in html_str

    def test_grace_period_reveal_css(self):
        html_str = _generate_html(_make_app())
        assert "@keyframes wc-reveal" in html_str
        assert "var(--wc-delay, 350ms) forwards" in html_str

    def test_fading_transition_css(self):
        html_str = _generate_html(_make_app())
        assert "wc-fading" in html_str
        assert "transition:opacity var(--wc-fade, 250ms) ease" in html_str

    def test_dormant_css_uses_resolved_delay(self):
        app = _make_app(loading={"reveal_delay_ms": 500})
        html_str = _generate_html(app, prerender=True)
        assert "var(--wc-delay, 500ms)" in html_str
        assert "body.wc-booting #webcompy-app" in html_str

    def test_fade_css_uses_resolved_fade(self):
        app = _make_app(loading={"fade_out_ms": 400})
        html_str = _generate_html(app)
        assert "var(--wc-fade, 400ms)" in html_str

    def test_dormant_css_scoped_to_custom_selector(self):
        app = _make_app(selector="#my-widget")
        html_str = _generate_html(app, prerender=True)
        assert "body.wc-booting #my-widget" in html_str
        assert "body.wc-booting #webcompy-app" not in html_str

    def test_dormant_css_default_selector(self):
        html_str = _generate_html(_make_app(), prerender=True)
        assert "body.wc-booting #webcompy-app" in html_str

    def test_default_config_keeps_default_css_fallbacks(self):
        html_str = _generate_html(_make_app())
        assert "var(--wc-delay, 350ms)" in html_str
        assert "var(--wc-fade, 250ms)" in html_str

    def test_theme_aware_styles(self):
        html_str = _generate_html(_make_app())
        assert "light-dark" in html_str
        assert "data-theme" in html_str

    def test_theme_css_vars_wired(self):
        html_str = _generate_html(_make_app())
        assert "var(--wc-fg" in html_str
        assert "var(--wc-ring" in html_str
        assert "var(--wc-accent" in html_str

    def test_theme_colors_follow_theme_tokens(self):
        html_str = _generate_html(_make_app())
        assert "var(--color-accent, light-dark(#1d4ed8, #7dd3fc))" in html_str
        assert "var(--color-border, light-dark(#d3d3d3, #4b5563))" in html_str
        assert "var(--color-fg, light-dark(#333333, #cccccc))" in html_str
        assert "var(--color-bg-elevated, light-dark(#e5e7eb, #374151))" in html_str

    def test_dark_backdrop_scoped_to_overlay_mode(self):
        html_str = _generate_html(_make_app())
        assert (
            "html[data-theme='dark'] #webcompy-loading[data-wc-mode='overlay']{background:rgba(0, 0, 0, 0.35);}"
            in html_str
        )
        assert "html[data-theme='dark'] #webcompy-loading{background:rgba(0, 0, 0, 0.35);}" not in html_str

    def test_hidden_utility_rule(self):
        html_str = _generate_html(_make_app())
        assert "#webcompy-loading [hidden]{display:none" in html_str

    def test_reduced_motion_rules(self):
        html_str = _generate_html(_make_app())
        assert "prefers-reduced-motion" in html_str
        assert "wc-spin" in html_str

    def test_controller_runs_from_external_module_not_inline_script(self):
        from webcompy_server._runtime_assets import runtime_asset_url

        html_str = _generate_html(_make_app())
        assert "<script>(function" not in html_str
        assert f'<script type="module" src="{runtime_asset_url("/", "main.js")}"></script>' in html_str
        assert 'id="wc-manifest"' in html_str

    def test_manifest_loading_stage_ceilings_emitted(self):
        import json
        import re

        html_str = _generate_html(_make_app())
        match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html_str, re.DOTALL)
        assert match is not None
        loading = json.loads(match.group(1))["loading"]
        assert loading["stage_ceilings"]["runtime_download"] == 60
        assert loading["stage_ceilings"]["runtime_ready"] == 93
        assert loading["stage_ceilings"]["app_start"] == 97
        assert "runtime_prepare" in loading["messages"]
        assert "runtime_download" in loading["messages"]
        assert "runtime_ready" in loading["messages"]

    def test_status_and_timeout_hooks_present(self):
        html_str = _generate_html(_make_app())
        assert "data-wc-status" in html_str
        assert "data-wc-substatus" in html_str
        assert "data-wc-timeout" in html_str
        assert "data-wc-reload" in html_str
        assert "aria-hidden" in html_str
        assert 'class="wc-substatus"' in html_str

    def test_custom_messages_merged_into_manifest(self):
        import json
        import re

        app = _make_app(loading={"messages": {"runtime_download": "ランタイムを取得中…"}})
        html_str = _generate_html(app)
        match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html_str, re.DOTALL)
        assert match is not None
        messages = json.loads(match.group(1))["loading"]["messages"]
        assert messages["runtime_download"] == "ランタイムを取得中…"
        assert messages["runtime_prepare"] == "Preparing Python runtime…"

    def test_stages_false_omits_status_markup(self):
        app = _make_app(loading={"stages": False})
        html_str = _generate_html(app)
        assert 'class="wc-status"' not in html_str
        assert 'class="wc-substatus"' not in html_str
        assert "data-wc-timeout" in html_str

    def test_stages_false_manifest_still_emitted(self):
        import json
        import re

        app = _make_app(loading={"stages": False})
        html_str = _generate_html(app)
        match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html_str, re.DOTALL)
        assert match is not None
        assert json.loads(match.group(1))["loading"]["stages"] is False

    def test_default_prerendered_page_uses_content_mode(self):
        html_str = _generate_html(_make_app(), prerender=True)
        assert 'data-wc-mode="content"' in html_str
        assert 'class="wc-booting"' in html_str
        assert "data-wc-bar" in html_str
        assert 'class="wc-loader"' not in html_str

    def test_non_prerendered_page_uses_overlay_mode(self):
        html_str = _generate_html(_make_app(), prerender=False)
        assert 'data-wc-mode="overlay"' in html_str
        assert 'class="wc-booting"' not in html_str
        assert 'class="wc-loader"' in html_str
        assert 'class="wc-bar"' not in html_str

    def test_explicit_mode_overrides_auto(self):
        app = _make_app(loading={"mode": "overlay"})
        html_str = _generate_html(app, prerender=True)
        assert 'data-wc-mode="overlay"' in html_str
        assert 'class="wc-loader"' in html_str

    def test_content_inert_attrs_emitted(self):
        app = _make_app(loading={"mode": "content", "interaction": "inert"})
        html_str = _generate_html(app, prerender=True)
        assert 'data-wc-interaction="inert"' in html_str
        assert "data-wc-selector" not in html_str

    def test_content_block_attrs_emitted(self):
        app = _make_app(loading={"mode": "content"})
        html_str = _generate_html(app, prerender=True)
        assert 'data-wc-interaction="block"' in html_str
        assert "data-wc-selector" not in html_str

    def test_dormant_false_omits_body_class(self):
        app = _make_app(loading={"mode": "content", "dormant": False})
        html_str = _generate_html(app, prerender=True)
        assert 'class="wc-booting"' not in html_str

    def test_content_mode_css_rules(self):
        html_str = _generate_html(_make_app(), prerender=True)
        assert "data-wc-mode='content'" in html_str
        assert "passthrough" in html_str
        assert "@keyframes wc-dormant-in" in html_str
        assert "wc-waking" in html_str
        assert "[data-wc-complete] .wc-bar-fill" in html_str

    def test_manifest_interaction_and_selector_config(self):
        import json
        import re

        app = _make_app(selector="#my-widget", loading={"mode": "content", "interaction": "inert"})
        html_str = _generate_html(app, prerender=True)
        match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html_str, re.DOTALL)
        assert match is not None
        manifest = json.loads(match.group(1))
        assert manifest["loading"]["interaction"] == "inert"
        assert manifest["app"]["selector"] == "#my-widget"

    def test_splash_preset_structure(self):
        app = _make_app(loading={"template": "splash"})
        html_str = _generate_html(app)
        assert 'class="wc-splash"' in html_str
        assert 'class="wc-splash-logo"' in html_str
        assert 'class="wc-loader"' not in html_str

    def test_bar_preset_structure(self):
        app = _make_app(loading={"template": "bar"})
        html_str = _generate_html(app)
        assert 'class="wc-bar"' in html_str
        assert 'class="wc-loader"' not in html_str

    def test_overlay_preset_structure(self):
        app = _make_app(loading={"template": "overlay"})
        html_str = _generate_html(app)
        assert 'class="wc-loader"' in html_str
        assert 'class="wc-bar"' not in html_str

    def test_custom_template_injected(self):
        template = (
            '<div id="webcompy-loading" data-wc-fade="300">'
            "<span data-wc-status></span>"
            "<span data-wc-timeout hidden></span>"
            "</div>"
        )
        app = _make_app(loading={"template": template})
        html_str = _generate_html(app)
        assert 'data-wc-fade="300"' in html_str
        assert "data-wc-status" in html_str
        assert "data-wc-template-marker" not in html_str

    def test_custom_template_missing_id_fails(self):
        app = _make_app(loading={"template": "<div>no contract</div>"})
        with pytest.raises(Exception, match="webcompy-loading"):
            _generate_html(app)

    def test_custom_template_file_resolution(self, tmp_path):
        template_path = tmp_path / "splash.html"
        template_path.write_text(
            '<div id="webcompy-loading"><span data-wc-status></span></div>',
            encoding="utf-8",
        )
        app = _make_app(loading={"template": "splash.html"})
        html_str = _generate_html(app, app_package_path=tmp_path)
        assert "data-wc-status" in html_str

    def test_custom_template_missing_file_fails(self, tmp_path):
        app = _make_app(loading={"template": "missing.html"})
        with pytest.raises(Exception, match=r"missing\.html"):
            _generate_html(app, app_package_path=tmp_path)

    def test_custom_template_without_hooks_warns(self, caplog):
        template = '<div id="webcompy-loading"><p>static splash</p></div>'
        app = _make_app(loading={"template": template})
        with caplog.at_level(logging.WARNING):
            _generate_html(app)
        assert any("no documented hooks" in r.getMessage() for r in caplog.records)

    def test_custom_template_gets_injected_attrs(self):
        template = '<div id="webcompy-loading"><span data-wc-status></span></div>'
        app = _make_app(
            loading={
                "template": template,
                "mode": "content",
                "interaction": "passthrough",
                "reveal_delay_ms": 500,
                "fade_out_ms": 400,
            }
        )
        html_str = _generate_html(app, prerender=True)
        assert 'role="status"' in html_str
        assert 'data-wc-mode="content"' in html_str
        assert 'data-wc-interaction="passthrough"' in html_str
        assert 'data-wc-fade="400"' in html_str
        assert "--wc-delay:500ms;--wc-fade:400ms" in html_str

    def test_custom_template_authored_role_preserved(self):
        template = '<div id="webcompy-loading" role="alert"><span data-wc-status></span></div>'
        app = _make_app(loading={"template": template})
        html_str = _generate_html(app)
        assert 'role="alert"' in html_str
        assert html_str.count('role="') == 1

    def test_custom_template_aria_roledescription_does_not_block_role_injection(self):
        template = '<div id="webcompy-loading" aria-roledescription="boot indicator"><span data-wc-status></span></div>'
        app = _make_app(loading={"template": template})
        html_str = _generate_html(app)
        assert 'role="status"' in html_str
        assert 'aria-roledescription="boot indicator"' in html_str

    def test_custom_template_authored_attrs_preserved(self):
        template = '<div id="webcompy-loading" data-wc-fade="300" style="color:red"><span data-wc-status></span></div>'
        app = _make_app(loading={"template": template, "fade_out_ms": 400})
        html_str = _generate_html(app)
        assert 'data-wc-fade="300"' in html_str
        assert 'data-wc-fade="400"' not in html_str
        assert 'style="color:red"' in html_str
        assert "--wc-fade:400ms" not in html_str
        assert 'data-wc-mode="overlay"' in html_str

    def test_custom_template_overlay_omits_interaction_attr(self):
        template = '<div id="webcompy-loading"><span data-wc-status></span></div>'
        app = _make_app(loading={"template": template, "mode": "overlay"})
        html_str = _generate_html(app, prerender=True)
        assert 'data-wc-mode="overlay"' in html_str
        assert 'data-wc-interaction="' not in html_str

    def test_custom_template_style_before_id_skips_style_injection(self):
        template = '<div style="color:red" id="webcompy-loading"><span data-wc-status></span></div>'
        app = _make_app(loading={"template": template, "fade_out_ms": 400})
        html_str = _generate_html(app)
        assert 'style="color:red"' in html_str
        assert "--wc-fade:400ms" not in html_str
        assert 'data-wc-mode="overlay"' in html_str

    def test_custom_template_gt_in_attr_value_before_fade(self):
        template = '<div id="webcompy-loading" aria-label="A > B" data-wc-fade="300"><span data-wc-status></span></div>'
        app = _make_app(loading={"template": template, "fade_out_ms": 400})
        html_str = _generate_html(app)
        assert 'data-wc-fade="300"' in html_str
        assert 'data-wc-fade="400"' not in html_str
        assert html_str.count('data-wc-fade="') == 1
        assert 'id="webcompy-loading" style=' not in html_str

    def test_custom_template_gt_in_attr_value_before_style(self):
        template = '<div id="webcompy-loading" aria-label="A > B" style="color:red"><span data-wc-status></span></div>'
        app = _make_app(loading={"template": template, "fade_out_ms": 400})
        html_str = _generate_html(app)
        assert 'style="color:red"' in html_str
        assert "--wc-fade:400ms" not in html_str
        assert 'data-wc-mode="overlay"' in html_str


class TestLoadingConfigResolution:
    def test_resolve_loading_config_copies_messages(self):
        from webcompy.app._config import _LOADING_DEFAULTS
        from webcompy_server._html import _resolve_loading_config

        resolved = _resolve_loading_config(None)
        assert resolved["messages"] is not _LOADING_DEFAULTS["messages"]
        resolved["messages"]["runtime_download"] = "Mutated"
        assert _LOADING_DEFAULTS["messages"] == {}

    def test_resolve_loading_config_merges_config(self):
        from webcompy_server._html import _resolve_loading_config

        resolved = _resolve_loading_config({"mode": "content", "fade_out_ms": 400})
        assert resolved["mode"] == "content"
        assert resolved["fade_out_ms"] == 400
        assert resolved["reveal_delay_ms"] == 350
        assert resolved["messages"] == {}


class _FakeNode:
    def __init__(self, attrs):
        self._attrs = attrs

    def getAttribute(self, name):
        return self._attrs.get(name)


class TestLoadingFadeResolution:
    def _app_with_loading(self, fade_out_ms):
        return _make_app(loading={"fade_out_ms": fade_out_ms})

    def test_attribute_wins_over_config(self):
        from webcompy.app._root_component import _loading_fade_ms

        node = _FakeNode({"data-wc-fade": "500"})
        app = self._app_with_loading(250)
        assert _loading_fade_ms(cast("Any", node), app) == 500

    def test_config_fallback_when_attr_missing(self):
        from webcompy.app._root_component import _loading_fade_ms

        node = _FakeNode({})
        app = self._app_with_loading(400)
        assert _loading_fade_ms(cast("Any", node), app) == 400

    def test_default_when_no_config(self):
        from webcompy.app._root_component import _loading_fade_ms

        node = _FakeNode({})
        app = _make_app()
        assert _loading_fade_ms(cast("Any", node), app) == 250

    def test_default_when_no_app(self):
        from webcompy.app._root_component import _loading_fade_ms

        node = _FakeNode({})
        assert _loading_fade_ms(cast("Any", node), None) == 250

    def test_invalid_attr_falls_back(self):
        from webcompy.app._root_component import _loading_fade_ms

        node = _FakeNode({"data-wc-fade": "abc"})
        app = self._app_with_loading(300)
        assert _loading_fade_ms(cast("Any", node), app) == 300

    def test_attr_clamped_to_max(self):
        from webcompy.app._root_component import _loading_fade_ms

        node = _FakeNode({"data-wc-fade": "999999"})
        assert _loading_fade_ms(cast("Any", node), None) == 10000

    def test_negative_attr_clamped_to_zero(self):
        from webcompy.app._root_component import _loading_fade_ms

        node = _FakeNode({"data-wc-fade": "-5"})
        assert _loading_fade_ms(cast("Any", node), None) == 0


class TestLoadingWakeTiming:
    def test_remaining_when_fade_shorter_than_wake(self):
        from webcompy.app._root_component import _loading_wake_remaining_ms

        assert _loading_wake_remaining_ms(250) == 50

    def test_zero_remaining_when_fade_equals_wake(self):
        from webcompy.app._root_component import _loading_wake_remaining_ms

        assert _loading_wake_remaining_ms(300) == 0

    def test_zero_remaining_when_fade_longer_than_wake(self):
        from webcompy.app._root_component import _loading_wake_remaining_ms

        assert _loading_wake_remaining_ms(400) == 0

    def test_full_remaining_when_fade_zero(self):
        from webcompy.app._root_component import _loading_wake_remaining_ms

        assert _loading_wake_remaining_ms(0) == 300
