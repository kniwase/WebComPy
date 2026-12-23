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
        r"@layer\s+reset,\s*tokens,\s*components,\s*prose,\s*webcompy-scope\s*;",
        css,
    ), "index.css must declare '@layer reset, tokens, components, prose, webcompy-scope;' once"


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
    assert re.search(r"@layer\s+reset,\s*tokens,\s*components,\s*prose,", css), (
        "prose.css must declare the layer order with prose after components"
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
