# browser-dualrun: skip
from __future__ import annotations

import io
import sys
from collections.abc import Callable, Sequence
from dataclasses import FrozenInstanceError
from typing import Any

import pytest

import webcompy_cli
from webcompy_cli._init_prompt import (
    PromptOption,
    confirm,
    multiselect,
    read_key_from_reader,
    render_multiselect_frame,
    render_select_frame,
    select,
    supports_ansi_terminal,
    text,
    with_raw_terminal,
)

_OPTIONS: tuple[PromptOption, ...] = (
    PromptOption(value="alpha", label="Alpha", hint="first hint", detail="Alpha detail block"),
    PromptOption(value="beta", label="Beta", hint="second hint", detail="Beta detail block"),
    PromptOption(value="gamma", label="Gamma", hint="third hint", detail="Gamma detail block"),
)


class _FakeBackend:
    def __init__(
        self,
        *,
        text_result: str = "entered text",
        confirm_result: bool = True,
        multiselect_result: Sequence[str] = ("alpha", "gamma"),
    ) -> None:
        self._text_result = text_result
        self._confirm_result = confirm_result
        self._multiselect_result = list(multiselect_result)
        self.select_calls: list[tuple[str, tuple[str, ...], int]] = []
        self.multiselect_calls: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = []
        self.text_calls: list[tuple[str, str]] = []
        self.confirm_calls: list[tuple[str, bool]] = []

    @property
    def is_tty(self) -> bool:
        return True

    @property
    def supports_ansi(self) -> bool:
        return True

    def select(self, prompt: str, options: Sequence[PromptOption], default_index: int = 0) -> str:
        self.select_calls.append((prompt, tuple(option.value for option in options), default_index))
        if 0 <= default_index < len(options):
            return options[default_index].value
        return ""

    def multiselect(self, prompt: str, options: Sequence[PromptOption], defaults: Sequence[str] = ()) -> list[str]:
        self.multiselect_calls.append((prompt, tuple(option.value for option in options), tuple(defaults)))
        return list(self._multiselect_result)

    def text(self, prompt: str, default: str = "") -> str:
        self.text_calls.append((prompt, default))
        return self._text_result

    def confirm(self, prompt: str, default: bool = False) -> bool:
        self.confirm_calls.append((prompt, default))
        return self._confirm_result


class _TtyStringIO(io.StringIO):
    def isatty(self) -> bool:
        return True


class _RawTerminalRecorder:
    def __init__(self) -> None:
        self.events: list[str] = []
        self.original_attrs: list[str] = ["original-attrs"]
        self.get_calls: list[int] = []
        self.setraw_calls: list[int] = []
        self.restore_calls: list[tuple[int, int, Any]] = []

    def tcgetattr(self, fd: int) -> Any:
        self.events.append("tcgetattr")
        self.get_calls.append(fd)
        return self.original_attrs

    def setraw(self, fd: int) -> Any:
        self.events.append("setraw")
        self.setraw_calls.append(fd)
        return None

    def tcsetattr(self, fd: int, when: int, attrs: Any) -> None:
        self.events.append("tcsetattr")
        self.restore_calls.append((fd, when, attrs))

    def run_ok(self) -> str:
        self.events.append("fn")
        return "fn-result"

    def run_runtime_error(self) -> str:
        self.events.append("fn")
        raise RuntimeError("boom")

    def run_keyboard_interrupt(self) -> str:
        self.events.append("fn")
        raise KeyboardInterrupt


def _reader_for(sequence: str) -> Callable[[], str]:
    iterator = iter(sequence)
    return lambda: next(iterator)


def _run_with_raw(recorder: _RawTerminalRecorder, fn: Callable[[], str]) -> str:
    return with_raw_terminal(
        0,
        fn,
        tcgetattr=recorder.tcgetattr,
        tcsetattr=recorder.tcsetattr,
        setraw=recorder.setraw,
    )


def _assert_numbered_lines(output: str) -> None:
    for index, option in enumerate(_OPTIONS, start=1):
        assert f"{index}. {option.label} — {option.hint}" in output


def _run_numbered_select(
    monkeypatch: pytest.MonkeyPatch, input_text: str, *, default_index: int = 0
) -> tuple[str, str]:
    stdout = io.StringIO()
    monkeypatch.setattr(sys, "stdin", io.StringIO(input_text))
    monkeypatch.setattr(sys, "stdout", stdout)
    result = select("Pick one:", list(_OPTIONS), default_index=default_index)
    return result, stdout.getvalue()


def _run_numbered_multiselect(
    monkeypatch: pytest.MonkeyPatch, input_text: str, *, defaults: Sequence[str] = ()
) -> tuple[list[str], str]:
    stdout = io.StringIO()
    monkeypatch.setattr(sys, "stdin", io.StringIO(input_text))
    monkeypatch.setattr(sys, "stdout", stdout)
    result = multiselect("Pick many:", list(_OPTIONS), defaults=defaults)
    return result, stdout.getvalue()


def test_prompt_option_defaults_and_frozen() -> None:
    option = PromptOption(value="alpha", label="Alpha")

    assert option.hint == ""
    assert option.detail == ""
    field_name = "value"
    with pytest.raises(FrozenInstanceError):
        setattr(option, field_name, "beta")


def test_select_delegates_to_backend() -> None:
    backend = _FakeBackend()

    result = select("Pick one:", list(_OPTIONS), default_index=1, backend=backend)

    assert result == "beta"
    assert backend.select_calls == [("Pick one:", ("alpha", "beta", "gamma"), 1)]


def test_multiselect_delegates_to_backend() -> None:
    backend = _FakeBackend()

    result = multiselect("Pick many:", list(_OPTIONS), defaults=("alpha",), backend=backend)

    assert result == ["alpha", "gamma"]
    assert backend.multiselect_calls == [("Pick many:", ("alpha", "beta", "gamma"), ("alpha",))]


def test_text_delegates_to_backend() -> None:
    backend = _FakeBackend()

    result = text("Your name?", default="default-name", backend=backend)

    assert result == "entered text"
    assert backend.text_calls == [("Your name?", "default-name")]


def test_confirm_delegates_to_backend() -> None:
    backend = _FakeBackend(confirm_result=True)

    result = confirm("Proceed?", default=False, backend=backend)

    assert result is True
    assert backend.confirm_calls == [("Proceed?", False)]


def test_supports_ansi_terminal_false_with_no_color() -> None:
    stream = _TtyStringIO()

    assert supports_ansi_terminal(stream, {"NO_COLOR": "1", "TERM": "xterm-256color"}) is False


def test_supports_ansi_terminal_false_with_dumb_term() -> None:
    stream = _TtyStringIO()

    assert supports_ansi_terminal(stream, {"TERM": "dumb"}) is False


def test_supports_ansi_terminal_false_for_non_tty() -> None:
    stream = io.StringIO()

    assert supports_ansi_terminal(stream, {"TERM": "xterm-256color"}) is False


def test_supports_ansi_terminal_true_for_ansi_tty() -> None:
    stream = _TtyStringIO()

    assert supports_ansi_terminal(stream, {"TERM": "xterm-256color"}) is True


def test_supports_ansi_terminal_uses_os_environ_when_env_is_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.delenv("NO_COLOR", raising=False)
    stream = _TtyStringIO()

    assert supports_ansi_terminal(stream) is True


def test_render_select_frame_shows_hints_and_focused_detail() -> None:
    frame = render_select_frame("Pick a flavour:", list(_OPTIONS), 0)

    assert "Pick a flavour:" in frame
    for option in _OPTIONS:
        assert option.label in frame
        assert option.hint in frame
    assert _OPTIONS[0].detail in frame
    assert _OPTIONS[1].detail not in frame
    assert _OPTIONS[2].detail not in frame


def test_render_select_frame_detail_follows_cursor() -> None:
    first_frame = render_select_frame("Pick a flavour:", list(_OPTIONS), 0)
    second_frame = render_select_frame("Pick a flavour:", list(_OPTIONS), 1)

    assert first_frame != second_frame
    assert _OPTIONS[1].detail in second_frame
    assert _OPTIONS[0].detail not in second_frame


def test_render_multiselect_frame_shows_hints_and_focused_detail() -> None:
    frame = render_multiselect_frame("Pick extras:", list(_OPTIONS), 0, {"alpha"})
    unselected_frame = render_multiselect_frame("Pick extras:", list(_OPTIONS), 0, set())

    assert "Pick extras:" in frame
    for option in _OPTIONS:
        assert option.label in frame
        assert option.hint in frame
    assert _OPTIONS[0].detail in frame
    assert _OPTIONS[1].detail not in frame
    assert _OPTIONS[2].detail not in frame
    assert frame != unselected_frame


def test_render_multiselect_frame_detail_follows_cursor() -> None:
    first_frame = render_multiselect_frame("Pick extras:", list(_OPTIONS), 0, set())
    second_frame = render_multiselect_frame("Pick extras:", list(_OPTIONS), 2, set())

    assert first_frame != second_frame
    assert _OPTIONS[2].detail in second_frame
    assert _OPTIONS[0].detail not in second_frame


@pytest.mark.parametrize(
    ("sequence", "expected"),
    [
        ("\x1b[A", "up"),
        ("\x1b[B", "down"),
        ("j", "j"),
        ("k", "k"),
        (" ", " "),
        ("\r", "enter"),
        ("\n", "enter"),
    ],
)
def test_read_key_from_reader_parses_keys(sequence: str, expected: str) -> None:
    assert read_key_from_reader(_reader_for(sequence)) == expected


def test_read_key_from_reader_raises_keyboard_interrupt_on_ctrl_c() -> None:
    with pytest.raises(KeyboardInterrupt):
        read_key_from_reader(_reader_for("\x03"))


def test_with_raw_terminal_restores_on_normal_return() -> None:
    recorder = _RawTerminalRecorder()

    result = _run_with_raw(recorder, recorder.run_ok)

    assert result == "fn-result"
    assert recorder.events == ["tcgetattr", "setraw", "fn", "tcsetattr"]
    assert recorder.get_calls == [0]
    assert recorder.setraw_calls == [0]
    assert len(recorder.restore_calls) == 1
    assert recorder.restore_calls[0][0] == 0
    assert recorder.restore_calls[0][2] is recorder.original_attrs


def test_with_raw_terminal_restores_on_runtime_error() -> None:
    recorder = _RawTerminalRecorder()

    with pytest.raises(RuntimeError, match="boom"):
        _run_with_raw(recorder, recorder.run_runtime_error)

    assert recorder.events == ["tcgetattr", "setraw", "fn", "tcsetattr"]
    assert len(recorder.restore_calls) == 1
    assert recorder.restore_calls[0][2] is recorder.original_attrs


def test_with_raw_terminal_restores_on_keyboard_interrupt() -> None:
    recorder = _RawTerminalRecorder()

    with pytest.raises(KeyboardInterrupt):
        _run_with_raw(recorder, recorder.run_keyboard_interrupt)

    assert recorder.events == ["tcgetattr", "setraw", "fn", "tcsetattr"]
    assert len(recorder.restore_calls) == 1
    assert recorder.restore_calls[0][2] is recorder.original_attrs


def test_numbered_select_uses_default_on_empty_input(monkeypatch: pytest.MonkeyPatch) -> None:
    result, output = _run_numbered_select(monkeypatch, "\n", default_index=1)

    assert result == "beta"
    _assert_numbered_lines(output)


def test_numbered_select_retries_on_invalid_input(monkeypatch: pytest.MonkeyPatch) -> None:
    result, output = _run_numbered_select(monkeypatch, "9\n2\n", default_index=0)

    assert result == "beta"
    _assert_numbered_lines(output)


def test_numbered_select_accepts_valid_number(monkeypatch: pytest.MonkeyPatch) -> None:
    result, output = _run_numbered_select(monkeypatch, "3\n", default_index=0)

    assert result == "gamma"
    _assert_numbered_lines(output)


def test_numbered_multiselect_accepts_comma_separated_numbers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result, output = _run_numbered_multiselect(monkeypatch, "1,3\n")

    assert result == ["alpha", "gamma"]
    _assert_numbered_lines(output)


def test_numbered_multiselect_empty_input_keeps_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    result, output = _run_numbered_multiselect(monkeypatch, "\n", defaults=("beta",))

    assert result == ["beta"]
    _assert_numbered_lines(output)


def test_numbered_multiselect_none_clears_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    result, output = _run_numbered_multiselect(monkeypatch, "none\n", defaults=("alpha", "beta"))

    assert result == []
    _assert_numbered_lines(output)


def test_public_all_excludes_prompt_stubs() -> None:
    assert webcompy_cli.__all__ == [
        "create_asgi_app",
        "discover_config",
        "generate_static_site",
        "prebuild_app",
        "run_inspect",
        "run_server",
    ]
    for name in ("PromptOption", "PromptBackend", "select", "multiselect", "text", "confirm"):
        assert name not in webcompy_cli.__all__
