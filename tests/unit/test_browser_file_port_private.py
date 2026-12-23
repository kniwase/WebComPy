"""Unit tests for fake and server blob, file, download ports and FakeDOMNode.click."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pytest


def test_browser_file_port_extraction_priority_and_has_file_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    import webcompy.ports._browser._file as browser_file_mod
    from webcompy.ports._browser._file import BrowserFilePort, _BrowserLocalFile

    class _FakeJsNull:
        def __bool__(self) -> bool:
            return False

        def __getattr__(self, name: str) -> object:
            raise TypeError(f"Cannot read properties of null (reading '{name}')")

    js_null = _FakeJsNull()
    monkeypatch.setattr(
        browser_file_mod,
        "_resolve_web_globals",
        lambda *_a, **_kw: SimpleNamespace(
            pyodide=SimpleNamespace(ffi=SimpleNamespace(is_none=lambda v: v is None or v is js_null))
        ),
    )

    port = BrowserFilePort()

    fake_js_2 = SimpleNamespace(name="drop.png", size=34, type="image/png", lastModified=200)
    fake_js_3 = SimpleNamespace(name="input.txt", size=5, type="text/plain", lastModified=300)

    # 1. Native dataTransfer.files and dataTransfer.types
    dt_ev = SimpleNamespace(
        dataTransfer=SimpleNamespace(files=[fake_js_2], types=["text/plain", "Files"]),
        target=SimpleNamespace(files=[fake_js_3]),
    )
    assert port.has_file_payload(dt_ev) is True  # type: ignore[arg-type]
    dt_files = port.extract_files(dt_ev)  # type: ignore[arg-type]
    assert len(dt_files) == 1
    assert isinstance(dt_files[0], _BrowserLocalFile)
    assert [f.name for f in dt_files] == ["drop.png"]

    text_drag_ev = SimpleNamespace(
        dataTransfer=SimpleNamespace(files=[], types=["text/plain"]),
        target=None,
    )
    assert port.has_file_payload(text_drag_ev) is False  # type: ignore[arg-type]

    # 2. Native target.files / currentTarget.files fallback (with JS null dataTransfer)
    input_ev = SimpleNamespace(
        dataTransfer=js_null,
        target=SimpleNamespace(files=[fake_js_3]),
        currentTarget=js_null,
    )
    assert port.has_file_payload(input_ev) is True  # type: ignore[arg-type]
    assert [f.name for f in port.extract_files(input_ev)] == ["input.txt"]  # type: ignore[arg-type]

    ct_ev = SimpleNamespace(
        dataTransfer=None,
        target=SimpleNamespace(files=[]),
        currentTarget=SimpleNamespace(files=[fake_js_3]),
    )
    assert port.has_file_payload(ct_ev) is True  # type: ignore[arg-type]
    assert [f.name for f in port.extract_files(ct_ev)] == ["input.txt"]  # type: ignore[arg-type]
