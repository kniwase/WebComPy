"""Self-tests for scripts/check_protected_tests.py (anti-tamper, trace, guard)."""

from __future__ import annotations

import importlib.util
import io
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


def _guard(monkeypatch: pytest.MonkeyPatch, stdin: str, labels: str = "", root: Path | None = None) -> int:
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
    monkeypatch.setenv("PROTECTION_LABELS", labels)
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
