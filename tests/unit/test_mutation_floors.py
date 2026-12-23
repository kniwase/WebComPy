# browser-dualrun: skip

"""Unit tests for scripts/check_mutation_floors.py."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_mutation_floors.py"
_spec = importlib.util.spec_from_file_location("check_mutation_floors", _SCRIPT)
assert _spec is not None and _spec.loader is not None
floors = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = floors
_spec.loader.exec_module(floors)


def _write_baseline(tmp_path: Path) -> Path:
    baseline = {
        "mutmut": {
            "targets": [
                {"name": "webcompy.signal", "prefixes": ["webcompy.signal"], "detected": 3, "total": 4},
                {
                    "name": "webcompy.ajax._sse+_serde",
                    "prefixes": ["webcompy.ajax._sse", "webcompy.ajax._serde"],
                    "detected": 1,
                    "total": 2,
                },
            ]
        },
        "stryker": {
            "overall": {"detected": 4, "survived": 1, "no_coverage": 0},
            "files": {"core/loading.ts": {"total_percent": 80.0, "covered_percent": 80.0}},
        },
    }
    path = tmp_path / "floors.json"
    path.write_text(json.dumps(baseline), encoding="utf-8")
    return path


def _mutmut_results(tmp_path: Path, lines: list[str]) -> Path:
    path = tmp_path / "mutmut-results.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _stryker_json(tmp_path: Path, statuses: list[str]) -> Path:
    data = {
        "files": {
            "src/core/loading.ts": {
                "mutants": [{"status": status} for status in statuses],
            }
        }
    }
    path = tmp_path / "mutation.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_mutmut_parser_and_floor_pass(tmp_path: Path) -> None:
    baseline = json.loads(_write_baseline(tmp_path).read_text(encoding="utf-8"))
    results = _mutmut_results(
        tmp_path,
        [
            "    webcompy.signal._core.x_effect__mutmut_1: killed",
            "    webcompy.signal._core.x_effect__mutmut_2: timeout",
            "    webcompy.signal._core.x_effect__mutmut_3: killed",
            "    webcompy.signal._core.x_effect__mutmut_4: survived",
            "    webcompy.ajax._sse.x_parse__mutmut_1: killed",
            "    webcompy.ajax._serde.x_decode__mutmut_1: survived",
        ],
    )
    rows, errors = floors.check_mutmut(results, baseline)
    assert errors == []
    by_name = {row.name: row for row in rows}
    assert by_name["webcompy.signal"].detected == 3
    assert by_name["webcompy.signal"].total == 4
    assert by_name["webcompy.signal"].passed is True
    assert by_name["webcompy.ajax._sse+_serde"].detected == 1
    assert by_name["webcompy.ajax._sse+_serde"].passed is True


def test_mutmut_floor_regression_fails(tmp_path: Path) -> None:
    baseline = json.loads(_write_baseline(tmp_path).read_text(encoding="utf-8"))
    results = _mutmut_results(
        tmp_path,
        [
            "    webcompy.signal._core.x_effect__mutmut_1: survived",
            "    webcompy.signal._core.x_effect__mutmut_2: survived",
            "    webcompy.signal._core.x_effect__mutmut_3: survived",
            "    webcompy.signal._core.x_effect__mutmut_4: survived",
            "    webcompy.ajax._sse.x_parse__mutmut_1: killed",
            "    webcompy.ajax._serde.x_decode__mutmut_1: survived",
        ],
    )
    rows, errors = floors.check_mutmut(results, baseline)
    assert rows[0].passed is False
    assert any("webcompy.signal" in error for error in errors)


def test_stryker_parser_and_floor_pass(tmp_path: Path) -> None:
    baseline = json.loads(_write_baseline(tmp_path).read_text(encoding="utf-8"))
    report = _stryker_json(tmp_path, ["Killed", "Timeout", "Killed", "Killed", "Survived"])
    rows, errors = floors.check_stryker(report, baseline)
    assert errors == []
    by_name = {row.name: row for row in rows}
    assert by_name["all files (total)"].passed is True
    assert by_name["core/loading.ts"].passed is True


def test_stryker_floor_regression_fails(tmp_path: Path) -> None:
    baseline = json.loads(_write_baseline(tmp_path).read_text(encoding="utf-8"))
    report = _stryker_json(tmp_path, ["Killed", "Survived", "Survived", "Survived", "NoCoverage"])
    rows, errors = floors.check_stryker(report, baseline)
    assert any(not row.passed for row in rows)
    assert any("Stryker" in error for error in errors)


def test_cli_handles_missing_and_passing_inputs(tmp_path: Path, capsys: object) -> None:
    baseline = _write_baseline(tmp_path)
    missing = tmp_path / "missing.txt"
    assert floors.main(["--mutmut-results", str(missing), "--baseline", str(baseline)]) == 1
    results = _mutmut_results(
        tmp_path,
        [
            "    webcompy.signal._core.x_effect__mutmut_1: killed",
            "    webcompy.signal._core.x_effect__mutmut_2: killed",
            "    webcompy.signal._core.x_effect__mutmut_3: killed",
            "    webcompy.signal._core.x_effect__mutmut_4: survived",
            "    webcompy.ajax._sse.x_parse__mutmut_1: killed",
            "    webcompy.ajax._serde.x_decode__mutmut_1: survived",
        ],
    )
    assert floors.main(["--mutmut-results", str(results), "--baseline", str(baseline)]) == 0
