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


def _guard(monkeypatch: pytest.MonkeyPatch, stdin: str, labels: str = "") -> int:
    monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
    monkeypatch.setenv("PROTECTION_LABELS", labels)
    return checker.run_guard()


def test_guard_protected_only_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _guard(monkeypatch, "tests/acceptance/api/test_x.py\n") == 1


def test_guard_spec_cochange_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _guard(monkeypatch, "tests/acceptance/api/test_x.py\nopenspec/specs/foo/spec.md\n") == 0


def test_guard_label_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _guard(monkeypatch, "runtime/tests/main.test.ts\n", labels="approved-protected-test-edit") == 0


def test_guard_unrelated_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _guard(monkeypatch, "docs_app/pages/home.py\n") == 0
