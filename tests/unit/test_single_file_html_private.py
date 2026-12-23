"""Private-internals tests for single-file HTML helpers.

Extracted from tests/acceptance/contracts/test_single_file_html.py: these
assertions target ``_inline_framework_index_css`` / ``_escape_*`` helpers and
``webcompy.ui._styles.get_styles_files``, which have no public equivalent.
The rendered-output escaping behavior remains covered in the acceptance file.
"""

from __future__ import annotations

from webcompy.ui._styles import get_styles_files
from webcompy_server._html import (
    _escape_js_script,
    _escape_json_script,
    _escape_style_content,
    _inline_framework_index_css,
)


def test_index_css_inlines_all_imported_stylesheets() -> None:
    css = _inline_framework_index_css()
    assert "@import" not in css
    assert "@layer reset, tokens, components, prose, webcompy-scope;" in css
    for name, content in get_styles_files().items():
        if name in ("index.css", "prose.css"):
            continue
        assert content.decode("utf-8").strip()[:40] in css


def test_escaping_helpers_direct() -> None:
    assert _escape_json_script('{"a":"</script><!--"}') == '{"a":"<\\/script>\\u003c!--"}'

    js_src = 'const re = a </regex/; const s = "</script></SCRIPT>";'
    escaped_js = _escape_js_script(js_src)
    assert "a </regex/" in escaped_js
    assert "</script>" not in escaped_js
    assert "</SCRIPT>" not in escaped_js
    assert "<\\/script>" in escaped_js
    assert "<\\/SCRIPT>" in escaped_js

    css_src = '.a::before { content: "</style></STYLE>"; }'
    escaped_css = _escape_style_content(css_src)
    assert "</style>" not in escaped_css
    assert "</STYLE>" not in escaped_css
    assert "<\\/style>" in escaped_css
    assert "<\\/STYLE>" in escaped_css
