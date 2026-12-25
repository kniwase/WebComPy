from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import webcompy.html as webcompy_html
import webcompy.reactive_view as webcompy_reactive_view

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPTS_DIR = ROOT / "scripts"


def _import_script(module_name: str, filename: str):
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_api_surface():
    return _import_script("_api_surface", "_api_surface.py")


def _load_generator():
    return _import_script("generate_api_reference", "generate_api_reference.py")


def test_api_reference_covers_all_html_and_reactive_view_exports() -> None:
    surf = _load_api_surface()
    gen = _load_generator()

    surface = surf.collect_public_surface()
    assigned = gen.assign_symbols_to_pages(surface)
    page_text = (ROOT / "docs_app" / "documents" / "api_core_elements_routing.md").read_text(encoding="utf-8")

    exports_by_mod_name = {
        (mod_name, export_name): sym for sym in surface.values() for mod_name, export_name in sym.exports
    }
    elements_assigned = {sym.key for syms in assigned["api_core_elements_routing.md"].values() for sym in syms}

    assert len(webcompy_html.__all__) == 208
    for name in webcompy_html.__all__:
        sym = exports_by_mod_name.get(("webcompy.html", name))
        assert sym is not None, f"webcompy.html.{name} not resolved in public API surface"
        assert sym.key in elements_assigned, f"webcompy.html.{name} ({sym.key}) not assigned to elements page"
        assert f"`{sym.key}`" in page_text, f"webcompy.html.{name} ({sym.key}) missing from API reference markdown"

    for name in webcompy_reactive_view.__all__:
        sym = exports_by_mod_name.get(("webcompy.reactive_view", name))
        assert sym is not None, f"webcompy.reactive_view.{name} not resolved in public API surface"
        assert sym.key in elements_assigned, f"webcompy.reactive_view.{name} ({sym.key}) not assigned to elements page"
        assert f"`{sym.key}`" in page_text, (
            f"webcompy.reactive_view.{name} ({sym.key}) missing from API reference markdown"
        )

    for alias in ("html.input", "html.map", "html.object"):
        assert alias in page_text


def test_check_reference_fails_when_required_all_export_is_unresolved(tmp_path: Path, capsys) -> None:
    gen = _load_generator()
    pkg = tmp_path / "webcompy"
    html_pkg = pkg / "html"
    rview_pkg = pkg / "reactive_view"
    html_pkg.mkdir(parents=True)
    rview_pkg.mkdir(parents=True)

    (pkg / "__init__.py").write_text('"""Sample root."""\n', encoding="utf-8")
    (html_pkg / "__init__.py").write_text(
        '"""Sample html."""\n\n'
        "def div() -> str:\n"
        '    """Build a div."""\n'
        '    return "div"\n\n'
        '__all__ = ["div", "missing_tag"]\n',
        encoding="utf-8",
    )
    (rview_pkg / "__init__.py").write_text(
        '"""Sample reactive_view."""\n\n'
        "def reactive_view() -> str:\n"
        '    """Sample reactive view."""\n'
        '    return "rv"\n\n'
        '__all__ = ["reactive_view"]\n',
        encoding="utf-8",
    )

    pages = (
        gen.ApiPageSpec(
            filename="api_core_elements_routing.md",
            slug="elements-and-routing",
            title="Elements API",
            description="Fixture elements page.",
            clusters=(
                gen.ApiClusterRule("HTML", ("webcompy.html",)),
                gen.ApiClusterRule("Reactive View", ("webcompy.reactive_view",)),
            ),
            default_intro="Intro.",
            default_see_also="See also.",
        ),
    )
    out_dir = tmp_path / "docs"
    gen.generate_reference(output_dir=out_dir, roots=[pkg], important_internals=[], pages=pages)

    drifts = gen.check_reference(output_dir=out_dir, roots=[pkg], important_internals=[], pages=pages)
    assert len(drifts) == 1
    assert drifts[0][0] == out_dir / "api_core_elements_routing.md"
    assert "webcompy.html.missing_tag (unresolved)" in drifts[0][1]


def test_check_reference_fails_when_required_all_export_missing_from_page(tmp_path: Path) -> None:
    gen = _load_generator()
    pkg = tmp_path / "webcompy"
    html_pkg = pkg / "html"
    rview_pkg = pkg / "reactive_view"
    html_pkg.mkdir(parents=True)
    rview_pkg.mkdir(parents=True)

    (pkg / "__init__.py").write_text('"""Sample root."""\n', encoding="utf-8")
    (html_pkg / "__init__.py").write_text(
        '"""Sample html."""\n\n'
        "def div() -> str:\n"
        '    """Build a div."""\n'
        '    return "div"\n\n'
        '__all__ = ["div"]\n',
        encoding="utf-8",
    )
    (rview_pkg / "__init__.py").write_text(
        '"""Sample reactive_view."""\n\n'
        "def reactive_view() -> str:\n"
        '    """Sample reactive view."""\n'
        '    return "rv"\n\n'
        '__all__ = ["reactive_view"]\n',
        encoding="utf-8",
    )

    pages = (
        gen.ApiPageSpec(
            filename="api_core_elements_routing.md",
            slug="elements-and-routing",
            title="Elements API",
            description="Fixture elements page.",
            clusters=(
                gen.ApiClusterRule("HTML", ("webcompy.html",)),
                gen.ApiClusterRule("Reactive View", ("webcompy.reactive_view",)),
            ),
            default_intro="Intro.",
            default_see_also="See also.",
        ),
    )
    out_dir = tmp_path / "docs"
    gen.generate_reference(output_dir=out_dir, roots=[pkg], important_internals=[], pages=pages)
    assert gen.check_reference(output_dir=out_dir, roots=[pkg], important_internals=[], pages=pages) == []

    target = out_dir / "api_core_elements_routing.md"
    target.write_text(target.read_text(encoding="utf-8").replace("`webcompy.html:div`", "`removed`"), encoding="utf-8")

    drifts = gen.check_reference(output_dir=out_dir, roots=[pkg], important_internals=[], pages=pages)
    assert len(drifts) == 1
    assert "webcompy.html.div (missing from page)" in drifts[0][1]
