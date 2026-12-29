"""Acceptance tests verifying static .pyi type stubs for webcompy.elements and webcompy.elements.raw."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.spec("TEST-HTMLDSL-010")
def test_pyi_stubs_validate_tag_specific_attributes_and_reject_invalid_types(tmp_path: Path) -> None:
    fixture = tmp_path / "html_dsl_stub_fixture.py"
    fixture.write_text(
        "\n".join(
            [
                "from webcompy import elements",
                "from webcompy.elements import (",
                "    ClassValue,",
                "    DOMEvent,",
                "    DomNodeRef,",
                "    a,",
                "    button,",
                "    div,",
                "    form,",
                "    img,",
                "    input_,",
                "    label,",
                "    option,",
                "    raw,",
                "    select,",
                "    textarea,",
                ")",
                "from webcompy.signal import Signal",
                "sig = Signal('hello')",
                "flag = Signal(False)",
                "node_ref = DomNodeRef()",
                "def fn(ev: DOMEvent) -> None:",
                "    pass",
                "ok_input = input_(type='email', bind=sig, on_input=fn)",
                "ok_range = input_(type='range', value=0.5, min=0, max=1.5, step=Signal(0.1))",
                "ok_range_none = input_(min=None)",
                "ok_typed_cls: ClassValue = 'active'",
                "ok_a = a(href='/docs', target='_blank')['Docs']",
                "ok_btn = button(type='submit', disabled=flag, on_click=fn)['Go']",
                "ok_form = form(action='/x', method='post')[ok_input, ok_btn]",
                "ok_img = img(src='/a.png', alt='logo', width=100)",
                "ok_label = label(for_='email')['Email']",
                "ok_select = select(bind=sig)[option(value='a')['A']]",
                "ok_textarea = textarea(rows=4, bind=sig)",
                "ok_div = div(cls={'a': flag}, style={'margin_top': 0}, ref=node_ref, key='k', preserve_children=True, attrs={'hx-get': '/x'})[ok_a, ok_img, ok_label, ok_select, ok_textarea, ok_form]",
                "ok_attr_input = elements.input(type='text')",
                "ok_raw = raw.DIV({}, 'ok')",
                "bad_ref = input_(ref='not-a-ref')",
                "bad_click = button(on_click=123)",
                "bad_btn_pointer = button(on_pointerdown=123)",
                "bad_label_hover = label(on_mouseenter=123)",
                "bad_option_click = option(on_click=123)",
                "bad_preserve = div(preserve_children='yes')",
                "bad_href = a(href=object())",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, "-m", "ty", "check", "--output-format", "gitlab", str(fixture)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.stdout, proc.stderr
    diags = json.loads(proc.stdout)
    error_lines = {d["location"]["positions"]["begin"]["line"] for d in diags}
    lines = fixture.read_text(encoding="utf-8").splitlines()
    valid_lines = {idx for idx, line in enumerate(lines, start=1) if line.startswith("ok_")}
    invalid_lines = {idx for idx, line in enumerate(lines, start=1) if line.startswith("bad_")}
    assert valid_lines.isdisjoint(error_lines), f"Unexpected errors on valid lines: {diags}"
    assert invalid_lines.issubset(error_lines), f"Missing expected errors on invalid lines: {diags}"


@pytest.mark.spec("TEST-HTMLDSL-010")
def test_pyi_stubs_resolve_raw_exports_and_text_without_warnings(tmp_path: Path) -> None:
    fixture = tmp_path / "raw_text_reexport_fixture.py"
    fixture.write_text(
        "\n".join(
            [
                "from webcompy.elements.raw import (",
                "    BR,",
                "    DIV,",
                "    TEXT,",
                "    DomNodeRefKey,",
                "    EventKey,",
                "    PreserveChildrenKey,",
                "    break_line,",
                "    create_element,",
                "    event,",
                "    noderef,",
                "    preserve_children_key,",
                ")",
                "ok_text = TEXT('hello')",
                "ok_text_plain = TEXT('hello', False)",
                "ok_br = BR()",
                "ok_br_fn = break_line()",
                "ok_div = DIV({event('sl-change'): lambda ev: None, noderef: None, preserve_children_key: True}, 'ok')",
                "ok_el = create_element('div', {'id': 'x', noderef: None, preserve_children_key: True}, 'ok')",
                "ok_keys = (EventKey, DomNodeRefKey, PreserveChildrenKey)",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, "-m", "ty", "check", "--output-format", "gitlab", str(fixture)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.stdout, proc.stderr
    diags = json.loads(proc.stdout)
    assert proc.returncode == 0, f"Unexpected ty diagnostics for raw exports: {diags}"
    assert diags == [], f"Unexpected ty errors/warnings for raw exports: {diags}"
