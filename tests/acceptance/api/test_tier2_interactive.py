import sys

import pytest

from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import TestRenderer

E2E_DIR = __import__("pathlib").Path(__file__).parent.parent.parent.parent / "e2e" / "core"


@pytest.fixture(autouse=True)
def _add_e2e_path(monkeypatch):
    monkeypatch.setattr(sys, "path", [str(E2E_DIR), *sys.path])


@pytest.mark.spec("TEST-COMPOSABLE-014")
def test_switch_toggle():
    from my_app.pages.switch_test import SwitchPage

    with TestRenderer.render(SwitchPage) as result:
        assert "switch-on" in result.to_html()
        assert "switch-off" not in result.to_html()

        btn = result.find_by_attribute("data-testid", "toggle-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))

        assert "switch-off" in result.to_html()
        assert "switch-on" not in result.to_html()


@pytest.mark.spec("TEST-TESTMOD-022")
def test_switch_toggle_back():
    from my_app.pages.switch_test import SwitchPage

    with TestRenderer.render(SwitchPage) as result:
        btn = result.find_by_attribute("data-testid", "toggle-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert "switch-off" in result.to_html()

        btn = result.find_by_attribute("data-testid", "toggle-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert "switch-on" in result.to_html()


@pytest.mark.spec("TEST-COMPOSABLE-002")
def test_reactive_signal():
    from my_app.pages.signal import ReactivePage

    with TestRenderer.render(ReactivePage) as result:
        count_el = result.find_by_attribute("data-testid", "count")
        assert count_el is not None
        assert count_el.textContent == "0"
        btn = result.find_by_attribute("data-testid", "increment-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert count_el.textContent == "1"


@pytest.mark.spec("TEST-COMPOSABLE-002")
def test_reactive_computed():
    from my_app.pages.signal import ReactivePage

    with TestRenderer.render(ReactivePage) as result:
        doubled_el = result.find_by_attribute("data-testid", "doubled")
        assert doubled_el is not None
        assert doubled_el.textContent == "0"
        btn = result.find_by_attribute("data-testid", "increment-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert doubled_el.textContent == "2"


@pytest.mark.spec("TEST-COMP-028")
def test_repeat_add_items():
    from my_app.pages.repeat import RepeatPage

    with TestRenderer.render(RepeatPage) as result:
        assert "<li" not in result.to_html()

        btn = result.find_by_attribute("data-testid", "add-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 1

        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 2


@pytest.mark.spec("TEST-COMP-028")
def test_repeat_remove_items():
    from my_app.pages.repeat import RepeatPage

    with TestRenderer.render(RepeatPage) as result:
        btn = result.find_by_attribute("data-testid", "add-btn")
        assert btn is not None
        for _ in range(3):
            btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 3

        btn_remove = result.find_by_attribute("data-testid", "remove-btn")
        assert btn_remove is not None
        btn_remove.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 2

        btn_remove.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 1

        btn_remove.dispatchEvent(VirtualDOMEvent("click"))
        assert "<li" not in result.to_html()


@pytest.mark.spec("TEST-ELEM-006")
def test_keyed_repeat_add_items():
    from my_app.pages.keyed_repeat import KeyedRepeatPage

    with TestRenderer.render(KeyedRepeatPage) as result:
        assert "<li" not in result.to_html()

        btn = result.find_by_attribute("data-testid", "keyed-add-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 1

        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 2


@pytest.mark.spec("TEST-COMP-018")
def test_keyed_repeat_remove_first():
    from my_app.pages.keyed_repeat import KeyedRepeatPage

    with TestRenderer.render(KeyedRepeatPage) as result:
        btn = result.find_by_attribute("data-testid", "keyed-add-btn")
        assert btn is not None
        for _ in range(3):
            btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 3

        btn_remove = result.find_by_attribute("data-testid", "keyed-remove-first-btn")
        assert btn_remove is not None
        btn_remove.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 2


@pytest.mark.spec("TEST-ELEM-006")
def test_keyed_repeat_insert_at_start():
    from my_app.pages.keyed_repeat import KeyedRepeatPage

    with TestRenderer.render(KeyedRepeatPage) as result:
        btn = result.find_by_attribute("data-testid", "keyed-add-btn")
        assert btn is not None
        for _ in range(2):
            btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 2

        btn_insert = result.find_by_attribute("data-testid", "keyed-add-start-btn")
        assert btn_insert is not None
        btn_insert.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 3


@pytest.mark.spec("TEST-LIST-007")
def test_dict_repeat_add_items():
    from my_app.pages.dict_repeat import DictRepeatPage

    with TestRenderer.render(DictRepeatPage) as result:
        assert "<li" not in result.to_html()

        btn = result.find_by_attribute("data-testid", "dict-add-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 1

        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 2


@pytest.mark.spec("TEST-LIST-007")
def test_dict_repeat_remove_first():
    from my_app.pages.dict_repeat import DictRepeatPage

    with TestRenderer.render(DictRepeatPage) as result:
        btn = result.find_by_attribute("data-testid", "dict-add-btn")
        assert btn is not None
        for _ in range(3):
            btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 3

        btn_remove = result.find_by_attribute("data-testid", "dict-remove-first-btn")
        assert btn_remove is not None
        btn_remove.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 2


@pytest.mark.spec("TEST-LIST-007")
def test_dict_repeat_clear():
    from my_app.pages.dict_repeat import DictRepeatPage

    with TestRenderer.render(DictRepeatPage) as result:
        btn = result.find_by_attribute("data-testid", "dict-add-btn")
        assert btn is not None
        for _ in range(2):
            btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("<li") == 2

        btn_clear = result.find_by_attribute("data-testid", "dict-clear-btn")
        assert btn_clear is not None
        btn_clear.dispatchEvent(VirtualDOMEvent("click"))
        assert "<li" not in result.to_html()


@pytest.mark.spec("TEST-ELEM-045")
def test_nested_dynamic_initial_list():
    from my_app.pages.nested_dynamic import NestedDynamicPage

    with TestRenderer.render(NestedDynamicPage) as result:
        assert "list-view" in result.to_html()
        assert "grid-view" not in result.to_html()
        assert result.to_html().count("list-item") == 3


@pytest.mark.spec("TEST-ELEM-045")
def test_nested_dynamic_switch_to_grid():
    from my_app.pages.nested_dynamic import NestedDynamicPage

    with TestRenderer.render(NestedDynamicPage) as result:
        btn = result.find_by_attribute("data-testid", "grid-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert "grid-view" in result.to_html()
        assert "list-view" not in result.to_html()
        assert result.to_html().count("grid-item") == 3


@pytest.mark.spec("TEST-ELEM-045")
def test_nested_dynamic_switch_back():
    from my_app.pages.nested_dynamic import NestedDynamicPage

    with TestRenderer.render(NestedDynamicPage) as result:
        grid_btn = result.find_by_attribute("data-testid", "grid-btn")
        assert grid_btn is not None
        grid_btn.dispatchEvent(VirtualDOMEvent("click"))
        assert "grid-view" in result.to_html()

        list_btn = result.find_by_attribute("data-testid", "list-btn")
        assert list_btn is not None
        list_btn.dispatchEvent(VirtualDOMEvent("click"))
        assert "list-view" in result.to_html()
        assert "grid-view" not in result.to_html()
        assert result.to_html().count("list-item") == 3


@pytest.mark.spec("TEST-ELEM-045")
def test_nested_dynamic_add_item():
    from my_app.pages.nested_dynamic import NestedDynamicPage

    with TestRenderer.render(NestedDynamicPage) as result:
        assert result.to_html().count("list-item") == 3

        btn = result.find_by_attribute("data-testid", "add-item-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("list-item") == 4


@pytest.mark.spec("TEST-ELEM-045")
def test_nested_dynamic_add_then_switch():
    from my_app.pages.nested_dynamic import NestedDynamicPage

    with TestRenderer.render(NestedDynamicPage) as result:
        add_btn = result.find_by_attribute("data-testid", "add-item-btn")
        assert add_btn is not None
        add_btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("list-item") == 4

        grid_btn = result.find_by_attribute("data-testid", "grid-btn")
        assert grid_btn is not None
        grid_btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("grid-item") == 4


@pytest.mark.spec("TEST-ELEM-045")
def test_nested_dynamic_remove_first():
    from my_app.pages.nested_dynamic import NestedDynamicPage

    with TestRenderer.render(NestedDynamicPage) as result:
        assert result.to_html().count("list-item") == 3

        btn = result.find_by_attribute("data-testid", "remove-first-btn")
        assert btn is not None
        btn.dispatchEvent(VirtualDOMEvent("click"))
        assert result.to_html().count("list-item") == 2


@pytest.mark.spec("TEST-COMP-003")
def test_di_provide_inject_from_parent():
    from my_app.pages.di_test import DiProviderWrapper

    with TestRenderer.render(DiProviderWrapper) as result:
        assert "dark-theme" in result.to_html()

        child = result.find_by_attribute("data-testid", "child-theme")
        assert child is not None
        assert child.textContent == "dark-theme"


@pytest.mark.spec("TEST-DI-001")
def test_di_inject_from_app_level():
    from my_app.keys import AppThemeKey
    from my_app.pages.di_test import DiInjectPage

    from webcompy.app import WebComPyApp, WebComPyAppConfig
    from webcompy_testing import render_app_html

    app = WebComPyApp(root_component=DiInjectPage, config=WebComPyAppConfig(base_url="/"))
    app.provide(AppThemeKey, "app-dark-theme")
    html_str = render_app_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
    )
    assert "app-dark-theme" in html_str


@pytest.mark.spec("TEST-COMP-011")
def test_reactive_list_operations():
    from my_app.pages.signal import ReactivePage

    with TestRenderer.render(ReactivePage) as result:
        list_count = result.find_by_attribute("data-testid", "list-count")
        assert list_count is not None
        assert list_count.textContent == "3"

        add_btn = result.find_by_attribute("data-testid", "list-add-btn")
        assert add_btn is not None
        add_btn.dispatchEvent(VirtualDOMEvent("click"))
        assert list_count.textContent == "4"

        remove_btn = result.find_by_attribute("data-testid", "list-remove-btn")
        assert remove_btn is not None
        remove_btn.dispatchEvent(VirtualDOMEvent("click"))
        assert list_count.textContent == "3"


@pytest.mark.spec("TEST-COMP-011")
def test_reactive_dict_operations():
    from my_app.pages.signal import ReactivePage

    with TestRenderer.render(ReactivePage) as result:
        dict_count = result.find_by_attribute("data-testid", "dict-count")
        assert dict_count is not None
        assert dict_count.textContent == "1"

        add_btn = result.find_by_attribute("data-testid", "dict-add-btn")
        assert add_btn is not None
        add_btn.dispatchEvent(VirtualDOMEvent("click"))
        assert dict_count.textContent == "2"


@pytest.mark.spec("TEST-CSSSTYLE-007")
def test_scoped_style_attribute_selector():
    from my_app.pages.component_styling import ScopedStylePage, ScopedStylePageStyles

    from webcompy_testing import create_test_app, render_app_html

    app = create_test_app(root_component=ScopedStylePage, base_url="/")
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    assert "@layer app" in html_str
    assert f".{ScopedStylePageStyles.root}" in html_str
    assert ".styled-text" in html_str
    assert "webcompy-cid" not in html_str


@pytest.mark.spec("TEST-CSSSTYLE-003")
def test_scoped_style_top_level_media_query():
    from my_app.pages.component_styling import ScopedStylePage

    from webcompy_testing import create_test_app, render_app_html

    app = create_test_app(root_component=ScopedStylePage, base_url="/")
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    assert "@media (max-width: 768px)" in html_str
    assert ".media-text" in html_str
    assert ".top-level-media-text" in html_str
    assert ":hover {" in html_str
    assert "@media[webcompy-cid" not in html_str
    assert "webcompy-cid" not in html_str


@pytest.mark.spec("TEST-COMP-010")
def test_lifecycle_hooks_fire():
    from my_app.pages.lifecycle import LifecyclePage

    with TestRenderer.render(LifecyclePage) as result:
        render_count = result.find_by_attribute("data-testid", "render-count")
        assert render_count is not None
        assert render_count.textContent == "1"
