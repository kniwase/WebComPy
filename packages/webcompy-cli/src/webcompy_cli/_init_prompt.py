"""Interactive prompt primitives for project scaffolding."""

from __future__ import annotations

import importlib
import os
import platform
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, TextIO, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class PromptOption:
    """A single selectable choice in an interactive prompt.

    Attributes:
        value: Machine-readable result returned when the option is chosen.
        label: Human-readable text shown for the option.
        hint: Short inline description shown next to the label.
        detail: Longer description shown for the focused option.

    """

    value: str
    label: str
    hint: str = ""
    detail: str = ""


class PromptBackend(Protocol):
    """Pluggable terminal interaction backend for interactive prompts."""

    @property
    def is_tty(self) -> bool:
        """Return whether the backend input stream is a terminal."""
        ...

    @property
    def supports_ansi(self) -> bool:
        """Return whether the backend can render ANSI escape sequences."""
        ...

    def select(self, prompt: str, options: Sequence[PromptOption], default_index: int = 0) -> str:
        """Prompt the user to choose exactly one option.

        Args:
            prompt: Question text shown to the user.
            options: Available choices.
            default_index: Index of the option preselected by default.

        Returns:
            The ``value`` of the chosen option.

        """
        ...

    def multiselect(self, prompt: str, options: Sequence[PromptOption], defaults: Sequence[str] = ()) -> list[str]:
        """Prompt the user to choose zero or more options.

        Args:
            prompt: Question text shown to the user.
            options: Available choices.
            defaults: Values preselected by default.

        Returns:
            The ``value`` of each chosen option.

        """
        ...

    def text(self, prompt: str, default: str = "") -> str:
        """Prompt the user for a single line of text.

        Args:
            prompt: Question text shown to the user.
            default: Text returned when the user enters nothing.

        Returns:
            The entered text, or ``default`` when nothing was entered.

        """
        ...

    def confirm(self, prompt: str, default: bool = False) -> bool:
        """Prompt the user to confirm or decline.

        Args:
            prompt: Question text shown to the user.
            default: Answer returned when the user enters nothing.

        Returns:
            True when confirmed, False otherwise.

        """
        ...


def select(
    prompt: str,
    options: Sequence[PromptOption],
    *,
    default_index: int = 0,
    backend: PromptBackend | None = None,
) -> str:
    """Choose one option through a prompt backend.

    Args:
        prompt: Question text shown to the user.
        options: Available choices.
        default_index: Index of the option preselected by default.
        backend: Backend to delegate to; a default backend is used when omitted.

    Returns:
        The ``value`` of the chosen option.

    """
    active_backend: PromptBackend = _DefaultPromptBackend() if backend is None else backend
    return active_backend.select(prompt, options, default_index=default_index)


def multiselect(
    prompt: str,
    options: Sequence[PromptOption],
    *,
    defaults: Sequence[str] = (),
    backend: PromptBackend | None = None,
) -> list[str]:
    """Choose zero or more options through a prompt backend.

    Args:
        prompt: Question text shown to the user.
        options: Available choices.
        defaults: Values preselected by default.
        backend: Backend to delegate to; a default backend is used when omitted.

    Returns:
        The ``value`` of each chosen option.

    """
    active_backend: PromptBackend = _DefaultPromptBackend() if backend is None else backend
    return active_backend.multiselect(prompt, options, defaults=defaults)


def text(prompt: str, *, default: str = "", backend: PromptBackend | None = None) -> str:
    """Ask for a line of text through a prompt backend.

    Args:
        prompt: Question text shown to the user.
        default: Text returned when the user enters nothing.
        backend: Backend to delegate to; a default backend is used when omitted.

    Returns:
        The entered text, or ``default`` when nothing was entered.

    """
    active_backend: PromptBackend = _DefaultPromptBackend() if backend is None else backend
    return active_backend.text(prompt, default=default)


def confirm(prompt: str, *, default: bool = False, backend: PromptBackend | None = None) -> bool:
    """Ask for confirmation through a prompt backend.

    Args:
        prompt: Question text shown to the user.
        default: Answer returned when the user enters nothing.
        backend: Backend to delegate to; a default backend is used when omitted.

    Returns:
        True when confirmed, False otherwise.

    """
    active_backend: PromptBackend = _DefaultPromptBackend() if backend is None else backend
    return active_backend.confirm(prompt, default=default)


def supports_ansi_terminal(stream: TextIO, env: Mapping[str, str] | None = None) -> bool:
    """Report whether ANSI escape sequences are supported for a stream.

    Args:
        stream: Stream to inspect for terminal capability.
        env: Environment mapping to inspect; the process environment is
            used when omitted.

    Returns:
        True when ANSI sequences are supported, False otherwise.

    """
    env_map: Mapping[str, str] = os.environ if env is None else env
    try:
        if not stream.isatty():
            return False
    except Exception:
        return False
    if env_map.get("NO_COLOR"):
        return False
    if sys.platform == "win32" or platform.system() == "Windows":
        return _windows_supports_virtual_terminal(env_map)
    term = (env_map.get("TERM") or "").lower()
    return term not in {"", "dumb"}


def read_key_from_reader(read_char: Callable[[], str]) -> str:
    """Read a single logical key from a character reader.

    Args:
        read_char: Callable returning the next single character.

    Returns:
        The logical key that was read.

    Raises:
        EOFError: If the reader is at the end of its input.
        KeyboardInterrupt: If Ctrl-C is read.

    """
    try:
        first = read_char()
    except StopIteration as exc:
        raise EOFError("Reader reached end of input.") from exc
    if first == "\x03":
        raise KeyboardInterrupt
    if first in {"\r", "\n"}:
        return "enter"
    if first == "":
        raise EOFError("Reader reached end of input.")
    if first != "\x1b":
        return first
    try:
        second = read_char()
    except (EOFError, StopIteration):
        return "escape"
    if second == "\x03":
        raise KeyboardInterrupt
    if second not in {"[", "O"}:
        return "escape"
    try:
        third = read_char()
    except (EOFError, StopIteration):
        return "escape"
    if third == "\x03":
        raise KeyboardInterrupt
    return {"A": "up", "B": "down", "C": "right", "D": "left"}.get(third, "escape")


def render_select_frame(prompt: str, options: Sequence[PromptOption], cursor: int) -> str:
    """Render one frame of a single-choice prompt.

    Args:
        prompt: Question text shown to the user.
        options: Available choices.
        cursor: Index of the currently focused option.

    Returns:
        The rendered frame as text.

    """
    return _render_frame(prompt, options, cursor, None)


def render_multiselect_frame(prompt: str, options: Sequence[PromptOption], cursor: int, selected: set[str]) -> str:
    """Render one frame of a multi-choice prompt.

    Args:
        prompt: Question text shown to the user.
        options: Available choices.
        cursor: Index of the currently focused option.
        selected: Values currently marked as selected.

    Returns:
        The rendered frame as text.

    """
    return _render_frame(prompt, options, cursor, selected)


def with_raw_terminal(
    fd: int,
    fn: Callable[[], T],
    *,
    tcgetattr: Callable[[int], Any],
    tcsetattr: Callable[[int, int, Any], None],
    setraw: Callable[[int], Any],
) -> T:
    """Run a callable with a terminal temporarily switched to raw mode.

    Args:
        fd: File descriptor of the terminal.
        fn: Callable to execute while raw mode is active.
        tcgetattr: Callable returning the current terminal attributes.
        tcsetattr: Callable restoring terminal attributes.
        setraw: Callable switching the terminal to raw mode.

    Returns:
        The value returned by ``fn``.

    """
    attrs = tcgetattr(fd)
    when = _tcsadrain_value()
    try:
        setraw(fd)
        return fn()
    finally:
        tcsetattr(fd, when, attrs)


def _tcsadrain_value() -> int:
    """Return the drain attribute flag for restoring a terminal.

    Returns:
        The ``TCSADRAIN`` value when available, otherwise 1.

    """
    try:
        import termios
    except ImportError:
        return 1
    value: Any = getattr(termios, "TCSADRAIN", 1)
    return int(value)


def _windows_supports_virtual_terminal(env: Mapping[str, str]) -> bool:
    """Report whether ANSI virtual-terminal processing is available on Windows.

    Args:
        env: Environment mapping to inspect.

    Returns:
        True when virtual-terminal processing appears available, False otherwise.

    """
    term = (env.get("TERM") or "").lower()
    term_ok = term not in {"", "dumb"}
    if "WT_SESSION" in env or "ANSICON" in env:
        return True
    try:
        import ctypes
    except ImportError:
        return term_ok
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return term_ok
    try:
        kernel32 = windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_ulong(0)
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return term_ok
        return bool(mode.value & 0x0004)
    except Exception:
        return term_ok


def _clamp_index(index: int, count: int) -> int:
    """Clamp an index to the valid range for a sequence length.

    Args:
        index: Index to clamp.
        count: Number of items in the sequence.

    Returns:
        A valid index, or 0 when the sequence is empty.

    """
    if count <= 0:
        return 0
    return min(max(index, 0), count - 1)


def _flush_stream(stream: TextIO) -> None:
    """Flush a stream when flushing is supported.

    Args:
        stream: Stream to flush.

    """
    try:
        stream.flush()
    except Exception:
        return


def _render_frame(prompt: str, options: Sequence[PromptOption], cursor: int, selected: set[str] | None) -> str:
    """Render a prompt frame for single or multi selection.

    Args:
        prompt: Question text shown to the user.
        options: Available choices.
        cursor: Index of the currently focused option.
        selected: Selected values for multi-selection, or None for single selection.

    Returns:
        The rendered frame as text.

    """
    lines: list[str] = [prompt]
    for index, option in enumerate(options):
        marker = "\u276f " if index == cursor else "  "
        row = f"{marker}{option.label}"
        if selected is not None:
            checkbox = "[x]" if option.value in selected else "[ ]"
            row = f"{marker}{checkbox} {option.label}"
        if option.hint:
            row += f" \x1b[2m— {option.hint}\x1b[0m"
        lines.append(row)
    if 0 <= cursor < len(options):
        for detail_line in options[cursor].detail.splitlines():
            lines.append(f"  \x1b[2m\u2139 {detail_line}\x1b[0m")
    return "\n".join(lines)


def _read_line() -> str:
    """Read one line of input.

    Returns:
        The line without a trailing newline, or empty when input ends.

    """
    readline = getattr(sys.stdin, "readline", None)
    if callable(readline):
        try:
            line = readline()
        except EOFError:
            return ""
        except (OSError, ValueError):
            try:
                return input()
            except (EOFError, OSError, ValueError):
                return ""
        if isinstance(line, str):
            return line.rstrip("\r\n")
        return ""
    try:
        return input()
    except (EOFError, OSError, ValueError):
        return ""


def _numbered_select(prompt: str, options: Sequence[PromptOption], default_index: int) -> str:
    """Choose one option by entering its number.

    Args:
        prompt: Question text shown to the user.
        options: Available choices.
        default_index: Index of the option preselected by default.

    Returns:
        The ``value`` of the chosen option.

    """
    if not options:
        return ""
    clamped_default = _clamp_index(default_index, len(options))
    print(prompt, file=sys.stdout)
    for index, option in enumerate(options, start=1):
        line = f"  {index}. {option.label}"
        if option.hint:
            line += f" — {option.hint}"
        print(line, file=sys.stdout)
    while True:
        raw = _read_line().strip()
        if not raw:
            return options[clamped_default].value
        try:
            chosen = int(raw)
        except ValueError:
            print(f"Please enter a number between 1 and {len(options)}.", file=sys.stdout)
            continue
        if 1 <= chosen <= len(options):
            return options[chosen - 1].value
        print(f"Please enter a number between 1 and {len(options)}.", file=sys.stdout)


def _numbered_multiselect(prompt: str, options: Sequence[PromptOption], defaults: Sequence[str]) -> list[str]:
    """Choose options by entering comma-separated numbers.

    Args:
        prompt: Question text shown to the user.
        options: Available choices.
        defaults: Values preselected by default.

    Returns:
        The ``value`` of each chosen option, in option order.

    """
    if not options:
        return []
    default_values = set(defaults)
    print(prompt, file=sys.stdout)
    for index, option in enumerate(options, start=1):
        line = f"  {index}. {option.label}"
        if option.hint:
            line += f" — {option.hint}"
        line += " [x]" if option.value in default_values else " [ ]"
        print(line, file=sys.stdout)
    while True:
        raw = _read_line().strip()
        if not raw:
            return [option.value for option in options if option.value in default_values]
        if raw.lower() == "none":
            return []
        chosen_indexes: set[int] = set()
        valid = True
        for token in raw.replace(",", " ").split():
            try:
                number = int(token)
            except ValueError:
                valid = False
                break
            if not 1 <= number <= len(options):
                valid = False
                break
            chosen_indexes.add(number - 1)
        if not valid:
            print(f"Please enter comma-separated numbers between 1 and {len(options)}, or 'none'.", file=sys.stdout)
            continue
        return [option.value for index, option in enumerate(options) if index in chosen_indexes]


def _line_text(prompt: str, default: str) -> str:
    """Ask for one line of text.

    Args:
        prompt: Question text shown to the user.
        default: Text returned when the user enters nothing.

    Returns:
        The entered text, or ``default`` when nothing was entered.

    """
    display = f"{prompt} [{default}] " if default else f"{prompt} "
    sys.stdout.write(display)
    _flush_stream(sys.stdout)
    entered = _read_line().strip()
    return entered if entered else default


def _line_confirm(prompt: str, default: bool) -> bool:
    """Ask for a yes or no answer.

    Args:
        prompt: Question text shown to the user.
        default: Answer returned when the user enters nothing.

    Returns:
        True when confirmed, False otherwise.

    """
    suffix = "[Y/n]" if default else "[y/N]"
    sys.stdout.write(f"{prompt} {suffix} ")
    _flush_stream(sys.stdout)
    while True:
        raw = _read_line().strip().lower()
        if not raw:
            return default
        if raw in {"y", "yes"}:
            return True
        if raw in {"n", "no"}:
            return False
        print("Please answer 'y' or 'n'.", file=sys.stdout)


def _run_interactive_frame_loop(
    prompt: str,
    options: Sequence[PromptOption],
    cursor: int,
    selected: set[str] | None,
    read_key: Callable[[], str],
) -> tuple[int, set[str]]:
    """Run a frame-based interactive selection loop.

    Args:
        prompt: Question text shown to the user.
        options: Available choices.
        cursor: Index of the currently focused option.
        selected: Selected values for multi-selection, or None for single selection.
        read_key: Callable returning the next logical key.

    Returns:
        A tuple of the final cursor index and the selected values.

    """
    selected_values: set[str] = set(selected) if selected is not None else set()
    is_multiselect = selected is not None
    previous_count = 0
    while True:
        frame = _render_frame(prompt, options, cursor, selected_values if is_multiselect else None)
        if previous_count:
            sys.stdout.write(f"\x1b[{previous_count}A\r\x1b[J")
        sys.stdout.write(frame.replace("\n", "\r\n"))
        sys.stdout.write("\r\n")
        _flush_stream(sys.stdout)
        previous_count = frame.count("\n") + 1
        key = read_key()
        if key == "enter" or not options:
            if previous_count:
                sys.stdout.write(f"\x1b[{previous_count}A\r\x1b[J")
                _flush_stream(sys.stdout)
            break
        if key in {"up", "k"}:
            cursor = (cursor - 1) % len(options)
        elif key in {"down", "j"}:
            cursor = (cursor + 1) % len(options)
        elif key == " " and is_multiselect and 0 <= cursor < len(options):
            value = options[cursor].value
            if value in selected_values:
                selected_values.remove(value)
            else:
                selected_values.add(value)
    return cursor, selected_values


def _next_windows_char(pending: list[str]) -> str:
    """Read the next character from a Windows console.

    Args:
        pending: Characters already translated from a console key sequence.

    Returns:
        The next single character.

    """
    if pending:
        return pending.pop(0)
    module: Any = importlib.import_module("msvcrt")
    getwch = module.getwch
    char = getwch()
    if not isinstance(char, str):
        return ""
    if char not in {"\x00", "\xe0"}:
        return char
    code = getwch()
    if not isinstance(code, str):
        return "\x1b"
    mapped = {"H": "\x1b[A", "P": "\x1b[B", "K": "\x1b[D", "M": "\x1b[C"}.get(code, "")
    if not mapped:
        return "\x00"
    pending.extend(mapped[1:])
    return mapped[0]


class _DefaultPromptBackend:
    """Default terminal prompt backend using ANSI frames when available."""

    @property
    def is_tty(self) -> bool:
        """Return whether standard input is a terminal."""
        try:
            return bool(sys.stdin.isatty())
        except Exception:
            return False

    @property
    def supports_ansi(self) -> bool:
        """Return whether standard output supports ANSI escape sequences."""
        return supports_ansi_terminal(sys.stdout)

    def select(self, prompt: str, options: Sequence[PromptOption], default_index: int = 0) -> str:
        """Prompt the user to choose exactly one option.

        Args:
            prompt: Question text shown to the user.
            options: Available choices.
            default_index: Index of the option preselected by default.

        Returns:
            The ``value`` of the chosen option.

        """
        if not options:
            return ""
        if not self._can_use_ansi():
            return _numbered_select(prompt, options, default_index)
        cursor = _clamp_index(default_index, len(options))
        try:
            final_cursor, _selected = self._run_ansi_loop(prompt, options, cursor, None)
        except EOFError:
            return options[cursor].value
        except (ImportError, OSError):
            return _numbered_select(prompt, options, default_index)
        chosen = options[_clamp_index(final_cursor, len(options))]
        print(f"{prompt} {chosen.label}", file=sys.stdout)
        return chosen.value

    def multiselect(self, prompt: str, options: Sequence[PromptOption], defaults: Sequence[str] = ()) -> list[str]:
        """Prompt the user to choose zero or more options.

        Args:
            prompt: Question text shown to the user.
            options: Available choices.
            defaults: Values preselected by default.

        Returns:
            The ``value`` of each chosen option.

        """
        if not options:
            return []
        if not self._can_use_ansi():
            return _numbered_multiselect(prompt, options, defaults)
        default_values = set(defaults)
        selected = {option.value for option in options if option.value in default_values}
        try:
            _cursor, selected = self._run_ansi_loop(prompt, options, 0, selected)
        except EOFError:
            return [option.value for option in options if option.value in selected]
        except (ImportError, OSError):
            return _numbered_multiselect(prompt, options, defaults)
        labels = [option.label for option in options if option.value in selected]
        summary = ", ".join(labels) if labels else "(none)"
        print(f"{prompt} {summary}", file=sys.stdout)
        return [option.value for option in options if option.value in selected]

    def text(self, prompt: str, default: str = "") -> str:
        """Prompt the user for a single line of text.

        Args:
            prompt: Question text shown to the user.
            default: Text returned when the user enters nothing.

        Returns:
            The entered text, or ``default`` when nothing was entered.

        """
        return _line_text(prompt, default)

    def confirm(self, prompt: str, default: bool = False) -> bool:
        """Prompt the user to confirm or decline.

        Args:
            prompt: Question text shown to the user.
            default: Answer returned when the user enters nothing.

        Returns:
            True when confirmed, False otherwise.

        """
        return _line_confirm(prompt, default)

    def _can_use_ansi(self) -> bool:
        """Report whether the interactive ANSI loop can be attempted.

        Returns:
            True when both standard streams support interactive ANSI use.

        """
        if not self.supports_ansi:
            return False
        try:
            return bool(sys.stdin.isatty())
        except Exception:
            return False

    def _run_ansi_loop(
        self,
        prompt: str,
        options: Sequence[PromptOption],
        cursor: int,
        selected: set[str] | None,
    ) -> tuple[int, set[str]]:
        """Run the interactive ANSI loop on the current platform.

        Args:
            prompt: Question text shown to the user.
            options: Available choices.
            cursor: Index of the currently focused option.
            selected: Selected values for multi-selection, or None for single selection.

        Returns:
            A tuple of the final cursor index and the selected values.

        Raises:
            OSError: If POSIX terminal raw mode cannot be configured.

        """
        if sys.platform == "win32" or platform.system() == "Windows":
            importlib.import_module("msvcrt")
            pending: list[str] = []
            return _run_interactive_frame_loop(
                prompt,
                options,
                cursor,
                selected,
                lambda: read_key_from_reader(lambda: _next_windows_char(pending)),
            )
        import termios
        import tty

        fd = sys.stdin.fileno()
        read_key: Callable[[], str] = lambda: read_key_from_reader(lambda: sys.stdin.read(1))
        try:
            return with_raw_terminal(
                fd,
                lambda: _run_interactive_frame_loop(prompt, options, cursor, selected, read_key),
                tcgetattr=termios.tcgetattr,
                tcsetattr=termios.tcsetattr,
                setraw=tty.setraw,
            )
        except termios.error as exc:
            raise OSError("Terminal raw mode unavailable") from exc
