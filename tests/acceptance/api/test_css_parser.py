from __future__ import annotations

import pytest

from webcompy.exception import WebComPyException
from webcompy.template import css_text


class TestBasicSelectors:
    @pytest.mark.spec("TEST-TMPL-030")
    def test_class_selector(self):
        assert css_text(".btn { color: red; }") == {".btn": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_id_selector(self):
        assert css_text("#app { color: red; }") == {"#app": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_element_selector(self):
        assert css_text("div { color: red; }") == {"div": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_universal_selector(self):
        assert css_text("* { box-sizing: border-box; }") == {"*": {"box-sizing": "border-box"}}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_empty_body(self):
        assert css_text(".btn {}") == {".btn": {}}

    @pytest.mark.spec("TEST-TMPL-001")
    def test_multiple_top_level_rules(self):
        assert css_text(".a { color: red; } .b { color: blue; }") == {".a": {"color": "red"}, ".b": {"color": "blue"}}

    @pytest.mark.spec("TEST-SCOPEDCSS-010")
    def test_selector_with_attribute_brackets(self):
        assert css_text("input[type='text'] { color: red; }") == {"input[type='text']": {"color": "red"}}


class TestCombinatorSelectors:
    @pytest.mark.spec("TEST-TMPL-030")
    def test_descendant_combinator(self):
        assert css_text(".a .b { color: red; }") == {".a .b": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-002")
    def test_child_combinator(self):
        assert css_text(".a > .b { color: red; }") == {".a > .b": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-004")
    def test_adjacent_sibling_combinator(self):
        assert css_text(".a + .b { color: red; }") == {".a + .b": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-004")
    def test_general_sibling_combinator(self):
        assert css_text(".a ~ .b { color: red; }") == {".a ~ .b": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-009")
    def test_multi_step_combinator_chain(self):
        assert css_text(".a > .b ~ .c { color: red; }") == {".a > .b ~ .c": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_combinator_with_pseudo(self):
        assert css_text(".a:hover > .b { color: red; }") == {".a:hover > .b": {"color": "red"}}


class TestPseudoClasses:
    @pytest.mark.spec("TEST-TMPL-013")
    def test_simple_pseudo(self):
        assert css_text(".x:hover { color: red; }") == {".x:hover": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_focus_pseudo(self):
        assert css_text(".x:focus { color: red; }") == {".x:focus": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_active_pseudo(self):
        assert css_text(".x:active { color: red; }") == {".x:active": {"color": "red"}}

    @pytest.mark.spec("TEST-SCOPEDCSS-009")
    def test_nth_child_functional_pseudo(self):
        assert css_text(".x:nth-child(2) { color: red; }") == {".x:nth-child(2)": {"color": "red"}}

    @pytest.mark.spec("TEST-SCOPEDCSS-009")
    def test_nth_child_with_keyword(self):
        assert css_text(".x:nth-child(odd) { color: red; }") == {".x:nth-child(odd)": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_nth_of_type_functional_pseudo(self):
        assert css_text(".x:nth-of-type(2n+1) { color: red; }") == {".x:nth-of-type(2n+1)": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-002")
    def test_not_with_simple_selector(self):
        assert css_text(".x:not(.y) { color: red; }") == {".x:not(.y)": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-002")
    def test_not_with_nested_parens_colon(self):
        assert css_text(".x:not(.y:disabled) { color: red; }") == {".x:not(.y:disabled)": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-002")
    def test_not_with_deeply_nested_parens(self):
        assert css_text(".x:not(.y:not(.z:hover)) { color: red; }") == {".x:not(.y:not(.z:hover))": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_lang_pseudo(self):
        assert css_text(".x:lang(en) { color: red; }") == {".x:lang(en)": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_pseudo_at_top_level(self):
        assert css_text(":root { color: red; }") == {":root": {"color": "red"}}


class TestPseudoElements:
    @pytest.mark.spec("TEST-TMPL-015")
    def test_double_colon_before(self):
        assert css_text(".x::before { content: 'a'; }") == {".x::before": {"content": "'a'"}}

    @pytest.mark.spec("TEST-TMPL-014")
    def test_double_colon_after(self):
        assert css_text(".x::after { content: 'b'; }") == {".x::after": {"content": "'b'"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_placeholder_pseudo_element(self):
        assert css_text(".x::placeholder { color: gray; }") == {".x::placeholder": {"color": "gray"}}

    @pytest.mark.spec("TEST-TMPL-024")
    def test_selection_pseudo_element(self):
        assert css_text(".x::selection { color: red; }") == {".x::selection": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_pseudo_element_with_value_preserved(self):
        assert css_text(".x::before { content: 'hello'; display: block; }") == {
            ".x::before": {"content": "'hello'", "display": "block"}
        }


class TestAtRules:
    @pytest.mark.spec("TEST-TMPL-030")
    def test_media_at_rule(self):
        assert css_text("@media (max-width: 768px) { .btn { font-size: 12px; } }") == {
            "@media (max-width: 768px)": {".btn": {"font-size": "12px"}}
        }

    @pytest.mark.spec("TEST-TMPL-001")
    def test_media_with_and_clause(self):
        assert css_text("@media (min-width: 600px) and (max-width: 1200px) { .x { color: red; } }") == {
            "@media (min-width: 600px) and (max-width: 1200px)": {".x": {"color": "red"}}
        }

    @pytest.mark.spec("TEST-SCOPEDCSS-010")
    def test_supports_at_rule(self):
        assert css_text("@supports (display: grid) { .btn { display: grid; } }") == {
            "@supports (display: grid)": {".btn": {"display": "grid"}}
        }

    @pytest.mark.spec("TEST-TMPL-030")
    def test_container_at_rule(self):
        assert css_text("@container (min-width: 400px) { .card { display: grid; } }") == {
            "@container (min-width: 400px)": {".card": {"display": "grid"}}
        }

    @pytest.mark.spec("TEST-TMPL-002")
    def test_at_rule_paren_colon_not_split(self):
        assert css_text("@media (max-width: 768px) { .btn { color: red; } }")["@media (max-width: 768px)"][".btn"] == {
            "color": "red"
        }


class TestKeyframes:
    @pytest.mark.spec("TEST-TMPL-030")
    def test_keyframes_percentage_selectors(self):
        assert css_text("@keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }") == {
            "@keyframes spin": {
                "0%": {"transform": "rotate(0deg)"},
                "100%": {"transform": "rotate(360deg)"},
            }
        }

    @pytest.mark.spec("TEST-TMPL-019")
    def test_keyframes_from_to_keywords(self):
        assert css_text("@keyframes fade { from { opacity: 0; } to { opacity: 1; } }") == {
            "@keyframes fade": {
                "from": {"opacity": "0"},
                "to": {"opacity": "1"},
            }
        }

    @pytest.mark.spec("TEST-TMPL-010")
    def test_keyframes_mixed_percentages_and_keywords(self):
        assert css_text("@keyframes mix { from { opacity: 0; } 50% { opacity: 0.5; } to { opacity: 1; } }") == {
            "@keyframes mix": {
                "from": {"opacity": "0"},
                "50%": {"opacity": "0.5"},
                "to": {"opacity": "1"},
            }
        }

    @pytest.mark.spec("TEST-TMPL-001")
    def test_keyframes_with_multiple_properties_in_step(self):
        assert css_text("@keyframes slide { from { left: 0; opacity: 0; } to { left: 100px; opacity: 1; } }") == {
            "@keyframes slide": {
                "from": {"left": "0", "opacity": "0"},
                "to": {"left": "100px", "opacity": "1"},
            }
        }


class TestNestedAtRules:
    @pytest.mark.spec("TEST-TMPL-019")
    def test_at_rule_inside_at_rule(self):
        assert css_text("@media (max-width: 768px) { @supports (display: grid) { .btn { display: grid; } } }") == {
            "@media (max-width: 768px)": {"@supports (display: grid)": {".btn": {"display": "grid"}}}
        }

    @pytest.mark.spec("TEST-TMPL-012")
    def test_double_nested_at_rules(self):
        assert css_text(
            "@media (max-width: 768px) { "
            "@supports (display: grid) { "
            "@container (min-width: 400px) { .card { display: grid; } } } }"
        ) == {
            "@media (max-width: 768px)": {
                "@supports (display: grid)": {"@container (min-width: 400px)": {".card": {"display": "grid"}}}
            }
        }


class TestMixedDeclarationsAndRules:
    @pytest.mark.spec("TEST-TMPL-030")
    def test_declaration_then_nested_rule(self):
        assert css_text(".btn { color: red; :hover { background: blue; } }") == {
            ".btn": {
                "color": "red",
                ":hover": {"background": "blue"},
            }
        }

    @pytest.mark.spec("TEST-TMPL-030")
    def test_nested_rule_then_declaration(self):
        assert css_text(".btn { :hover { background: blue; } font-size: 14px; }") == {
            ".btn": {
                ":hover": {"background": "blue"},
                "font-size": "14px",
            }
        }

    @pytest.mark.spec("TEST-TMPL-012")
    def test_interleaved_declarations_and_nested_rules(self):
        assert css_text(".btn { color: red; :hover { color: green; } font-size: 14px; :focus { outline: none; } }") == {
            ".btn": {
                "color": "red",
                ":hover": {"color": "green"},
                "font-size": "14px",
                ":focus": {"outline": "none"},
            }
        }

    @pytest.mark.spec("TEST-TMPL-025")
    def test_declaration_after_nested_block(self):
        assert css_text(".btn { :hover { background: blue; } color: red; }") == {
            ".btn": {
                ":hover": {"background": "blue"},
                "color": "red",
            }
        }


class TestComments:
    @pytest.mark.spec("TEST-TMPL-015")
    def test_comment_before_rule(self):
        assert css_text("/* comment */ .btn { color: red; }") == {".btn": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-059")
    def test_multiline_block_comment(self):
        assert css_text("/* line one\nline two\nline three */ .btn { color: red; }") == {".btn": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_inline_comment_between_selector_and_brace(self):
        assert css_text(".btn /* inline */ { color: red; }") == {".btn": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-059")
    def test_inline_comment_inside_block(self):
        assert css_text(".btn { color: red; /* note */ font-size: 14px; }") == {
            ".btn": {"color": "red", "font-size": "14px"}
        }

    @pytest.mark.spec("TEST-TMPL-004")
    def test_comment_in_property_position_dropped(self):
        assert css_text(".btn { /* skip me */ }") == {".btn": {}}

    @pytest.mark.spec("TEST-TMPL-059")
    def test_comment_only_input(self):
        assert css_text("/* only a comment */") == {}


class TestMultiValueProperties:
    @pytest.mark.spec("TEST-SCOPEDCSS-003")
    def test_font_family_three_values(self):
        assert css_text(".x { font-family: a, b, c; }") == {".x": {"font-family": "a, b, c"}}

    @pytest.mark.spec("TEST-TMPL-013")
    def test_transform_function_chain(self):
        assert css_text(".x { transform: rotate(45deg) scale(1.5); }") == {
            ".x": {"transform": "rotate(45deg) scale(1.5)"}
        }

    @pytest.mark.spec("TEST-TMPL-001")
    def test_linear_gradient_with_commas_in_parens(self):
        assert css_text(".x { background: linear-gradient(red, blue); }") == {
            ".x": {"background": "linear-gradient(red, blue)"}
        }

    @pytest.mark.spec("TEST-TMPL-012")
    def test_complex_value_with_nested_parens(self):
        assert css_text(".x { background: calc((100% - 20px) / 2); }") == {
            ".x": {"background": "calc((100% - 20px) / 2)"}
        }

    @pytest.mark.spec("TEST-TMPL-003")
    def test_url_function_value(self):
        assert css_text(".x { background-image: url('/img.png'); }") == {".x": {"background-image": "url('/img.png')"}}

    @pytest.mark.spec("TEST-TMPL-002")
    def test_trailing_semicolon_stripped(self):
        assert css_text(".x { color: red; }") == {".x": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-002")
    def test_no_trailing_semicolon(self):
        assert css_text(".x { color: red }") == {".x": {"color": "red"}}


class TestCSSVariables:
    @pytest.mark.spec("TEST-TMPL-013")
    def test_custom_property_simple(self):
        assert css_text(".x { --custom: value; }") == {".x": {"--custom": "value"}}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_custom_property_color_value(self):
        assert css_text(".x { --my-color: #fff; }") == {".x": {"--my-color": "#fff"}}

    @pytest.mark.spec("TEST-TMPL-051")
    def test_custom_property_with_dashes(self):
        assert css_text(".x { --my-long-prop: 10px; }") == {".x": {"--my-long-prop": "10px"}}

    @pytest.mark.spec("TEST-TMPL-051")
    def test_custom_property_used_along_regular_properties(self):
        assert css_text(".x { color: red; --accent: blue; background: white; }") == {
            ".x": {
                "color": "red",
                "--accent": "blue",
                "background": "white",
            }
        }

    @pytest.mark.spec("TEST-TMPL-003")
    def test_custom_property_with_complex_value(self):
        assert css_text(".x { --shadow: 0 4px 6px rgba(0, 0, 0, 0.1); }") == {
            ".x": {"--shadow": "0 4px 6px rgba(0, 0, 0, 0.1)"}
        }


class TestParenthesisAwareColons:
    @pytest.mark.spec("TEST-TMPL-030")
    def test_inner_colon_in_at_rule_does_not_split_key(self):
        result = css_text("@media (max-width: 768px) { .btn { color: red; } }")
        assert "@media (max-width: 768px)" in result
        assert ":768px" not in result.get("@media (max-width: 768px)", {})

    @pytest.mark.spec("TEST-TMPL-015")
    def test_inner_colon_in_functional_pseudo_preserved(self):
        result = css_text(".x:not(.y:disabled) { color: red; }")
        assert ".x:not(.y:disabled)" in result

    @pytest.mark.spec("TEST-TMPL-027")
    def test_inner_colon_with_multiple_nested_parens(self):
        result = css_text(".x:not(.y:not(.z:checked:hover)) { color: red; }")
        assert ".x:not(.y:not(.z:checked:hover))" in result


class TestMiscEdgeCases:
    @pytest.mark.spec("TEST-TMPL-003")
    def test_empty_input(self):
        assert css_text("") == {}

    @pytest.mark.spec("TEST-TMPL-001")
    def test_whitespace_only_input(self):
        assert css_text("   \n\t  ") == {}

    @pytest.mark.spec("TEST-TMPL-015")
    def test_dedent_applied_before_parsing(self):
        indented = """
            .btn {
                color: red;
            }
        """
        assert css_text(indented) == {".btn": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-009")
    def test_multiline_body_preserved(self):
        assert css_text(".btn {\n  color: red;\n  font-size: 14px;\n}") == {
            ".btn": {"color": "red", "font-size": "14px"}
        }

    @pytest.mark.spec("TEST-TMPL-015")
    def test_property_with_special_chars_preserved(self):
        assert css_text(".x { content: 'a > b < c & d'; }") == {".x": {"content": "'a > b < c & d'"}}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_property_with_unicode_value(self):
        assert css_text(".x { content: 'こんにちは'; }") == {".x": {"content": "'こんにちは'"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_selector_with_leading_combinator_preserved(self):
        assert css_text("@media (max-width: 768px) { > li { color: blue; } }") == {
            "@media (max-width: 768px)": {"> li": {"color": "blue"}}
        }

    @pytest.mark.spec("TEST-TMPL-030")
    def test_double_colon_pseudo_at_top_level(self):
        assert css_text("::before { color: red; }") == {"::before": {"color": "red"}}


class TestErrorHandling:
    @pytest.mark.spec("TEST-TMPL-006")
    def test_unbalanced_braces_missing_close_raises_webcompy_exception(self):
        with pytest.raises(WebComPyException, match="Unbalanced"):
            css_text(".x { color: red;")

    @pytest.mark.spec("TEST-TMPL-025")
    def test_unbalanced_nested_braces_raises_webcompy_exception(self):
        with pytest.raises(WebComPyException, match="Unbalanced"):
            css_text(".x { :hover { color: red; }")

    @pytest.mark.spec("TEST-SCOPEDCSS-006")
    def test_unbalanced_at_rule_braces_raises_webcompy_exception(self):
        with pytest.raises(WebComPyException, match="Unbalanced"):
            css_text("@media (max-width: 768px) { .btn { color: red; }")

    @pytest.mark.spec("TEST-TMPL-012")
    def test_extra_close_brace_silently_consumed(self):
        assert css_text(".x { color: red; }}") == {".x": {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-012")
    def test_lone_close_brace_at_top_silently_consumed(self):
        assert css_text("}") == {}


class TestStringAndBracketAwareness:
    @pytest.mark.spec("TEST-TMPL-003")
    def test_attribute_value_with_semicolon(self):
        assert css_text('[data-x="a;b"] { color: red; }') == {'[data-x="a;b"]': {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-012")
    def test_attribute_value_with_open_brace(self):
        assert css_text('[data-x="a{b"] { color: red; }') == {'[data-x="a{b"]': {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-012")
    def test_attribute_value_with_close_brace(self):
        assert css_text('[data-x="a}b"] { color: red; }') == {'[data-x="a}b"]': {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_attribute_value_with_comma(self):
        assert css_text('[data-x="a,b"] { color: red; }') == {'[data-x="a,b"]': {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-012")
    def test_content_with_open_brace_in_string(self):
        assert css_text(r".x { content: '{'; }") == {".x": {"content": "'{'"}}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_content_with_semicolon_in_string(self):
        assert css_text(r".x { content: ';'; }") == {".x": {"content": "';'"}}

    @pytest.mark.spec("TEST-TMPL-012")
    def test_content_with_close_brace_in_string(self):
        assert css_text(r".x { content: '}'; }") == {".x": {"content": "'}'"}}

    @pytest.mark.spec("TEST-TMPL-015")
    def test_comment_inside_string_preserved(self):
        assert css_text(r".x { content: '/* not a comment */'; }") == {".x": {"content": "'/* not a comment */'"}}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_double_quote_string(self):
        assert css_text(r'.x { content: "/* not a comment */"; }') == {".x": {"content": '"/* not a comment */"'}}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_attribute_value_with_at_rule_media_inside_string(self):
        assert css_text(r'.x[data-x="@media"] { color: red; }') == {'.x[data-x="@media"]': {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-012")
    def test_unbalanced_brace_in_string_does_not_trigger_error(self):
        assert css_text(r".x { content: 'unbalanced { here'; }") == {".x": {"content": "'unbalanced { here'"}}

    @pytest.mark.spec("TEST-TMPL-016")
    def test_real_unbalanced_brace_still_raises(self):
        with pytest.raises(WebComPyException, match="Unbalanced"):
            css_text(".x { color: red")

    @pytest.mark.spec("TEST-TMPL-002")
    def test_comment_in_string_does_not_split_declarations(self):
        result = css_text(r'.x { content: "a; b"; color: red; }')
        assert result == {".x": {"content": '"a; b"', "color": "red"}}


class TestParserEdgeCases:
    @pytest.mark.spec("TEST-TMPL-030")
    def test_comments_between_tokens_are_stripped(self):
        assert css_text(".a /* c */ { color: /* in */ red; margin: 0; }") == {".a": {"color": "red", "margin": "0"}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_comment_markers_inside_strings_are_preserved(self):
        assert css_text(r'.a { content: "/* not a comment */"; }') == {".a": {"content": '"/* not a comment */"'}}

    @pytest.mark.spec("TEST-TMPL-030")
    def test_escaped_quote_inside_string_does_not_end_string(self):
        assert css_text(r'.a { content: "a\"b /* still string */"; color: red; }') == {
            ".a": {"content": r'"a\"b /* still string */"', "color": "red"}
        }

    @pytest.mark.spec("TEST-TMPL-030")
    def test_string_with_semicolons_colons_and_braces_is_one_value(self):
        assert css_text(r'.a { content: "a;b{c:d}"; color: blue; }') == {
            ".a": {"content": '"a;b{c:d}"', "color": "blue"}
        }

    @pytest.mark.spec("TEST-TMPL-030")
    def test_url_value_with_colon_and_semicolon_params(self):
        assert css_text(".a { background: url(data:image/svg+xml;utf8,<svg>); color: red; }") == {
            ".a": {"background": "url(data:image/svg+xml;utf8,<svg>)", "color": "red"}
        }

    @pytest.mark.spec("TEST-TMPL-030")
    def test_selector_with_colon_inside_attribute_string(self):
        assert css_text('input[data-x="a:b"] { color: red; }') == {'input[data-x="a:b"]': {"color": "red"}}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_nested_rules_and_media_queries(self):
        result = css_text(".a { color: red; .b { color: blue; } } @media (min-width: 600px) { .c { color: green; } }")
        assert result[".a"]["color"] == "red"
        assert result[".a"][".b"] == {"color": "blue"}
        assert result["@media (min-width: 600px)"][".c"] == {"color": "green"}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_trailing_declaration_without_semicolon_and_garbage_segments(self):
        assert css_text(".a { garbage; color: red }") == {".a": {"color": "red"}}
        assert css_text(".a { color: red;; margin: 0 }") == {".a": {"color": "red", "margin": "0"}}

    @pytest.mark.spec("TEST-TMPL-003")
    def test_duplicate_property_last_wins(self):
        assert css_text(".a { color: red; color: blue; }") == {".a": {"color": "blue"}}

    @pytest.mark.spec("TEST-TMPL-016")
    def test_closing_brace_inside_string_does_not_close_block(self):
        assert css_text(r'.a { content: "}"; color: red; }') == {".a": {"content": '"}"', "color": "red"}}

    @pytest.mark.spec("TEST-TMPL-016")
    def test_unterminated_string_leaves_block_unbalanced(self):
        with pytest.raises(WebComPyException, match="Unbalanced"):
            css_text(r'.a { content: "oops; color: red; }')
