#!/usr/bin/env python3
"""Summarize mutation testing results and enforce recorded Wave 12 score floors.

Parses ``mutmut results --all=true`` output and StrykerJS ``mutation.json``
reports, prints Markdown score tables for ``GITHUB_STEP_SUMMARY``, and exits
non-zero when any calibrated module or file regresses below its floor.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_BASELINE = Path(__file__).resolve().parent / "mutation_floors.json"
DEFAULT_COUNT_TOLERANCE = 0.10
MUTANT_LINE_RE = re.compile(r"^\s*(\S+):\s*(.+?)\s*$")
DETECTED_STATUSES = {"killed", "timeout"}


@dataclass
class Row:
    name: str
    detected: int
    total: int
    score: float
    floor: float
    passed: bool
    note: str = ""
    warning: str = ""


def _mutant_module(mutant_name: str) -> str:
    markers = [index for index in (mutant_name.find(".x_"), mutant_name.find(".x\u01c1")) if index >= 0]
    if markers:
        return mutant_name[: min(markers)]
    return mutant_name.rsplit(".", 1)[0] if "." in mutant_name else mutant_name


def parse_mutmut_results(path: Path) -> dict[str, dict[str, int]]:
    """Aggregate mutmut mutant statuses by source module prefix.

    Args:
        path: Path to the text output of ``mutmut results --all=true``.

    Returns:
        Mapping of module name to ``{"detected": int, "total": int}`` counts.

    """
    modules: dict[str, dict[str, int]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = MUTANT_LINE_RE.match(line)
        if match is None:
            continue
        module = _mutant_module(match.group(1))
        status = match.group(2).strip().lower()
        bucket = modules.setdefault(module, {"detected": 0, "total": 0})
        bucket["total"] += 1
        if status in DETECTED_STATUSES:
            bucket["detected"] += 1
    return modules


def _aggregate_mutmut_target(modules: dict[str, dict[str, int]], prefixes: list[str]) -> tuple[int, int]:
    detected = 0
    total = 0
    for module, counts in modules.items():
        if any(module == prefix or module.startswith(prefix + ".") for prefix in prefixes):
            detected += counts["detected"]
            total += counts["total"]
    return detected, total


def _score(detected: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return detected / total * 100.0


def _percent_failed(actual: float, floor: float) -> bool:
    return actual + 0.005 < floor


def _evaluate_count_floor(
    label: str,
    actual_detected: int,
    floor_detected: int,
    actual_total: int,
    floor_total: int,
    count_tolerance: float,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    tol_pct = count_tolerance * 100.0
    for metric, actual, floor in (
        ("detected", actual_detected, floor_detected),
        ("total", actual_total, floor_total),
    ):
        if floor <= 0 or actual >= floor:
            continue
        min_allowed = floor * (1.0 - count_tolerance)
        if actual + 1e-9 < min_allowed:
            errors.append(f"{label} {metric} count {actual} is below recorded {floor} beyond {tol_pct:.1f}% tolerance")
        else:
            warnings.append(
                f"{label} {metric} count {actual} is below recorded {floor} (within {tol_pct:.1f}% tolerance)"
            )
    return errors, warnings


def check_mutmut(
    results_path: Path,
    baseline: dict[str, Any],
    *,
    count_tolerance: float = DEFAULT_COUNT_TOLERANCE,
) -> tuple[list[Row], list[str]]:
    errors: list[str] = []
    rows: list[Row] = []
    if not results_path.is_file():
        return [], [f"mutmut results file not found: {results_path}"]
    modules = parse_mutmut_results(results_path)
    if not modules:
        return [], [f"no mutmut results parsed from {results_path}"]
    targets = baseline.get("mutmut", {}).get("targets", [])
    for target in targets:
        name = str(target["name"])
        prefixes = [str(prefix) for prefix in target["prefixes"]]
        detected, total = _aggregate_mutmut_target(modules, prefixes)
        floor_detected = int(target["detected"])
        floor_total = int(target["total"])
        floor_score = _score(floor_detected, floor_total)
        actual_score = _score(detected, total)
        percent_fail = total <= 0 or _percent_failed(actual_score, floor_score)
        count_errors, count_warnings = (
            ([], [])
            if total <= 0
            else _evaluate_count_floor(
                f"mutmut target '{name}'",
                detected,
                floor_detected,
                total,
                floor_total,
                count_tolerance,
            )
        )
        passed = not percent_fail and not count_errors
        notes: list[str] = []
        if total <= 0:
            notes.append("no results")
        if count_errors:
            notes.append(f"count drop ({detected}/{total} vs {floor_detected}/{floor_total})")
        elif count_warnings:
            notes.append(f"warning: count drop ({detected}/{total} vs {floor_detected}/{floor_total})")
        rows.append(
            Row(
                name=name,
                detected=detected,
                total=total,
                score=actual_score,
                floor=floor_score,
                passed=passed,
                note="; ".join(notes),
                warning="; ".join(count_warnings),
            )
        )
        if percent_fail:
            errors.append(f"mutmut target '{name}' score {actual_score:.2f}% is below floor {floor_score:.2f}%")
        errors.extend(count_errors)
    return rows, errors


def parse_stryker_json(path: Path) -> dict[str, dict[str, int]]:
    """Extract detected/survived/no-coverage counts per normalized file.

    Args:
        path: Path to StrykerJS ``mutation.json``.

    Returns:
        Mapping of normalized runtime-relative file paths to count dictionaries.

    """
    data = json.loads(path.read_text(encoding="utf-8"))
    files = data.get("files", {})
    result: dict[str, dict[str, int]] = {}
    for raw_path, info in files.items():
        counts: Counter[str] = Counter()
        for mutant in info.get("mutants", []):
            counts[str(mutant.get("status", "")).lower()] += 1
        normalized = str(raw_path)
        while normalized.startswith("./"):
            normalized = normalized[2:]
        if normalized.startswith("src/"):
            normalized = normalized[4:]
        result[normalized] = {
            "detected": counts["killed"] + counts["timeout"],
            "survived": counts["survived"],
            "no_coverage": counts["nocoverage"],
        }
    return result


def _stryker_scores(counts: dict[str, int]) -> tuple[float, float]:
    detected = counts["detected"]
    survived = counts["survived"]
    no_coverage = counts["no_coverage"]
    total = detected + survived + no_coverage
    covered = detected + survived
    total_score = detected / total * 100.0 if total else 0.0
    covered_score = detected / covered * 100.0 if covered else 0.0
    return total_score, covered_score


def check_stryker(
    path: Path,
    baseline: dict[str, Any],
    *,
    count_tolerance: float = DEFAULT_COUNT_TOLERANCE,
) -> tuple[list[Row], list[str]]:
    errors: list[str] = []
    rows: list[Row] = []
    if not path.is_file():
        return [], [f"Stryker mutation report not found: {path}"]
    files = parse_stryker_json(path)
    if not files:
        return [], [f"no Stryker file results parsed from {path}"]
    baseline_stryker = baseline.get("stryker", {})
    overall = baseline_stryker.get("overall", {})
    if overall:
        detected = sum(counts["detected"] for counts in files.values())
        survived = sum(counts["survived"] for counts in files.values())
        no_coverage = sum(counts["no_coverage"] for counts in files.values())
        total = detected + survived + no_coverage
        floor_detected = int(overall["detected"])
        floor_survived = int(overall["survived"])
        floor_no_coverage = int(overall["no_coverage"])
        floor_total_count = floor_detected + floor_survived + floor_no_coverage
        actual_total, actual_covered = _stryker_scores(
            {"detected": detected, "survived": survived, "no_coverage": no_coverage}
        )
        floor_total, floor_covered = _stryker_scores(
            {
                "detected": floor_detected,
                "survived": floor_survived,
                "no_coverage": floor_no_coverage,
            }
        )
        percent_fail = _percent_failed(actual_total, floor_total) or _percent_failed(actual_covered, floor_covered)
        count_errors, count_warnings = _evaluate_count_floor(
            "Stryker overall",
            detected,
            floor_detected,
            total,
            floor_total_count,
            count_tolerance,
        )
        passed = not percent_fail and not count_errors
        note = ""
        if count_errors:
            note = f"count drop ({detected}/{total} vs {floor_detected}/{floor_total_count})"
        elif count_warnings:
            note = f"warning: count drop ({detected}/{total} vs {floor_detected}/{floor_total_count})"
        rows.append(
            Row(
                name="all files (total)",
                detected=detected,
                total=total,
                score=actual_total,
                floor=floor_total,
                passed=passed,
                note=note,
                warning="; ".join(count_warnings),
            )
        )
        rows.append(
            Row(
                name="all files (covered)",
                detected=detected,
                total=detected + survived,
                score=actual_covered,
                floor=floor_covered,
                passed=passed,
            )
        )
        if percent_fail:
            errors.append(
                f"Stryker overall score {actual_total:.2f}% / covered {actual_covered:.2f}% "
                f"is below floor {floor_total:.2f}% / {floor_covered:.2f}%"
            )
        errors.extend(count_errors)
    for file_name, floors in baseline_stryker.get("files", {}).items():
        counts = files.get(file_name)
        if counts is None:
            errors.append(f"Stryker file '{file_name}' missing from mutation report")
            rows.append(
                Row(
                    name=file_name,
                    detected=0,
                    total=0,
                    score=0.0,
                    floor=float(floors["total_percent"]),
                    passed=False,
                    note="missing",
                )
            )
            continue
        total_score, covered_score = _stryker_scores(counts)
        floor_total = float(floors["total_percent"])
        floor_covered = float(floors["covered_percent"])
        passed = not (_percent_failed(total_score, floor_total) or _percent_failed(covered_score, floor_covered))
        rows.append(
            Row(
                name=file_name,
                detected=counts["detected"],
                total=counts["detected"] + counts["survived"] + counts["no_coverage"],
                score=total_score,
                floor=floor_total,
                passed=passed,
                note=f"covered {covered_score:.2f}% (floor {floor_covered:.2f}%)",
            )
        )
        if not passed:
            errors.append(
                f"Stryker file '{file_name}' score {total_score:.2f}% / covered {covered_score:.2f}% "
                f"is below floor {floor_total:.2f}% / {floor_covered:.2f}%"
            )
    return rows, errors


def render_markdown(title: str, rows: list[Row]) -> list[str]:
    lines = [
        f"### {title}",
        "",
        "| Module | Detected | Total | Score | Floor | Status |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        status = "PASS" if row.passed else "FAIL"
        if row.note:
            status = f"{status} ({row.note})"
        lines.append(
            f"| `{row.name}` | {row.detected} | {row.total} | {row.score:.2f}% | {row.floor:.2f}% | {status} |"
        )
    lines.append("")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mutmut-results", type=Path, help="Path to mutmut results --all=true output")
    parser.add_argument("--stryker-json", type=Path, help="Path to Stryker mutation.json report")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE, help="Path to mutation floor baseline JSON")
    parser.add_argument(
        "--count-tolerance",
        type=float,
        default=DEFAULT_COUNT_TOLERANCE,
        help="Fractional drop tolerated below recorded detected/total counts before failing (default: 0.10)",
    )
    args = parser.parse_args(argv)
    if args.mutmut_results is None and args.stryker_json is None:
        print("error: provide --mutmut-results and/or --stryker-json", file=sys.stderr)
        return 2
    if not (0.0 <= args.count_tolerance <= 1.0):
        print(f"error: --count-tolerance must be between 0.0 and 1.0 (got {args.count_tolerance})", file=sys.stderr)
        return 2
    try:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: failed to load baseline {args.baseline}: {exc}", file=sys.stderr)
        return 2

    all_errors: list[str] = []
    all_warnings: list[str] = []
    output: list[str] = []
    if args.mutmut_results is not None:
        rows, errors = check_mutmut(args.mutmut_results, baseline, count_tolerance=args.count_tolerance)
        output.extend(render_markdown("Python mutation (mutmut)", rows))
        all_errors.extend(errors)
        all_warnings.extend(row.warning for row in rows if row.warning)
    if args.stryker_json is not None:
        rows, errors = check_stryker(args.stryker_json, baseline, count_tolerance=args.count_tolerance)
        output.extend(render_markdown("TypeScript mutation (StrykerJS)", rows))
        all_errors.extend(errors)
        all_warnings.extend(row.warning for row in rows if row.warning)
    if all_warnings:
        output.append("### Mutation count warnings")
        output.append("")
        output.extend(f"- {warning}" for warning in all_warnings)
        output.append("")
    if all_errors:
        output.append("### Mutation floor regressions")
        output.append("")
        output.extend(f"- {error}" for error in all_errors)
        output.append("")
    print("\n".join(output))
    for warning in all_warnings:
        print(f"warning: {warning}", file=sys.stderr)
    for error in all_errors:
        print(f"error: {error}", file=sys.stderr)
    return 1 if all_errors else 0


if __name__ == "__main__":
    sys.exit(main())
