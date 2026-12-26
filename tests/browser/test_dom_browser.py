"""Real-port DOM manipulation validated against the live document.

Top-level imports must stay CPython-importable: browser-only modules are
imported inside function bodies (CPython-importability invariant).
"""


def test_create_real_div(app, dom_root):
    from webcompy.di import inject
    from webcompy.ports._keys import DOM_PORT_KEY

    port = inject(DOM_PORT_KEY)
    element = port.create_element("div")
    element.setAttribute("data-wc-browser-test", "ok")
    element.textContent = "hello browser tier"
    dom_root.appendChild(element)

    import js

    found = js.document.querySelector("[data-wc-browser-test='ok']")
    assert found is not None
    assert str(found.textContent) == "hello browser tier"


def test_create_text_node_and_query_selector(app, dom_root):
    from webcompy.di import inject
    from webcompy.ports._keys import DOM_PORT_KEY

    port = inject(DOM_PORT_KEY)
    parent = port.create_element("section")
    text = port.create_text_node("nested")
    parent.appendChild(text)
    dom_root.appendChild(parent)

    assert dom_root.querySelector("section") is not None
    assert dom_root.textContent == "nested"


def test_static_element_template_clone_and_single_text(app, dom_root):
    from webcompy.di import inject
    from webcompy.elements import raw as html
    from webcompy.elements.types._element import Element
    from webcompy.elements.types._static import _StaticChildrenSpec, next_static_spec_id
    from webcompy.ports._keys import DOM_PORT_KEY

    port = inject(DOM_PORT_KEY)
    single_spec = _StaticChildrenSpec(
        spec_id=next_static_spec_id(),
        html_unscoped="direct text",
        html_scoped_factory=None,
        single_text="direct text",
        plain_text="direct text",
        subtree_tags=frozenset(),
        materialize_children=lambda: ["direct text"],
    )
    single_node = port._create_static_element("p", {"class": "lead"}, static_spec=single_spec)
    assert single_node is not None
    dom_root.appendChild(single_node)
    assert str(single_node.textContent) == "direct text"
    assert str(single_node.getAttribute("class")) == "lead"

    multi_spec = _StaticChildrenSpec(
        spec_id=next_static_spec_id(),
        html_unscoped="<strong>bold</strong><br><span>end</span>",
        html_scoped_factory=lambda cid: (
            f'<strong webcompy-cid-{cid}="">bold</strong><br><span webcompy-cid-{cid}="">end</span>'
        ),
        single_text=None,
        plain_text="boldend",
        subtree_tags=frozenset({"strong", "span"}),
        materialize_children=lambda: [html.STRONG({}, "bold"), html.SPAN({}, "end")],
    )
    first_node = port._create_static_element("div", {"class": "card"}, static_spec=multi_spec, belonging_component="9")
    second_node = port._create_static_element("div", {"class": "card"}, static_spec=multi_spec, belonging_component="9")
    assert first_node is not None and second_node is not None
    assert first_node is not second_node
    assert (multi_spec.spec_id, "9") in port._static_template_cache
    dom_root.appendChild(first_node)

    strong_el = first_node.querySelector("strong")
    br_el = first_node.querySelector("br")
    assert strong_el is not None and strong_el.hasAttribute("webcompy-cid-9")
    assert br_el is not None and not br_el.hasAttribute("webcompy-cid-9")
    assert str(first_node.getAttribute("class")) == "card"
    assert isinstance(
        Element._with_static_children("div", {}, {}, None, multi_spec),
        Element,
    )


def test_static_subtree_hydration_preserves_dom_identity_without_expanding_children(app, dom_root):
    import js

    from webcompy.elements import raw as html
    from webcompy.elements.types._element import Element
    from webcompy.elements.types._static import _StaticChildrenSpec, next_static_spec_id

    ssr_div = js.document.createElement("div")
    ssr_div.setAttribute("class", "before")
    ssr_span = js.document.createElement("span")
    ssr_span.textContent = "kept"
    ssr_span.__test_marker = "preserved"
    ssr_div.appendChild(ssr_span)
    ssr_div.__webcompy_prerendered_node__ = True
    ssr_span.__webcompy_prerendered_node__ = True
    dom_root.appendChild(ssr_div)

    parent = type(
        "_DomParent",
        (),
        {
            "_get_node": lambda s: dom_root,
            "_get_belonging_component": lambda s: "",
            "_get_belonging_components": lambda s: (),
            "_re_index_children": lambda s, r: None,
        },
    )()

    spec = _StaticChildrenSpec(
        spec_id=next_static_spec_id(),
        html_unscoped="<span>kept</span>",
        html_scoped_factory=None,
        single_text=None,
        plain_text="kept",
        subtree_tags=frozenset({"span"}),
        materialize_children=lambda: [html.SPAN({}, "kept")],
    )
    el = Element._with_static_children("div", {"class": "after"}, {}, None, spec)
    from typing import Any, cast

    cast("Any", el)._parent = parent
    el._node_idx = 0
    el._hydrate_node()

    assert el._mounted is True
    assert el._children_list == []
    assert str(ssr_div.getAttribute("class")) == "after"
    assert ssr_div.firstChild == ssr_span
    assert str(ssr_div.firstChild.__test_marker) == "preserved"


def test_browser_template_static_table_and_entities_round_trip(app, dom_root):
    from webcompy.di import inject
    from webcompy.ports._keys import DOM_PORT_KEY
    from webcompy.template import render_template

    el = render_template("<table><tbody><tr><td><code>x &amp; y</code></td></tr></tbody></table>")
    assert el._static_children is not None

    port = inject(DOM_PORT_KEY)
    node = port._create_static_element(
        el._tag_name,
        {},
        static_spec=el._static_children,
    )
    assert node is not None
    dom_root.appendChild(node)
    assert len(list(node.querySelectorAll("tbody"))) == 1
    code_el = node.querySelector("td > code")
    assert code_el is not None and str(code_el.textContent) == "x & y"
