"""Unit tests for the zero-dependency scientific adapters in ``webcompy.ui._adapters``."""

from __future__ import annotations

import math
import os
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import pytest

from webcompy.ui._adapters import (
    NormalizedTabular,
    coerce_figure_source,
    is_figure_object,
    is_scientific_tabular,
    is_tabular_object,
    normalize_tabular,
    validate_max_rows,
)

_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR-fake-png"
_SVG_BYTES = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"></svg>'
_SVG_XML_BYTES = b'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg"></svg>'
_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00fake-jpeg"
_WEBP_BYTES = b"RIFF\x12\x00\x00\x00WEBPVP8 fake-webp"
_GIF_BYTES = b"GIF89a\x01\x00\x01\x00\x80\x00\x00fake-gif"


class NAType:
    """Fake pandas ``NAType`` sentinel class."""

    def __repr__(self) -> str:
        """Return the pandas-style repr."""
        return "<NA>"


class NaTType:
    """Fake pandas ``NaTType`` sentinel class."""

    def __repr__(self) -> str:
        """Return the pandas-style repr."""
        return "NaT"


class Timestamp:
    """Fake pandas ``Timestamp`` carrying a ``to_pydatetime()`` conversion."""

    def __init__(self, value: datetime | None = None, *, invalid: bool = False) -> None:
        self._value = value
        self._invalid = invalid

    def to_pydatetime(self) -> datetime:
        """Return the wrapped datetime, raising for NaT-like values."""
        if self._invalid or self._value is None:
            raise ValueError("NaT out of range")
        return self._value


class Figure:
    """Fake Matplotlib ``Figure`` recording ``savefig`` calls."""

    def __init__(self) -> None:
        self.savefig_calls: list[dict[str, Any]] = []

    def savefig(
        self,
        buf: Any = None,
        format: str | None = None,
        dpi: int | None = None,
        bbox_inches: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Record the call and write a fake PNG or SVG payload."""
        self.savefig_calls.append({"format": format, "dpi": dpi, "bbox_inches": bbox_inches, **kwargs})
        payload = _SVG_BYTES if (format or "").lower() == "svg" else _PNG_BYTES
        if buf is not None and hasattr(buf, "write"):
            buf.write(payload)


class Axes:
    """Fake Matplotlib ``Axes`` delegating to its owning figure."""

    def __init__(self, figure: Figure) -> None:
        self.figure = figure


class Image:
    """Fake PIL ``Image`` recording ``save`` calls."""

    def __init__(self, size: tuple[int, int] = (2, 2), mode: str = "RGB") -> None:
        self.saved_formats: list[str] = []
        self.size = size
        self.mode = mode

    def save(self, fp: Any = None, format: str | None = None, **kwargs: Any) -> None:
        """Record the effective format and write a fake payload."""
        effective = (format or "PNG").upper()
        self.saved_formats.append(effective)
        payload = {
            "JPEG": _JPEG_BYTES,
            "WEBP": _WEBP_BYTES,
            "GIF": _GIF_BYTES,
            "SVG": _SVG_BYTES,
        }.get(effective, _PNG_BYTES)
        if fp is not None and hasattr(fp, "write"):
            fp.write(payload)


class _FakeNumpyScalar:
    """Fake NumPy 0D scalar exposing ``item()``, ``dtype`` and ``ndim``."""

    def __init__(self, value: Any) -> None:
        self._value = value
        self.dtype = "int64"
        self.ndim = 0

    def item(self) -> Any:
        """Return the wrapped Python primitive."""
        return self._value

    def tolist(self) -> Any:
        """Return the wrapped Python primitive."""
        return self._value


class _FakeNdarray:
    """Fake NumPy-like ``ndarray`` exposing ``ndim``, ``shape`` and ``tolist``."""

    def __init__(self, data: Any, *, ndim: int, shape: tuple[int, ...]) -> None:
        self._data = data
        self.ndim = ndim
        self.shape = shape
        self.dtype = "float64"

    def tolist(self) -> Any:
        """Return the nested Python payload."""
        return self._data

    def __len__(self) -> int:
        """Return the length of the first axis."""
        return int(self.shape[0]) if self.shape else 0

    def __iter__(self) -> Iterator[Any]:
        """Iterate over the first axis."""
        if self.ndim == 0:
            return iter(())
        return iter(self.tolist())

    def __getitem__(self, index: Any) -> Any:
        """Index into the nested payload."""
        return self.tolist()[index]


class _FakePyArrowTable:
    """Fake PyArrow ``Table``/``RecordBatch`` with ``to_pylist`` and ``column_names``."""

    def __init__(self, rows: list[dict[str, Any]], column_names: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.column_names = list(column_names)
        self.slice_calls: list[tuple[int, int | None]] = []

    def to_pylist(self) -> list[dict[str, Any]]:
        """Return row dictionaries."""
        return [dict(row) for row in self._rows]

    def slice(self, offset: int = 0, length: int | None = None) -> _FakePyArrowTable:
        """Record the slice and return a sliced copy."""
        self.slice_calls.append((offset, length))
        end = None if length is None else offset + length
        return _FakePyArrowTable(self._rows[offset:end], self.column_names)


class _FakeArrowSchema:
    """Fake Arrow schema exposing only ``names``."""

    def __init__(self, names: list[str]) -> None:
        self.names = list(names)


class _FakePyArrowSchemaTable:
    """Fake PyArrow table exposing ``schema.names`` instead of ``column_names``."""

    def __init__(self, rows: list[dict[str, Any]], column_names: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.schema = _FakeArrowSchema(column_names)

    def to_pylist(self) -> list[dict[str, Any]]:
        """Return row dictionaries."""
        return [dict(row) for row in self._rows]

    def slice(self, offset: int = 0, length: int | None = None) -> _FakePyArrowSchemaTable:
        """Return a sliced copy."""
        end = None if length is None else offset + length
        return _FakePyArrowSchemaTable(self._rows[offset:end], self.schema.names)


class _FakeArrowTableBytes:
    """Fake ``ArrowTableBytes`` wrapper with ``to_pyarrow()`` and bytes ``data``."""

    def __init__(self, table: _FakePyArrowTable) -> None:
        self.data = b"fake-arrow-ipc-bytes"
        self._table = table

    def to_pyarrow(self) -> _FakePyArrowTable:
        """Return the wrapped fake PyArrow table."""
        return self._table


class _FakePolarsFrame:
    """Fake polars ``DataFrame`` with ``to_dicts()``, ``columns`` and ``head``."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.columns = list(columns)
        self.head_calls: list[int] = []

    def to_dicts(self) -> list[dict[str, Any]]:
        """Return row dictionaries."""
        return [dict(row) for row in self._rows]

    def head(self, n: int = 5) -> _FakePolarsFrame:
        """Record the call and return a truncated copy."""
        self.head_calls.append(n)
        return _FakePolarsFrame(self._rows[:n], self.columns)


class _FakePandasIloc:
    """Fake pandas ``iloc`` indexer recording slice accesses on its parent frame."""

    def __init__(self, parent: _FakePandasFrame) -> None:
        self._parent = parent

    def __getitem__(self, index: Any) -> _FakePandasFrame:
        """Record the slice and return a sliced frame copy."""
        self._parent.iloc_slices.append(index)
        return _FakePandasFrame(self._parent._rows[index], self._parent.columns)


class _FakePandasFrame:
    """Fake pandas ``DataFrame`` with ``to_dict(orient=...)``, ``columns`` and ``iterrows``/``dtypes``."""

    def __init__(self, rows: list[dict[str, Any]], columns: list[str]) -> None:
        self._rows = [dict(row) for row in rows]
        self.columns = list(columns)
        self.head_calls: list[int] = []
        self.iloc_slices: list[Any] = []

    @property
    def dtypes(self) -> dict[str, str]:
        """Return a fake dtype mapping."""
        return {name: "int64" for name in self.columns}

    def iterrows(self) -> Iterator[tuple[int, dict[str, Any]]]:
        """Yield ``(index, row)`` pairs."""
        for index, row in enumerate(self._rows):
            yield index, dict(row)

    def to_dict(self, orient: str = "dict") -> Any:
        """Return records or a columnar mapping depending on ``orient``."""
        if orient == "records":
            return [dict(row) for row in self._rows]
        return {name: [row.get(name) for row in self._rows] for name in self.columns}

    def head(self, n: int = 5) -> _FakePandasFrame:
        """Record the call and return a truncated copy."""
        self.head_calls.append(n)
        return _FakePandasFrame(self._rows[:n], self.columns)

    @property
    def iloc(self) -> _FakePandasIloc:
        """Return the fake ``iloc`` indexer."""
        return _FakePandasIloc(self)


def _pyarrow_table(
    rows: list[dict[str, Any]] | None = None,
    columns: list[str] | None = None,
) -> _FakePyArrowTable:
    return _FakePyArrowTable(
        rows if rows is not None else [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}],
        columns if columns is not None else ["a", "b"],
    )


def _polars_frame(
    rows: list[dict[str, Any]] | None = None,
    columns: list[str] | None = None,
) -> _FakePolarsFrame:
    return _FakePolarsFrame(
        rows if rows is not None else [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}],
        columns if columns is not None else ["a", "b"],
    )


def _pandas_frame(
    rows: list[dict[str, Any]] | None = None,
    columns: list[str] | None = None,
) -> _FakePandasFrame:
    return _FakePandasFrame(
        rows if rows is not None else [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}],
        columns if columns is not None else ["a", "b"],
    )


class _PandasCollision:
    """Object with ``columns`` and a zero-argument ``to_dict()`` but no pandas markers."""

    def __init__(self) -> None:
        self.columns: list[str] = ["a", "b"]

    def to_dict(self) -> dict[str, list[int]]:
        """Return a columnar mapping."""
        return {"a": [1, 2], "b": [3, 4]}


class _MappingPandasCollision(dict[str, Any]):
    """Columnar mapping carrying ``columns`` and a zero-argument ``to_dict()``."""

    def __init__(self, values: dict[str, Any]) -> None:
        super().__init__(values)
        self.columns = list(values.keys())

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dict copy."""
        return dict(self)


@dataclass
class _RowDataclass:
    """Dataclass row used in row-sequence tests."""

    a: int = 0
    b: str = ""


class _RowToDict:
    """Row object exposing a callable ``to_dict()``."""

    def __init__(self, payload: Any) -> None:
        self._payload = payload

    def to_dict(self) -> Any:
        """Return the wrapped payload."""
        return self._payload


class _FakePyplot:
    """Fake ``matplotlib.pyplot`` module recording ``close`` calls."""

    def __init__(self) -> None:
        self.closed: list[Any] = []

    def close(self, fig: Any) -> None:
        """Record the closed figure."""
        self.closed.append(fig)


@pytest.mark.parametrize("value,expected", [(None, None), (0, 0), (5, 5)])
def test_validate_max_rows_accepts_valid_values(value: Any, expected: Any) -> None:
    """Accept ``None`` and non-negative integers unchanged."""
    assert validate_max_rows(value) == expected


@pytest.mark.parametrize("value", [True, False, "5", 5.0, 2.5])
def test_validate_max_rows_rejects_bool_and_non_int(value: Any) -> None:
    """Reject booleans and non-integer types with ``TypeError``."""
    with pytest.raises(TypeError):
        validate_max_rows(value)


@pytest.mark.parametrize("value", [-1, -100])
def test_validate_max_rows_rejects_negative(value: int) -> None:
    """Reject negative limits with ``ValueError``."""
    with pytest.raises(ValueError):
        validate_max_rows(value)


def test_normalize_tabular_none() -> None:
    """Normalize ``None`` to empty rows without a schema."""
    result = normalize_tabular(None)
    assert isinstance(result, NormalizedTabular)
    assert result.rows == []
    assert result.columns is None


@pytest.mark.parametrize(
    "value",
    ["text", b"bytes", bytearray(b"bytes"), memoryview(b"bytes")],
)
def test_normalize_tabular_rejects_str_and_buffers(value: Any) -> None:
    """Reject string and binary buffer payloads with ``TypeError``."""
    with pytest.raises(TypeError):
        normalize_tabular(value)


def test_normalize_tabular_rejects_bool_max_rows() -> None:
    """Reject a boolean ``max_rows`` through ``normalize_tabular``."""
    with pytest.raises(TypeError):
        normalize_tabular([{"a": 1}], max_rows=True)


def test_normalize_tabular_rejects_negative_max_rows() -> None:
    """Reject a negative ``max_rows`` through ``normalize_tabular``."""
    with pytest.raises(ValueError):
        normalize_tabular([{"a": 1}], max_rows=-1)


def test_normalize_tabular_arrow_table_bytes_mock() -> None:
    """Delegate an ``ArrowTableBytes``-shaped mock to its PyArrow table."""
    result = normalize_tabular(_FakeArrowTableBytes(_pyarrow_table()))
    assert result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert result.columns == ["a", "b"]


def test_normalize_tabular_arrow_table_bytes_max_rows() -> None:
    """Cap rows from an ``ArrowTableBytes``-shaped mock."""
    result = normalize_tabular(_FakeArrowTableBytes(_pyarrow_table()), max_rows=1)
    assert result.rows == [{"a": 1, "b": "x"}]
    assert result.columns == ["a", "b"]


def test_normalize_tabular_pyarrow_table_mock() -> None:
    """Normalize a fake PyArrow table via ``to_pylist`` and ``column_names``."""
    result = normalize_tabular(_pyarrow_table())
    assert result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert result.columns == ["a", "b"]


def test_normalize_tabular_pyarrow_schema_names_fallback() -> None:
    """Fall back to ``schema.names`` when ``column_names`` is absent."""
    table = _FakePyArrowSchemaTable([{"a": 1, "b": "x"}], ["a", "b"])
    result = normalize_tabular(table)
    assert result.rows == [{"a": 1, "b": "x"}]
    assert result.columns == ["a", "b"]


def test_normalize_tabular_pyarrow_max_rows_uses_slice() -> None:
    """Use ``slice`` for efficient ``max_rows`` capping of PyArrow tables."""
    table = _pyarrow_table(
        rows=[{"a": 0}, {"a": 1}, {"a": 2}, {"a": 3}, {"a": 4}],
        columns=["a"],
    )
    result = normalize_tabular(table, max_rows=2)
    assert table.slice_calls == [(0, 2)]
    assert result.rows == [{"a": 0}, {"a": 1}]
    assert result.columns == ["a"]


def test_normalize_tabular_pyarrow_zero_rows_preserves_columns() -> None:
    """Preserve PyArrow column names at zero rows."""
    result = normalize_tabular(_pyarrow_table(rows=[], columns=["a", "b"]))
    assert result.rows == []
    assert result.columns == ["a", "b"]


def test_normalize_tabular_pyarrow_normalizes_cells() -> None:
    """Normalize sentinel and scalar cells inside PyArrow rows."""
    table = _pyarrow_table(rows=[{"a": NAType(), "b": _FakeNumpyScalar(7)}])
    result = normalize_tabular(table)
    assert result.rows == [{"a": None, "b": 7}]


def test_normalize_tabular_polars_mock() -> None:
    """Normalize a fake polars frame via ``to_dicts`` and ``columns``."""
    result = normalize_tabular(_polars_frame())
    assert result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert result.columns == ["a", "b"]


def test_normalize_tabular_polars_max_rows_uses_head() -> None:
    """Use ``head`` for ``max_rows`` capping of polars frames."""
    frame = _polars_frame(rows=[{"a": 0}, {"a": 1}, {"a": 2}])
    result = normalize_tabular(frame, max_rows=2)
    assert frame.head_calls == [2]
    assert result.rows == [{"a": 0}, {"a": 1}]
    assert result.columns == ["a", "b"]


def test_normalize_tabular_polars_zero_rows_preserves_columns() -> None:
    """Preserve polars column names at zero rows."""
    result = normalize_tabular(_FakePolarsFrame([], ["a", "b"]))
    assert result.rows == []
    assert result.columns == ["a", "b"]


def test_normalize_tabular_pandas_mock() -> None:
    """Normalize a fake pandas frame via records, ``columns`` and ``iterrows``/``dtypes``."""
    frame = _pandas_frame()
    assert hasattr(frame, "iterrows")
    assert frame.dtypes == {"a": "int64", "b": "int64"}
    result = normalize_tabular(frame)
    assert result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert result.columns == ["a", "b"]


def test_normalize_tabular_pandas_max_rows_uses_slicing() -> None:
    """Cap pandas rows through ``head`` or ``iloc`` slicing."""
    frame = _pandas_frame(rows=[{"a": 0}, {"a": 1}, {"a": 2}])
    result = normalize_tabular(frame, max_rows=2)
    assert result.rows == [{"a": 0}, {"a": 1}]
    assert result.columns == ["a", "b"]
    assert frame.head_calls == [2] or frame.iloc_slices in ([slice(None, 2)], [slice(0, 2)])


def test_normalize_tabular_pandas_zero_rows_preserves_columns() -> None:
    """Preserve pandas column names at zero rows."""
    result = normalize_tabular(_FakePandasFrame([], ["a", "b"]))
    assert result.rows == []
    assert result.columns == ["a", "b"]


def test_normalize_tabular_pandas_collision_guard_plain_object() -> None:
    """Reject a ``columns`` plus zero-argument ``to_dict()`` object as non-pandas."""
    with pytest.raises(TypeError):
        normalize_tabular(_PandasCollision())


def test_normalize_tabular_pandas_collision_guard_mapping() -> None:
    """Treat a mapping with ``columns`` and ``to_dict()`` as columnar, not pandas."""
    value = _MappingPandasCollision({"a": [1, 2], "b": [3, 4]})
    result = normalize_tabular(value)
    assert result.rows == [{"a": 1, "b": 3}, {"a": 2, "b": 4}]
    assert result.columns == ["a", "b"]


@pytest.mark.parametrize(
    "value",
    [_FakePandasFrame, _FakePolarsFrame, _FakePyArrowTable, _FakeNdarray, Figure, dict],
)
def test_normalize_tabular_rejects_type_objects(value: Any) -> None:
    """Reject class objects themselves, not only instances, with ``TypeError``."""
    with pytest.raises(TypeError):
        normalize_tabular(value)


def test_normalize_tabular_columnar_mapping_transpose() -> None:
    """Transpose an equal-length columnar mapping preserving order."""
    result = normalize_tabular({"a": [1, 2], "b": ["x", "y"]})
    assert result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert result.columns == ["a", "b"]


def test_normalize_tabular_columnar_mapping_with_ndarray_mock() -> None:
    """Transpose a columnar mapping whose values include a 1D ndarray mock."""
    result = normalize_tabular({"a": _FakeNdarray([1, 2], ndim=1, shape=(2,)), "b": [3, 4]})
    assert result.rows == [{"a": 1, "b": 3}, {"a": 2, "b": 4}]
    assert result.columns == ["a", "b"]


def test_normalize_tabular_columnar_mapping_zero_rows() -> None:
    """Preserve columns of a zero-row columnar mapping."""
    result = normalize_tabular({"a": [], "b": []})
    assert result.rows == []
    assert result.columns == ["a", "b"]


def test_normalize_tabular_columnar_mapping_max_rows() -> None:
    """Cap rows of a columnar mapping."""
    result = normalize_tabular({"a": [1, 2, 3]}, max_rows=2)
    assert result.rows == [{"a": 1}, {"a": 2}]
    assert result.columns == ["a"]


def test_normalize_tabular_columnar_mismatched_lengths() -> None:
    """Raise ``ValueError`` naming columns and lengths for mismatched columns."""
    with pytest.raises(ValueError) as excinfo:
        normalize_tabular({"a": [1, 2, 3], "b": [1]})
    message = str(excinfo.value)
    assert "a" in message
    assert "b" in message
    assert "3" in message
    assert "1" in message


def test_normalize_tabular_columnar_mismatched_lengths_before_max_rows() -> None:
    """Validate column lengths before ``max_rows`` slicing can hide a mismatch."""
    with pytest.raises(ValueError):
        normalize_tabular({"a": [1, 2, 3], "b": [1]}, max_rows=1)


@pytest.mark.parametrize(
    "value",
    [{}, {"a": 1}, {"a": "abc"}, {"a": b"xy"}, {"a": {"k": 1}}],
)
def test_normalize_tabular_rejects_invalid_columnar_mappings(value: Any) -> None:
    """Reject empty or scalar/str/bytes/mapping columnar mappings with ``TypeError``."""
    with pytest.raises(TypeError):
        normalize_tabular(value)


def test_normalize_tabular_ndarray_1d_single_value_column() -> None:
    """Normalize a 1D ndarray mock to a single ``value`` column."""
    result = normalize_tabular(_FakeNdarray([10, 20, 30], ndim=1, shape=(3,)))
    assert result.rows == [{"value": 10}, {"value": 20}, {"value": 30}]
    assert result.columns == ["value"]


def test_normalize_tabular_ndarray_2d_generated_columns() -> None:
    """Normalize a 2D ndarray mock to generated ``col_N`` columns."""
    result = normalize_tabular(_FakeNdarray([[1, 2, 3], [4, 5, 6]], ndim=2, shape=(2, 3)))
    assert result.rows == [
        {"col_0": 1, "col_1": 2, "col_2": 3},
        {"col_0": 4, "col_1": 5, "col_2": 6},
    ]
    assert result.columns == ["col_0", "col_1", "col_2"]


@pytest.mark.parametrize(
    "value",
    [
        _FakeNdarray(5, ndim=0, shape=()),
        _FakeNdarray([[[1]]], ndim=3, shape=(1, 1, 1)),
    ],
)
def test_normalize_tabular_ndarray_0d_and_3d_raise(value: Any) -> None:
    """Raise ``ValueError`` for 0D and 3D ndarray mocks."""
    with pytest.raises(ValueError):
        normalize_tabular(value)


def test_normalize_tabular_ndarray_max_rows() -> None:
    """Cap rows from 1D and 2D ndarray mocks."""
    one_d = normalize_tabular(_FakeNdarray([1, 2, 3], ndim=1, shape=(3,)), max_rows=2)
    assert one_d.rows == [{"value": 1}, {"value": 2}]
    assert one_d.columns == ["value"]
    two_d = normalize_tabular(_FakeNdarray([[1, 2], [3, 4], [5, 6]], ndim=2, shape=(3, 2)), max_rows=1)
    assert two_d.rows == [{"col_0": 1, "col_1": 2}]
    assert two_d.columns == ["col_0", "col_1"]


def test_normalize_tabular_numpy_scalar_mock_cell() -> None:
    """Convert a NumPy 0D scalar mock cell to a Python primitive."""
    result = normalize_tabular([{"a": _FakeNumpyScalar(42)}])
    assert result.rows == [{"a": 42}]
    assert type(result.rows[0]["a"]) is int


def test_normalize_tabular_pandas_sentinel_cells() -> None:
    """Convert ``NAType`` and ``NaTType`` cells to ``None``."""
    result = normalize_tabular([{"a": NAType(), "b": NaTType()}])
    assert result.rows == [{"a": None, "b": None}]


def test_normalize_tabular_timestamp_cell() -> None:
    """Convert a ``Timestamp`` mock cell via ``to_pydatetime()``."""
    moment = datetime(2024, 1, 2, 3, 4, 5)
    result = normalize_tabular([{"a": Timestamp(moment)}])
    assert result.rows == [{"a": moment}]


def test_normalize_tabular_nat_like_timestamp_cell() -> None:
    """Convert a NaT-like timestamp raising ``ValueError`` to ``None``."""
    result = normalize_tabular([{"a": Timestamp(invalid=True)}])
    assert result.rows == [{"a": None}]


def test_normalize_tabular_row_mapping_sequence() -> None:
    """Normalize a sequence of mappings without a schema."""
    result = normalize_tabular([{"a": 1, "b": "x"}, {"a": 2, "b": "y"}])
    assert result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert result.columns is None


def test_normalize_tabular_row_tuple_sequence() -> None:
    """Normalize a tuple of mappings without a schema."""
    result = normalize_tabular(({"a": 1}, {"a": 2}))
    assert result.rows == [{"a": 1}, {"a": 2}]
    assert result.columns is None


def test_normalize_tabular_row_dataclass_sequence() -> None:
    """Normalize a sequence of dataclass rows without a schema."""
    result = normalize_tabular([_RowDataclass(a=1, b="x"), _RowDataclass(a=2, b="y")])
    assert result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert result.columns is None


def test_normalize_tabular_row_to_dict_sequence() -> None:
    """Normalize a sequence of ``to_dict()`` rows without a schema."""
    result = normalize_tabular([_RowToDict({"a": 1}), _RowToDict({"a": 2})])
    assert result.rows == [{"a": 1}, {"a": 2}]
    assert result.columns is None


def test_normalize_tabular_row_mixed_sequence() -> None:
    """Normalize mixed mapping, dataclass and ``to_dict()`` rows without a schema."""
    result = normalize_tabular(
        [
            {"a": 1, "b": "x"},
            _RowDataclass(a=2, b="y"),
            _RowToDict({"a": 3, "b": "z"}),
        ]
    )
    assert result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}, {"a": 3, "b": "z"}]
    assert result.columns is None


def test_normalize_tabular_row_sequence_max_rows() -> None:
    """Cap rows of a plain row sequence keeping ``columns`` as ``None``."""
    result = normalize_tabular([{"a": 0}, {"a": 1}, {"a": 2}], max_rows=2)
    assert result.rows == [{"a": 0}, {"a": 1}]
    assert result.columns is None


def test_normalize_tabular_empty_row_sequence() -> None:
    """Normalize an empty row sequence to empty rows without a schema."""
    result = normalize_tabular([])
    assert result.rows == []
    assert result.columns is None


def test_normalize_tabular_rejects_scalar_rows() -> None:
    """Reject a sequence of scalars with ``TypeError``."""
    with pytest.raises(TypeError):
        normalize_tabular([1, 2, 3])


def test_normalize_tabular_rejects_non_mapping_to_dict() -> None:
    """Reject rows whose ``to_dict()`` returns a non-mapping with ``TypeError``."""
    with pytest.raises(TypeError):
        normalize_tabular([_RowToDict([1, 2, 3])])


def test_normalize_tabular_preserves_nan_and_decimal() -> None:
    """Preserve ``float('nan')`` and ``Decimal`` cell values."""
    result = normalize_tabular([{"a": float("nan"), "b": Decimal("1.50")}])
    assert math.isnan(result.rows[0]["a"])
    assert result.rows[0]["b"] == Decimal("1.50")
    assert isinstance(result.rows[0]["b"], Decimal)


def test_normalize_tabular_max_rows_zero_columnar() -> None:
    """Return empty rows at ``max_rows=0`` preserving columnar columns."""
    result = normalize_tabular({"a": [1, 2], "b": [3, 4]}, max_rows=0)
    assert result.rows == []
    assert result.columns == ["a", "b"]


def test_normalize_tabular_max_rows_zero_pandas() -> None:
    """Return empty rows at ``max_rows=0`` preserving pandas columns."""
    result = normalize_tabular(_pandas_frame(), max_rows=0)
    assert result.rows == []
    assert result.columns == ["a", "b"]


def test_normalize_tabular_max_rows_zero_polars() -> None:
    """Return empty rows at ``max_rows=0`` preserving polars columns."""
    result = normalize_tabular(_polars_frame(), max_rows=0)
    assert result.rows == []
    assert result.columns == ["a", "b"]


def test_normalize_tabular_max_rows_zero_pyarrow() -> None:
    """Return empty rows at ``max_rows=0`` preserving PyArrow columns."""
    result = normalize_tabular(_pyarrow_table(), max_rows=0)
    assert result.rows == []
    assert result.columns == ["a", "b"]


def test_normalize_tabular_max_rows_zero_arrow_table_bytes() -> None:
    """Return empty rows at ``max_rows=0`` preserving Arrow bytes columns."""
    result = normalize_tabular(_FakeArrowTableBytes(_pyarrow_table()), max_rows=0)
    assert result.rows == []
    assert result.columns == ["a", "b"]


def test_is_tabular_object_true_cases() -> None:
    """Report tabular dispatch for scientific table shapes."""
    values: list[Any] = [
        _FakeArrowTableBytes(_pyarrow_table()),
        _pyarrow_table(),
        _FakePyArrowSchemaTable([{"a": 1}], ["a"]),
        _polars_frame(),
        _pandas_frame(),
        _FakeNdarray([1, 2], ndim=1, shape=(2,)),
        _FakeNdarray([[1, 2]], ndim=2, shape=(1, 2)),
    ]
    for value in values:
        assert is_tabular_object(value) is True


def test_is_tabular_object_false_cases() -> None:
    """Reject mappings, 0D/3D arrays, strings, buffers, rows and ``None`` for dispatch."""
    values: list[Any] = [
        {},
        {"a": [1, 2]},
        _FakeNdarray(5, ndim=0, shape=()),
        _FakeNdarray([[[1]]], ndim=3, shape=(1, 1, 1)),
        "text",
        b"bytes",
        [{"a": 1}],
        None,
    ]
    for value in values:
        assert is_tabular_object(value) is False


def test_is_scientific_tabular_true_cases() -> None:
    """Report scientific tabular for table shapes including 0D and 3D arrays."""
    values: list[Any] = [
        _FakeArrowTableBytes(_pyarrow_table()),
        _pyarrow_table(),
        _FakePyArrowSchemaTable([{"a": 1}], ["a"]),
        _polars_frame(),
        _pandas_frame(),
        _FakeNdarray([1, 2], ndim=1, shape=(2,)),
        _FakeNdarray([[1, 2]], ndim=2, shape=(1, 2)),
        _FakeNdarray(5, ndim=0, shape=()),
        _FakeNdarray([[[1]]], ndim=3, shape=(1, 1, 1)),
    ]
    for value in values:
        assert is_scientific_tabular(value) is True


def test_is_scientific_tabular_false_cases() -> None:
    """Reject mappings, strings, buffers, row lists and ``None`` as scientific tabular."""
    values: list[Any] = [
        {},
        {"a": [1, 2]},
        "text",
        b"bytes",
        [{"a": 1}],
        None,
        Figure(),
    ]
    for value in values:
        assert is_scientific_tabular(value) is False


def test_is_figure_object_true_cases() -> None:
    """Report figure objects for Matplotlib and PIL mocks."""
    fig = Figure()
    assert is_figure_object(fig) is True
    assert is_figure_object(Axes(fig)) is True
    assert is_figure_object(Image()) is True


def test_is_figure_object_false_cases() -> None:
    """Reject ``None``, buffers, strings, mappings and scalars as figure objects."""
    values: list[Any] = [None, _PNG_BYTES, "https://example.com/fig.png", {"a": 1}, 123]
    for value in values:
        assert is_figure_object(value) is False


@pytest.mark.parametrize(
    "value",
    [
        _FakePandasFrame,
        _FakePolarsFrame,
        _FakePyArrowTable,
        _FakeNdarray,
        _FakeArrowTableBytes,
        Figure,
        Axes,
        Image,
        dict,
        list,
    ],
)
def test_predicates_reject_type_objects(value: Any) -> None:
    """Reject class objects in every duck-typed predicate."""
    assert is_tabular_object(value) is False
    assert is_scientific_tabular(value) is False
    assert is_figure_object(value) is False


def test_coerce_figure_source_none() -> None:
    """Return ``None`` for a ``None`` source."""
    assert coerce_figure_source(None) is None


def test_coerce_figure_source_str_passthrough() -> None:
    """Return URL strings unchanged, even with an explicit MIME type."""
    url = "https://example.com/figure.png"
    assert coerce_figure_source(url) == url
    assert coerce_figure_source(url, mime_type="image/png") == url


@pytest.mark.parametrize(
    "value,expected_mime",
    [
        (_PNG_BYTES, "image/png"),
        (_SVG_BYTES, "image/svg+xml"),
        (_SVG_XML_BYTES, "image/svg+xml"),
        (_JPEG_BYTES, "image/jpeg"),
        (_WEBP_BYTES, "image/webp"),
        (_GIF_BYTES, "image/gif"),
    ],
)
def test_coerce_figure_source_bytes_header_inference(value: bytes, expected_mime: str) -> None:
    """Infer MIME types from image byte headers."""
    assert coerce_figure_source(value) == (value, expected_mime)


def test_coerce_figure_source_bytes_explicit_mime_override() -> None:
    """Prefer an explicit MIME type over header inference for bytes."""
    assert coerce_figure_source(_PNG_BYTES, mime_type="image/x-custom") == (_PNG_BYTES, "image/x-custom")


def test_coerce_figure_source_matplotlib_figure_png_default() -> None:
    """Render a Matplotlib ``Figure`` mock to PNG by default."""
    fig = Figure()
    result = coerce_figure_source(fig)
    assert result == (_PNG_BYTES, "image/png")
    assert fig.savefig_calls[-1]["format"] == "png"


def test_coerce_figure_source_matplotlib_figure_svg() -> None:
    """Render a Matplotlib ``Figure`` mock to SVG for the SVG MIME type."""
    fig = Figure()
    result = coerce_figure_source(fig, mime_type="image/svg+xml")
    assert result == (_SVG_BYTES, "image/svg+xml")
    assert fig.savefig_calls[-1]["format"] == "svg"


def test_coerce_figure_source_matplotlib_figure_dpi_forwarded() -> None:
    """Forward a non-``None`` ``dpi`` to Matplotlib ``savefig``."""
    fig = Figure()
    result = coerce_figure_source(fig, dpi=200)
    assert result == (_PNG_BYTES, "image/png")
    assert fig.savefig_calls[-1]["dpi"] == 200


def test_coerce_figure_source_matplotlib_figure_bbox_inches_forwarded() -> None:
    """Forward the default ``bbox_inches='tight'`` to Matplotlib ``savefig``."""
    fig = Figure()
    coerce_figure_source(fig)
    assert fig.savefig_calls[-1]["bbox_inches"] == "tight"
    coerce_figure_source(fig, bbox_inches="tight")
    assert fig.savefig_calls[-1]["bbox_inches"] == "tight"


def test_coerce_figure_source_matplotlib_axes_delegates_to_figure() -> None:
    """Delegate an ``Axes`` mock to ``axes.figure.savefig``."""
    fig = Figure()
    result = coerce_figure_source(Axes(fig), mime_type="image/svg+xml")
    assert result == (_SVG_BYTES, "image/svg+xml")
    assert fig.savefig_calls[-1]["format"] == "svg"


def test_coerce_figure_source_close_figure_without_pyplot_loaded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Skip closing without importing ``matplotlib.pyplot`` when it is not loaded."""
    monkeypatch.delitem(sys.modules, "matplotlib.pyplot", raising=False)
    fig = Figure()
    result = coerce_figure_source(fig, close_figure=True)
    assert result == (_PNG_BYTES, "image/png")
    assert "matplotlib.pyplot" not in sys.modules


def test_coerce_figure_source_close_figure_with_pyplot_loaded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Close the figure once through an already-loaded ``matplotlib.pyplot``."""
    fake_pyplot = _FakePyplot()
    monkeypatch.setitem(
        cast("dict[str, Any]", sys.modules),
        "matplotlib.pyplot",
        cast("ModuleType", fake_pyplot),
    )
    fig = Figure()
    result = coerce_figure_source(fig, close_figure=True)
    assert result == (_PNG_BYTES, "image/png")
    assert fake_pyplot.closed == [fig]


def test_coerce_figure_source_no_close_when_close_figure_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Skip closing when ``close_figure`` is false even if pyplot is loaded."""
    fake_pyplot = _FakePyplot()
    monkeypatch.setitem(
        cast("dict[str, Any]", sys.modules),
        "matplotlib.pyplot",
        cast("ModuleType", fake_pyplot),
    )
    fig = Figure()
    result = coerce_figure_source(fig, close_figure=False)
    assert result == (_PNG_BYTES, "image/png")
    assert fake_pyplot.closed == []


def test_coerce_figure_source_pil_image_png_default() -> None:
    """Render a PIL ``Image`` mock to PNG by default."""
    image = Image()
    result = coerce_figure_source(image)
    assert result == (_PNG_BYTES, "image/png")
    assert image.saved_formats == ["PNG"]


@pytest.mark.parametrize(
    "mime_type,expected_bytes,expected_format",
    [
        ("image/jpeg", _JPEG_BYTES, "JPEG"),
        ("image/webp", _WEBP_BYTES, "WEBP"),
        ("image/gif", _GIF_BYTES, "GIF"),
    ],
)
def test_coerce_figure_source_pil_image_formats(
    mime_type: str,
    expected_bytes: bytes,
    expected_format: str,
) -> None:
    """Render a PIL ``Image`` mock in the format matching the MIME type."""
    image = Image()
    result = coerce_figure_source(image, mime_type=mime_type)
    assert result == (expected_bytes, mime_type)
    assert image.saved_formats == [expected_format]


@pytest.mark.parametrize("value", [123, 1.5, object(), ["x"], {"a": 1}])
def test_coerce_figure_source_unknown_object(value: Any) -> None:
    """Return ``None`` for unsupported figure sources."""
    assert coerce_figure_source(value) is None


def test_adapters_module_imports_no_scientific_libraries() -> None:
    """Verify a fresh interpreter importing the adapters loads no scientific libraries."""
    repo_root = Path(__file__).resolve().parents[2]
    src_paths = [
        repo_root / "packages" / "webcompy" / "src",
        repo_root / "packages" / "webcompy-server" / "src",
        repo_root / "packages" / "webcompy-cli" / "src",
        repo_root / "packages" / "webcompy-testing" / "src",
    ]
    code = (
        "import sys\n"
        "import webcompy.ui._adapters\n"
        "bad = [name for name in ('pandas', 'polars', 'pyarrow', 'numpy', 'matplotlib', 'PIL')"
        " if name in sys.modules]\n"
        "assert not bad, bad\n"
        "print('ok')\n"
    )
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(str(path) for path in src_paths)}
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "ok" in proc.stdout


def test_real_numpy_integration() -> None:
    """Normalize real NumPy arrays and scalars when NumPy is available."""
    np = cast("Any", pytest.importorskip("numpy"))
    one_d = normalize_tabular(np.array([1, 2, 3]))
    assert one_d.rows == [{"value": 1}, {"value": 2}, {"value": 3}]
    assert one_d.columns == ["value"]
    two_d = normalize_tabular(np.array([[1, 2], [3, 4]]))
    assert two_d.rows == [{"col_0": 1, "col_1": 2}, {"col_0": 3, "col_1": 4}]
    assert two_d.columns == ["col_0", "col_1"]
    with pytest.raises(ValueError):
        normalize_tabular(np.array(5))
    with pytest.raises(ValueError):
        normalize_tabular(np.zeros((2, 2, 2)))
    capped = normalize_tabular(np.array([1, 2, 3]), max_rows=2)
    assert capped.rows == [{"value": 1}, {"value": 2}]
    scalar = normalize_tabular([{"a": np.int64(7), "b": np.array(8)}])
    assert scalar.rows == [{"a": 7, "b": 8}]
    assert type(scalar.rows[0]["a"]) is int
    assert type(scalar.rows[0]["b"]) is int
    assert is_tabular_object(np.array([1, 2])) is True
    assert is_tabular_object(np.array(5)) is False
    assert is_scientific_tabular(np.array(5)) is True
    assert is_scientific_tabular(np.zeros((2, 2, 2))) is True


def test_real_pyarrow_integration() -> None:
    """Normalize real PyArrow tables, batches and ``ArrowTableBytes`` when available."""
    pa = cast("Any", pytest.importorskip("pyarrow"))
    from webcompy.data.types import ArrowTableBytes as RealArrowTableBytes

    table = pa.table({"a": [1, 2], "b": ["x", "y"]})
    result = normalize_tabular(table)
    assert result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert result.columns == ["a", "b"]
    batch = table.to_batches()[0]
    batch_result = normalize_tabular(batch)
    assert batch_result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert batch_result.columns == ["a", "b"]
    wrapped = RealArrowTableBytes.from_pyarrow(table)
    wrapped_result = normalize_tabular(wrapped)
    assert wrapped_result.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert wrapped_result.columns == ["a", "b"]
    empty = pa.table(
        {
            "a": pa.array([], type=pa.int64()),
            "b": pa.array([], type=pa.string()),
        }
    )
    empty_result = normalize_tabular(empty)
    assert empty_result.rows == []
    assert empty_result.columns == ["a", "b"]
    assert is_tabular_object(table) is True
    assert is_scientific_tabular(batch) is True


def test_real_matplotlib_integration() -> None:
    """Coerce real Matplotlib figures and axes when Matplotlib is available."""
    pytest.importorskip("matplotlib")
    from matplotlib.figure import Figure as RealFigure

    fig = RealFigure()
    assert is_figure_object(fig) is True
    assert is_figure_object(RealFigure) is False
    png_result = coerce_figure_source(fig)
    assert isinstance(png_result, tuple)
    assert png_result[1] == "image/png"
    assert png_result[0].startswith(b"\x89PNG\r\n\x1a\n")
    svg_result = coerce_figure_source(fig, mime_type="image/svg+xml")
    assert isinstance(svg_result, tuple)
    assert svg_result[1] == "image/svg+xml"
    assert b"<svg" in svg_result[0][:4096]
    dpi_result = coerce_figure_source(fig, dpi=150)
    assert isinstance(dpi_result, tuple)
    assert dpi_result[1] == "image/png"
    assert dpi_result[0].startswith(b"\x89PNG\r\n\x1a\n")
    axes_fig = RealFigure()
    axes = axes_fig.add_subplot(1, 1, 1)
    assert is_figure_object(axes) is True
    axes_result = coerce_figure_source(axes)
    assert isinstance(axes_result, tuple)
    assert axes_result[1] == "image/png"
    assert axes_result[0].startswith(b"\x89PNG\r\n\x1a\n")


def test_real_pil_integration() -> None:
    """Coerce real PIL images when PIL is available."""
    pil_image = cast("Any", pytest.importorskip("PIL.Image"))
    image = pil_image.new("RGB", (2, 2))
    assert is_figure_object(image) is True
    png_result = coerce_figure_source(image)
    assert isinstance(png_result, tuple)
    assert png_result[1] == "image/png"
    assert png_result[0].startswith(b"\x89PNG\r\n\x1a\n")
    jpeg_result = coerce_figure_source(image, mime_type="image/jpeg")
    assert isinstance(jpeg_result, tuple)
    assert jpeg_result[1] == "image/jpeg"
    assert jpeg_result[0].startswith(b"\xff\xd8")
