"""Direct Pyodide browser tests for with reactive_view: and @reactive_view."""

from __future__ import annotations

import asyncio
from typing import Any


def _wrap_dom_parent(dom_root: Any) -> Any:
    return type(
        "_DomParent",
        (),
        {
            "_get_node": lambda s: dom_root,
            "_get_belonging_component": lambda s: "",
            "_get_belonging_components": lambda s: (),
            "_re_index_children": lambda s, r: None,
        },
    )()


async def test_reactive_view_modes_conditionals_expressions_and_lists_in_browser(app, dom_root) -> None:
    from webcompy.components import ComponentContext, define_component
    from webcompy.elements import button, div, h1, input_, li, p, section, span, ul
    from webcompy.reactive_view import reactive_view
    from webcompy.signal import ReactiveDict, ReactiveList, Signal

    mode = Signal("idle")
    draft = Signal("")
    hide_done = Signal(False)
    clicked: list[int] = []
    todos: ReactiveList[dict[str, Any]] = ReactiveList(
        [
            {"id": 1, "title": "Alpha", "done": Signal(False)},
            {"id": 2, "title": "Beta", "done": Signal(True)},
        ]
    )
    records = ReactiveDict({"a": Signal(1), "b": Signal(2)})

    def select(item_id: int) -> None:
        clicked.append(item_id)

    @reactive_view
    def status_helper(sig: Signal[str]):
        return span(id="rv-helper")[f"state={sig.value}"]

    @define_component("rv-browser-widget")
    def RvBrowserWidget(context: ComponentContext[None]):
        with reactive_view() as banner:
            if mode.value == "loading":
                banner.set(p(id="rv-banner")["Loading"])
            elif mode.value == "done":
                banner.set(p(id="rv-banner")["Done"])
            else:
                banner.set(p(id="rv-banner")["Idle"])

        with reactive_view:
            return section(id="rv-root")[
                h1(id="rv-title")["RV Browser"],
                banner,
                status_helper(mode),
                input_(id="rv-inp", bind=draft),
                span(id="rv-len")[f"len={len(draft.value)}"],
                button(id="rv-save", disabled=not draft.value, cls={"btn": True, "ready": bool(draft.value)})["Save"],
                ul(id="rv-todos")[
                    [
                        li(
                            id=f"rv-t-{t['id']}",
                            key=t["id"],
                            on_click=lambda ev: select(t["id"]),  # noqa: B023
                        )[t["title"]]
                        for t in todos
                        if (not hide_done.value) or (not t["done"].value)
                    ]
                ],
                div(id="rv-dict")[[span(id=f"rv-d-{k}")[f"{k}:{v.value}"] for k, v in records.items()]],
            ]

    comp: Any = RvBrowserWidget()
    comp._parent = _wrap_dom_parent(dom_root)
    comp._node_idx = 0
    await comp._render()

    title = dom_root.querySelector("#rv-title")
    assert title is not None
    assert str(dom_root.querySelector("#rv-banner").textContent) == "Idle"
    assert str(dom_root.querySelector("#rv-helper").textContent) == "state=idle"
    assert str(dom_root.querySelector("#rv-len").textContent) == "len=0"
    assert bool(dom_root.querySelector("#rv-save").hasAttribute("disabled")) is True

    mode.value = "loading"
    await asyncio.sleep(0)
    assert dom_root.querySelector("#rv-title") == title
    assert str(dom_root.querySelector("#rv-banner").textContent) == "Loading"
    assert str(dom_root.querySelector("#rv-helper").textContent) == "state=loading"

    draft.value = "hello"
    await asyncio.sleep(0)
    assert str(dom_root.querySelector("#rv-len").textContent) == "len=5"
    assert str(dom_root.querySelector("#rv-inp").value) == "hello"
    save_btn = dom_root.querySelector("#rv-save")
    assert bool(save_btn.hasAttribute("disabled")) is False
    assert "ready" in str(save_btn.getAttribute("class"))

    t1 = dom_root.querySelector("#rv-t-1")
    t2 = dom_root.querySelector("#rv-t-2")
    assert t1 is not None and t2 is not None
    t1.click()
    t2.click()
    assert clicked == [1, 2]

    hide_done.value = True
    await asyncio.sleep(0)
    assert dom_root.querySelector("#rv-t-1") == t1
    assert not dom_root.querySelector("#rv-t-2")

    da = dom_root.querySelector("#rv-d-a")
    assert da is not None
    records["a"].value = 42
    records["c"] = Signal(3)
    del records["b"]
    await asyncio.sleep(0)
    assert dom_root.querySelector("#rv-d-a") == da
    assert str(da.textContent) == "a:42"
    assert not dom_root.querySelector("#rv-d-b")
    assert bool(dom_root.querySelector("#rv-d-c"))


async def test_reactive_view_ssr_hydration_adoption_in_browser(app, dom_root) -> None:
    import js

    from webcompy.components import ComponentContext, define_component
    from webcompy.elements import div, li, p, span, ul
    from webcompy.reactive_view import reactive_view
    from webcompy.signal import ReactiveList, Signal

    def _mark(node: Any) -> Any:
        node.__webcompy_prerendered_node__ = True
        return node

    sec = _mark(js.document.createElement("div"))
    sec.setAttribute("id", "hyd-root")
    sec.__rv_marker = "adopted-root"

    lbl = _mark(js.document.createElement("span"))
    lbl.setAttribute("id", "hyd-lbl")
    lbl.__rv_marker = "adopted-lbl"
    lbl.appendChild(_mark(js.document.createTextNode("Count: 0")))
    sec.appendChild(lbl)

    branch = _mark(js.document.createElement("p"))
    branch.setAttribute("id", "hyd-branch")
    branch.appendChild(_mark(js.document.createTextNode("Off")))
    sec.appendChild(branch)

    lst = _mark(js.document.createElement("ul"))
    lst.setAttribute("id", "hyd-list")
    li1 = _mark(js.document.createElement("li"))
    li1.setAttribute("id", "hyd-i-1")
    li1.__rv_marker = "adopted-li-1"
    li1.appendChild(_mark(js.document.createTextNode("One")))
    lst.appendChild(li1)
    sec.appendChild(lst)

    host_el = _mark(js.document.createElement("rv-hyd-comp"))
    host_el.appendChild(sec)
    dom_root.appendChild(host_el)

    count = Signal(0)
    on = Signal(False)
    items: ReactiveList[dict[str, Any]] = ReactiveList([{"id": 1, "label": "One"}])

    @define_component("rv-hyd-comp")
    def HydComp(context: ComponentContext[None]):
        with reactive_view:
            return div(id="hyd-root")[
                span(id="hyd-lbl")[f"Count: {count.value}"],
                p(id="hyd-branch")["On" if on.value else "Off"],
                ul(id="hyd-list")[[li(id=f"hyd-i-{x['id']}", key=x["id"])[x["label"]] for x in items]],
            ]

    comp: Any = HydComp()
    comp._parent = _wrap_dom_parent(dom_root)
    comp._node_idx = 0
    comp._hydrate_node()
    await comp._render()

    assert dom_root.querySelector("#hyd-root") == sec, f"dom={dom_root.innerHTML!r}"
    assert str(dom_root.querySelector("#hyd-root").__rv_marker) == "adopted-root"
    assert dom_root.querySelector("#hyd-lbl") == lbl
    assert str(dom_root.querySelector("#hyd-lbl").__rv_marker) == "adopted-lbl"
    assert dom_root.querySelector("#hyd-i-1") == li1
    assert str(dom_root.querySelector("#hyd-i-1").__rv_marker) == "adopted-li-1"

    count.value = 5
    on.value = True
    items.append({"id": 2, "label": "Two"})
    await asyncio.sleep(0)

    assert dom_root.querySelector("#hyd-root") == sec
    assert dom_root.querySelector("#hyd-lbl") == lbl
    assert str(lbl.textContent) == "Count: 5"
    assert str(dom_root.querySelector("#hyd-branch").textContent) == "On"
    assert dom_root.querySelector("#hyd-i-1") == li1
    assert str(dom_root.querySelector("#hyd-i-2").textContent) == "Two"
