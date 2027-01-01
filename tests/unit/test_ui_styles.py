from __future__ import annotations

import re
from pathlib import Path

STYLES_DIR = (
    Path(__file__).resolve().parent.parent.parent / "packages" / "webcompy" / "src" / "webcompy" / "ui" / "_styles"
)


COLOR_TOKENS = [
    "color-bg",
    "color-bg-elevated",
    "color-bg-code",
    "color-bg-card",
    "color-fg",
    "color-fg-muted",
    "color-fg-subtle",
    "color-link",
    "color-link-hover",
    "color-accent",
    "color-on-accent",
    "color-border",
    "color-border-muted",
    "color-success",
    "color-danger",
    "color-warning",
]

SYNTAX_TOKENS = [
    "tok-kw",
    "tok-str",
    "tok-num",
    "tok-comment",
    "tok-fn",
    "tok-builtin",
    "tok-decorator",
    "tok-op",
    "tok-punct",
    "tok-ident",
]


def _css_text(name: str) -> str:
    return (STYLES_DIR / name).read_text(encoding="utf-8")


def test_required_files_exist() -> None:
    expected = [
        "tokens.css",
        "reset.css",
        "components.css",
        "code-block.css",
        "syntax-theme.css",
        "index.css",
    ]
    for name in expected:
        assert (STYLES_DIR / name).is_file(), f"Missing CSS file: {name}"


def test_index_css_declares_layer_order() -> None:
    css = _css_text("index.css")
    assert re.search(
        r"@layer\s+reset,\s*tokens,\s*layout,\s*components,\s*prose,\s*app\s*;",
        css,
    ), "index.css must declare '@layer reset, tokens, layout, components, prose, app;' once"


def test_index_css_does_not_import_tokens_dark() -> None:
    css = _css_text("index.css")
    assert "tokens-dark" not in css, (
        "tokens-dark.css was removed; dark theme tokens are now applied "
        "via app.append_style(reactive_block(...)) at runtime"
    )


def test_tokens_light_defined_for_every_color_token() -> None:
    css = _css_text("tokens.css")
    for token in COLOR_TOKENS + SYNTAX_TOKENS:
        assert f"--{token}" in css, f"Light theme missing token --{token}"


def test_dark_tokens_defined_in_python() -> None:
    """Dark theme tokens are now in Python (webcompy/ui/theme/_tokens.py)
    so the reactive style system can inject them at runtime (unlayered,
    with !important on individual declarations to win over static tokens).
    """
    from webcompy.ui.theme._tokens import DARK_TOKENS

    for token in COLOR_TOKENS + SYNTAX_TOKENS + ["shadow-sm", "shadow-md", "shadow-lg"]:
        assert f"--{token}" in DARK_TOKENS, f"Dark theme missing token --{token} in webcompy/ui/theme/_tokens.py"


def test_tokens_light_defined_for_shadow_tokens() -> None:
    css = _css_text("tokens.css")
    for token in ("shadow-sm", "shadow-md", "shadow-lg"):
        assert f"--{token}" in css, f"Light theme missing token --{token}"


def test_reset_layer_defines_native_form_control_defaults() -> None:
    css = _css_text("reset.css")
    assert "@layer reset" in css
    assert "color-scheme: inherit" in css
    assert "var(--color-fg)" in css
    assert "var(--color-bg-card)" in css
    assert "var(--color-border)" in css


def test_primitives_overlay_backdrops_and_drawer_styles() -> None:
    css = _css_text("primitives.css")
    modal_backdrop = re.search(r"\.webcompy-modal-backdrop\s*\{([^}]*)\}", css, re.DOTALL)
    assert modal_backdrop is not None
    assert "rgba(0, 0, 0," in modal_backdrop.group(1)
    assert "var(--color-fg)" not in modal_backdrop.group(1)

    drawer_backdrop = re.search(r"\.webcompy-drawer-backdrop\s*\{([^}]*)\}", css, re.DOTALL)
    assert drawer_backdrop is not None
    assert "rgba(0, 0, 0," in drawer_backdrop.group(1)

    drawer_panel = re.search(r"\.webcompy-drawer-panel\s*\{([^}]*)\}", css, re.DOTALL)
    assert drawer_panel is not None
    panel_body = drawer_panel.group(1)
    assert "padding:" in panel_body
    assert "var(--color-bg-elevated)" in panel_body
    assert "var(--color-fg)" in panel_body
    assert "var(--shadow-lg)" in panel_body


def test_tokens_declares_color_scheme_on_root() -> None:
    css = _css_text("tokens.css")
    assert re.search(r":root\s*\{[^}]*color-scheme:\s*light\s+dark", css, re.DOTALL), (
        "tokens.css must declare 'color-scheme: light dark' on :root"
    )


def test_reset_layer_used() -> None:
    css = _css_text("reset.css")
    assert "@layer reset" in css, "reset.css must be in the reset layer"


def test_components_layer_used() -> None:
    css = _css_text("components.css")
    assert "@layer components" in css, "components.css must be in the components layer"


def test_code_block_uses_scope_for_italic_comment() -> None:
    css = _css_text("code-block.css")
    assert "@scope (.code-block)" in css, "code-block.css should use @scope to limit token overrides"
    assert "tok-comment" in css, "code-block.css should style .tok-comment"


def test_tokens_layer_used() -> None:
    css = _css_text("tokens.css")
    assert "@layer tokens" in css, "tokens.css must be in the tokens layer"


def test_syntax_theme_includes_pygments_short_aliases() -> None:
    css = _css_text("syntax-theme.css")
    for token in SYNTAX_TOKENS:
        assert f".{token}" in css, f"syntax-theme.css should style .{token}"


def test_tokens_dark_css_removed_from_styles_registry() -> None:
    """``tokens-dark.css`` was removed when dark tokens were moved to
    Python in the reactive theme migration. The ``_STYLES_FILES`` allowlist
    must no longer mention it, and the file must not exist on disk.
    """
    from webcompy.ui._styles import _STYLES_FILES, get_styles_file

    assert "tokens-dark.css" not in _STYLES_FILES
    assert get_styles_file("tokens-dark.css") is None
    assert not (STYLES_DIR / "tokens-dark.css").exists()


def test_prose_css_registered() -> None:
    from webcompy.ui._styles import _STYLES_FILES, get_styles_file, get_styles_files

    assert "prose.css" in _STYLES_FILES
    assert get_styles_file("prose.css") is not None
    assert "prose.css" in get_styles_files()


def test_prose_css_not_imported_by_index() -> None:
    css = _css_text("index.css")
    assert "prose.css" not in css, "index.css must not import prose.css (it is loaded separately)"


def test_prose_css_layer_and_scope() -> None:
    css = _css_text("prose.css")
    assert "@layer prose" in css
    for rule in css.split("}"):
        selector_part = rule.split("{")[0]
        if "@layer prose" in selector_part or not selector_part.strip():
            continue
        assert ".prose" in selector_part, f"Unscoped rule selector block: {selector_part!r}"


def test_prose_css_uses_tokens_no_hardcoded_colors() -> None:
    css = _css_text("prose.css")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css), "prose.css must not hard-code hex colors"
    assert "var(--" in css, "prose.css must reference CSS variables"


def test_prose_css_code_block_margin() -> None:
    css = _css_text("prose.css")
    assert re.search(r"\.prose\s+pre\s*\{[^}]*margin:\s*var\(--space-4\)\s+0\b", css), (
        "prose.css must give code blocks symmetric vertical spacing via .prose pre"
    )


def test_prose_css_declares_layer_order() -> None:
    css = _css_text("prose.css")
    assert re.search(r"@layer\s+reset,\s*tokens,\s*layout,\s*components,\s*prose,\s*app\s*;", css), (
        "prose.css must declare the fixed six-layer order"
    )


def test_code_block_css_in_components_layer() -> None:
    css = _css_text("code-block.css")
    assert "@layer components" in css, "code-block.css must be wrapped in @layer components"
    assert ".code-block-container" in css
    assert ".code-block-copy" in css


def test_prose_css_code_block_container_and_heading_anchors() -> None:
    css = _css_text("prose.css")
    assert ".prose .code-block-container" in css
    assert ".prose .heading-anchor" in css
    assert ":not(:has(> .heading-anchor)):hover::after" in css


def test_prose_css_overflow_and_responsive_media_rules() -> None:
    css = _css_text("prose.css")
    wrapper_match = re.search(r"\.prose\s+\.prose-table-wrapper\s*\{([^}]*)\}", css, re.DOTALL)
    assert wrapper_match is not None
    wrapper_body = wrapper_match.group(1)
    assert "overflow-x: auto" in wrapper_body
    assert "max-width: 100%" in wrapper_body

    inline_code_match = re.search(r"\.prose\s+:not\(pre\)\s*>\s*code\s*\{([^}]*)\}", css, re.DOTALL)
    assert inline_code_match is not None
    assert "overflow-wrap: anywhere" in inline_code_match.group(1)

    img_match = re.search(r"\.prose\s+img\s*\{([^}]*)\}", css, re.DOTALL)
    assert img_match is not None
    assert "max-width: 100%" in img_match.group(1)


def test_tokens_006_all_accessors_return_exact_var_strings_matching_tokens_css() -> None:
    from webcompy.ui.tokens import Tokens

    status_names = ("info", "success", "warning", "danger")
    expected: dict[str, dict[str, str]] = {
        "color": {
            "bg": "--color-bg",
            "bg_subtle": "--color-bg-subtle",
            "bg_elevated": "--color-bg-elevated",
            "bg_hover": "--color-bg-hover",
            "bg_active": "--color-bg-active",
            "bg_code": "--color-bg-code",
            "bg_card": "--color-bg-card",
            "fg": "--color-fg",
            "fg_muted": "--color-fg-muted",
            "fg_subtle": "--color-fg-subtle",
            "link": "--color-link",
            "link_hover": "--color-link-hover",
            "accent": "--color-accent",
            "on_accent": "--color-on-accent",
            "border": "--color-border",
            "border_muted": "--color-border-muted",
            **{
                suffix: token_name
                for status in status_names
                for suffix, token_name in (
                    (status, f"--color-{status}"),
                    (f"{status}_fg", f"--color-{status}-fg"),
                    (f"{status}_subtle", f"--color-{status}-subtle"),
                    (f"{status}_border", f"--color-{status}-border"),
                )
            },
            "focus_ring": "--color-focus-ring",
        },
        "space": {f"s{index}": f"--space-{index}" for index in range(1, 9)},
        "radius": {"sm": "--radius-sm", "md": "--radius-md", "lg": "--radius-lg"},
        "shadow": {"sm": "--shadow-sm", "md": "--shadow-md", "lg": "--shadow-lg"},
        "font": {
            "size_sm": "--font-size-sm",
            "size_base": "--font-size-base",
            "size_lg": "--font-size-lg",
            "size_xl": "--font-size-xl",
            "size_2xl": "--font-size-2xl",
            "sans": "--font-sans",
            "mono": "--font-mono",
        },
        "z": {
            "base": "--z-base",
            "dropdown": "--z-dropdown",
            "sticky": "--z-sticky",
            "overlay": "--z-overlay",
            "modal": "--z-modal",
            "popover": "--z-popover",
            "toast": "--z-toast",
            "tooltip": "--z-tooltip",
        },
        "control": {
            "height_sm": "--control-height-sm",
            "height_md": "--control-height-md",
            "height_lg": "--control-height-lg",
        },
        "chart": {f"c{index}": f"--color-chart-{index}" for index in range(1, 9)},
        "syntax": {
            "kw": "--tok-kw",
            "str": "--tok-str",
            "num": "--tok-num",
            "comment": "--tok-comment",
            "fn": "--tok-fn",
            "builtin": "--tok-builtin",
            "decorator": "--tok-decorator",
            "op": "--tok-op",
            "punct": "--tok-punct",
            "ident": "--tok-ident",
        },
    }

    css = _css_text("tokens.css")
    css_names = set(re.findall(r"(--[a-z0-9-]+):", css))
    expected_names = {token_name for mapping in expected.values() for token_name in mapping.values()}
    assert css_names == expected_names, (
        f"tokens.css / Tokens name parity mismatch: only-in-css={sorted(css_names - expected_names)}, "
        f"only-in-Tokens={sorted(expected_names - css_names)}"
    )

    for namespace_name, mapping in expected.items():
        namespace = getattr(Tokens, namespace_name)
        for attr_name, token_name in mapping.items():
            value = getattr(namespace, attr_name)
            assert value == f"var({token_name})", (
                f"Tokens.{namespace_name}.{attr_name} must be 'var({token_name})', got {value!r}"
            )


def test_tokens_006_semantic_color_keys_mirrored_in_light_and_dark_tokens() -> None:
    from webcompy.ui.theme._tokens import DARK_TOKENS, LIGHT_TOKENS

    css = _css_text("tokens.css")
    css_color_keys = set(re.findall(r"(--color-[a-z0-9-]+):", css))
    semantic_keys = {
        "--color-bg-subtle",
        "--color-bg-hover",
        "--color-bg-active",
        "--color-focus-ring",
        *(f"--color-{status}" for status in ("info", "success", "warning", "danger")),
        *(
            f"--color-{status}-{suffix}"
            for status in ("info", "success", "warning", "danger")
            for suffix in ("fg", "subtle", "border")
        ),
        *(f"--color-chart-{index}" for index in range(1, 9)),
    }
    assert semantic_keys <= css_color_keys, (
        f"tokens.css is missing semantic --color-* tokens: {sorted(semantic_keys - css_color_keys)}"
    )
    for label, tokens in (("LIGHT_TOKENS", LIGHT_TOKENS), ("DARK_TOKENS", DARK_TOKENS)):
        assert css_color_keys <= set(tokens), (
            f"{label} is missing --color-* keys from tokens.css: {sorted(css_color_keys - set(tokens))}"
        )
        assert semantic_keys <= set(tokens), f"{label} is missing semantic keys: {sorted(semantic_keys - set(tokens))}"


def _token006_srgb_channel(val: int) -> float:
    channel = val / 255.0
    return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4


def _token006_relative_luminance(hex_color: str) -> float:
    assert hex_color.startswith("#") and len(hex_color) == 7, f"expected #rrggbb color, got {hex_color!r}"
    raw = hex_color.lstrip("#")
    red, green, blue = int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
    return (
        0.2126 * _token006_srgb_channel(red)
        + 0.7152 * _token006_srgb_channel(green)
        + 0.0722 * _token006_srgb_channel(blue)
    )


def _token006_contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    fg_luminance = _token006_relative_luminance(fg_hex)
    bg_luminance = _token006_relative_luminance(bg_hex)
    hi, lo = max(fg_luminance, bg_luminance), min(fg_luminance, bg_luminance)
    return (hi + 0.05) / (lo + 0.05)


def test_tokens_006_status_fg_on_subtle_contrast_aa_in_light_and_dark() -> None:
    from webcompy.ui.theme._tokens import DARK_TOKENS, LIGHT_TOKENS

    for label, tokens in (("LIGHT_TOKENS", LIGHT_TOKENS), ("DARK_TOKENS", DARK_TOKENS)):
        for status in ("info", "success", "warning", "danger"):
            fg_key = f"--color-{status}-fg"
            bg_key = f"--color-{status}-subtle"
            assert fg_key in tokens, f"{label} is missing {fg_key}"
            assert bg_key in tokens, f"{label} is missing {bg_key}"
            ratio = _token006_contrast_ratio(tokens[fg_key], tokens[bg_key])
            assert ratio >= 4.5, f"{label} {fg_key} on {bg_key} contrast {ratio:.2f}:1 < 4.5:1"


def test_tokens_006_importing_ui_does_not_load_tokens_submodule() -> None:
    import subprocess
    import sys

    code = (
        "import sys\n"
        "import webcompy.ui\n"
        "assert 'webcompy.ui.tokens' not in sys.modules, 'webcompy.ui.tokens must stay lazy'\n"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr


def test_ui_sources_contain_no_data_theme_attribute_literal() -> None:
    ui_dir = Path(__file__).resolve().parent.parent.parent / "packages" / "webcompy" / "src" / "webcompy" / "ui"
    needle = "data" + "-theme"
    offenders: list[str] = []
    for path in sorted(ui_dir.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        if needle in path.read_text(encoding="utf-8", errors="ignore"):
            offenders.append(str(path.relative_to(ui_dir)))
    assert offenders == [], f"ui sources must not contain the theme attribute literal: {offenders}"


def test_primitives_math_rule_preserves_native_mathml_display() -> None:
    css = _css_text("primitives.css")
    assert ".webcompy-math:not(math)" in css
    assert not re.search(r"(?<!:not\(math\))\.webcompy-math\s*\{[^}]*display\s*:", css)
    assert not re.search(r'(?<!:not\(math\))\.webcompy-math\[data-display="block"\]\s*\{[^}]*display\s*:', css)


def test_primitives_css_contains_form_error_dropdown_accordion_skeleton_and_toast_rules() -> None:
    css = _css_text("primitives.css")

    def _rule_body(selector: str) -> str:
        start = css.index(f"{selector} {{")
        end = css.index("}", start)
        return css[start:end]

    form_field_error = _rule_body(".webcompy-form-field-error")
    assert "display: flex" in form_field_error
    assert "flex-direction: column" in form_field_error
    assert "gap: var(--space-1)" in form_field_error

    dropdown_menu = _rule_body(".webcompy-dropdown-menu")
    assert "list-style: none" in dropdown_menu
    assert "margin: 0" in dropdown_menu

    accordion_trigger = _rule_body(".webcompy-accordion .webcompy-collapse-trigger")
    assert "padding: var(--space-3) var(--space-4)" in accordion_trigger

    accordion_content = _rule_body(".webcompy-accordion .webcompy-collapse-content > *")
    assert "padding-inline: var(--space-4)" in accordion_content

    accordion_first_child = _rule_body(".webcompy-accordion .webcompy-collapse-content > * > :first-child")
    assert "margin-top: 0" in accordion_first_child

    accordion_last_child = _rule_body(".webcompy-accordion .webcompy-collapse-content > * > :last-child")
    assert "margin-bottom: var(--space-3)" in accordion_last_child

    skeleton = _rule_body(".webcompy-skeleton")
    assert "background: var(--color-bg-active, var(--color-border))" in skeleton
    assert "background: color-mix(in srgb, var(--color-fg) 14%, transparent)" in skeleton

    toast = _rule_body(".webcompy-toast")
    assert "display: flex" in toast
    assert "align-items: center" in toast
    assert "justify-content: space-between" in toast
    assert "gap: var(--space-3)" in toast


def test_code_block_container_code_block_padding_top_without_padding_right() -> None:
    css = _css_text("code-block.css")
    match = re.search(r"\.code-block-container\s*>\s*\.code-block\s*\{([^}]*)\}", css, re.DOTALL)
    assert match is not None
    assert "padding-top: calc(var(--space-4) + 1.5rem)" in match.group(1)
    assert "padding-right: 4.75rem" not in css


def test_primitives_css_qa_visual_rules() -> None:
    css = _css_text("primitives.css")

    math_rule = re.search(r"\.webcompy-math\s+math\s*\{([^}]*)\}", css, re.DOTALL)
    assert math_rule is not None
    assert "font-family:" in math_rule.group(1)
    assert "STIX Two Math" in math_rule.group(1)
    assert "serif" in math_rule.group(1)

    track_rail = re.search(r"\.webcompy-range-slider-track::before\s*\{([^}]*)\}", css, re.DOTALL)
    assert track_rail is not None
    assert "background-color: var(--color-border)" in track_rail.group(1)
    assert "color-mix(" in track_rail.group(1)

    range_fill = re.search(r"\.webcompy-range-slider-range\s*\{([^}]*)\}", css, re.DOTALL)
    assert range_fill is not None
    assert "z-index: 1" in range_fill.group(1)

    stat_rule = re.search(r"\.webcompy-stat\s*\{([^}]*)\}", css, re.DOTALL)
    assert stat_rule is not None
    assert "padding: var(--space-4)" in stat_rule.group(1)
    assert "border: 1px solid var(--color-border)" in stat_rule.group(1)

    checkbox_rule = re.search(r"\.webcompy-data-table-cell\s+input\[type=\"checkbox\"\]\s*\{([^}]*)\}", css, re.DOTALL)
    assert checkbox_rule is not None
    assert "margin-inline-end: var(--space-2)" in checkbox_rule.group(1)

    editor_scroll = re.search(r"\.webcompy-data-editor\s*>\s*div\s*\{([^}]*)\}", css, re.DOTALL)
    assert editor_scroll is not None
    assert "overflow-x: auto" in editor_scroll.group(1)

    delete_rule = re.search(
        r"\.webcompy-data-editor\s+\.webcompy-headless-data-editor-delete\s*\{([^}]*)\}", css, re.DOTALL
    )
    assert delete_rule is not None
    assert "border-color: var(--color-danger-border)" in delete_rule.group(1)
    assert "background-color: var(--color-danger-subtle)" in delete_rule.group(1)

    prose = _css_text("prose.css")
    table_rule = re.search(r"\.prose\s+\.prose-table-wrapper\s*>\s*table\s*\{([^}]*)\}", prose, re.DOTALL)
    assert table_rule is not None
    assert "width: 100%" in table_rule.group(1)
    cell_code = re.search(
        r"\.prose\s+\.prose-table-wrapper\s+:is\(th,\s*td\)\s*>\s*code\s*\{([^}]*)\}", prose, re.DOTALL
    )
    assert cell_code is not None
    assert "overflow-wrap: break-word" in cell_code.group(1)


def test_layout_css_collapsed_sidebar_toggle_centering() -> None:
    css = _css_text("layout.css")
    desktop_blocks = re.findall(r"@media\s*\(min-width:\s*769px\)\s*\{((?:[^{}]*\{[^{}]*\})*[^{}]*)\}", css, re.DOTALL)
    assert desktop_blocks
    matched_rules = [
        match.group(1)
        for block in desktop_blocks
        if (
            match := re.search(
                r"\.webcompy-sidebar\[data-state='closed'\]:not\(\[data-drawer='true'\]\)\s+\.webcompy-sidebar-toggle\s*\{([^}]*)\}",
                block,
                re.DOTALL,
            )
        )
        is not None
    ]
    assert len(matched_rules) == 1
    assert "align-self: center" in matched_rules[0]
    assert "margin-inline: auto" in matched_rules[0]
