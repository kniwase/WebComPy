"""Acceptance tests for SSR rendering, SSG, and single-file builds of reactive_view apps."""

from __future__ import annotations

import base64
import io
import json
import re
import tarfile
import zipfile
from pathlib import Path
from typing import Any

import pytest

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import button, div, h1, input_, li, p, section, span, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import ReactiveDict, ReactiveList, Signal
from webcompy_testing import TestRenderer, VirtualDOMEvent, render_app_html


def _build_demo_components():
    draft = Signal("hi")
    mode = Signal("idle")
    hide_done = Signal(False)
    items: ReactiveList[dict[str, Any]] = ReactiveList(
        [
            {"id": 1, "title": "First", "done": Signal(False)},
            {"id": 2, "title": "Second", "done": Signal(True)},
        ]
    )
    records = ReactiveDict({"a": Signal(1), "b": Signal(2)})

    @reactive_view
    def status_badge(sig: Signal[str]):
        return span(id="badge")[f"Mode: {sig.value}"]

    @define_component("rview-parity-root")
    def ParityRoot(context: ComponentContext[None]):
        with reactive_view() as banner:
            if mode.value == "loading":
                banner.set(p(id="banner")["Loading..."])
            elif mode.value == "error":
                banner.set(p(id="banner")["Oops"])
            else:
                banner.set(p(id="banner")["Ready"])

        with reactive_view:
            return section(id="app-root")[
                h1(id="title")["Reactive View Parity"],
                banner,
                status_badge(mode),
                input_(id="draft-inp", bind=draft),
                span(id="draft-len")[f"Len: {len(draft.value)}"],
                button(id="save-btn", disabled=not draft.value)["Save"],
                ul(id="todo-list")[
                    [
                        li(id=f"todo-{t['id']}", key=t["id"])[t["title"]]
                        for t in items
                        if (not hide_done.value) or (not t["done"].value)
                    ]
                ],
                div(id="dict-box")[[span(id=f"rec-{k}")[f"{k}={v.value}"] for k, v in records.items()]],
            ]

    return ParityRoot, draft, mode, hide_done, items, records


@pytest.mark.spec("TEST-RVIEW-001")
def test_ssr_and_live_updates_match_for_all_reactive_view_features() -> None:
    ParityRoot, draft, mode, hide_done, items, records = _build_demo_components()
    app = WebComPyApp(root_component=ParityRoot)
    html = render_app_html(
        app,
        app_package_name="rview_parity",
        dev_mode=False,
        prerender=True,
        wheel_filename="rview_parity-0.0.1.zip",
    )

    assert "Reactive View Parity" in html
    assert "Ready" in html
    assert "Mode: idle" in html
    assert "Len: 2" in html
    assert "First" in html and "Second" in html
    assert "a=1" in html and "b=2" in html

    with TestRenderer.render(ParityRoot) as result:
        inp = result.find_by_attribute("id", "draft-inp")
        assert inp is not None
        inp.value = "hello"
        inp.dispatchEvent(VirtualDOMEvent("input"))
        assert draft.value == "hello"
        assert (result.find_by_attribute("id", "draft-len") or inp).textContent == "Len: 5"

        mode.value = "loading"
        assert (result.find_by_attribute("id", "banner") or inp).textContent == "Loading..."
        assert (result.find_by_attribute("id", "badge") or inp).textContent == "Mode: loading"

        hide_done.value = True
        ul_el = result.find_by_attribute("id", "todo-list")
        assert ul_el is not None
        assert [c.textContent for c in ul_el.childNodes] == ["First"]

        items.append({"id": 3, "title": "Third", "done": Signal(False)})
        assert [c.textContent for c in ul_el.childNodes] == ["First", "Third"]

        records["a"].value = 99
        records["c"] = Signal(3)
        del records["b"]
        dict_el = result.find_by_attribute("id", "dict-box")
        assert dict_el is not None
        assert [c.textContent for c in dict_el.childNodes] == ["a=99", "c=3"]


def _extract_inline_py_files(html: str) -> list[str]:
    match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html, re.DOTALL)
    assert match is not None
    manifest = json.loads(match.group(1))
    py_files: list[str] = []
    files_map = manifest.get("pyodide", {}).get("files", {})
    for key in files_map:
        if not isinstance(key, str) or not key.startswith("inline:") or ";base64," not in key:
            continue
        _, b64_data = key.split(";base64,", 1)
        raw_bytes = base64.b64decode(b64_data)
        if raw_bytes[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                py_files.extend(name for name in zf.namelist() if name.endswith(".py"))
        else:
            with tarfile.open(fileobj=io.BytesIO(raw_bytes), mode="r:*") as tf:
                py_files.extend(m.name for m in tf.getmembers() if m.name.endswith(".py"))
    return py_files


def _write_minimal_app(root_dir: Path, pkg_dir: Path) -> None:
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "static").mkdir()
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "app.py").write_text(
        """from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import div, p
from webcompy.reactive_view import reactive_view
from webcompy.router import Router
from webcompy.signal import Signal


@define_component("rv-ssg-root")
def Root(context: ComponentContext[None]):
    flag = Signal(True)
    with reactive_view:
        if flag.value:
            return div(id="rv-ssg")[p["SSG Reactive View OK"]]
        return div(id="rv-ssg")[p["Hidden"]]


app = WebComPyApp(
    root_component=Root,
    router=Router({"path": "/", "component": Root}, mode="hash"),
)
""",
        encoding="utf-8",
    )
    (root_dir / "webcompy_config.py").write_text(
        """from rv_demo_pkg import app as app_mod
from webcompy_cli.config import WebComPyBuildConfig

config = WebComPyBuildConfig(
    app_module=app_mod,
    dependencies=[],
    serve_all_deps=False,
)
""",
        encoding="utf-8",
    )
    lock_cache = pkg_dir / ".webcompy_modules" / "pyodide-lock" / "pyodide-lock-314.0.3.json"
    lock_cache.parent.mkdir(parents=True, exist_ok=True)
    lock_cache.write_text('{"packages": {}}', encoding="utf-8")


@pytest.mark.spec("TEST-RVIEW-015")
def test_ssg_and_single_file_builds_preserve_py_source_and_prerender_reactive_view(tmp_path: Path) -> None:
    import subprocess
    import sys

    pkg_dir = tmp_path / "rv_demo_pkg"
    _write_minimal_app(tmp_path, pkg_dir)

    ssg_dir = tmp_path / "dist_ssg"
    ssg_proc = subprocess.run(
        [sys.executable, "-m", "webcompy", "generate", "--config", "webcompy_config", "--dist", str(ssg_dir)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ssg_proc.returncode == 0, ssg_proc.stderr + ssg_proc.stdout
    ssg_html = (ssg_dir / "index.html").read_text(encoding="utf-8")
    assert "SSG Reactive View OK" in ssg_html

    archives = list(ssg_dir.rglob("*.whl")) + list(ssg_dir.rglob("*.tar.gz")) + list(ssg_dir.rglob("*.zip"))
    py_sources_found: list[str] = []
    for arch in archives:
        if arch.suffix in (".whl", ".zip"):
            with zipfile.ZipFile(arch) as zf:
                py_sources_found.extend(n for n in zf.namelist() if n.endswith("app.py"))
        else:
            with tarfile.open(arch, "r:*") as tf:
                py_sources_found.extend(m.name for m in tf.getmembers() if m.name.endswith("app.py"))
    assert any(name.endswith("rv_demo_pkg/app.py") or name == "app.py" for name in py_sources_found), py_sources_found

    sf_dir = tmp_path / "dist_sf"
    sf_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "webcompy",
            "generate",
            "--config",
            "webcompy_config",
            "--single-file",
            "--dist",
            str(sf_dir),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert sf_proc.returncode == 0, sf_proc.stderr + sf_proc.stdout
    emitted = sorted(p.relative_to(sf_dir).as_posix() for p in sf_dir.rglob("*"))
    assert emitted == ["index.html"]
    sf_html = (sf_dir / "index.html").read_text(encoding="utf-8")
    assert "SSG Reactive View OK" in sf_html
    assert "inline:rv_demo_pkg-" in sf_html
    inline_py = _extract_inline_py_files(sf_html)
    assert any(name.endswith("app.py") for name in inline_py), inline_py
