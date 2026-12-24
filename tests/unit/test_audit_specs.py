"""Unit tests for scripts/audit_specs.py covering Checks 1-13."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "audit_specs.py"
_spec = importlib.util.spec_from_file_location("audit_specs", _SCRIPT)
assert _spec is not None and _spec.loader is not None
audit_specs = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = audit_specs
_spec.loader.exec_module(audit_specs)


def _write_spec_tree(tmp_path: Path, cap: str, content: str, *, with_testing: bool = True) -> Path:
    specs_root = tmp_path / "openspec" / "specs"
    specs_root.mkdir(parents=True, exist_ok=True)
    index_path = tmp_path / "openspec" / "SPEC_INDEX.md"
    if not index_path.exists():
        index_path.write_text(
            "# Index\n\n## Domain ID Prefix Registry\n\n| Wave | Scope | Prefixes |\n|---|---|---|\n| W1 | Test | `FOO`, `BDUALRUN` |\n",
            encoding="utf-8",
        )
    cap_dir = specs_root / cap
    cap_dir.mkdir(parents=True, exist_ok=True)
    (cap_dir / "spec.md").write_text(content, encoding="utf-8")
    if with_testing and not cap.endswith(("-testing", "-invariants")):
        t_dir = specs_root / f"{cap}-testing"
        t_dir.mkdir(parents=True, exist_ok=True)
        (t_dir / "spec.md").write_text(
            f"# {cap}-testing Specification\n\n"
            "## Purpose\n\n"
            f"Verification specification for `{cap}` tracing every requirement to deterministic tier-1 pass criteria.\n\n"
            "## Requirements\n\n"
            "### Requirement: Foo verification [TEST-FOO-001]\n\n"
            "- **Traces**: `REQ-FOO-001`\n"
            "- **Tier**: `tier-1`\n"
            "- **Boundary-Classes**: `api`; valid input, empty input, invalid type\n"
            "- **Pass-Criteria**: Calling the entry point returns the exact value for valid inputs and raises ValueError on empty input.\n\n"
            "#### Scenario: Traced requirement 001 holds\n\n"
            "- **WHEN** valid and empty inputs are supplied\n"
            "- **THEN** every stated pass criterion SHALL hold with exact equality\n",
            encoding="utf-8",
        )
    return specs_root


CLEAN_BEHAVIOR = (
    "# Foo Specification\n\n"
    "## Purpose\n\n"
    "Provides deterministic foo transformation with a static anchor placeholder for UI mounting.\n\n"
    "## Requirements\n\n"
    "### Requirement: Foo transforms values deterministically [REQ-FOO-001]\n\n"
    "- **Boundary**: `api`\n\n"
    "The `foo()` helper SHALL transform non-empty strings and raise `ValueError` on empty input.\n\n"
    "#### Scenario: [API] Valid input transforms\n\n"
    "- **WHEN** `foo('bar')` is called\n"
    "- **THEN** the return value SHALL equal `'BAR'`\n"
)


def test_clean_tree_passes_all_13_checks(tmp_path: Path) -> None:
    specs_root = _write_spec_tree(tmp_path, "foo", CLEAN_BEHAVIOR)
    issues, summary = audit_specs.audit_all(str(specs_root), check_legacy=True, extended=True)
    assert issues == []
    assert summary["total_issues"] == 0


def test_check10_flags_purpose_issues_and_allows_anchor_placeholder(tmp_path: Path) -> None:
    bad_purpose = CLEAN_BEHAVIOR.replace(
        "Provides deterministic foo transformation with a static anchor placeholder for UI mounting.",
        "This PyScript helper uses `_private_fn` in `packages/webcompy/src/foo.py` cleanly after `render-context-abc`.",
    )
    specs_root = _write_spec_tree(tmp_path, "foo", bad_purpose)
    issues, _ = audit_specs.audit_all(str(specs_root), check_legacy=True, extended=True)
    codes = {i.code for i in issues if i.check == 10}
    assert codes == {
        "legacy_term_in_purpose",
        "private_symbol_in_purpose",
        "file_path_in_purpose",
        "vague_word_in_purpose",
        "retired_cap_ref_in_purpose",
    }


def test_check10_does_not_false_positive_on_derived_spec_names(tmp_path: Path) -> None:
    purpose_with_invariant = CLEAN_BEHAVIOR.replace(
        "Provides deterministic foo transformation with a static anchor placeholder for UI mounting.",
        "See `openspec/specs/css-architecture-invariants/spec.md` for layer rules and deterministic transforms.",
    )
    specs_root = _write_spec_tree(tmp_path, "foo", purpose_with_invariant)
    issues, _ = audit_specs.audit_all(str(specs_root), check_legacy=True, extended=True)
    assert [i for i in issues if i.check == 10] == []


def test_check11_flags_bare_boundary_classes_and_testing_leaks(tmp_path: Path) -> None:
    specs_root = _write_spec_tree(tmp_path, "foo", CLEAN_BEHAVIOR)
    testing_spec = specs_root / "foo-testing" / "spec.md"
    testing_spec.write_text(
        "# foo-testing Specification\n\n"
        "## Purpose\n\n"
        "Verification specification for `foo` tracing every requirement to deterministic tier-1 pass criteria.\n\n"
        "## Requirements\n\n"
        "### Requirement: Foo verification [TEST-FOO-001]\n\n"
        "- **Traces**: `REQ-FOO-001`, `REQ-FOO-002`\n"
        "- **Tier**: `tier-1`\n"
        "- **Boundary-Classes**: `api`\n"
        "- **Pass-Criteria**: short\n\n"
        "Uses `_secret_helper` from `./_wc_fw`.\n\n"
        "#### Scenario: Traced requirement 001 holds\n\n"
        "- **WHEN** valid input is supplied\n"
        "- **THEN** the criterion SHALL hold\n",
        encoding="utf-8",
    )
    issues, _ = audit_specs.audit_all(str(specs_root), check_legacy=True, extended=True)
    c11 = {i.code: i.message for i in issues if i.check == 11}
    assert set(c11) == {
        "invalid_testing_traces",
        "bare_boundary_classes",
        "missing_pass_criteria",
        "private_symbol_in_testing",
    }
    assert "_secret_helper" in c11["private_symbol_in_testing"]


def test_check12_flags_missing_when_then_or_normative_keyword(tmp_path: Path) -> None:
    bad_scen = (
        "# Foo Specification\n\n"
        "## Purpose\n\n"
        "Provides deterministic foo transformation across browser and server boundaries.\n\n"
        "## Requirements\n\n"
        "### Requirement: Foo transforms values [REQ-FOO-001]\n\n"
        "- **Boundary**: `api`\n\n"
        "The `foo()` helper SHALL transform inputs.\n\n"
        "#### Scenario: [API] Missing normative keyword\n\n"
        "- **WHEN** `foo('bar')` is called\n"
        "- **THEN** it returns `'BAR'`\n"
    )
    specs_root = _write_spec_tree(tmp_path, "foo", bad_scen)
    issues, _ = audit_specs.audit_all(str(specs_root), extended=True)
    assert [i.code for i in issues if i.check == 12] == ["missing_normative_keyword"]


def test_check13_flags_extra_meta_and_repo_or_private_dirs(tmp_path: Path) -> None:
    bad_meta_and_dir = (
        "# Foo Specification\n\n"
        "## Purpose\n\n"
        "Provides deterministic foo transformation across browser and server boundaries.\n\n"
        "## Requirements\n\n"
        "### Requirement: Foo transforms values [REQ-FOO-001]\n\n"
        "- **Boundary**: `api`\n"
        "- **Scope**: `foo/bar.py`\n\n"
        "The `foo()` helper SHALL run without `_browser/` or `tests/` dependencies.\n\n"
        "#### Scenario: [API] Valid input transforms\n\n"
        "- **WHEN** `foo('bar')` is called\n"
        "- **THEN** the return value SHALL equal `'BAR'`\n"
    )
    specs_root = _write_spec_tree(tmp_path, "foo", bad_meta_and_dir)
    issues, _ = audit_specs.audit_all(str(specs_root), extended=True)
    codes = {i.code for i in issues if i.check == 13}
    assert codes == {"extra_behavior_metadata", "private_dir_leak", "repo_dir_leak"}


def test_check9_allows_narrow_legacy_req_allowlist_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert audit_specs.LEGACY_REQ_ALLOWLIST == set()
    dualrun_spec = (
        "# Browser Dualrun Specification\n\n"
        "## Purpose\n\n"
        "Classifies tests for Direct Pyodide dual-run execution and compares outputs.\n\n"
        "## Requirements\n\n"
        "### Requirement: Bucket mismatch names current runtime bucket [REQ-BDUALRUN-002]\n\n"
        "- **Boundary**: `contract`\n\n"
        "The report SHALL emit the literal bucket name `PyScript-only-fail` for browser-only failures.\n\n"
        "#### Scenario: [Contract] Browser failure bucketed\n\n"
        "- **WHEN** a test fails only in Pyodide\n"
        "- **THEN** the report key SHALL equal `PyScript-only-fail`\n\n"
        "### Requirement: Other requirement forbids legacy [REQ-BDUALRUN-003]\n\n"
        "- **Boundary**: `contract`\n\n"
        "The runner SHALL NOT mention PyScript here.\n\n"
        "#### Scenario: [Contract] Runner runs\n\n"
        "- **WHEN** the runner starts\n"
        "- **THEN** it SHALL succeed\n"
    )
    specs_root = _write_spec_tree(tmp_path, "browser-dualrun", dualrun_spec, with_testing=False)
    default_issues, _ = audit_specs.audit_all(str(specs_root), check_legacy=True, extended=True)
    default_legacy_issues = [i for i in default_issues if i.check == 9]
    assert len(default_legacy_issues) == 3
    assert any(i.line <= 15 for i in default_legacy_issues)
    assert any(i.line > 15 for i in default_legacy_issues)

    monkeypatch.setattr(audit_specs, "LEGACY_REQ_ALLOWLIST", {"REQ-BDUALRUN-002"})
    issues, _ = audit_specs.audit_all(str(specs_root), check_legacy=True, extended=True)
    legacy_issues = [i for i in issues if i.check == 9]
    assert len(legacy_issues) == 1
    assert legacy_issues[0].line > 15


def test_default_audit_enforces_checks_10_to_13_without_extended_flag(tmp_path: Path) -> None:
    bad_spec = (
        "# Foo Specification\n\n"
        "## Purpose\n\n"
        "This PyScript helper uses `_private_fn` cleanly in `packages/webcompy/src/foo.py`.\n\n"
        "## Requirements\n\n"
        "### Requirement: Foo transforms values [REQ-FOO-001]\n\n"
        "- **Boundary**: `api`\n"
        "- **Scope**: `foo/bar.py`\n\n"
        "The `foo()` helper SHALL transform inputs without `_browser/` or `tests/` paths.\n\n"
        "#### Scenario: [API] Missing normative keyword\n\n"
        "- **WHEN** `foo('bar')` is called\n"
        "- **THEN** it returns `'BAR'`\n"
    )
    specs_root = _write_spec_tree(tmp_path, "foo", bad_spec)
    testing_spec = specs_root / "foo-testing" / "spec.md"
    testing_spec.write_text(
        "# foo-testing Specification\n\n"
        "## Purpose\n\n"
        "Verification specification for `foo` tracing every requirement to deterministic tier-1 pass criteria.\n\n"
        "## Requirements\n\n"
        "### Requirement: Foo verification [TEST-FOO-001]\n\n"
        "- **Traces**: `REQ-FOO-001`\n"
        "- **Tier**: `tier-1`\n"
        "- **Boundary-Classes**: `api`\n"
        "- **Pass-Criteria**: Calling the entry point returns the exact value for valid inputs and raises ValueError on empty input.\n\n"
        "#### Scenario: Traced requirement 001 holds\n\n"
        "- **WHEN** valid and empty inputs are supplied\n"
        "- **THEN** every stated pass criterion SHALL hold with exact equality\n",
        encoding="utf-8",
    )
    issues, _ = audit_specs.audit_all(str(specs_root), check_legacy=True)
    checks = {i.check for i in issues}
    assert {10, 11, 12, 13}.issubset(checks)


def test_cli_default_strict_returns_nonzero_on_extended_violations(tmp_path: Path, capsys: object) -> None:
    bad_spec = CLEAN_BEHAVIOR.replace(
        "Provides deterministic foo transformation with a static anchor placeholder for UI mounting.",
        "This PyScript helper uses `_private_fn` cleanly in `packages/webcompy/src/foo.py`.",
    )
    specs_root = _write_spec_tree(tmp_path, "foo", bad_spec)
    exit_code = audit_specs.main(["--specs-root", str(specs_root), "--strict", "--check-legacy"])
    assert exit_code == 1


def test_check11_and_12_flag_unbalanced_backticks_and_dangling_and_fragment(tmp_path: Path) -> None:
    specs_root = _write_spec_tree(tmp_path, "foo", CLEAN_BEHAVIOR)
    testing_spec = specs_root / "foo-testing" / "spec.md"
    testing_spec.write_text(
        "# foo-testing Specification\n\n"
        "## Purpose\n\n"
        "Verification specification for `foo` tracing every requirement to deterministic tier-1 pass criteria.\n\n"
        "## Requirements\n\n"
        "### Requirement: Foo verification [TEST-FOO-001]\n\n"
        "- **Traces**: `REQ-FOO-001`\n"
        "- **Tier**: `tier-1`\n"
        "- **Boundary-Classes**: `api`; valid input, empty input, invalid type\n"
        "- **Pass-Criteria**: Calling `foo()` emits `bar { x: 1.\n\n"
        "#### Scenario: Traced requirement 001 holds\n\n"
        "- **WHEN** valid input is supplied\n"
        "- **THEN** every stated pass criterion SHALL hold with exact equality\n"
        "- **AND** }` closes the rule identically in SSR and runtime output.\n",
        encoding="utf-8",
    )
    issues, _ = audit_specs.audit_all(str(specs_root), check_legacy=True, extended=True)
    codes = {(i.check, i.code) for i in issues}
    assert (11, "unbalanced_backticks_pass_criteria") in codes
    assert (12, "unbalanced_backticks_scenario") in codes
    assert (12, "dangling_and_fragment") in codes
