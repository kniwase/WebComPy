"""Interactive prompt primitives for project scaffolding."""

from __future__ import annotations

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

    Raises:
        NotImplementedError: Always, because no implementation is available yet.

    """
    raise NotImplementedError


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

    Raises:
        NotImplementedError: Always, because no implementation is available yet.

    """
    raise NotImplementedError


def text(prompt: str, *, default: str = "", backend: PromptBackend | None = None) -> str:
    """Ask for a line of text through a prompt backend.

    Args:
        prompt: Question text shown to the user.
        default: Text returned when the user enters nothing.
        backend: Backend to delegate to; a default backend is used when omitted.

    Returns:
        The entered text, or ``default`` when nothing was entered.

    Raises:
        NotImplementedError: Always, because no implementation is available yet.

    """
    raise NotImplementedError


def confirm(prompt: str, *, default: bool = False, backend: PromptBackend | None = None) -> bool:
    """Ask for confirmation through a prompt backend.

    Args:
        prompt: Question text shown to the user.
        default: Answer returned when the user enters nothing.
        backend: Backend to delegate to; a default backend is used when omitted.

    Returns:
        True when confirmed, False otherwise.

    Raises:
        NotImplementedError: Always, because no implementation is available yet.

    """
    raise NotImplementedError


def supports_ansi_terminal(stream: TextIO, env: Mapping[str, str] | None = None) -> bool:
    """Report whether ANSI escape sequences are supported for a stream.

    Args:
        stream: Stream to inspect for terminal capability.
        env: Environment mapping to inspect; the process environment is
            used when omitted.

    Returns:
        True when ANSI sequences are supported, False otherwise.

    Raises:
        NotImplementedError: Always, because no implementation is available yet.

    """
    raise NotImplementedError


def read_key_from_reader(read_char: Callable[[], str]) -> str:
    """Read a single logical key from a character reader.

    Args:
        read_char: Callable returning the next single character.

    Returns:
        The logical key that was read.

    Raises:
        NotImplementedError: Always, because no implementation is available yet.

    """
    raise NotImplementedError


def render_select_frame(prompt: str, options: Sequence[PromptOption], cursor: int) -> str:
    """Render one frame of a single-choice prompt.

    Args:
        prompt: Question text shown to the user.
        options: Available choices.
        cursor: Index of the currently focused option.

    Returns:
        The rendered frame as text.

    Raises:
        NotImplementedError: Always, because no implementation is available yet.

    """
    raise NotImplementedError


def render_multiselect_frame(prompt: str, options: Sequence[PromptOption], cursor: int, selected: set[str]) -> str:
    """Render one frame of a multi-choice prompt.

    Args:
        prompt: Question text shown to the user.
        options: Available choices.
        cursor: Index of the currently focused option.
        selected: Values currently marked as selected.

    Returns:
        The rendered frame as text.

    Raises:
        NotImplementedError: Always, because no implementation is available yet.

    """
    raise NotImplementedError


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

    Raises:
        NotImplementedError: Always, because no implementation is available yet.

    """
    raise NotImplementedError
