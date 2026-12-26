from __future__ import annotations

from contextlib import contextmanager
from typing import Any, cast

from webcompy.components import define_component
from webcompy.components._component import HeadPropsStore
from webcompy.components._generator import ComponentGenerator, ComponentStore
from webcompy.di import _pending_di_parent
from webcompy.di._keys import _COMPONENT_STORE_KEY, _HEAD_PROPS_KEY
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.elements.types._element import Element
from webcompy.elements.types._text import NewLine, TextElement
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.template import render_template
from webcompy.template._cache import clear_cache
from webcompy.template._parser import parse_template
from webcompy_testing import FakeBrowserDOMPort, TestRenderer, run_sync


@contextmanager
def _template_scope(store: ComponentStore | None = None):
    clear_cache()
    scope = DIScope()
    port = FakeBrowserDOMPort()
    scope.provide(DOM_PORT_KEY, port)
    scope.provide(_COMPONENT_STORE_KEY, store if store is not None else ComponentStore())
    scope.provide(_HEAD_PROPS_KEY, HeadPropsStore())
    di_token = _active_di_scope.set(scope)
    pending_token = _pending_di_parent.set(scope)
    try:
        yield scope, port
    finally:
        _pending_di_parent.reset(pending_token)
        _active_di_scope.reset(di_token)
        scope.dispose()
        clear_cache()


def test_nested_static_template_skips_eager_children_and_expands_lazily():
    with _template_scope() as (_scope, port):
        el = render_template('<p class="lead">Hello <strong>world</strong> and <code>x</code></p>')
        assert isinstance(el, Element)
        assert el._static_children is not None
        assert el._static_children.single_text is None
        assert el._static_children.subtree_tags == frozenset({"strong", "code"})
        assert el._children_list == []

        parent_dom = port.create_element("div")
        el._parent = cast(
            "Any",
            type(
                "_P",
                (),
                {
                    "_get_node": lambda s: parent_dom,
                    "_get_belonging_component": lambda s: "",
                    "_get_belonging_components": lambda s: (),
                    "_re_index_children": lambda s, r: None,
                },
            )(),
        )
        el._node_idx = 0
        run_sync(el._render())
        assert el._children_list == []
        assert (
            port.render_html(parent_dom)
            == '<div><p class="lead">Hello <strong>world</strong> and <code>x</code></p></div>'
        )

        kids = el._children
        assert len(kids) == 4
        assert isinstance(kids[0], TextElement)
        assert kids[0]._get_text() == "Hello "
        assert isinstance(kids[1], Element)
        assert kids[1]._tag_name == "strong"
        assert kids[1]._mounted is True


def test_single_text_static_element_skips_text_element_and_raw_braces_restore():
    with _template_scope():
        el = render_template("<p>Plain text</p>")
        assert el._static_children is not None
        assert el._static_children.single_text == "Plain text"
        assert el._children_list == []
        assert len(el._children) == 1
        assert isinstance(el._children[0], TextElement)
        assert el._children[0]._get_text() == "Plain text"

        raw_el = render_template("<p>{% raw %}{{ literal }}{% endraw %}</p>")
        assert raw_el._static_children is not None
        assert raw_el._static_children.single_text == "{{ literal }}"


def test_empty_and_void_elements_bypass_static_children_descriptor():
    with _template_scope():
        empty_div = render_template('<div class="spacer"></div>')
        assert empty_div._static_children is None
        hr_wrap = render_template("<div><hr></div>")
        assert hr_wrap._static_children is not None
        kids = hr_wrap._children
        assert len(kids) == 1
        assert isinstance(kids[0], Element)
        assert kids[0]._static_children is None


def test_registered_non_hyphenated_component_inside_subtree_disables_static_collapsing():
    store = ComponentStore()
    with _template_scope(store):
        badge = ComponentGenerator(
            "badge",
            lambda ctx: Element("span", {"class": "badge"}, {}, None, ["ok"]),
            custom_element_name="x-badge",
        )
        assert store.components["badge"] is badge
        root = render_template("<div><badge>New</badge></div>")
        assert root._static_children is None
        assert len(root._children) == 1
        assert root._children[0].__class__.__name__ == "Component"


def test_html5_boundary_constructs_bypass_unsafe_template_batching():
    bare_table_ast = parse_template("<table><tr><td>a</td></tr></table>")
    assert cast("Any", bare_table_ast[0])._static_children is None

    explicit_table_ast = parse_template("<table><tbody><tr><td>a</td></tr></tbody></table>")
    assert cast("Any", explicit_table_ast[0])._static_children is not None

    pre_nl_ast = parse_template("<pre>\ncode</pre>")
    assert cast("Any", pre_nl_ast[0])._static_children is None

    pre_inline_ast = parse_template("<pre><code>code</code></pre>")
    assert cast("Any", pre_inline_ast[0])._static_children is not None

    for tag in ("svg", "math", "template", "noscript", "textarea"):
        ast = parse_template(f"<{tag}><span>inner</span></{tag}>")
        assert cast("Any", ast[0])._static_children is None


def test_scoped_cid_applies_to_descendants_except_br_in_static_subtree():
    @define_component()
    def ScopedComp(context):
        return render_template('<p class="wrap"><b>hi</b><br><input disabled></p>')

    ScopedComp.scoped_style = {".wrap": {"color": "red"}}
    cid = ScopedComp._id
    try:
        with TestRenderer.render(ScopedComp) as res:
            html_out = res.to_html()
            assert f'<b webcompy-cid-{cid}="">hi</b>' in html_out
            assert "<br>" in html_out
            assert f"<br webcompy-cid-{cid}" not in html_out
            assert f'<input disabled="" webcompy-cid-{cid}="">' in html_out
    finally:
        ScopedComp.scoped_style = {}

    with _template_scope():
        el = render_template("<p>a<br>b</p>")
        assert el._static_children is not None
        assert el._static_children.html_scoped_factory is None
        assert el._static_children.render_inner_html("5") == "a<br>b"
        assert isinstance(el._children[1], NewLine)


def test_static_subtree_coalesces_adjacent_text_split_by_comment():
    from webcompy.elements.types._text import TextElement

    with _template_scope():
        el = render_template("<p>alpha<!-- split -->beta</p>")
        assert isinstance(el, Element)
        assert el._static_children is not None
        children = el._children
        assert len(children) == 1
        assert isinstance(children[0], TextElement)
        assert children[0]._get_text() == "alphabeta"
