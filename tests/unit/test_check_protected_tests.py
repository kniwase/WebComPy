"""Self-tests for scripts/check_protected_tests.py (anti-tamper, trace, guard)."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_protected_tests.py"
_spec = importlib.util.spec_from_file_location("check_protected_tests", _SCRIPT)
assert _spec is not None and _spec.loader is not None
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def _write(root: Path, relative: str, content: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _tree(tmp_path: Path) -> Path:
    _write(
        tmp_path,
        "openspec/specs/foo-testing/spec.md",
        "# Foo Testing\n\n## Requirements\n\n### Requirement: Foo verification [TEST-FOO-001]\n\ntext\n",
    )
    return tmp_path


CLEAN_PY = "def test_ok():\n    assert 1 + 1 == 2\n"


@pytest.mark.parametrize(
    "source",
    [
        "import pytest\n\n@pytest.mark.skipif(True, reason='x')\ndef test_a():\n    pass\n",
        "import pytest\n\n@pytest.mark.xfail\ndef test_a():\n    pass\n",
        "import pytest\n\n@pytest.mark.skip\nclass TestA:\n    def test_a(self):\n        pass\n",
        "import pytest\n\npytestmark = [pytest.mark.skipif(True, reason='x')]\n\ndef test_a():\n    pass\n",
        "from pytest import mark\n\n@mark.skipif(True, reason='x')\ndef test_a():\n    pass\n",
        "import pytest\n\ndef test_a():\n    pytest.skip('no')\n",
    ],
)
def test_anti_tamper_flags_skip_forms(tmp_path: Path, source: str) -> None:
    root = _tree(tmp_path)
    _write(root, "tests/acceptance/test_sample.py", source)
    assert checker.run_anti_tamper(root) == 1


def test_anti_tamper_flags_type_ignore_private_and_mock(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "tests/acceptance/test_sample.py",
        "from webcompy.di._scope import DIScope  # type: ignore\n\n"
        "def test_a(mock):\n"
        "    mock.assert_called_once()\n"
        "    assert DIScope is not None\n",
    )
    assert checker.run_anti_tamper(root) == 1


@pytest.mark.parametrize(
    "comment",
    [
        "# ty: ignore",
        "# ty: ignore[invalid-argument-type]",
        "# pyright: ignore",
        "# pyright: ignore[reportArgumentType]",
    ],
)
def test_anti_tamper_flags_ty_and_pyright_ignore(tmp_path: Path, comment: str) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "tests/acceptance/test_sample.py",
        f"def test_a():\n    x = 1  {comment}\n    assert x == 1\n",
    )
    assert checker.run_anti_tamper(root) == 1


def test_anti_tamper_clean_tree_passes(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "tests/acceptance/test_sample.py", CLEAN_PY)
    _write(root, "runtime/tests/ok.test.ts", "it('[TEST-FOO-001] works', () => {})\n")
    assert checker.run_anti_tamper(root) == 0


@pytest.mark.parametrize(
    "source",
    [
        "it.skip('[TEST-FOO-001] skipped', () => {})\n",
        "it.only('[TEST-FOO-001] focused', () => {})\n",
        "// @ts-ignore\nit('[TEST-FOO-001] x', () => {})\n",
    ],
)
def test_anti_tamper_flags_ts_forbidden(tmp_path: Path, source: str) -> None:
    root = _tree(tmp_path)
    _write(root, "runtime/tests/deep/sample.test.ts", source)
    assert checker.run_anti_tamper(root) == 1


def test_trace_tagged_acceptance_and_runtime_pass(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "tests/acceptance/test_sample.py",
        "import pytest\n\n@pytest.mark.spec('TEST-FOO-001')\ndef test_a():\n    assert True\n",
    )
    _write(root, "runtime/tests/ok.test.ts", "it('[TEST-FOO-001] works', () => {})\n")
    assert checker.run_trace(root) == 0


def test_trace_untagged_acceptance_fails(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "tests/acceptance/test_sample.py", CLEAN_PY)
    assert checker.run_trace(root) == 1


def test_trace_orphan_marker_fails(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "tests/acceptance/test_sample.py",
        "import pytest\n\n@pytest.mark.spec('TEST-XYZ-999')\ndef test_a():\n    assert True\n",
    )
    assert checker.run_trace(root) == 1


def test_trace_untagged_runtime_fails(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "runtime/tests/ok.test.ts", "it('works', () => {})\n")
    assert checker.run_trace(root) == 1


def test_anti_tamper_blocks_private_assignment_bypass_and_acceptance_bans(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "tests/acceptance/test_private_var.py",
        "def test_a():\n    _app = object()\n    assert _app._hidden is None\n",
    )
    assert checker.run_anti_tamper(root) == 1


@pytest.mark.parametrize(
    "source",
    [
        "from unittest.mock import patch\n\ndef test_a():\n    assert patch is not None\n",
        "import unittest.mock\n\ndef test_a():\n    assert unittest.mock is not None\n",
        "from unittest import mock\n\ndef test_a():\n    assert mock is not None\n",
        "import time\n\ndef test_a():\n    time.sleep(0)\n",
        "from time import sleep\n\ndef test_a():\n    sleep(0)\n",
        "def test_a(monkeypatch):\n    monkeypatch.setattr(object(), '_private', 1)\n",
        "def test_a():\n    getattr(object(), '_private')\n",
        "def test_a():\n    setattr(object(), '_private', 1)\n",
    ],
)
def test_anti_tamper_enforces_acceptance_only_bans(tmp_path: Path, source: str) -> None:
    root = _tree(tmp_path)
    _write(root, "tests/acceptance/test_sample.py", source)
    assert checker.run_anti_tamper(root) == 1


def test_anti_tamper_allows_invariants_mock_and_non_private_attr_calls(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "tests/invariants/test_inv.py",
        "from unittest.mock import patch\n\ndef test_a(monkeypatch):\n"
        "    monkeypatch.setattr(object(), 'public_name', 1)\n"
        "    getattr(object(), '__dunder__', None)\n"
        "    assert patch is not None\n",
    )
    _write(
        root,
        "tests/acceptance/test_ok.py",
        "def test_a(monkeypatch):\n"
        "    obj = object()\n"
        "    monkeypatch.setattr(obj, 'public_name', 1)\n"
        "    assert hasattr(obj, '_missing_public_probe') is False\n",
    )
    assert checker.run_anti_tamper(root) == 0


def test_trace_counts_module_pytestmark_and_invariant_ids(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "openspec/specs/foo-invariants/spec.md",
        "# Foo Invariants\n\n## Requirements\n\n"
        "### Requirement: Foo invariant [INV-FOO-001]\n\ntext\n\n"
        "### Requirement: Bar invariant [INV-FOO-002]\n\ntext\n",
    )
    _write(
        root,
        "tests/acceptance/test_sample.py",
        "import pytest\n\n@pytest.mark.spec('TEST-FOO-001')\ndef test_a():\n    assert True\n",
    )
    _write(
        root,
        "tests/invariants/test_inv.py",
        "import pytest\n\npytestmark = pytest.mark.spec('INV-FOO-001')\n\ndef test_inv():\n    assert True\n",
    )
    assert checker.run_trace(root, update_baseline=True) == 0
    baseline = (root / "tests" / ".trace-baseline.json").read_text(encoding="utf-8")
    assert "INV-FOO-002" in baseline
    assert "INV-FOO-001" not in baseline
    assert checker.run_trace(root) == 0


def test_trace_ratchet_rejects_new_uncovered_id_and_accepts_tightening(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "openspec/specs/foo-testing/spec.md",
        "# Foo Testing\n\n## Requirements\n\n"
        "### Requirement: A [TEST-FOO-001]\n\ntext\n\n"
        "### Requirement: B [TEST-FOO-002]\n\ntext\n",
    )
    _write(
        root,
        "tests/acceptance/test_sample.py",
        "import pytest\n\n@pytest.mark.spec('TEST-FOO-001')\ndef test_a():\n    assert True\n",
    )
    assert checker.run_trace(root) == 1
    assert checker.run_trace(root, update_baseline=True) == 0
    assert checker.run_trace(root) == 0
    _write(
        root,
        "openspec/specs/foo-testing/spec.md",
        "# Foo Testing\n\n## Requirements\n\n"
        "### Requirement: A [TEST-FOO-001]\n\ntext\n\n"
        "### Requirement: B [TEST-FOO-002]\n\ntext\n\n"
        "### Requirement: C [TEST-FOO-003]\n\ntext\n",
    )
    assert checker.run_trace(root) == 1
    _write(
        root,
        "tests/acceptance/test_sample.py",
        "import pytest\n\n@pytest.mark.spec('TEST-FOO-001')\ndef test_a():\n    assert True\n\n"
        "@pytest.mark.spec('TEST-FOO-002')\ndef test_b():\n    assert True\n\n"
        "@pytest.mark.spec('TEST-FOO-003')\ndef test_c():\n    assert True\n",
    )
    assert checker.run_trace(root) == 0


def test_trace_rejects_orphan_invariant_marker(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "openspec/specs/foo-invariants/spec.md",
        "# Foo Invariants\n\n## Requirements\n\n### Requirement: A [INV-FOO-001]\n\ntext\n",
    )
    _write(
        root,
        "tests/invariants/test_inv.py",
        "import pytest\n\npytestmark = pytest.mark.spec('INV-NOPE-999')\n\ndef test_inv():\n    assert True\n",
    )
    assert checker.run_trace(root, update_baseline=True) == 1


def _guard_tree(tmp_path: Path) -> Path:
    _write(
        tmp_path,
        "openspec/specs/foo-testing/spec.md",
        "# Foo Testing\n\n## Requirements\n\n### Requirement: Foo [TEST-FOO-001]\n\ntext\n",
    )
    _write(
        tmp_path,
        "openspec/specs/bar-testing/spec.md",
        "# Bar Testing\n\n## Requirements\n\n### Requirement: Bar [TEST-BAR-001]\n\ntext\n",
    )
    _write(
        tmp_path,
        "openspec/changes/feat-delta/specs/foo/spec.md",
        "# Delta for foo\n",
    )
    _write(
        tmp_path,
        "tests/acceptance/api/test_x.py",
        "import pytest\n\n@pytest.mark.spec('TEST-FOO-001')\ndef test_a():\n    assert True\n",
    )
    _write(
        tmp_path,
        "tests/acceptance/api/test_untagged.py",
        "def test_a():\n    assert True\n",
    )
    _write(
        tmp_path,
        "runtime/tests/foo.test.ts",
        "it('[TEST-FOO-001] works', () => {})\n",
    )
    return tmp_path


def _guard(
    monkeypatch: pytest.MonkeyPatch,
    stdin: str,
    labels: str = "",
    root: Path | None = None,
    base_sha: str | None = None,
) -> int:
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
    monkeypatch.setenv("PROTECTION_LABELS", labels)
    if base_sha is None:
        monkeypatch.delenv("BASE_SHA", raising=False)
    else:
        monkeypatch.setenv("BASE_SHA", base_sha)
    return checker.run_guard(root) if root is not None else checker.run_guard()


def test_guard_protected_only_fails(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    assert _guard(monkeypatch, "tests/acceptance/api/test_x.py\n", root=root) == 1


def test_guard_spec_cochange_passes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    assert _guard(monkeypatch, "tests/acceptance/api/test_x.py\nopenspec/specs/foo/spec.md\n", root=root) == 0
    assert _guard(monkeypatch, "runtime/tests/foo.test.ts\nopenspec/specs/foo-testing/spec.md\n", root=root) == 0


def test_guard_unrelated_spec_cochange_fails(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    assert _guard(monkeypatch, "tests/acceptance/api/test_x.py\nopenspec/specs/bar/spec.md\n", root=root) == 1
    assert _guard(monkeypatch, "runtime/tests/foo.test.ts\nopenspec/specs/bar-testing/spec.md\n", root=root) == 1


def test_guard_active_change_delta_cochange_passes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    assert (
        _guard(
            monkeypatch,
            "tests/acceptance/api/test_x.py\nopenspec/changes/feat-delta/specs/foo/spec.md\n",
            root=root,
        )
        == 0
    )


def test_guard_deleted_or_untagged_file_requires_label(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    assert _guard(monkeypatch, "tests/acceptance/api/test_missing.py\nopenspec/specs/foo/spec.md\n", root=root) == 1
    assert _guard(monkeypatch, "tests/acceptance/api/test_untagged.py\nopenspec/specs/foo/spec.md\n", root=root) == 1


def test_guard_label_passes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    assert _guard(monkeypatch, "runtime/tests/main.test.ts\n", labels="approved-protected-test-edit", root=root) == 0


def test_guard_unrelated_passes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    assert _guard(monkeypatch, "docs_app/pages/home.py\n", root=root) == 0


TRACE_BASELINE = "tests/.trace-baseline.json"
MUTATION_FLOORS = "scripts/mutation_floors.json"


def _floors_payload(
    *,
    detected: int = 50,
    total: int = 100,
    overall_detected: int = 80,
    overall_survived: int = 20,
    overall_no_coverage: int = 0,
    file_total: float = 75.0,
    file_covered: float = 80.0,
) -> dict[str, object]:
    return {
        "mutmut": {
            "targets": [
                {
                    "name": "webcompy.signal",
                    "prefixes": ["webcompy.signal"],
                    "detected": detected,
                    "total": total,
                }
            ]
        },
        "stryker": {
            "overall": {
                "detected": overall_detected,
                "survived": overall_survived,
                "no_coverage": overall_no_coverage,
            },
            "files": {
                "core/a.ts": {"total_percent": file_total, "covered_percent": file_covered},
            },
        },
    }


def _patch_base(
    monkeypatch: pytest.MonkeyPatch,
    base_files: dict[str, str | None],
    *,
    valid_revision: bool = True,
) -> None:
    monkeypatch.setattr(checker, "_revision_exists", lambda _root, _revision: valid_revision)
    monkeypatch.setattr(
        checker,
        "_read_base_file",
        lambda _root, _base_sha, relative: base_files.get(relative),
    )


def _write_trace_baseline(root: Path, uncovered: list[str]) -> None:
    _write(root, TRACE_BASELINE, json.dumps({"uncovered": uncovered}, indent=2) + "\n")


def test_guard_blocks_trace_baseline_additions_without_label(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {TRACE_BASELINE: json.dumps({"uncovered": ["TEST-FOO-002"]})})
    _write_trace_baseline(root, ["TEST-FOO-002", "TEST-FOO-003"])
    changed = f"{TRACE_BASELINE}\n"
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1
    assert _guard(monkeypatch, changed + "openspec/specs/foo/spec.md\n", base_sha="abc123", root=root) == 1
    assert (
        _guard(
            monkeypatch,
            changed,
            labels="approved-protected-test-edit",
            base_sha="abc123",
            root=root,
        )
        == 0
    )


def test_guard_allows_trace_baseline_tightening(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(
        monkeypatch,
        {TRACE_BASELINE: json.dumps({"uncovered": ["TEST-FOO-002", "TEST-FOO-003"]})},
    )
    _write_trace_baseline(root, ["TEST-FOO-002"])
    assert _guard(monkeypatch, f"{TRACE_BASELINE}\n", base_sha="abc123", root=root) == 0


def test_guard_treats_new_trace_baseline_as_additions(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {})
    _write_trace_baseline(root, [])
    assert _guard(monkeypatch, f"{TRACE_BASELINE}\n", base_sha="abc123", root=root) == 0
    _write_trace_baseline(root, ["TEST-FOO-002"])
    assert _guard(monkeypatch, f"{TRACE_BASELINE}\n", base_sha="abc123", root=root) == 1


def test_guard_blocks_mutmut_floor_regressions(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    base_payload = _floors_payload()
    _patch_base(monkeypatch, {MUTATION_FLOORS: json.dumps(base_payload)})
    changed = f"{MUTATION_FLOORS}\n"

    _write(root, MUTATION_FLOORS, json.dumps(_floors_payload(detected=49)))
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1
    assert (
        _guard(
            monkeypatch,
            changed,
            labels="approved-protected-test-edit",
            base_sha="abc123",
            root=root,
        )
        == 0
    )

    removed = _floors_payload()
    mutmut_section = removed["mutmut"]
    assert isinstance(mutmut_section, dict)
    mutmut_section["targets"] = []
    _write(root, MUTATION_FLOORS, json.dumps(removed))
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1


def test_guard_blocks_stryker_floor_regressions(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {MUTATION_FLOORS: json.dumps(_floors_payload())})
    changed = f"{MUTATION_FLOORS}\n"

    _write(
        root,
        MUTATION_FLOORS,
        json.dumps(_floors_payload(overall_detected=79, overall_survived=20, overall_no_coverage=1)),
    )
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1

    _write(root, MUTATION_FLOORS, json.dumps(_floors_payload(file_total=74.99)))
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1

    _write(root, MUTATION_FLOORS, json.dumps(_floors_payload(file_covered=79.99)))
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1

    removed = _floors_payload()
    stryker_section = removed["stryker"]
    assert isinstance(stryker_section, dict)
    stryker_section["files"] = {}
    _write(root, MUTATION_FLOORS, json.dumps(removed))
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1


def test_guard_allows_raised_or_added_mutation_floors(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {MUTATION_FLOORS: json.dumps(_floors_payload())})

    raised = _floors_payload(
        detected=60,
        overall_detected=90,
        overall_survived=10,
        file_total=80.0,
        file_covered=90.0,
    )
    stryker_section = raised["stryker"]
    assert isinstance(stryker_section, dict)
    files = stryker_section["files"]
    assert isinstance(files, dict)
    files["core/b.ts"] = {"total_percent": 50.0, "covered_percent": 60.0}
    _write(root, MUTATION_FLOORS, json.dumps(raised))
    assert _guard(monkeypatch, f"{MUTATION_FLOORS}\n", base_sha="abc123", root=root) == 0


def test_guard_rejects_malformed_guarded_configs(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {TRACE_BASELINE: "{not valid json", MUTATION_FLOORS: json.dumps(_floors_payload())})
    _write(root, TRACE_BASELINE, json.dumps({"uncovered": []}))
    assert _guard(monkeypatch, f"{TRACE_BASELINE}\n", base_sha="abc123", root=root) == 1

    _write(root, TRACE_BASELINE, json.dumps({"uncovered": []}))
    _write(root, MUTATION_FLOORS, json.dumps({"mutmut": {"targets": "bad"}}))
    assert _guard(monkeypatch, f"{MUTATION_FLOORS}\n", base_sha="abc123", root=root) == 1


def test_guard_deleted_guarded_config_requires_label(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {TRACE_BASELINE: json.dumps({"uncovered": []})})
    assert _guard(monkeypatch, f"{TRACE_BASELINE}\n", base_sha="abc123", root=root) == 1


def test_guard_rejects_invalid_base_sha(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {}, valid_revision=False)
    _write_trace_baseline(root, [])
    assert _guard(monkeypatch, f"{TRACE_BASELINE}\n", base_sha="bad-sha", root=root) == 1


def test_guard_skips_baseline_comparison_without_base_sha(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _guard_tree(tmp_path)
    _write_trace_baseline(root, ["TEST-FOO-002"])
    assert _guard(monkeypatch, f"{TRACE_BASELINE}\n", root=root) == 0
    captured = capsys.readouterr()
    assert "BASE_SHA is unset" in captured.out


@pytest.mark.parametrize(
    "source",
    [
        "import unittest\n\n@unittest.skip('reason')\ndef test_a():\n    pass\n",
        "import unittest\n\n@unittest.skipIf(True, 'reason')\ndef test_a():\n    pass\n",
        "import unittest\n\n@unittest.skipUnless(False, 'reason')\ndef test_a():\n    pass\n",
        "import unittest\n\n@unittest.expectedFailure\ndef test_a():\n    pass\n",
        "import unittest as u\n\n@u.skip('reason')\ndef test_a():\n    pass\n",
        "from unittest import skip as uskip\n\n@uskip('reason')\ndef test_a():\n    pass\n",
        "from unittest.case import expectedFailure\n\n@expectedFailure\ndef test_a():\n    pass\n",
        "import pytest\n\ndef test_a():\n    pytest.importorskip('nonexistent')\n",
        "from pytest import importorskip\n\ndef test_a():\n    importorskip('nonexistent')\n",
        "import pytest\n\npytestmark = pytest.mark.skip\n\ndef test_a():\n    pass\n",
        "import pytest\n\npytestmark = [pytest.mark.xfail]\n\ndef test_a():\n    pass\n",
        "from pytest import mark as m\n\n@m.skip\ndef test_a():\n    pass\n",
        "from pytest import mark as m\n\n@m.skipif(True, reason='x')\ndef test_a():\n    pass\n",
        "from pytest import mark as m\n\npytestmark = m.xfail\n\ndef test_a():\n    pass\n",
    ],
)
def test_anti_tamper_flags_extended_python_skip_forms(tmp_path: Path, source: str) -> None:
    root = _tree(tmp_path)
    _write(root, "tests/acceptance/test_sample.py", source)
    assert checker.run_anti_tamper(root) == 1


@pytest.mark.parametrize(
    "source",
    [
        "test.skipIf(true)('[TEST-FOO-001] x', () => {})\n",
        "it.skipIf(cond)('[TEST-FOO-001] x', () => {})\n",
        "describe.skipIf(cond)('suite', () => {})\n",
        "it.skip.each([1])('[TEST-FOO-001] x %s', () => {})\n",
        "it.only.each([1])('[TEST-FOO-001] x %s', () => {})\n",
        "it.todo.each([1])('[TEST-FOO-001] x %s', () => {})\n",
        "it.concurrent.skip('[TEST-FOO-001] x', () => {})\n",
    ],
)
def test_anti_tamper_flags_ts_modifier_chains(tmp_path: Path, source: str) -> None:
    root = _tree(tmp_path)
    _write(root, "runtime/tests/chained.test.ts", source)
    assert checker.run_anti_tamper(root) == 1


def test_trace_flags_untagged_ts_modifier_chain(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(root, "runtime/tests/concurrent.test.ts", "test.concurrent('untagged case', () => {})\n")
    assert checker.run_trace(root) == 1


def test_trace_recognizes_aliased_pytest_mark_spec(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "tests/acceptance/test_sample.py",
        "from pytest import mark as m\n\n@m.spec('TEST-FOO-001')\ndef test_a():\n    assert True\n",
    )
    assert checker.run_trace(root) == 0


def test_guard_catches_renamed_protected_file_and_guarded_config(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import subprocess

    root = _guard_tree(tmp_path)
    _write(root, "tests/acceptance/test_moved.py", "def test_a():\n    assert True\n")
    _write(root, MUTATION_FLOORS, json.dumps(_floors_payload()))
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "base"], check=True)
    base_sha = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()

    (root / "tests" / "browser").mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "-C", str(root), "mv", "tests/acceptance/test_moved.py", "tests/browser/test_moved.py"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(root), "mv", MUTATION_FLOORS, "scripts/mutation_floors_moved.json"],
        check=True,
    )
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "rename away"], check=True)

    changed = subprocess.check_output(
        ["git", "-C", str(root), "diff", "--no-renames", "--name-only", base_sha, "HEAD"],
        text=True,
    )
    assert "tests/acceptance/test_moved.py" in changed
    assert MUTATION_FLOORS in changed
    assert _guard(monkeypatch, changed, base_sha=base_sha, root=root) == 1
    assert _guard(monkeypatch, changed, labels="approved-protected-test-edit", base_sha=base_sha, root=root) == 0


PYPROJECT = "pyproject.toml"
STRYKER_CONFIG = "runtime/stryker.config.mjs"


@pytest.mark.parametrize(
    "prefixes",
    [
        ["webcompy.signal.core"],
        ["webcompy.router"],
        ["webcompy.signal", "webcompy.signal_extra"],
        [],
    ],
)
def test_guard_blocks_mutmut_prefix_changes_and_empty_prefixes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, prefixes: list[str]
) -> None:
    root = _guard_tree(tmp_path)
    base_payload = _floors_payload(detected=50, total=100)
    _patch_base(monkeypatch, {MUTATION_FLOORS: json.dumps(base_payload)})
    changed = f"{MUTATION_FLOORS}\n"

    updated = _floors_payload(detected=80, total=100)
    mutmut_section = updated["mutmut"]
    assert isinstance(mutmut_section, dict)
    targets = mutmut_section["targets"]
    assert isinstance(targets, list)
    assert isinstance(targets[0], dict)
    targets[0]["prefixes"] = prefixes
    _write(root, MUTATION_FLOORS, json.dumps(updated))

    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1
    assert _guard(monkeypatch, changed, labels="approved-protected-test-edit", base_sha="abc123", root=root) == 0


def test_guard_blocks_duplicate_mutmut_target_names(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {MUTATION_FLOORS: json.dumps(_floors_payload())})
    duplicated = _floors_payload()
    mutmut_section = duplicated["mutmut"]
    assert isinstance(mutmut_section, dict)
    targets = mutmut_section["targets"]
    assert isinstance(targets, list)
    targets.append(dict(targets[0]))
    _write(root, MUTATION_FLOORS, json.dumps(duplicated))
    assert _guard(monkeypatch, f"{MUTATION_FLOORS}\n", base_sha="abc123", root=root) == 1


@pytest.mark.parametrize(
    ("detected", "total"),
    [
        (40, 50),
        (50, 90),
    ],
)
def test_guard_blocks_mutmut_count_reductions_even_at_higher_percent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, detected: int, total: int
) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {MUTATION_FLOORS: json.dumps(_floors_payload(detected=50, total=100))})
    changed = f"{MUTATION_FLOORS}\n"
    _write(root, MUTATION_FLOORS, json.dumps(_floors_payload(detected=detected, total=total)))
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1
    assert _guard(monkeypatch, changed, labels="approved-protected-test-edit", base_sha="abc123", root=root) == 0


@pytest.mark.parametrize(
    ("detected", "total"),
    [
        (60, 100),
        (60, 110),
    ],
)
def test_guard_allows_mutmut_count_increases(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, detected: int, total: int
) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {MUTATION_FLOORS: json.dumps(_floors_payload(detected=50, total=100))})
    _write(root, MUTATION_FLOORS, json.dumps(_floors_payload(detected=detected, total=total)))
    assert _guard(monkeypatch, f"{MUTATION_FLOORS}\n", base_sha="abc123", root=root) == 0


def test_guard_blocks_stryker_overall_count_reduction_even_at_higher_percent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(
        monkeypatch,
        {MUTATION_FLOORS: json.dumps(_floors_payload(overall_detected=80, overall_survived=20, overall_no_coverage=0))},
    )
    changed = f"{MUTATION_FLOORS}\n"
    _write(
        root,
        MUTATION_FLOORS,
        json.dumps(_floors_payload(overall_detected=9, overall_survived=1, overall_no_coverage=0)),
    )
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1
    assert _guard(monkeypatch, changed, labels="approved-protected-test-edit", base_sha="abc123", root=root) == 0


def _base_pyproject() -> str:
    return (
        "[tool.ruff]\n"
        "line-length = 120\n\n"
        "[tool.mutmut]\n"
        'source_paths = ["src/webcompy/", "src/webcompy_data/"]\n'
        'only_mutate = ["src/webcompy/signal/*", "src/webcompy_data/*"]\n'
        'do_not_mutate = ["src/webcompy/generated/*"]\n'
        'pytest_add_cli_args_test_selection = ["tests/acceptance/"]\n'
        "mutate_only_covered_lines = false\n"
    )


def test_guard_pyproject_allows_unrelated_widening_and_initial_intro(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    root = _guard_tree(tmp_path)
    base_text = _base_pyproject()
    _patch_base(monkeypatch, {PYPROJECT: base_text})
    changed = f"{PYPROJECT}\n"

    _write(root, PYPROJECT, base_text.replace("line-length = 120", "line-length = 100"))
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 0

    widened = (
        base_text.replace(
            'only_mutate = ["src/webcompy/signal/*", "src/webcompy_data/*"]',
            'only_mutate = ["src/webcompy/signal/*", "src/webcompy_data/*", "src/webcompy/router/*"]',
        )
        .replace(
            'source_paths = ["src/webcompy/", "src/webcompy_data/"]',
            'source_paths = ["src/webcompy/", "src/webcompy_data/", "src/webcompy_cli/"]',
        )
        .replace('do_not_mutate = ["src/webcompy/generated/*"]', "do_not_mutate = []")
    )
    _write(root, PYPROJECT, widened)
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 0

    _patch_base(monkeypatch, {PYPROJECT: "[tool.ruff]\nline-length = 120\n"})
    _write(root, PYPROJECT, base_text)
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 0

    _patch_base(
        monkeypatch,
        {PYPROJECT: base_text.replace("mutate_only_covered_lines = false", "mutate_only_covered_lines = true")},
    )
    _write(root, PYPROJECT, base_text)
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 0


@pytest.mark.parametrize(
    "current_text",
    [
        _base_pyproject().replace(
            'only_mutate = ["src/webcompy/signal/*", "src/webcompy_data/*"]', 'only_mutate = ["src/webcompy/signal/*"]'
        ),
        _base_pyproject().replace(
            'source_paths = ["src/webcompy/", "src/webcompy_data/"]', 'source_paths = ["src/webcompy/"]'
        ),
        _base_pyproject().replace(
            'do_not_mutate = ["src/webcompy/generated/*"]',
            'do_not_mutate = ["src/webcompy/generated/*", "src/webcompy/signal/*"]',
        ),
        _base_pyproject().replace(
            'pytest_add_cli_args_test_selection = ["tests/acceptance/"]',
            'pytest_add_cli_args_test_selection = ["tests/unit/"]',
        ),
        _base_pyproject() + 'pytest_add_cli_args = ["-k", "smoke"]\n',
        _base_pyproject() + 'also_copy = ["e2e"]\n',
        _base_pyproject() + "unknown_future_key = true\n",
        _base_pyproject().replace("mutate_only_covered_lines = false", "mutate_only_covered_lines = true"),
        "[tool.ruff]\nline-length = 120\n",
        "[tool.mutmut\nbroken = [",
    ],
)
def test_guard_pyproject_blocks_mutmut_narrowing_and_invalid_toml(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, current_text: str
) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {PYPROJECT: _base_pyproject()})
    changed = f"{PYPROJECT}\n"
    _write(root, PYPROJECT, current_text)
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1
    assert _guard(monkeypatch, changed, labels="approved-protected-test-edit", base_sha="abc123", root=root) == 0


def _base_stryker_config() -> str:
    return (
        "// @ts-check\n"
        '/** @type {import("@stryker-mutator/api/core").StrykerOptions} */\n'
        "export default {\n"
        '  testRunner: "vitest",\n'
        "  vitest: {\n"
        '    configFile: "vitest.config.ts",\n'
        "    related: true,\n"
        "  },\n"
        '  coverageAnalysis: "off",\n'
        '  mutate: ["src/**/*.ts", "!src/**/*.d.ts"],\n'
        '  reporters: ["progress", "clear-text", "json"],\n'
        "  jsonReporter: {\n"
        '    fileName: "reports/mutation/mutation.json",\n'
        "  },\n"
        "  thresholds: {\n"
        "    high: 80,\n"
        "    low: 60,\n"
        "    break: null,\n"
        "  },\n"
        '  concurrency: "50%",\n'
        "};\n"
    )


def test_guard_parses_real_repo_stryker_config() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    text = (repo_root / STRYKER_CONFIG).read_text(encoding="utf-8")
    parsed = checker._parse_stryker_config(text)
    assert isinstance(parsed["mutate"], list)
    assert "src/**/*.ts" in parsed["mutate"]


def test_guard_stryker_config_allows_unrelated_and_widening(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = _guard_tree(tmp_path)
    base_text = _base_stryker_config()
    _patch_base(monkeypatch, {STRYKER_CONFIG: base_text})
    changed = f"{STRYKER_CONFIG}\n"

    _write(root, STRYKER_CONFIG, base_text.replace("// @ts-check", "// @ts-check\n// comment"))
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 0

    widened = base_text.replace(
        'mutate: ["src/**/*.ts", "!src/**/*.d.ts"]',
        'mutate: ["src/**/*.ts", "scripts/**/*.ts"]',
    ).replace(
        'reporters: ["progress", "clear-text", "json"]',
        'reporters: ["progress", "clear-text", "json", "html"]',
    )
    _write(root, STRYKER_CONFIG, widened)
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 0

    _patch_base(
        monkeypatch,
        {
            STRYKER_CONFIG: base_text.replace(
                'concurrency: "50%",',
                'ignorePatterns: ["dist/**"],\n  mutator: { excludedMutations: ["StringLiteral"] },\n  ignoreStatic: true,\n  concurrency: "50%",',
            )
        },
    )
    _write(root, STRYKER_CONFIG, base_text)
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 0


@pytest.mark.parametrize(
    "current_text",
    [
        _base_stryker_config().replace(
            'mutate: ["src/**/*.ts", "!src/**/*.d.ts"]', 'mutate: ["src/core/*.ts", "!src/**/*.d.ts"]'
        ),
        _base_stryker_config().replace(
            'mutate: ["src/**/*.ts", "!src/**/*.d.ts"]', 'mutate: ["src/**/*.ts", "!src/**/*.d.ts", "!src/workers/**"]'
        ),
        _base_stryker_config().replace(
            'concurrency: "50%",', 'ignorePatterns: ["src/workers/**"],\n  concurrency: "50%",'
        ),
        _base_stryker_config().replace(
            'concurrency: "50%",', 'mutator: { excludedMutations: ["StringLiteral"] },\n  concurrency: "50%",'
        ),
        _base_stryker_config().replace(
            'concurrency: "50%",', 'mutator: { plugins: ["custom"] },\n  concurrency: "50%",'
        ),
        _base_stryker_config().replace('concurrency: "50%",', 'ignoreStatic: true,\n  concurrency: "50%",'),
        _base_stryker_config().replace('coverageAnalysis: "off"', 'coverageAnalysis: "perTest"'),
        _base_stryker_config().replace('concurrency: "50%",', 'timeoutMS: 100,\n  concurrency: "50%",'),
        _base_stryker_config().replace("related: true", "related: false"),
        _base_stryker_config().replace('concurrency: "50%"', 'concurrency: "75%"'),
        _base_stryker_config().replace('concurrency: "50%",', 'unknownOption: true,\n  concurrency: "50%",'),
        _base_stryker_config().replace('testRunner: "vitest"', 'testRunner: "command"'),
        _base_stryker_config().replace('configFile: "vitest.config.ts"', 'configFile: "vitest.alt.ts"'),
        _base_stryker_config().replace('fileName: "reports/mutation/mutation.json"', 'fileName: "other.json"'),
        _base_stryker_config().replace('reporters: ["progress", "clear-text", "json"]', 'reporters: ["progress"]'),
        'const x = ["src/**/*.ts"]; export default { mutate: x };\n',
    ],
)
def test_guard_stryker_config_blocks_narrowing_and_dynamic_js(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, current_text: str
) -> None:
    root = _guard_tree(tmp_path)
    _patch_base(monkeypatch, {STRYKER_CONFIG: _base_stryker_config()})
    changed = f"{STRYKER_CONFIG}\n"
    _write(root, STRYKER_CONFIG, current_text)
    assert _guard(monkeypatch, changed, base_sha="abc123", root=root) == 1
    assert _guard(monkeypatch, changed, labels="approved-protected-test-edit", base_sha="abc123", root=root) == 0


@pytest.mark.parametrize(
    "source",
    [
        "from builtins import getattr as ga\n\ndef test_a():\n    ga(object(), '_private')\n",
        "from builtins import setattr as sa\n\ndef test_a():\n    sa(object(), '_private', 1)\n",
        "import builtins as b\n\ndef test_a():\n    b.getattr(object(), '_private')\n",
        "def test_a(helper):\n    helper.getattr(object(), '_private')\n",
        "def test_a():\n    ga = getattr\n    ga(object(), '_private')\n",
        "def test_a(monkeypatch):\n    sa = monkeypatch.setattr\n    sa(object(), '_private', 1)\n",
        "def test_a(monkeypatch):\n    monkeypatch.setattr(object(), name='_private', value=1)\n",
    ],
)
def test_anti_tamper_flags_aliased_and_dotted_private_attr_calls(tmp_path: Path, source: str) -> None:
    root = _tree(tmp_path)
    _write(root, "tests/acceptance/test_sample.py", source)
    assert checker.run_anti_tamper(root) == 1


def test_anti_tamper_allows_aliased_non_private_attr_calls(tmp_path: Path) -> None:
    root = _tree(tmp_path)
    _write(
        root,
        "tests/acceptance/test_ok.py",
        "from builtins import getattr as ga, setattr as sa\n\n"
        "def test_a(helper):\n"
        "    obj = object()\n"
        "    ga(obj, 'public')\n"
        "    ga(obj, '__dunder__', None)\n"
        "    sa(obj, name='public', value=1)\n"
        "    helper.getattr(obj, 'public')\n",
    )
    assert checker.run_anti_tamper(root) == 0
