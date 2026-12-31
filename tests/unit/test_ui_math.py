"""Unit tests for Math MathML rendering and the MathRenderer DI protocol."""

from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope, InjectKey
from webcompy.elements.raw import create_element
from webcompy.elements.types import ElementAbstract
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Signal
from webcompy.ui.math import MATH_RENDERER_KEY, MathRenderer
from webcompy_testing import TestRenderer, run_sync

_REPO_ROOT = Path(__file__).resolve().parents[2]
_page_counter = 0
_DANGEROUS_SCHEMES = ("javascript:", "data:", "vbscript:")
_MATHML_NS = "http://www.w3.org/1998/Math/MathML"


def _next_page_name(prefix: str) -> str:
    global _page_counter
    _page_counter += 1
    return f"{prefix}-{_page_counter}"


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


def _math_components() -> list[tuple[str, Any]]:
    import webcompy.ui as ui_ns
    import webcompy.ui.headless as headless_ns

    return [("headless", headless_ns.Math), ("themed", ui_ns.Math)]


def _element(component: Any, props: dict[str, Any]) -> Any:
    return lambda: component(cast("Any", dict(props)))


def _page(factory: Any) -> Any:
    @define_component(custom_element_name=_next_page_name("test-ui-math-page"))
    def Page(ctx: ComponentContext[Any], _factory: Any = factory) -> Any:
        return _factory()

    return Page


def _render(component: Any, props: dict[str, Any], parent_scope: Any = None) -> Any:
    page = _page(_element(component, props))
    if parent_scope is None:
        return TestRenderer.render(page)
    return TestRenderer.render(page, parent_scope=parent_scope)


def _drain(result: Any) -> None:
    scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
    if scheduler is not None:
        run_sync(scheduler.drain())


def _classes(node: Any) -> list[str]:
    return cast("list[str]", (node.getAttribute("class") or "").split())


def _find_by_class_fragment(root: Any, fragment: str) -> Any:
    matches = _find_all(
        root, lambda n: fragment in (n.getAttribute("class") or "") if hasattr(n, "getAttribute") else False
    )
    assert matches, f"no element carries class fragment {fragment!r}"
    return matches[0]


def _assert_no_raw_html_or_dangerous_attributes(html_text: str, result: Any) -> None:
    lowered = html_text.lower()
    assert "<script" not in lowered
    assert "<img" not in lowered
    assert result.query_selector("script") is None
    assert result.query_selector("img") is None
    assert result.query_selector("svg") is None
    assert result.query_selector("iframe") is None
    assert result.query_selector("a") is None
    for node in _find_all(result.body_node, lambda n: True):
        names_fn = getattr(node, "getAttributeNames", None)
        if not callable(names_fn):
            continue
        for name in list(names_fn()):
            attr_name = str(name).lower()
            assert not attr_name.startswith("on"), f"event-handler attribute {name!r} emitted"
            assert attr_name != "href", "href attribute emitted"
            value = node.getAttribute(name) or ""
            normalized = re.sub(r"[\x00-\x20]+", "", value).lower()
            for scheme in _DANGEROUS_SCHEMES:
                assert scheme not in normalized, f"dangerous scheme in attribute {name}={value!r}"


def _assert_escaped_fallback(html_text: str, payload: str) -> None:
    assert html.escape(payload, quote=False) in html_text or html.escape(payload, quote=True) in html_text


class _RecordingRenderer:
    """Renderer double recording calls and returning a marker element."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, bool]] = []

    def render(self, latex: str, *, display: bool) -> ElementAbstract:
        self.calls.append((latex, display))
        return create_element("span", {"class": "custom-math-output"}, f"custom:{latex}:{display}")


@pytest.mark.spec("TEST-UISCI-002")
class TestMathMathMLCore:
    """Math compiles LaTeX to escaped MathML Core with bounded fallback."""

    def test_inline_math_renders_mathml_core_root(self) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": "x + y", "display": False}) as result:
                html_text = result.to_html()
                math_node = result.query_selector("math")
                assert math_node is not None
                assert math_node.getAttribute("xmlns") == _MATHML_NS
                assert math_node.getAttribute("display") == "inline"
                assert "<math" in html_text
                assert f'xmlns="{_MATHML_NS}"' in html_text
                assert 'display="inline"' in html_text

    def test_block_math_renders_display_block(self) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": "x + y", "display": True}) as result:
                html_text = result.to_html()
                math_node = result.query_selector("math")
                assert math_node is not None
                assert math_node.getAttribute("xmlns") == _MATHML_NS
                assert math_node.getAttribute("display") == "block"
                assert 'display="block"' in html_text

    def test_fraction_sqrt_superscript_render_mfrac_msqrt_msup(self) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": r"\frac{x^2 + 1}{\sqrt{y}}", "display": True}) as result:
                html_text = result.to_html()
                assert 'display="block"' in html_text
                assert "<mfrac>" in html_text or "<mfrac " in html_text
                assert "<msup>" in html_text or "<msup " in html_text
                assert "<msqrt>" in html_text or "<msqrt " in html_text
                assert "x" in html_text
                assert "y" in html_text

    def test_sqrt_with_optional_index_renders_mroot(self) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": r"\sqrt[3]{x}", "display": False}) as result:
                html_text = result.to_html()
                assert "<mroot>" in html_text or "<mroot " in html_text
                assert "3" in html_text
                assert "x" in html_text

    def test_superscript_subscript_and_combined_scripts(self) -> None:
        cases = [
            (r"x^2", "<msup"),
            (r"x_1", "<msub"),
            (r"x_i", "<msub"),
            (r"x_1^2", "<msubsup"),
            (r"x^2_1", "<msubsup"),
        ]
        for latex, fragment in cases:
            for _name, component in _math_components():
                with _render(component, {"latex": latex, "display": False}) as result:
                    assert fragment in result.to_html(), latex

    def test_greek_letters_render_unicode_symbols(self) -> None:
        latex = r"\alpha \beta \gamma \delta \epsilon \Gamma \Delta \theta \lambda \mu \pi \sigma \phi \omega \Omega"
        expected = [
            "\u03b1",
            "\u03b2",
            "\u03b3",
            "\u03b4",
            "\u03b5",
            "\u0393",
            "\u0394",
            "\u03b8",
            "\u03bb",
            "\u03bc",
            "\u03c0",
            "\u03c3",
            "\u03c6",
            "\u03c9",
            "\u03a9",
        ]
        for _name, component in _math_components():
            with _render(component, {"latex": latex, "display": False}) as result:
                html_text = result.to_html()
                for symbol in expected:
                    assert symbol in html_text, symbol

    def test_large_operators_sum_int_prod_render(self) -> None:
        latex = r"\sum_{i=1}^{n} i \prod_{j=1}^{m} j \int_0^1 f(x) dx"
        for _name, component in _math_components():
            with _render(component, {"latex": latex, "display": False}) as result:
                html_text = result.to_html()
                assert "∑" in html_text
                assert "∏" in html_text
                assert "∫" in html_text
                assert "<msubsup" in html_text

    def test_matrices_matrix_pmatrix_bmatrix_render_mtable(self) -> None:
        cases = [
            (r"\begin{matrix} a & b \\ c & d \end{matrix}", ()),
            (r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}", ("(", ")")),
            (r"\begin{bmatrix} a & b \\ c & d \end{bmatrix}", ("[", "]")),
        ]
        for latex, delimiters in cases:
            for _name, component in _math_components():
                with _render(component, {"latex": latex, "display": False}) as result:
                    html_text = result.to_html()
                    assert "<mtable" in html_text, latex
                    assert result.query_selector("mtable") is not None
                    cells = [getattr(cell, "textContent", "") for cell in result.query_selector_all("mtd")]
                    assert cells == ["a", "b", "c", "d"], latex
                    for delimiter in delimiters:
                        assert delimiter in html_text, latex

    def test_left_right_delimiters_are_preserved(self) -> None:
        cases = [
            (r"\left( \frac{x}{y} \right)", ("(", ")")),
            (r"\left[ x + y \right]", ("[", "]")),
            (r"\left\{ x \right\}", ("{", "}")),
            (r"\left| x \right|", ("|",)),
        ]
        for latex, delimiters in cases:
            for _name, component in _math_components():
                with _render(component, {"latex": latex, "display": False}) as result:
                    html_text = result.to_html()
                    for delimiter in delimiters:
                        assert delimiter in html_text, latex
        for _name, component in _math_components():
            with _render(component, {"latex": r"\left( \frac{x}{y} \right)", "display": False}) as result:
                assert "<mfrac" in result.to_html()

    def test_text_and_mathbf_render(self) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": r"\text{hello world} + \mathbf{A}", "display": False}) as result:
                html_text = result.to_html()
                assert "hello world" in html_text
                assert "<mtext" in html_text
                assert "bold" in html_text.lower()
                assert "A" in html_text

    def test_inequality_is_xml_escaped(self) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": "x < y", "display": False}) as result:
                html_text = result.to_html()
                assert "&lt;" in html_text
                assert "x < y" not in html_text
                assert result.query_selector("y") is None
                _assert_no_raw_html_or_dangerous_attributes(html_text, result)

    def test_deeply_nested_braces_fall_back_to_source_text(self) -> None:
        payload = "{" * 40 + "x" + "}" * 40
        nested_frac = r"\frac{" * 20 + "x" + "}" * 20
        for latex in (payload, nested_frac):
            for _name, component in _math_components():
                with _render(component, {"latex": latex, "display": False}) as result:
                    html_text = result.to_html()
                    _assert_escaped_fallback(html_text, latex)
                    _assert_no_raw_html_or_dangerous_attributes(html_text, result)

    @pytest.mark.parametrize(
        "latex",
        [r"\frac{x}", r"\frac{x}{", r"\sqrt[", r"x^{", r"\begin{matrix} a & b", r"\frac{{x}{y}"],
    )
    def test_malformed_latex_falls_back_to_escaped_source(self, latex: str) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": latex, "display": False}) as result:
                html_text = result.to_html()
                _assert_escaped_fallback(html_text, latex)
                _assert_no_raw_html_or_dangerous_attributes(html_text, result)

    @pytest.mark.parametrize(
        "payload",
        [
            "<script>alert(1)</script>",
            "<img src=x onerror=alert(1)>",
            "<svg onload=alert(1)>",
            '<a href="javascript:alert(1)">click</a>',
        ],
    )
    def test_raw_html_is_escaped_fallback_with_zero_raw_html(self, payload: str) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": payload, "display": False}) as result:
                html_text = result.to_html()
                _assert_escaped_fallback(html_text, payload)
                assert "&lt;" in html_text
                _assert_no_raw_html_or_dangerous_attributes(html_text, result)

    @pytest.mark.parametrize(
        "latex",
        [
            r"\href{javascript:alert(1)}{x}",
            r"\href{https://example.com}{x}",
            r"\url{data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==}",
            r"\url{javascript:alert(1)}",
        ],
    )
    def test_forbidden_href_and_url_commands_fall_back_without_href(self, latex: str) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": latex, "display": False}) as result:
                html_text = result.to_html()
                _assert_escaped_fallback(html_text, latex)
                assert result.query_selector("a") is None
                _assert_no_raw_html_or_dangerous_attributes(html_text, result)

    @pytest.mark.parametrize(
        "latex",
        [
            "javascript:alert(1)",
            "JaVaScRiPt:alert(1)",
            "  javascript:alert(1)",
            "java\tscript:alert(1)",
            "data:text/html,<script>alert(1)</script>",
            "vbscript:msgbox(1)",
            " VbScRiPt:msgbox(1)",
            "\x01javascript:alert(1)",
        ],
    )
    def test_dangerous_schemes_emit_zero_raw_html_or_scheme_attributes(self, latex: str) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": latex, "display": False}) as result:
                html_text = result.to_html()
                _assert_no_raw_html_or_dangerous_attributes(html_text, result)

    def test_reactive_signal_latex_updates(self) -> None:
        for _name, component in _math_components():
            latex_sig: Signal[str] = Signal(r"\frac{x}{y}")
            with _render(component, {"latex": latex_sig, "display": False}) as result:
                assert "<mfrac" in result.to_html()
                latex_sig.value = r"\sqrt{z}"
                _drain(result)
                updated = result.to_html()
                assert "<msqrt" in updated
                assert "<mfrac" not in updated

    def test_reactive_signal_display_updates(self) -> None:
        for _name, component in _math_components():
            display_sig: Signal[bool] = Signal(False)
            with _render(component, {"latex": "x + y", "display": display_sig}) as result:
                math_node = result.query_selector("math")
                assert math_node is not None
                assert math_node.getAttribute("display") == "inline"
                display_sig.value = True
                _drain(result)
                updated_node = result.query_selector("math")
                assert updated_node is not None
                assert updated_node.getAttribute("display") == "block"
                assert 'display="block"' in result.to_html()

    def test_cls_appends_after_framework_and_themed_defaults(self) -> None:
        for name, component in _math_components():
            with _render(component, {"latex": "x + y", "display": False, "cls": "user-math-cls"}) as result:
                host_node = _find_by_class_fragment(result.body_node, "user-math-cls")
                classes = _classes(host_node)
                assert classes[-1] == "user-math-cls"
                assert "webcompy-headless-math" in classes
                assert classes.index("webcompy-headless-math") < classes.index("user-math-cls")
                if name == "themed":
                    assert "webcompy-math" in classes
                    assert classes.index("webcompy-math") < classes.index("user-math-cls")
                math_node = result.query_selector("math")
                assert math_node is not None
                assert "user-math-cls" not in _classes(math_node)
            with _render(
                component,
                {"latex": "x + y", "display": False, "cls": ["user-a", {"user-b": True, "user-c": False}]},
            ) as result:
                host_node = _find_by_class_fragment(result.body_node, "user-a")
                classes = _classes(host_node)
                assert classes[-2:] == ["user-a", "user-b"]

    def test_cls_fallback_appends_after_fallback_defaults(self) -> None:
        for _name, component in _math_components():
            with _render(
                component,
                {"latex": r"\frac{x}", "display": False, "cls_fallback": "user-math-fallback-cls"},
            ) as result:
                html_text = result.to_html()
                _assert_escaped_fallback(html_text, r"\frac{x}")
                fallback_node = _find_by_class_fragment(result.body_node, "user-math-fallback-cls")
                classes = _classes(fallback_node)
                assert classes[-1] == "user-math-fallback-cls"
                assert classes[0].startswith("webcompy-")
                assert classes.index(classes[0]) < classes.index("user-math-fallback-cls")

    @pytest.mark.parametrize("legacy_key", ["class_name", "class_fallback", "class_legacy"])
    def test_legacy_class_props_raise_type_error(self, legacy_key: str) -> None:
        for _name, component in _math_components():
            props = {"latex": "x + y", "display": False, legacy_key: "legacy"}
            with pytest.raises(TypeError, match=re.escape(legacy_key)), _render(component, props):
                pass


@pytest.mark.spec("TEST-UISCI-003")
class TestMathRendererDIAndLazyLoading:
    """Lazy webcompy.ui.math loading and MathRenderer DI override/default."""

    def test_subprocess_importing_webcompy_and_ui_does_not_load_math_until_accessed(self) -> None:
        script_math_access = "\n".join(
            [
                "import json, sys",
                "import webcompy",
                "import webcompy.ui",
                "before = any(n == 'webcompy.ui.math' or n.startswith('webcompy.ui.math.') for n in sys.modules)",
                "mod = webcompy.ui.math",
                "after = 'webcompy.ui.math' in sys.modules",
                "print(json.dumps({'before': before, 'after': after, 'mod_name': mod.__name__, 'has_key': hasattr(mod, 'MATH_RENDERER_KEY')}))",
            ]
        )
        proc = subprocess.run(
            [sys.executable, "-c", script_math_access],
            cwd=str(_REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        assert proc.returncode == 0, proc.stderr
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        assert data["before"] is False
        assert data["after"] is True
        assert data["mod_name"] == "webcompy.ui.math"
        assert data["has_key"] is True

        script_key_access = "\n".join(
            [
                "import json, sys",
                "import webcompy.ui as ui",
                "before = any(n == 'webcompy.ui.math' or n.startswith('webcompy.ui.math.') for n in sys.modules)",
                "key = ui.MATH_RENDERER_KEY",
                "after = 'webcompy.ui.math' in sys.modules",
                "import webcompy.ui.components as components",
                "import webcompy.ui.headless as headless",
                "print(json.dumps({'before': before, 'after': after, 'key_name': key.name, 'same_key': key is headless.MATH_RENDERER_KEY is components.MATH_RENDERER_KEY, 'same_renderer': ui.MathRenderer is headless.MathRenderer is components.MathRenderer}))",
            ]
        )
        proc_key = subprocess.run(
            [sys.executable, "-c", script_key_access],
            cwd=str(_REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        assert proc_key.returncode == 0, proc_key.stderr
        key_data = json.loads(proc_key.stdout.strip().splitlines()[-1])
        assert key_data["before"] is False
        assert key_data["after"] is True
        assert key_data["key_name"] == "webcompy.ui.math.renderer"
        assert key_data["same_key"] is True
        assert key_data["same_renderer"] is True

    def test_math_renderer_key_and_protocol_identity(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        assert isinstance(MATH_RENDERER_KEY, InjectKey)
        assert MATH_RENDERER_KEY.name == "webcompy.ui.math.renderer"
        assert ui_ns.MATH_RENDERER_KEY is MATH_RENDERER_KEY
        assert headless_ns.MATH_RENDERER_KEY is MATH_RENDERER_KEY
        assert components_ns.MATH_RENDERER_KEY is MATH_RENDERER_KEY
        assert ui_ns.MathRenderer is MathRenderer
        assert headless_ns.MathRenderer is MathRenderer
        assert components_ns.MathRenderer is MathRenderer
        assert isinstance(_RecordingRenderer(), MathRenderer)
        assert not isinstance(object(), MathRenderer)

    def test_custom_renderer_via_di_scope_is_invoked_and_mounted(self) -> None:
        for _name, component in _math_components():
            renderer = _RecordingRenderer()
            parent_scope = DIScope({MATH_RENDERER_KEY: renderer})
            with _render(
                component,
                {"latex": "E = mc^2", "display": False},
                parent_scope=parent_scope,
            ) as result:
                html_text = result.to_html()
                assert renderer.calls == [("E = mc^2", False)]
                assert "custom:E = mc^2:False" in html_text
                custom_node = _find_by_class_fragment(result.body_node, "custom-math-output")
                assert getattr(custom_node, "textContent", "") == "custom:E = mc^2:False"

            block_renderer = _RecordingRenderer()
            block_scope = DIScope({MATH_RENDERER_KEY: block_renderer})
            with _render(
                component,
                {"latex": "x^2", "display": True},
                parent_scope=block_scope,
            ) as result:
                assert block_renderer.calls == [("x^2", True)]
                assert "custom:x^2:True" in result.to_html()

    def test_default_renderer_runs_when_no_di_override(self) -> None:
        for _name, component in _math_components():
            with _render(component, {"latex": "E = mc^2", "display": False}) as result:
                html_text = result.to_html()
                assert result.query_selector("math") is not None
                assert "<msup" in html_text
                assert "E" in html_text

    def test_three_namespace_identity_and_custom_element_names(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        assert ui_ns.Math is components_ns.Math
        assert ui_ns.Math is not headless_ns.Math
        assert headless_ns.Math.custom_element_name == "headless-math"
        assert components_ns.Math.custom_element_name == "webcompy-math"
        assert ui_ns.Math.custom_element_name == "webcompy-math"
        assert ui_ns.MathProps is components_ns.MathProps
        assert ui_ns.MathProps is not headless_ns.MathProps
        for namespace in (ui_ns, components_ns, headless_ns):
            assert "Math" in namespace.__all__
            assert "MathProps" in namespace.__all__
            assert "MathRenderer" in namespace.__all__
            assert "MATH_RENDERER_KEY" in namespace.__all__
        assert "math" in ui_ns.__all__

        from webcompy.ui.components._math import ThemedMathProps

        assert ui_ns.MathProps is ThemedMathProps
        assert components_ns.MathProps is ThemedMathProps

    def test_reactive_math_renders_once_per_update_and_omits_math_version(self) -> None:
        from webcompy.ui import MATH_RENDERER_KEY, Math

        renderer = _RecordingRenderer()
        scope = DIScope()
        scope.provide(MATH_RENDERER_KEY, renderer)
        latex_sig: Signal[str] = Signal("x^2")
        with _render(Math, {"latex": latex_sig, "display": False}, parent_scope=scope) as result:
            assert len(renderer.calls) == 1
            assert "math-version" not in result.to_html()
            latex_sig.value = "y^2"
            _drain(result)
            assert len(renderer.calls) == 2
        scope.dispose()

    def test_text_with_on_word_before_equals_does_not_false_positive_fallback(self) -> None:
        from webcompy.ui import Math

        with _render(Math, {"latex": r"\text{only = 1}", "display": False}) as result:
            assert result.query_selector("math") is not None
            assert result.query_selector("mtext") is not None

    def test_text_metadata_colon_and_mathbf_descendant_mathvariant(self) -> None:
        from webcompy.ui import Math

        with _render(Math, {"latex": r"\text{metadata: 1}", "display": False}) as result:
            assert result.query_selector("math") is not None
            assert "metadata: 1" in (result.body_node.textContent or "")
        with _render(Math, {"latex": r"\mathbf{x^2}", "display": False}) as result:
            msup = result.query_selector("msup")
            mi = result.query_selector("mi")
            assert msup is not None
            assert msup.getAttribute("mathvariant") is None
            assert mi is not None
            assert mi.getAttribute("mathvariant") == "bold"

    def test_reactive_signal_transitions_between_rendered_and_fallback(self) -> None:
        from webcompy.ui import Math

        latex_sig: Signal[str] = Signal(r"E = mc^2")
        with _render(Math, {"latex": latex_sig, "display": True}) as result:
            root = _find_by_class_fragment(result.body_node, "webcompy-math")
            assert root.getAttribute("data-state") == "rendered"
            assert result.query_selector("math") is not None

            latex_sig.value = r"\frac{1}{2"
            _drain(result)
            assert root.getAttribute("data-state") == "fallback"
            assert r"\frac{1}{2" in (result.body_node.textContent or "")

            latex_sig.value = r"E = mc^2"
            _drain(result)
            assert root.getAttribute("data-state") == "rendered"
            assert result.query_selector("math") is not None
