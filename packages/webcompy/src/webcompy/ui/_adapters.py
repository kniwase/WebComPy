"""Zero-dependency duck-typed adapters for scientific tabular and figure objects."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class NormalizedTabular:
    """Normalized row records paired with an optional ordered column schema.

    Attributes:
        rows: Plain row dictionaries with normalized scalar cell values.
        columns: Ordered column names preserved from columnar sources even at
            zero rows, or ``None`` for plain row sequences without a schema.

    """

    rows: list[dict[str, Any]]
    columns: list[str] | None


def validate_max_rows(max_rows: int | None) -> int | None:
    """Validate an optional non-negative integer row limit.

    Args:
        max_rows: Maximum number of rows to materialize, or ``None`` for no
            limit.

    Returns:
        The validated limit, or ``None``.

    Raises:
        TypeError: When ``max_rows`` is a ``bool`` or not an ``int``.
        ValueError: When ``max_rows`` is negative.

    """
    raise NotImplementedError


def is_scientific_tabular(value: Any) -> bool:
    """Report whether ``value`` is a duck-typed scientific tabular object.

    Covers ``ArrowTableBytes``, PyArrow ``Table`` / ``RecordBatch``, polars
    ``DataFrame``, pandas ``DataFrame``, and array-like ``ndarray`` objects.

    Args:
        value: Candidate value to inspect.

    Returns:
        ``True`` when ``value`` matches a scientific tabular shape.

    """
    raise NotImplementedError


def is_tabular_object(value: Any) -> bool:
    """Report whether ``value`` should auto-dispatch as tabular in UI writers.

    Matches ``ArrowTableBytes``, PyArrow ``Table`` / ``RecordBatch``, polars
    ``DataFrame``, pandas ``DataFrame``, and 1D/2D ``ndarray`` objects.
    Generic mappings and 0D/3D+ arrays return ``False``.

    Args:
        value: Candidate value to inspect.

    Returns:
        ``True`` when ``value`` dispatches as a table.

    """
    raise NotImplementedError


def is_figure_object(value: Any) -> bool:
    """Report whether ``value`` is a Matplotlib ``Figure``/``Axes`` or PIL ``Image``.

    Args:
        value: Candidate value to inspect.

    Returns:
        ``True`` when ``value`` matches a supported figure or image object.

    """
    raise NotImplementedError


def normalize_tabular(data_value: Any, *, max_rows: int | None = None) -> NormalizedTabular:
    """Normalize a tabular input into row dictionaries and optional schema columns.

    Supports ``None``, ``ArrowTableBytes``, PyArrow ``Table`` /
    ``RecordBatch``, polars ``DataFrame``, pandas ``DataFrame``, non-empty
    columnar mappings, 1D/2D ``ndarray`` objects, and standard sequences of
    mappings, dataclass instances, or ``to_dict()`` objects without importing
    optional third-party libraries.

    Args:
        data_value: Raw tabular payload to normalize.
        max_rows: Optional non-negative limit on materialized rows. Defaults
            to ``None`` (unlimited).

    Returns:
        A :class:`NormalizedTabular` containing normalized rows and any
        preserved schema columns.

    Raises:
        TypeError: When ``max_rows`` is invalid or ``data_value`` is not a
            supported tabular shape.
        ValueError: When ``max_rows`` is negative, columnar lengths disagree,
            or an ``ndarray`` is 0D or 3D+.

    """
    raise NotImplementedError


def coerce_figure_source(
    raw: Any,
    *,
    mime_type: str | None = None,
    dpi: int | None = None,
    bbox_inches: str | None = "tight",
    close_figure: bool = False,
) -> tuple[bytes, str] | str | None:
    """Coerce a figure source once into ``(bytes, mime_type)``, URL, or ``None``.

    Converts Matplotlib ``Figure`` / ``Axes`` objects via ``savefig`` and PIL
    ``Image`` objects via ``save`` using ``io.BytesIO`` without importing
    optional libraries. When ``close_figure`` is ``True``, closes Matplotlib
    figures only if ``matplotlib.pyplot`` is already present in
    ``sys.modules``.

    Args:
        raw: Source URL, binary buffer, Matplotlib ``Figure``/``Axes``, PIL
            ``Image``, or ``None``.
        mime_type: Optional explicit MIME type override.
        dpi: Optional resolution forwarded to Matplotlib ``savefig``.
        bbox_inches: Bounding-box mode forwarded to Matplotlib ``savefig``.
        close_figure: Whether to close a Matplotlib figure via an already
            loaded ``matplotlib.pyplot`` module after rendering.

    Returns:
        ``(bytes, resolved_mime_type)`` for binary or coerced image objects,
        the original URL string for ``str``, or ``None`` otherwise.

    """
    raise NotImplementedError
