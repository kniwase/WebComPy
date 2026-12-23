# browser-dualrun: skip

"""Unit tests for scripts/check_mutation_floors.py."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pytest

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


def test_mutmut_count_drop_beyond_tolerance_fails_even_at_higher_percent(tmp_path: Path) -> None:
    baseline = {
        "mutmut": {
            "targets": [{"name": "webcompy.signal", "prefixes": ["webcompy.signal"], "detected": 80, "total": 100}]
        }
    }
    lines = [f"    webcompy.signal._core.x_f__mutmut_{i}: killed" for i in range(45)] + [
        f"    webcompy.signal._core.x_f__mutmut_{i}: survived" for i in range(45, 50)
    ]
    results = _mutmut_results(tmp_path, lines)
    rows, errors = floors.check_mutmut(results, baseline)
    assert rows[0].passed is False
    assert any("detected count 45 is below recorded 80" in error for error in errors)
    assert any("total count 50 is below recorded 100" in error for error in errors)


def test_mutmut_count_drop_within_tolerance_warns_and_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    baseline_data = {
        "mutmut": {
            "targets": [{"name": "webcompy.signal", "prefixes": ["webcompy.signal"], "detected": 80, "total": 100}]
        }
    }
    baseline_path = tmp_path / "floors.json"
    baseline_path.write_text(json.dumps(baseline_data), encoding="utf-8")
    lines = [f"    webcompy.signal._core.x_f__mutmut_{i}: killed" for i in range(76)] + [
        f"    webcompy.signal._core.x_f__mutmut_{i}: survived" for i in range(76, 95)
    ]
    results = _mutmut_results(tmp_path, lines)
    code = floors.main(["--mutmut-results", str(results), "--baseline", str(baseline_path)])
    assert code == 0
    captured = capsys.readouterr()
    assert "### Mutation count warnings" in captured.out
    assert "warning:" in captured.err


def test_stryker_overall_count_drop_beyond_and_within_tolerance(tmp_path: Path) -> None:
    baseline = {
        "stryker": {
            "overall": {"detected": 80, "survived": 20, "no_coverage": 0},
            "files": {},
        }
    }
    shrunk = _stryker_json(tmp_path, ["Killed"] * 45 + ["Survived"] * 5)
    rows, errors = floors.check_stryker(shrunk, baseline)
    assert rows[0].passed is False
    assert any("Stryker overall detected count 45 is below recorded 80" in error for error in errors)
    assert any("Stryker overall total count 50 is below recorded 100" in error for error in errors)

    small_drop = _stryker_json(tmp_path, ["Killed"] * 76 + ["Survived"] * 19)
    rows, errors = floors.check_stryker(small_drop, baseline)
    assert errors == []
    assert rows[0].passed is True
    assert "within 10.0% tolerance" in rows[0].warning


def test_cli_count_tolerance_validation_and_override(tmp_path: Path) -> None:
    baseline_path = _write_baseline(tmp_path)
    results = _mutmut_results(
        tmp_path,
        [
            "    webcompy.signal._core.x_effect__mutmut_1: killed",
            "    webcompy.signal._core.x_effect__mutmut_2: killed",
            "    webcompy.signal._core.x_effect__mutmut_3: killed",
            "    webcompy.ajax._sse.x_parse__mutmut_1: killed",
            "    webcompy.ajax._serde.x_decode__mutmut_1: survived",
        ],
    )
    assert (
        floors.main(["--mutmut-results", str(results), "--baseline", str(baseline_path), "--count-tolerance", "1.5"])
        == 2
    )
    assert (
        floors.main(["--mutmut-results", str(results), "--baseline", str(baseline_path), "--count-tolerance", "0.0"])
        == 1
    )
    assert (
        floors.main(["--mutmut-results", str(results), "--baseline", str(baseline_path), "--count-tolerance", "0.3"])
        == 0
    )
