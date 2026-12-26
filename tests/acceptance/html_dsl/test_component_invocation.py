"""Acceptance tests for unified component invocation, subscript slots, and typing overloads."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from webcompy.components import ComponentContext, WebComPyComponentException, define_component
from webcompy.elements import div, p, slot, span, strong
from webcompy.signal import Signal
from webcompy_testing import TestRenderer


@pytest.mark.spec("TEST-COMP-034")
def test_zero_arg_keyword_positional_and_reserved_invocation_forms() -> None:
    seen: list[Any] = []

    @define_component()
    def RecorderComp(context: ComponentContext[Any]):
        seen.append(context.props)
        return div[str(context.props)]

    gen: Any = RecorderComp
    count_sig = Signal(3)

    @define_component()
    def HostComp(context: ComponentContext[None]):
        return div[
            gen(),
            gen({"a": 1}),
            gen(title="Tasks", count=count_sig),
            gen(key="p1", page=2, slots={"extra": lambda: span["x"]}),
            gen({"key": "p1", "slots": 3}),
        ]

    with TestRenderer.render(HostComp):
        assert seen == [
            None,
            {"a": 1},
            {"title": "Tasks", "count": count_sig},
            {"page": 2},
            {"key": "p1", "slots": 3},
        ]

    with pytest.raises(TypeError):
        gen({"name": "Alice"}, count=3)

    with pytest.raises(TypeError):
        gen(key=True, page=1)


@pytest.mark.spec("TEST-COMP-035")
def test_subscript_slot_projection_default_named_and_lazy() -> None:
    @define_component()
    def PanelCard(context: ComponentContext[Any]):
        return div[
            div(cls="hdr")[context.slots("header")],
            div(cls="body")[context.slots("default")],
            div(cls="ftr")[context.slots("footer")],
        ]

    @define_component()
    def BareBox(context: ComponentContext[None]):
        return div[context.slots("default")]

    gen: Any = PanelCard

    @define_component()
    def HostComp(context: ComponentContext[None]):
        return div[
            gen(title="Summary")[
                slot("header")[strong["Top"]],
                p["Body"],
                slot("footer", lambda: span["End"]),
            ],
            BareBox[span["Direct"]],
        ]

    with TestRenderer.render(HostComp) as result:
        import re

        rendered = re.sub(r'\s*webcompy-(?:component|cid-[a-f0-9]+)(?:="[^"]*")?', "", result.to_html())
        assert "<strong>Top</strong>" in rendered
        assert "<p>Body</p>" in rendered
        assert "<span>End</span>" in rendered
        assert "<span>Direct</span>" in rendered


@pytest.mark.spec("TEST-COMP-035")
def test_subscript_slot_conflicts_raise_component_exception() -> None:
    @define_component()
    def PanelCard(context: ComponentContext[Any]):
        return div[context.slots("default")]

    gen: Any = PanelCard

    with pytest.raises(WebComPyComponentException):
        _ = gen(slots={"default": lambda: p["A"]})[p["B"]]

    with pytest.raises(WebComPyComponentException):
        _ = gen()[slot("header")[p["A"]], slot("header")[p["B"]]]

    with pytest.raises(WebComPyComponentException):
        _ = gen()[p["A"], slot(lambda: p["B"])]


@pytest.mark.spec("TEST-COMP-037")
def test_component_invocation_overloads_preserve_static_typing(tmp_path: Path) -> None:
    fixture = tmp_path / "comp_typing_fixture.py"
    fixture.write_text(
        "\n".join(
            [
                "from dataclasses import dataclass",
                "from typing import TypedDict",
                "from webcompy.components import ComponentContext, define_component",
                "from webcompy.elements import raw",
                "class CardProps(TypedDict):",
                "    title: str",
                "@dataclass",
                "class BoxProps:",
                "    count: int",
                "@define_component()",
                "def Card(context: ComponentContext[CardProps]):",
                "    return raw.DIV({}, context.props['title'])",
                "@define_component()",
                "def Box(context: ComponentContext[BoxProps]):",
                "    return raw.DIV({}, str(context.props.count))",
                "ok_pos = Card({'title': 'A'})",
                "ok_dc = Box(BoxProps(count=1))",
                "ok_zero = Card()",
                "ok_kw = Card(title='A', key='k1')",
                "bad_td = Card({'title': 1})",
                "bad_dc = Box(BoxProps(count='x'))",
                "bad_slots = Card(slots=123)",
                "bad_key = Card(key=[1])",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, "-m", "pyright", "--outputjson", str(fixture)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.stdout, proc.stderr
    import json

    data = json.loads(proc.stdout)
    diags = data.get("generalDiagnostics", [])
    error_lines = {d["range"]["start"]["line"] + 1 for d in diags if d.get("severity") == "error"}
    lines = fixture.read_text(encoding="utf-8").splitlines()
    valid_lines = {idx for idx, line in enumerate(lines, start=1) if line.startswith("ok_")}
    invalid_lines = {idx for idx, line in enumerate(lines, start=1) if line.startswith("bad_")}
    assert valid_lines.isdisjoint(error_lines), f"Unexpected errors on valid lines: {diags}"
    assert invalid_lines.issubset(error_lines), f"Missing expected errors on invalid lines: {diags}"
