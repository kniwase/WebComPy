"""Real-browser MathML namespace tests for Math rendering.

Top-level imports must stay CPython-importable: browser-only modules are
imported inside function bodies (CPython-importability invariant).
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest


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


@pytest.mark.spec("TEST-UISCI-002")
async def test_math_uses_mathml_namespace_on_csr_and_reactive_updates(app, dom_root) -> None:
    import contextlib

    from webcompy.components import ComponentContext, define_component
    from webcompy.di import inject
    from webcompy.elements import raw as html
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy.signal import Signal
    from webcompy.ui.headless import Math

    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)

    async def _flush() -> None:
        await scheduler.await_pending()
        await asyncio.sleep(0)
        await scheduler.await_pending()

    async def _wait_until(check, description) -> None:
        for _ in range(100):
            if check():
                return
            await _flush()
            await asyncio.sleep(0.01)
        assert check(), description

    reactive_latex: Signal[str] = Signal("x + y")

    @define_component("wc-math-mathml-ns-page")
    def Page(context: ComponentContext[None]):
        return html.DIV(
            {},
            html.DIV(
                {"id": "math-static"},
                Math({"latex": r"\frac{x^2 + 1}{\sqrt{y}}", "display": True}),
            ),
            html.DIV(
                {"id": "math-reactive"},
                Math({"latex": reactive_latex, "display": False}),
            ),
        )

    comp: Any = None
    try:
        comp = Page()
        comp._parent = _wrap_dom_parent(dom_root)
        comp._node_idx = 0
        await comp._render()
        await _flush()

        static_host = dom_root.querySelector("#math-static")
        static_math = static_host.querySelector("math") or None
        static_mfrac = static_host.querySelector("mfrac") or None
        static_msup = static_host.querySelector("msup") or None
        static_msqrt = static_host.querySelector("msqrt") or None
        assert static_math is not None
        assert static_mfrac is not None
        assert static_msup is not None
        assert static_msqrt is not None
        assert str(static_math.namespaceURI) == "http://www.w3.org/1998/Math/MathML"
        assert str(static_mfrac.namespaceURI) == "http://www.w3.org/1998/Math/MathML"
        assert str(static_msup.namespaceURI) == "http://www.w3.org/1998/Math/MathML"
        assert str(static_msqrt.namespaceURI) == "http://www.w3.org/1998/Math/MathML"

        reactive_host = dom_root.querySelector("#math-reactive")
        assert (reactive_host.querySelector("mfrac") or None) is None

        reactive_latex.value = r"\frac{x^2 + 1}{\sqrt{y}}"
        await _flush()
        await _wait_until(
            lambda: (reactive_host.querySelector("mfrac") or None) is not None,
            "reactive math mfrac mounted",
        )

        reactive_math = reactive_host.querySelector("math") or None
        reactive_mfrac = reactive_host.querySelector("mfrac") or None
        reactive_msup = reactive_host.querySelector("msup") or None
        reactive_msqrt = reactive_host.querySelector("msqrt") or None
        assert reactive_math is not None
        assert reactive_mfrac is not None
        assert reactive_msup is not None
        assert reactive_msqrt is not None
        assert str(reactive_math.namespaceURI) == "http://www.w3.org/1998/Math/MathML"
        assert str(reactive_mfrac.namespaceURI) == "http://www.w3.org/1998/Math/MathML"
        assert str(reactive_msup.namespaceURI) == "http://www.w3.org/1998/Math/MathML"
        assert str(reactive_msqrt.namespaceURI) == "http://www.w3.org/1998/Math/MathML"
    finally:
        if comp is not None:
            with contextlib.suppress(Exception):
                comp._remove_element()
