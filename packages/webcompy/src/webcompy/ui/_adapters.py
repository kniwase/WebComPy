"""Zero-dependency duck-typed adapters for scientific tabular and figure objects."""

from __future__ import annotations

import dataclasses
import io
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

_BINARY_OR_TEXT_TYPES = (str, bytes, bytearray, memoryview)
_MISSING_SENTINEL_TYPE_NAMES = ("NAType", "NaTType")
_PIL_MIME_FORMATS: dict[str, tuple[str, str]] = {
    "image/png": ("PNG", "image/png"),
    "image/jpeg": ("JPEG", "image/jpeg"),
    "image/webp": ("WEBP", "image/webp"),
    "image/gif": ("GIF", "image/gif"),
}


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
    if max_rows is None:
        return None
    if isinstance(max_rows, bool) or not isinstance(max_rows, int):
        raise TypeError(f"max_rows must be an int or None, got {type(max_rows).__name__}")
    if max_rows < 0:
        raise ValueError(f"max_rows must be non-negative, got {max_rows}")
    return max_rows


def _is_arrow_table_bytes(value: Any) -> bool:
    return (
        not isinstance(value, type)
        and callable(getattr(value, "to_pyarrow", None))
        and isinstance(getattr(value, "data", None), bytes)
    )


def _is_pyarrow_table(value: Any) -> bool:
    return (
        not isinstance(value, type)
        and not isinstance(value, Mapping)
        and callable(getattr(value, "to_pylist", None))
        and (hasattr(value, "column_names") or hasattr(getattr(value, "schema", None), "names"))
    )


def _is_polars_dataframe(value: Any) -> bool:
    return (
        not isinstance(value, type)
        and not isinstance(value, Mapping)
        and callable(getattr(value, "to_dicts", None))
        and hasattr(value, "columns")
    )


def _is_pandas_dataframe(value: Any) -> bool:
    return (
        not isinstance(value, type)
        and not isinstance(value, Mapping)
        and callable(getattr(value, "to_dict", None))
        and hasattr(value, "columns")
        and (hasattr(value, "iterrows") or hasattr(value, "dtypes"))
    )


def _is_ndarray_like(value: Any) -> bool:
    return (
        not isinstance(value, type)
        and hasattr(value, "ndim")
        and hasattr(value, "tolist")
        and hasattr(value, "shape")
        and callable(value.tolist)
    )


def _is_matplotlib_axes(value: Any) -> bool:
    if isinstance(value, type) or not hasattr(value, "figure"):
        return False
    figure = getattr(value, "figure", None)
    return figure is not None and not isinstance(figure, type) and callable(getattr(figure, "savefig", None))


def _is_matplotlib_figure(value: Any) -> bool:
    return not isinstance(value, type) and callable(getattr(value, "savefig", None))


def _is_pil_image(value: Any) -> bool:
    return (
        not isinstance(value, type)
        and callable(getattr(value, "save", None))
        and hasattr(value, "size")
        and hasattr(value, "mode")
    )


def _is_column_sequence(value: Any) -> bool:
    if isinstance(value, (*_BINARY_OR_TEXT_TYPES, Mapping)):
        return False
    if _is_ndarray_like(value):
        return getattr(value, "ndim", None) == 1
    return isinstance(value, Sequence)


def _normalize_scalar(value: Any) -> Any:
    if (
        not isinstance(value, type)
        and hasattr(value, "item")
        and callable(value.item)
        and hasattr(value, "dtype")
        and getattr(value, "ndim", None) == 0
    ):
        value = value.item()
    if type(value).__name__ in _MISSING_SENTINEL_TYPE_NAMES:
        return None
    if (
        not isinstance(value, type)
        and callable(getattr(value, "to_pydatetime", None))
        and (type(value).__name__ == "Timestamp" or hasattr(value, "tzinfo"))
    ):
        try:
            return value.to_pydatetime()
        except ValueError:
            return None
    return value


def _normalize_mapping_row(row: Mapping[Any, Any]) -> dict[str, Any]:
    return {key: _normalize_scalar(val) for key, val in row.items()}


def _normalize_sequence_row(row: Any) -> dict[str, Any]:
    if isinstance(row, Mapping):
        return _normalize_mapping_row(row)
    if dataclasses.is_dataclass(row) and not isinstance(row, type):
        return {
            field_info.name: _normalize_scalar(getattr(row, field_info.name)) for field_info in dataclasses.fields(row)
        }
    to_dict = getattr(row, "to_dict", None)
    if callable(to_dict):
        result = to_dict()
        if isinstance(result, Mapping):
            return _normalize_mapping_row(result)
        raise TypeError(f"to_dict() must return a mapping, got {type(result).__name__}")
    raise TypeError(f"unsupported row type {type(row).__name__}; expected mapping, dataclass, or to_dict object")


def _normalize_pyarrow(table: Any, limit: int | None) -> NormalizedTabular:
    raw_cols = getattr(table, "column_names", None)
    if raw_cols is None:
        raw_cols = table.schema.names
    columns = [str(col) for col in raw_cols]
    target = table
    if limit is not None and callable(getattr(table, "slice", None)):
        target = table.slice(0, limit)
    raw_rows = target.to_pylist()
    if limit is not None:
        raw_rows = raw_rows[:limit]
    rows = [{str(k): _normalize_scalar(val) for k, val in row.items()} for row in raw_rows]
    return NormalizedTabular(rows=rows, columns=columns)


def _normalize_polars(frame: Any, limit: int | None) -> NormalizedTabular:
    columns = [str(col) for col in frame.columns]
    target = frame
    if limit is not None and callable(getattr(frame, "head", None)):
        target = frame.head(limit)
    raw_rows = target.to_dicts()
    if limit is not None:
        raw_rows = raw_rows[:limit]
    rows = [{str(k): _normalize_scalar(val) for k, val in row.items()} for row in raw_rows]
    return NormalizedTabular(rows=rows, columns=columns)


def _normalize_pandas(frame: Any, limit: int | None) -> NormalizedTabular:
    columns = [str(col) for col in frame.columns]
    target = frame
    if limit is not None:
        iloc = getattr(frame, "iloc", None)
        if iloc is not None:
            target = iloc[:limit]
        elif callable(getattr(frame, "head", None)):
            target = frame.head(limit)
    raw_rows = target.to_dict(orient="records")
    if limit is not None:
        raw_rows = raw_rows[:limit]
    rows = [{str(k): _normalize_scalar(val) for k, val in row.items()} for row in raw_rows]
    return NormalizedTabular(rows=rows, columns=columns)


def _normalize_columnar_mapping(mapping: Mapping[Any, Any], limit: int | None) -> NormalizedTabular:
    if len(mapping) == 0:
        raise TypeError("data must be a sequence of rows or non-empty columnar mapping, got empty dict")
    if not all(_is_column_sequence(col) for col in mapping.values()):
        raise TypeError("data must be a sequence of rows or columnar mapping of non-string sequences")
    columns = [str(key) for key in mapping]
    materialized: list[list[Any]] = []
    lengths: list[tuple[str, int]] = []
    for col_name, col in zip(columns, mapping.values(), strict=True):
        values = col.tolist() if _is_ndarray_like(col) else list(col)
        materialized.append(values)
        lengths.append((col_name, len(values)))
    expected = lengths[0][1]
    if any(length != expected for _, length in lengths[1:]):
        detail = ", ".join(f"{name}={length}" for name, length in lengths)
        raise ValueError(f"column lengths must match: {detail}")
    row_count = expected if limit is None else min(expected, limit)
    rows = [
        {columns[col_idx]: _normalize_scalar(materialized[col_idx][row_idx]) for col_idx in range(len(columns))}
        for row_idx in range(row_count)
    ]
    return NormalizedTabular(rows=rows, columns=columns)


def _slice_ndarray(array: Any, limit: int | None) -> list[Any]:
    if limit is None:
        return list(array.tolist())
    try:
        sliced = array[:limit]
    except TypeError:
        return list(array.tolist())[:limit]
    tolist = getattr(sliced, "tolist", None)
    if callable(tolist):
        return list(tolist())
    return list(sliced)[:limit]


def _normalize_ndarray(array: Any, limit: int | None) -> NormalizedTabular:
    ndim = getattr(array, "ndim", None)
    if ndim == 1:
        values = _slice_ndarray(array, limit)
        rows = [{"value": _normalize_scalar(item)} for item in values]
        return NormalizedTabular(rows=rows, columns=["value"])
    if ndim == 2:
        shape = getattr(array, "shape", ())
        ncols = int(shape[1]) if len(shape) >= 2 else 0
        columns = [f"col_{idx}" for idx in range(ncols)]
        raw_rows = _slice_ndarray(array, limit)
        rows = [
            {columns[col_idx]: _normalize_scalar(cell) for col_idx, cell in enumerate(raw_row)} for raw_row in raw_rows
        ]
        return NormalizedTabular(rows=rows, columns=columns)
    raise ValueError(f"unsupported ndarray dimensionality {ndim}; expected 1D or 2D")


def _infer_image_mime_type(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    head = data
    if head.startswith(b"\xef\xbb\xbf"):
        head = head[3:]
    head = head.lstrip(b" \t\r\n")
    lowered = head.lower()
    if lowered.startswith(b"<svg"):
        return "image/svg+xml"
    if lowered.startswith(b"<?xml"):
        svg_index = lowered.find(b"<svg", 0, 4096)
        if svg_index != -1:
            after = lowered[svg_index + 4 : svg_index + 5]
            if after in (b"", b">", b" ", b"\t", b"\r", b"\n", b"/"):
                return "image/svg+xml"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "image/gif"
    return "image/png"


def is_scientific_tabular(value: Any) -> bool:
    """Report whether ``value`` is a duck-typed scientific tabular object.

    Covers ``ArrowTableBytes``, PyArrow ``Table`` / ``RecordBatch``, polars
    ``DataFrame``, pandas ``DataFrame``, and array-like ``ndarray`` objects.

    Args:
        value: Candidate value to inspect.

    Returns:
        ``True`` when ``value`` matches a scientific tabular shape.

    """
    return (
        _is_arrow_table_bytes(value)
        or _is_pyarrow_table(value)
        or _is_polars_dataframe(value)
        or _is_pandas_dataframe(value)
        or _is_ndarray_like(value)
    )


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
    if (
        _is_arrow_table_bytes(value)
        or _is_pyarrow_table(value)
        or _is_polars_dataframe(value)
        or _is_pandas_dataframe(value)
    ):
        return True
    if _is_ndarray_like(value):
        return getattr(value, "ndim", None) in (1, 2)
    return False


def is_figure_object(value: Any) -> bool:
    """Report whether ``value`` is a Matplotlib ``Figure``/``Axes`` or PIL ``Image``.

    Args:
        value: Candidate value to inspect.

    Returns:
        ``True`` when ``value`` matches a supported figure or image object.

    """
    return _is_matplotlib_axes(value) or _is_matplotlib_figure(value) or _is_pil_image(value)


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
    limit = validate_max_rows(max_rows)
    if data_value is None:
        return NormalizedTabular(rows=[], columns=None)
    if isinstance(data_value, _BINARY_OR_TEXT_TYPES):
        raise TypeError(f"data must be a sequence of rows, got {type(data_value).__name__}")
    if _is_arrow_table_bytes(data_value):
        return _normalize_pyarrow(data_value.to_pyarrow(), limit)
    if _is_pyarrow_table(data_value):
        return _normalize_pyarrow(data_value, limit)
    if _is_polars_dataframe(data_value):
        return _normalize_polars(data_value, limit)
    if _is_pandas_dataframe(data_value):
        return _normalize_pandas(data_value, limit)
    if isinstance(data_value, Mapping):
        return _normalize_columnar_mapping(data_value, limit)
    if _is_ndarray_like(data_value):
        ndim = getattr(data_value, "ndim", None)
        if ndim not in (1, 2):
            raise ValueError(f"unsupported ndarray dimensionality {ndim}; expected 1D or 2D")
        return _normalize_ndarray(data_value, limit)
    if not isinstance(data_value, Sequence):
        raise TypeError(f"data must be a sequence of rows, got {type(data_value).__name__}")
    items = data_value[:limit] if limit is not None else data_value
    return NormalizedTabular(rows=[_normalize_sequence_row(row) for row in items], columns=None)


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
    if raw is None:
        return None
    if isinstance(raw, (bytes, bytearray, memoryview)):
        raw_bytes = bytes(raw)
        resolved = mime_type if isinstance(mime_type, str) and mime_type else _infer_image_mime_type(raw_bytes)
        return (raw_bytes, resolved)
    if isinstance(raw, str):
        return raw
    figure: Any = None
    if _is_matplotlib_axes(raw):
        figure = raw.figure
    elif _is_matplotlib_figure(raw):
        figure = raw
    if figure is not None:
        fmt = "svg" if mime_type == "image/svg+xml" else "png"
        resolved = "image/svg+xml" if fmt == "svg" else "image/png"
        buffer = io.BytesIO()
        save_kwargs: dict[str, Any] = {"format": fmt, "bbox_inches": bbox_inches}
        if dpi is not None:
            save_kwargs["dpi"] = dpi
        figure.savefig(buffer, **save_kwargs)
        if close_figure:
            pyplot = sys.modules.get("matplotlib.pyplot")
            close_fn = getattr(pyplot, "close", None) if pyplot is not None else None
            if callable(close_fn):
                close_fn(figure)
        return (buffer.getvalue(), resolved)
    if _is_pil_image(raw):
        pil_format, resolved = _PIL_MIME_FORMATS.get(mime_type or "", ("PNG", "image/png"))
        buffer = io.BytesIO()
        raw.save(buffer, format=pil_format)
        return (buffer.getvalue(), resolved)
    return None
