from __future__ import annotations

from typing import Any, cast

import pytest

from tests.unit.conftest import FakeDOMNode
from webcompy.components import define_component
from webcompy.di._scope import _active_di_scope
from webcompy.elements.types._element import Element
from webcompy.elements.types._text import RawHTMLElement, TextElement
from webcompy.ports._keys import MARKDOWN_PORT_KEY
from webcompy.signal import ReactiveDict, ReactiveList, Signal
from webcompy.template import render_template
from webcompy.template._markdown_default import DefaultMarkdownParser
from webcompy.template._markdown_for import MarkdownForElement
from webcompy_testing import TestRenderer


class TestUnkeyedForRefreshPreservesFollowingSibling:
    def test_following_sibling_preserved_after_append(self):
        items = ReactiveList(["x", "y"])

        @define_component()
        def SiblingPage(context):
            return render_template(
                "<div>{% for item in items %}<b>{{ item }}</b>{% endfor %}<span>tail</span></div>",
                {"items": items},
            )

        with TestRenderer.render(SiblingPage) as result:
            assert [b.textContent for b in result.query_selector_all("b")] == ["x", "y"]
            items.append("z")
            assert [b.textContent for b in result.query_selector_all("b")] == ["x", "y", "z"]
            assert cast("Any", result.query_selector("span")).textContent == "tail"
            div = result.query_selector("div")
            assert div is not None
            assert [c.nodeName for c in div.childNodes] == ["B", "B", "B", "SPAN"]


class TestKeyedDictRepeatPreservesFollowingSibling:
    def test_following_sibling_preserved_after_dict_insert(self):
        d = ReactiveDict({"a": 1, "b": 2})

        @define_component()
        def DictPage(context):
            return render_template(
                "<div>{% for k, v in d %}<b>{{ k }}={{ v }}</b>{% endfor %}<span>tail</span></div>",
                {"d": d},
            )

        with TestRenderer.render(DictPage) as result:
            assert [b.textContent for b in result.query_selector_all("b")] == ["a=1", "b=2"]
            d["c"] = 3
            assert [b.textContent for b in result.query_selector_all("b")] == ["a=1", "b=2", "c=3"]
            assert cast("Any", result.query_selector("span")).textContent == "tail"
            div = result.query_selector("div")
            assert div is not None
            assert [c.nodeName for c in div.childNodes] == ["B", "B", "B", "SPAN"]


class TestIfBranchTogglePreservesFollowingSibling:
    def test_following_sibling_preserved_after_branch_toggle(self):
        flag = Signal(True)

        @define_component()
        def BranchPage(context):
            return render_template(
                "<div>{% if flag %}<span>on</span>{% else %}<em>off</em>{% endif %}<p>tail</p></div>",
                {"flag": flag},
            )

        with TestRenderer.render(BranchPage) as result:
            assert cast("Any", result.query_selector("span")).textContent == "on"
            assert cast("Any", result.query_selector("p")).textContent == "tail"
            flag.value = False
            assert cast("Any", result.query_selector("em")).textContent == "off"
            assert result.query_selector("span") is None
            assert cast("Any", result.query_selector("p")).textContent == "tail"
            flag.value = True
            assert cast("Any", result.query_selector("span")).textContent == "on"
            assert cast("Any", result.query_selector("p")).textContent == "tail"


class _FakeRootElement(Element):
    _get_belonging_component = lambda self: ""
    _get_belonging_components = lambda self: ()


class TestMarkdownForRefreshPreservesFollowingSibling:
    @pytest.mark.asyncio
    async def test_following_sibling_preserved_after_append_from_empty(self, fake_browser_full):
        cast("Any", _active_di_scope.get()).provide(MARKDOWN_PORT_KEY, DefaultMarkdownParser())
        items = ReactiveList([])
        mfe = MarkdownForElement(["item"], "items", "- {{ item }}", {"items": items})
        parent = _FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent._append_child(mfe)
        tail = Element("span", {}, {}, None, [TextElement("tail")])
        parent._append_child(tail)
        await mfe._render()
        await tail._render()

        div = parent._node_cache
        assert [c.nodeName for c in div.childNodes] == ["SPAN"]

        items.append("c")

        assert [c.nodeName for c in div.childNodes] == ["UL", "SPAN"]
        ul_node = div.childNodes[0]
        lis = [c for c in ul_node.childNodes if c.nodeName == "LI"]
        assert len(lis) == 1
        assert lis[0].textContent == "c"
        assert div.childNodes[1] is tail._node_cache


class TestPrerenderMismatchStillRecreated:
    def _setup_parent(self):
        parent = _FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        return parent

    def test_element_prerendered_tag_mismatch_removed(self, fake_browser_full):
        parent = self._setup_parent()
        existing = FakeDOMNode("p")
        existing.__webcompy_prerendered_node__ = True
        parent._node_cache.appendChild(existing)
        el = Element("span", {}, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        node = el._init_node()
        assert node is not existing
        assert node.nodeName == "SPAN"
        assert existing.parentNode is None

    def test_text_element_prerendered_type_mismatch_removed(self, fake_browser_full):
        parent = self._setup_parent()
        existing = FakeDOMNode("p")
        existing.__webcompy_prerendered_node__ = True
        parent._node_cache.appendChild(existing)
        el = TextElement("hello")
        el._parent = parent
        el._node_idx = 0
        node = el._init_node()
        assert node is not existing
        assert node.nodeName == "#text"
        assert node.textContent == "hello"
        assert existing.parentNode is None

    def test_raw_html_element_prerendered_tag_mismatch_removed(self, fake_browser_full):
        parent = self._setup_parent()
        existing = FakeDOMNode("div")
        existing.__webcompy_prerendered_node__ = True
        parent._node_cache.appendChild(existing)
        el = RawHTMLElement("<b>hi</b>")
        el._parent = parent
        el._node_idx = 0
        node = el._init_node()
        assert node is not existing
        assert node.nodeName == "SPAN"
        assert existing.parentNode is None


class TestAdoptedPrerenderedNodeNotReAdopted:
    def _setup_parent(self):
        parent = _FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        return parent

    def _adopted_node(self, tag: str, text_content: str | None = None) -> FakeDOMNode:
        node = FakeDOMNode(tag, text_content=text_content)
        node.__webcompy_prerendered_node__ = True
        node.__webcompy_node__ = True
        return node

    def test_element_abstract_hydrate_node_skips_already_adopted(self, fake_browser_full):
        from webcompy.elements.types._abstract import ElementAbstract

        parent = self._setup_parent()
        existing = self._adopted_node("span")
        parent._node_cache.appendChild(existing)
        el = Element("span", {}, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        result = ElementAbstract._hydrate_node(el)
        assert result is not existing
        assert existing.parentNode is parent._node_cache
        assert existing.__webcompy_prerendered_node__ is True
        assert existing.__webcompy_node__ is True

    def test_element_base_init_node_skips_already_adopted(self, fake_browser_full):
        parent = self._setup_parent()
        existing = self._adopted_node("div")
        existing.setAttribute("class", "keep")
        parent._node_cache.appendChild(existing)
        el = Element("div", {"class": "new"}, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        node = el._init_node()
        assert node is not existing
        assert existing.parentNode is parent._node_cache
        assert existing.getAttribute("class") == "keep"
        assert existing.__webcompy_prerendered_node__ is True
        assert existing.__webcompy_node__ is True

    def test_newline_init_node_skips_already_adopted(self, fake_browser_full):
        from webcompy.elements.types._text import NewLine

        parent = self._setup_parent()
        existing = self._adopted_node("br")
        parent._node_cache.appendChild(existing)
        el = NewLine()
        el._parent = parent
        el._node_idx = 0
        node = el._init_node()
        assert node is not existing
        assert existing.parentNode is parent._node_cache
        assert existing.__webcompy_prerendered_node__ is True
        assert existing.__webcompy_node__ is True

    def test_text_element_init_node_skips_already_adopted(self, fake_browser_full):
        parent = self._setup_parent()
        existing = self._adopted_node("#text", text_content="keep")
        parent._node_cache.appendChild(existing)
        el = TextElement("new")
        el._parent = parent
        el._node_idx = 0
        node = el._init_node()
        assert node is not existing
        assert existing.parentNode is parent._node_cache
        assert existing.textContent == "keep"
        assert existing.__webcompy_prerendered_node__ is True
        assert existing.__webcompy_node__ is True

    def test_raw_html_element_init_node_skips_already_adopted(self, fake_browser_full):
        parent = self._setup_parent()
        existing = self._adopted_node("span")
        existing.innerHTML = "<b>keep</b>"
        parent._node_cache.appendChild(existing)
        el = RawHTMLElement("<b>new</b>", wrapper="span")
        el._parent = parent
        el._node_idx = 0
        node = el._init_node()
        assert node is not existing
        assert existing.parentNode is parent._node_cache
        assert existing.innerHTML == "<b>keep</b>"
        assert existing.__webcompy_prerendered_node__ is True
        assert existing.__webcompy_node__ is True

    @pytest.mark.asyncio
    async def test_teleport_hydrate_node_skips_already_adopted(self, fake_browser_full, eager_scheduler):
        from webcompy.elements.types._teleport import TeleportElement

        parent = self._setup_parent()
        existing = self._adopted_node("#comment", text_content=TeleportElement._ANCHOR_DATA)
        parent._node_cache.appendChild(existing)
        el = TeleportElement({"to": "body"})
        el._parent = parent
        el._node_idx = 0
        el._hydrate_node()
        await eager_scheduler.await_pending()
        assert el._node_cache is not existing
        assert existing.parentNode is parent._node_cache
        assert existing.__webcompy_prerendered_node__ is True
        assert existing.__webcompy_node__ is True
