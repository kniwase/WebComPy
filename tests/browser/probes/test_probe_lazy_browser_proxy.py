"""Lazy ``_PyodideBrowserModule`` delegation and live ``window`` globals contract.

Contract codified as observed in direct Pyodide:

- ``webcompy.ports._browser._raw.browser`` exposes ``pyodide`` (with
  ``pyodide.ffi``) and live ``js``/``window`` properties via ``__getattr__``
  without populating ``window`` attributes eagerly in ``__init__`` or caching
  mutable globals inside ``browser.__dict__``.
- Late-attached or overwritten ``window`` properties are observable on the
  next ``getattr(browser, name)`` lookup and appear in ``dir(browser)``.
- Private underscore-prefixed lookups and missing globals raise
  ``AttributeError``.
"""

from __future__ import annotations


def test_lazy_browser_proxy_exposes_core_globals_without_caching_window_attrs(app) -> None:
    from webcompy.ports._browser._raw import browser

    assert browser is not None
    assert "pyodide" in browser.__dict__
    assert hasattr(browser.pyodide, "ffi")
    assert "document" not in browser.__dict__
    assert "window" not in browser.__dict__

    doc = browser.document
    el = doc.createElement("div")
    assert el.tagName == "DIV"
    assert "document" not in browser.__dict__


def test_lazy_browser_proxy_tracks_late_attached_and_updated_window_globals(app) -> None:
    import js

    from webcompy.ports._browser._raw import browser

    assert browser is not None
    prop = "wcProbeLateGlobal"
    js.Reflect.deleteProperty(js.window, prop)
    try:
        assert not hasattr(browser, prop)

        js.window.wcProbeLateGlobal = "first-value"
        assert getattr(browser, prop) == "first-value"
        assert prop in dir(browser)
        assert prop not in browser.__dict__

        js.window.wcProbeLateGlobal = "second-value"
        assert getattr(browser, prop) == "second-value"
    finally:
        js.Reflect.deleteProperty(js.window, prop)


def test_lazy_browser_proxy_dir_and_missing_attributes(app) -> None:
    from webcompy.ports._browser._raw import browser

    assert browser is not None
    names = dir(browser)
    assert "document" in names
    assert "pyodide" in names

    try:
        _ = browser._private_attribute_must_fail
    except AttributeError:
        pass
    else:
        raise AssertionError("Expected AttributeError for private underscore attribute")

    try:
        _ = browser.nonexistentWindowGlobalForProbeTest
    except AttributeError:
        pass
    else:
        raise AssertionError("Expected AttributeError for missing window global")
