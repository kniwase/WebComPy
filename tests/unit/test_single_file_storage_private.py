from __future__ import annotations

import logging as std_logging
from types import SimpleNamespace
from typing import Any

import webcompy.ports._browser._storage as browser_storage_mod
import webcompy.storage._composable as storage_composable_mod
from webcompy import use_local_storage, use_session_storage
from webcompy.di._scope import DIScope
from webcompy.ports._browser._storage import BrowserStoragePort


class TestStorageUnavailableFallback:
    def test_browser_storage_port_null_origin_marks_storage_unavailable(self, monkeypatch, caplog) -> None:
        class _ThrowingStorage:
            def getItem(self, _k: str) -> str | None:
                raise AssertionError("Should not access localStorage when origin is null")

            def setItem(self, _k: str, _v: str) -> None:
                raise AssertionError("Should not access localStorage when origin is null")

            def removeItem(self, _k: str) -> None:
                raise AssertionError("Should not access localStorage when origin is null")

        win = SimpleNamespace(
            origin="null",
            localStorage=_ThrowingStorage(),
            sessionStorage=_ThrowingStorage(),
            addEventListener=lambda *_a: None,
            removeEventListener=lambda *_a: None,
        )
        monkeypatch.setattr(browser_storage_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(browser_storage_mod, "_raw_browser", SimpleNamespace(window=win))
        monkeypatch.setattr(browser_storage_mod, "is_js_none", lambda v: v is None)
        monkeypatch.setattr(
            browser_storage_mod, "import_module", lambda _name: SimpleNamespace(create_proxy=lambda fn: fn)
        )

        with caplog.at_level(std_logging.WARNING):
            port = BrowserStoragePort()
            assert port.storage_unavailable is True
            assert port.get_item("local", "k") is None
            port.set_item("local", "k", "v")
            port.remove_item("session", "k")
            unsub = port.subscribe_storage("k", lambda _v: None)
            unsub()

        assert any("storage_unavailable" in r.message for r in caplog.records)

    def test_browser_storage_port_security_error_marks_storage_unavailable(self, monkeypatch, caplog) -> None:
        class _SecurityErrorWindow:
            origin = "https://example.com"

            @property
            def localStorage(self):
                raise RuntimeError("SecurityError: storage disabled")

            @property
            def sessionStorage(self):
                raise RuntimeError("SecurityError: storage disabled")

            def addEventListener(self, *_a: Any) -> None:
                pass

            def removeEventListener(self, *_a: Any) -> None:
                pass

        monkeypatch.setattr(browser_storage_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(browser_storage_mod, "_raw_browser", SimpleNamespace(window=_SecurityErrorWindow()))
        monkeypatch.setattr(browser_storage_mod, "is_js_none", lambda v: v is None)
        monkeypatch.setattr(
            browser_storage_mod, "import_module", lambda _name: SimpleNamespace(create_proxy=lambda fn: fn)
        )

        with caplog.at_level(std_logging.WARNING):
            port = BrowserStoragePort()
            assert port.storage_unavailable is False
            assert port.get_item("local", "k") is None
            assert port.storage_unavailable is True
            port.set_item("local", "k", "v")
            port.remove_item("session", "k")

        assert any("storage_unavailable" in r.message for r in caplog.records)

    def test_browser_storage_port_destroys_proxy_when_add_event_listener_fails(self, monkeypatch, caplog) -> None:
        destroyed = []

        class _FakeProxy:
            def __init__(self, fn: Any) -> None:
                self.fn = fn

            def destroy(self) -> None:
                destroyed.append(True)

        class _FailingListenerWindow:
            origin = "https://example.com"

            def addEventListener(self, *_a: Any) -> None:
                raise RuntimeError("SecurityError: storage listener blocked")

            def removeEventListener(self, *_a: Any) -> None:
                pass

        monkeypatch.setattr(browser_storage_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(browser_storage_mod, "_raw_browser", SimpleNamespace(window=_FailingListenerWindow()))
        monkeypatch.setattr(browser_storage_mod, "is_js_none", lambda v: v is None)
        monkeypatch.setattr(
            browser_storage_mod, "import_module", lambda _name: SimpleNamespace(create_proxy=_FakeProxy)
        )

        with caplog.at_level(std_logging.WARNING):
            port = BrowserStoragePort()
            unsub = port.subscribe_storage("k", lambda _v: None)
            assert port.storage_unavailable is True
            assert port._attached is False
            assert port._proxy is None
            assert destroyed == [True]
            unsub()

        assert any("storage_unavailable" in r.message for r in caplog.records)

    def test_composable_direct_browser_null_origin_falls_back_gracefully(self, monkeypatch, caplog) -> None:
        monkeypatch.setattr(storage_composable_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(storage_composable_mod, "_browser_window", lambda: SimpleNamespace(origin="null"))

        with caplog.at_level(std_logging.WARNING):
            sig = use_local_storage("theme", "light")
            assert sig.value == "light"
            sig.value = "dark"
            assert sig.value == "dark"

        assert any("storage_unavailable" in r.message for r in caplog.records)

    def test_composable_direct_browser_deduplicates_warnings_per_di_scope(self, monkeypatch, caplog) -> None:
        win = SimpleNamespace(origin="null")
        monkeypatch.setattr(storage_composable_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(storage_composable_mod, "_browser_window", lambda: win)

        with caplog.at_level(std_logging.WARNING):
            root1 = DIScope()
            with root1:
                use_local_storage("a", 1)
                use_session_storage("b", 2)
                child = root1.create_child()
                with child:
                    use_local_storage("c", 3)

            warnings_after_first_scope = [r for r in caplog.records if "storage_unavailable" in r.message]
            assert len(warnings_after_first_scope) == 1

            root2 = DIScope()
            with root2:
                use_local_storage("d", 4)

            warnings_after_second_scope = [r for r in caplog.records if "storage_unavailable" in r.message]
            assert len(warnings_after_second_scope) == 2

    def test_composable_direct_browser_deduplicates_warnings_on_shared_window_without_scope(
        self, monkeypatch, caplog
    ) -> None:
        win = SimpleNamespace(origin="null")
        monkeypatch.setattr(storage_composable_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(storage_composable_mod, "_browser_window", lambda: win)
        monkeypatch.setattr(storage_composable_mod, "_get_app_di_scope", lambda: None)

        with caplog.at_level(std_logging.WARNING):
            s1 = use_local_storage("a", "one")
            s2 = use_session_storage("b", "two")
            s1.value = "updated"
            assert s1.value == "updated"
            assert s2.value == "two"

        warnings = [r for r in caplog.records if "storage_unavailable" in r.message]
        assert len(warnings) == 1

    def test_composable_raw_storage_security_error_latches_and_warns_once(self, monkeypatch, caplog) -> None:
        class _SecErrStorage:
            def __init__(self, *, fail_get: bool) -> None:
                self.fail_get = fail_get
                self.set_attempts = 0

            def getItem(self, _k: str) -> str | None:
                if self.fail_get:
                    raise RuntimeError("SecurityError: read denied")
                return None

            def setItem(self, _k: str, _v: str) -> None:
                self.set_attempts += 1
                raise RuntimeError("SecurityError: write denied")

        win = SimpleNamespace(origin="https://example.com")
        monkeypatch.setattr(storage_composable_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(storage_composable_mod, "_browser_window", lambda: win)
        monkeypatch.setattr(storage_composable_mod, "_js_ffi_is_none", lambda v: v is None)

        with DIScope():
            read_denied = _SecErrStorage(fail_get=True)
            monkeypatch.setattr(storage_composable_mod, "_local_storage", lambda: read_denied)
            with caplog.at_level(std_logging.WARNING):
                sig1 = use_local_storage("k1", "default")
                sig1.value = "next1"
                sig1.value = "next2"
                assert sig1.value == "next2"
                assert read_denied.set_attempts == 0

                write_denied = _SecErrStorage(fail_get=False)
                monkeypatch.setattr(storage_composable_mod, "_session_storage", lambda: write_denied)
                sig2 = use_session_storage("k2", "init")
                sig2.value = "v1"
                sig2.value = "v2"
                assert sig2.value == "v2"
                assert write_denied.set_attempts == 1

        warnings = [r for r in caplog.records if "storage_unavailable" in r.message]
        assert len(warnings) == 1

    def test_storage_sync_registry_destroys_proxy_when_add_event_listener_fails(self, monkeypatch, caplog) -> None:
        destroyed: list[bool] = []

        class _FakeProxy:
            def __init__(self, fn: Any) -> None:
                self.fn = fn

            def destroy(self) -> None:
                destroyed.append(True)

        class _FailingListenerWindow:
            origin = "https://example.com"

            def addEventListener(self, *_a: Any) -> None:
                raise RuntimeError("SecurityError: storage listener blocked")

        monkeypatch.setattr(storage_composable_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(storage_composable_mod, "_browser_window", lambda: _FailingListenerWindow())
        monkeypatch.setattr(storage_composable_mod, "_create_event_proxy", _FakeProxy)

        registry = storage_composable_mod._StorageSyncRegistry()
        with DIScope(), caplog.at_level(std_logging.WARNING):
            registry.subscribe("k", lambda _v: None)

        assert registry._attached is False
        assert registry._proxy is None
        assert destroyed == [True]
        assert any("storage_unavailable" in r.message for r in caplog.records)
