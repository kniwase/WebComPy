"""Secret masking, DSN redaction, and mounted secret-file loading."""

from __future__ import annotations

import hmac
import logging
import os
import re
import warnings
from collections.abc import Iterable
from pathlib import Path
from typing import Final

from webcompy.exception import WebComPyException

_logger = logging.getLogger(__name__)

_MASK: Final[str] = "***"

_EXACT_SECRET_FIELDS: Final[frozenset[str]] = frozenset(
    {
        "password",
        "token",
        "api_token",
        "secret",
        "private_key",
        "private_key_passphrase",
    }
)

_SECRET_FIELD_SUFFIXES: Final[tuple[str, ...]] = ("_secret", "_token", "_key")

_NON_SECRET_KEY_FIELDS: Final[frozenset[str]] = frozenset(
    {
        "storage_key",
        "partition_key",
        "primary_key",
        "foreign_key",
        "sort_key",
        "cache_key",
        "principal_key",
        "routing_key",
        "idempotency_key",
    }
)

_DSN_USER_PASS_RE = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*://)([^\s/@:]+):([^\s/@]+)@")
_DSN_EMPTY_USER_PASS_RE = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*://):([^\s/@]+)@")


class ConnectionConfigError(WebComPyException):
    """Raised when connection configuration, secrets, or cache policies are invalid."""


class SecurityWarning(UserWarning):
    """Warning emitted when a mounted secret file has permissive POSIX permissions."""


class SecretValue:
    """Wrapper holding sensitive string or bytes material without accidental exposure.

    ``str()``, ``repr()``, and ``format()`` always render a masked placeholder,
    ``json.dumps()`` raises ``TypeError``, and equality comparisons use
    constant-time digests via :func:`hmac.compare_digest`.

    Args:
        value: Sensitive ``str`` or ``bytes`` payload to protect.

    Raises:
        TypeError: If ``value`` is neither ``str`` nor ``bytes``.

    """

    __slots__ = ("_value",)

    def __init__(self, value: str | bytes) -> None:
        if not isinstance(value, (str, bytes)):
            raise TypeError(f"SecretValue expects str or bytes, got {type(value).__name__}")
        self._value: str | bytes = value

    def get_secret_value(self) -> str | bytes:
        """Return the underlying raw secret string or bytes.

        Returns:
            The unwrapped secret ``str`` or ``bytes`` value.

        """
        return self._value

    def get_secret_str(self) -> str:
        """Return the underlying secret decoded as UTF-8 text.

        Returns:
            The unwrapped secret as a ``str``.

        """
        if isinstance(self._value, bytes):
            return self._value.decode("utf-8")
        return self._value

    def get_secret_bytes(self) -> bytes:
        """Return the underlying secret encoded as UTF-8 bytes.

        Returns:
            The unwrapped secret as ``bytes``.

        """
        if isinstance(self._value, str):
            return self._value.encode("utf-8")
        return self._value

    def __str__(self) -> str:
        return _MASK

    def __repr__(self) -> str:
        return f"SecretValue('{_MASK}')"

    def __format__(self, format_spec: str) -> str:
        return _MASK

    def __bool__(self) -> bool:
        return bool(self._value)

    def __len__(self) -> int:
        return len(self._value)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SecretValue):
            return NotImplemented
        if type(self._value) is not type(other._value):
            return False
        if isinstance(self._value, str) and isinstance(other._value, str):
            return hmac.compare_digest(self._value.encode("utf-8"), other._value.encode("utf-8"))
        assert isinstance(self._value, bytes) and isinstance(other._value, bytes)
        return hmac.compare_digest(self._value, other._value)

    __hash__ = None  # type: ignore[assignment]


def is_secret_field(field_name: str) -> bool:
    """Return whether ``field_name`` classifies as a secret configuration field.

    Args:
        field_name: Configuration field name to classify.

    Returns:
        ``True`` when the field holds secret material and should be wrapped in
        :class:`SecretValue`.

    """
    lowered = field_name.lower()
    if lowered in _NON_SECRET_KEY_FIELDS:
        return False
    if lowered in _EXACT_SECRET_FIELDS:
        return True
    return any(lowered.endswith(suffix) for suffix in _SECRET_FIELD_SUFFIXES)


def secret_field_for_file_field(field_name: str) -> str | None:
    """Return the companion secret field name for a ``*_file`` key, if applicable.

    Args:
        field_name: Candidate configuration key.

    Returns:
        The base secret field name (without ``_file``) when ``field_name`` is a
        secret-file companion key, otherwise ``None``.

    """
    lowered = field_name.lower()
    if not lowered.endswith("_file"):
        return None
    base = lowered[:-5]
    if base and is_secret_field(base):
        return base
    return None


def redact_dsn(value: str) -> str:
    """Mask embedded passwords inside DSN or URL strings.

    Args:
        value: Arbitrary string or DSN that may contain ``scheme://user:pass@host``.

    Returns:
        A copy of ``value`` with URL password segments replaced by ``"***"``.

    """
    redacted = _DSN_USER_PASS_RE.sub(rf"\1\2:{_MASK}@", value)
    return _DSN_EMPTY_USER_PASS_RE.sub(rf"\1:{_MASK}@", redacted)


def sanitize_error_message(message: str, secrets: Iterable[SecretValue | str] = ()) -> str:
    """Scrub DSN passwords and known secret strings from an error message.

    Args:
        message: Raw log or exception text.
        secrets: Optional iterable of :class:`SecretValue` instances or raw
            secret strings to redact in addition to DSN passwords.

    Returns:
        The sanitized string with credentials masked as ``"***"``.

    """
    result = redact_dsn(message)
    candidates: set[str] = set()
    for item in secrets:
        raw = item.get_secret_value() if isinstance(item, SecretValue) else item
        text = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else raw
        if text:
            candidates.add(text)
    for text in sorted(candidates, key=len, reverse=True):
        result = result.replace(text, _MASK)
    return result


def load_secret_file(
    path: str | Path,
    *,
    strict_permissions: bool = False,
    preserve_newlines: bool = False,
) -> SecretValue:
    """Read a mounted secret file into a :class:`SecretValue` with POSIX permission checks.

    On POSIX systems, files readable or writable by group or others
    (``st_mode & 0o077 != 0``) emit a :class:`SecurityWarning` and warning log
    by default, or raise :class:`ConnectionConfigError` when
    ``strict_permissions=True``.

    Args:
        path: Filesystem path to the secret file.
        strict_permissions: When ``True``, reject group- or world-accessible
            POSIX secret files with :class:`ConnectionConfigError`.
        preserve_newlines: When ``True``, preserve trailing newlines (for
            example, PEM-encoded private keys). When ``False``, strip trailing
            ``\\r`` and ``\\n`` characters.

    Returns:
        A :class:`SecretValue` wrapping the loaded secret contents.

    Raises:
        ConnectionConfigError: If the file does not exist, cannot be read, or
            violates ``strict_permissions``.

    """
    file_path = Path(path)
    if not file_path.is_file():
        raise ConnectionConfigError(f"Secret file not found: {file_path}")

    if os.name == "posix":
        mode = file_path.stat().st_mode & 0o777
        if (mode & 0o077) != 0:
            msg = (
                f"Secret file '{file_path}' has overly permissive POSIX mode {oct(mode)}; "
                "restrict permissions to 0o600 or 0o400"
            )
            if strict_permissions:
                raise ConnectionConfigError(msg)
            _logger.warning("SecurityWarning: %s", msg)
            warnings.warn(msg, SecurityWarning, stacklevel=2)

    try:
        raw_bytes = file_path.read_bytes()
    except OSError as err:
        raise ConnectionConfigError(f"Failed to read secret file '{file_path}': {err}") from err

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return SecretValue(raw_bytes)

    if not preserve_newlines:
        text = text.rstrip("\r\n")
    return SecretValue(text)


__all__ = [
    "ConnectionConfigError",
    "SecretValue",
    "SecurityWarning",
    "is_secret_field",
    "load_secret_file",
    "redact_dsn",
    "sanitize_error_message",
    "secret_field_for_file_field",
]
