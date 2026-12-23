#!/usr/bin/env python3
"""Anti-tampering and traceability gate for protected test layers.

Protected layers are ``tests/acceptance/`` and ``tests/invariants/`` (Python)
plus ``runtime/tests/`` (TypeScript). Future feature work must not weaken
them, so this script mechanically forbids the usual weakening moves:

Python (AST-based):

- ``pytest.mark.skip`` / ``skipif`` / ``xfail`` decorators and
  ``pytest.skip(...)`` / ``pytest.xfail(...)`` calls.
- ``# type: ignore`` comments.
- Imports of private (``_``-prefixed) module segments or names from the
  framework packages (webcompy, webcompy_server, webcompy_cli,
  webcompy_testing, webcompy_data, webcompy_data_server).
- Private attribute accesses on objects other than ``self``/``cls`` or
  test-local helper definitions in the same file.
- ``.assert_called*`` mock assertions; ``unittest.mock`` imports,
  ``sleep(`` calls, and literal ``_``-prefixed ``getattr``/``setattr``
  attribute names in acceptance tests.

TypeScript (line-based):

- ``.skip(`` / ``.todo(``, ``@ts-ignore``, ``@ts-expect-error``.

Usage:
    python3 scripts/check_protected_tests.py                        # anti-tamper scan
    python3 scripts/check_protected_tests.py --trace                # spec-id traceability
    python3 scripts/check_protected_tests.py --update-trace-baseline  # refresh uncovered baseline
    python3 scripts/check_protected_tests.py --guard                # protected-edit guard

``--trace`` verifies 1-to-1 traceability: every ``TEST-<DOMAIN>-<NNN>`` id in
``openspec/specs/*-testing/spec.md`` and every ``INV-<DOMAIN>-<NNN>`` id in
``openspec/specs/*-invariants/spec.md`` is a valid marker target, every
acceptance and invariant test carries exactly one primary
``@pytest.mark.spec(...)`` marker (browser/e2e markers are validated when
present but untagged tests are only counted there for now), and every runtime
``it``/``test`` case carries a ``[TEST-...]`` title tag or ``// @spec
TEST-...`` comment. Orphan, malformed, duplicate-distinct, or missing-required
markers fail. Uncovered ids are compared with the committed non-increasing
baseline in ``tests/.trace-baseline.json``: a newly uncovered id fails, while
covering more ids never fails. ``--update-trace-baseline`` is the only writer.

``--guard`` reads changed file paths from stdin (one per line) and the
comma-joined PR label names from the ``PROTECTION_LABELS`` environment
variable. Each modified protected file passes only when it exists, carries
spec markers whose owning capability family matches a co-modified capability
spec under ``openspec/specs/<cap>/spec.md`` or
``openspec/changes/<id>/specs/<cap>/spec.md``, or the
``approved-protected-test-edit`` label is present. Deleted or untagged
protected files require the label. Changes to ``tests/.trace-baseline.json``
and ``scripts/mutation_floors.json`` are compared with the pull request base
commit from the ``BASE_SHA`` environment variable: added uncovered ids or
lowered or removed mutation floors require the label, while tightening or
raising floors passes. When ``BASE_SHA`` is unset locally, that comparison is
skipped.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tokenize
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

FRAMEWORK_PACKAGES = frozenset(
    {
        "webcompy",
        "webcompy_server",
        "webcompy_cli",
        "webcompy_testing",
        "webcompy_data",
        "webcompy_data_server",
    }
)

PYTHON_PROTECTED_DIRS = ("tests/acceptance", "tests/invariants")
ACCEPTANCE_PREFIX = "tests/acceptance/"
TS_PROTECTED_DIR = "runtime/tests"
PROTECTED_PREFIXES = ("tests/acceptance/", "tests/invariants/", "runtime/tests/")
APPROVAL_LABEL = "approved-protected-test-edit"
TRACE_BASELINE_PATH = "tests/.trace-baseline.json"
MUTATION_FLOORS_PATH = "scripts/mutation_floors.json"
TRACE_BASELINE_REL = Path(TRACE_BASELINE_PATH)
GUARDED_CONFIG_PATHS = frozenset({TRACE_BASELINE_PATH, MUTATION_FLOORS_PATH})

TEST_ID_RE = re.compile(r"^TEST-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d+$")
INV_ID_RE = re.compile(r"^INV-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d+$")
TEST_ID_IN_TEXT_RE = re.compile(r"TEST-[A-Za-z0-9-]+")
TYPE_IGNORE_RE = re.compile(r"#\s*type:\s*ignore\b")
PYTEST_DIRECT_SKIP_NAMES = frozenset({"skip", "skipif", "xfail", "importorskip"})
PYTEST_MARK_SKIP_NAMES = frozenset({"skip", "skipif", "xfail"})
PYTEST_MOD_CALL_SKIP_NAMES = frozenset({"skip", "xfail", "importorskip"})
UNITTEST_SKIP_NAMES = frozenset({"skip", "skipIf", "skipUnless", "expectedFailure"})

TS_FORBIDDEN_RES = (
    (
        re.compile(
            r"\b(?:it|test|describe)\.(?:[A-Za-z0-9_$]+\.)*(?:skip|skipIf|todo)\s*(?:\(|\.)|\.(?:skip|todo)\s*\("
        ),
        "skipped/todo test case",
    ),
    (
        re.compile(r"\b(?:it|test|describe)\.(?:[A-Za-z0-9_$]+\.)*only\s*(?:\(|\.)|\.(?:only)\s*\("),
        "focused (.only) test case",
    ),
    (re.compile(r"@ts-ignore\b"), "@ts-ignore directive"),
    (re.compile(r"@ts-expect-error\b"), "@ts-expect-error directive"),
)
TS_CASE_RE = re.compile(
    r"""(?<![\w.])
    (?:it|test)
    (?:\.(?:only|each|skip|todo|concurrent|sequential|fails|skipIf|runIf)(?:\([^)\n]*\))?)*\s*\(\s*
    (?:"([^"\n]*)"|'([^'\n]*)'|`([^`\n]*)`)
    """,
    re.VERBOSE,
)
TS_SPEC_COMMENT_RE = re.compile(r"@spec\s+(TEST-[A-Za-z0-9-]+)")


def _is_private(name: str) -> bool:
    return name.startswith("_") and not name.startswith("__")


def _dotted(node: ast.AST) -> str:
    parts: list[str] = []
    current: ast.AST = node
    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value
    if isinstance(current, ast.Name):
        parts.append(current.id)
        return ".".join(reversed(parts))
    return ""


def _root_name(node: ast.AST) -> str:
    current: ast.AST = node
    while isinstance(current, ast.Attribute):
        current = current.value
    if isinstance(current, ast.Name):
        return current.id
    return ""


def _python_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for relative in PYTHON_PROTECTED_DIRS:
        directory = root / relative
        if directory.is_dir():
            files.extend(p for p in sorted(directory.rglob("*.py")) if "__pycache__" not in p.parts)
    return files


def _local_private_names(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and _is_private(node.name):
            names.add(node.name)
    return names


def _collect_skip_aliases(
    tree: ast.Module,
) -> tuple[set[str], set[str], set[str], set[str], set[str]]:
    """Return (pytest_mods, pytest_marks, pytest_direct_skips, unittest_mods, unittest_direct_skips)."""
    pytest_mods = {"pytest"}
    pytest_marks: set[str] = set()
    pytest_direct_skips: set[str] = set()
    unittest_mods = {"unittest"}
    unittest_direct_skips: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "pytest":
                    pytest_mods.add(alias.asname or "pytest")
                elif alias.name == "unittest":
                    unittest_mods.add(alias.asname or "unittest")
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module == "pytest":
                for alias in node.names:
                    local = alias.asname or alias.name
                    if alias.name == "mark":
                        pytest_marks.add(local)
                    elif alias.name in PYTEST_DIRECT_SKIP_NAMES:
                        pytest_direct_skips.add(local)
            elif node.module in {"unittest", "unittest.case"}:
                for alias in node.names:
                    local = alias.asname or alias.name
                    if alias.name in UNITTEST_SKIP_NAMES:
                        unittest_direct_skips.add(local)
    return pytest_mods, pytest_marks, pytest_direct_skips, unittest_mods, unittest_direct_skips


def _pytest_aliases(tree: ast.Module) -> set[str]:
    """Local names bound to the pytest module or its mark/skip members."""
    pytest_mods, pytest_marks, pytest_direct_skips, _, _ = _collect_skip_aliases(tree)
    return pytest_mods | pytest_marks | pytest_direct_skips


def _is_skip_dotted(
    dotted: str,
    pytest_mods: set[str],
    pytest_marks: set[str],
    pytest_direct_skips: set[str],
    unittest_mods: set[str],
    unittest_direct_skips: set[str],
    *,
    allow_direct: bool,
) -> bool:
    if not dotted:
        return False
    parts = dotted.split(".")
    if len(parts) == 1:
        return allow_direct and (parts[0] in pytest_direct_skips or parts[0] in unittest_direct_skips)
    if len(parts) == 2:
        return (
            (parts[0] in pytest_mods and parts[1] in PYTEST_MOD_CALL_SKIP_NAMES)
            or (parts[0] in pytest_marks and parts[1] in PYTEST_MARK_SKIP_NAMES)
            or (parts[0] in unittest_mods and parts[1] in UNITTEST_SKIP_NAMES)
        )
    if len(parts) == 3:
        return (parts[0] in pytest_mods and parts[1] == "mark" and parts[2] in PYTEST_MARK_SKIP_NAMES) or (
            parts[0] in unittest_mods and parts[1] == "case" and parts[2] in UNITTEST_SKIP_NAMES
        )
    return False


def _is_unittest_mock_import(node: ast.Import | ast.ImportFrom) -> bool:
    if isinstance(node, ast.Import):
        return any(alias.name == "unittest.mock" or alias.name.startswith("unittest.mock.") for alias in node.names)
    if node.level == 0 and node.module:
        if node.module == "unittest.mock" or node.module.startswith("unittest.mock."):
            return True
        if node.module == "unittest" and any(alias.name == "mock" for alias in node.names):
            return True
    return False


def _literal_private_attr_call(node: ast.Call, dotted: str) -> str | None:
    parts = dotted.split(".")
    leaf = parts[-1] if parts else ""
    is_accessor = dotted in {"getattr", "setattr", "builtins.getattr", "builtins.setattr"} or leaf == "setattr"
    if not is_accessor or len(node.args) < 2:
        return None
    attr_arg = node.args[1]
    if isinstance(attr_arg, ast.Constant) and isinstance(attr_arg.value, str) and _is_private(attr_arg.value):
        return attr_arg.value
    return None


def _check_python_file(path: Path, display: str, *, is_acceptance: bool = False) -> list[str]:
    findings: list[str] = []
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))

    try:
        tokens = tokenize.generate_tokens(iter(source.splitlines(keepends=True)).__next__)
        for tok in tokens:
            if tok.type == tokenize.COMMENT and TYPE_IGNORE_RE.search(tok.string):
                findings.append(f"{display}:{tok.start[0]}: forbidden '# type: ignore' comment")
    except tokenize.TokenError:
        pass

    local_privates = _local_private_names(tree)
    skip_aliases = _collect_skip_aliases(tree)

    handled_skip_nodes: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for decorator in node.decorator_list:
                target = decorator.func if isinstance(decorator, ast.Call) else decorator
                handled_skip_nodes.add(id(target))
                dotted = _dotted(target)
                if _is_skip_dotted(dotted, *skip_aliases, allow_direct=True):
                    findings.append(f"{display}:{decorator.lineno}: forbidden skip/xfail decorator '{dotted}'")

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if is_acceptance and _is_unittest_mock_import(node):
                findings.append(f"{display}:{node.lineno}: forbidden unittest.mock import in acceptance test")
            for alias in node.names:
                segments = alias.name.split(".")
                if segments[0] in FRAMEWORK_PACKAGES and any(_is_private(segment) for segment in segments):
                    findings.append(
                        f"{display}:{node.lineno}: private import of '{alias.name}' from a framework package"
                    )
        elif isinstance(node, ast.ImportFrom):
            if is_acceptance and _is_unittest_mock_import(node):
                findings.append(f"{display}:{node.lineno}: forbidden unittest.mock import in acceptance test")
            if node.level == 0 and node.module:
                segments = node.module.split(".")
                if segments[0] in FRAMEWORK_PACKAGES:
                    if any(_is_private(segment) for segment in segments):
                        findings.append(
                            f"{display}:{node.lineno}: private import of '{node.module}' from a framework package"
                        )
                    for alias in node.names:
                        if _is_private(alias.name):
                            findings.append(
                                f"{display}:{node.lineno}: private name '{alias.name}' imported from '{node.module}'"
                            )
        elif isinstance(node, ast.Call):
            dotted = _dotted(node.func)
            handled_skip_nodes.add(id(node.func))
            if _is_skip_dotted(dotted, *skip_aliases, allow_direct=True):
                findings.append(f"{display}:{node.lineno}: forbidden '{dotted}' call")
            if is_acceptance and dotted in {"sleep", "time.sleep"}:
                findings.append(f"{display}:{node.lineno}: forbidden '{dotted}' call in acceptance test")
            if is_acceptance:
                private_attr = _literal_private_attr_call(node, dotted)
                if private_attr is not None:
                    findings.append(
                        f"{display}:{node.lineno}: forbidden literal private attribute name '{private_attr}' in '{dotted}'"
                    )

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("assert_called"):
                findings.append(f"{display}:{node.lineno}: forbidden '.{node.attr}' mock assertion")
            elif _is_private(node.attr):
                root_name = _root_name(node.value)
                if root_name not in {"self", "cls"} and root_name not in local_privates:
                    findings.append(
                        f"{display}:{node.lineno}: private attribute access '.{node.attr}' on '{root_name or '?'}'"
                    )
            elif id(node) not in handled_skip_nodes:
                dotted = _dotted(node)
                if _is_skip_dotted(dotted, *skip_aliases, allow_direct=False):
                    findings.append(f"{display}:{node.lineno}: forbidden skip/xfail marker '{dotted}'")

    return findings


def _check_ts_file(path: Path, display: str) -> list[str]:
    findings: list[str] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        for pattern, label in TS_FORBIDDEN_RES:
            if pattern.search(line):
                findings.append(f"{display}:{lineno}: forbidden {label} in protected TypeScript tests")
                break
    return findings


def run_anti_tamper(root: Path) -> int:
    findings: list[str] = []
    for path in _python_files(root):
        display = str(path.relative_to(root))
        findings.extend(_check_python_file(path, display, is_acceptance=display.startswith(ACCEPTANCE_PREFIX)))
    ts_dir = root / TS_PROTECTED_DIR
    if ts_dir.is_dir():
        for path in sorted(ts_dir.rglob("*.ts")):
            findings.extend(_check_ts_file(path, str(path.relative_to(root))))

    for finding in findings:
        print(finding, file=sys.stderr)
    if findings:
        print(f"\n{len(findings)} protected-test violation(s) found.", file=sys.stderr)
        return 1
    print("OK: no protected-test anti-tampering violations")
    return 0


def _spec_marker_index(root: Path) -> dict[str, str]:
    index: dict[str, str] = {}
    specs_dir = root / "openspec" / "specs"
    if specs_dir.is_dir():
        for pattern in ("*-testing/spec.md", "*-invariants/spec.md"):
            for path in sorted(specs_dir.glob(pattern)):
                cap = path.parent.name
                for match in re.finditer(r"\[((?:TEST|INV)-[A-Za-z0-9-]+)\]", path.read_text(encoding="utf-8")):
                    index[match.group(1)] = cap
    return index


def _valid_spec_id(spec_id: str) -> bool:
    return bool(TEST_ID_RE.match(spec_id) or INV_ID_RE.match(spec_id))


def _capability_family(cap: str) -> str:
    for suffix in ("-testing", "-invariants"):
        if cap.endswith(suffix) and len(cap) > len(suffix):
            return cap[: -len(suffix)]
    return cap


def _trace_baseline_path(root: Path) -> Path:
    return root / TRACE_BASELINE_REL


def _parse_trace_baseline_text(text: str, source: str) -> set[str]:
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid trace baseline format in {source}")
    uncovered = data.get("uncovered", [])
    if not isinstance(uncovered, list) or not all(isinstance(item, str) for item in uncovered):
        raise ValueError(f"Invalid trace baseline format in {source}")
    return set(uncovered)


def _load_trace_baseline(root: Path) -> set[str]:
    path = _trace_baseline_path(root)
    if not path.is_file():
        return set()
    return _parse_trace_baseline_text(path.read_text(encoding="utf-8"), str(path))


def _write_trace_baseline(root: Path, uncovered: set[str]) -> Path:
    path = _trace_baseline_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"uncovered": sorted(uncovered)}, indent=2) + "\n", encoding="utf-8")
    return path


def _spec_marker_id(decorator: ast.AST, aliases: set[str], mark_aliases: set[str] | None = None) -> str | None:
    if not isinstance(decorator, ast.Call):
        return None
    dotted = _dotted(decorator.func)
    parts = dotted.split(".")
    is_mod_mark = len(parts) >= 3 and (parts[0] in aliases or parts[0] == "pytest") and "mark" in parts[1:-1]
    is_direct_mark = bool(mark_aliases) and len(parts) == 2 and parts[0] in mark_aliases
    if parts[-1] != "spec" or not (is_mod_mark or is_direct_mark):
        return None
    if not decorator.args or not isinstance(decorator.args[0], ast.Constant):
        return None
    value = decorator.args[0].value
    return value if isinstance(value, str) else None


def _module_pytestmark_spec(tree: ast.Module, aliases: set[str], mark_aliases: set[str] | None = None) -> str | None:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "pytestmark" for target in node.targets
        ):
            values = node.value.elts if isinstance(node.value, (ast.List, ast.Tuple)) else [node.value]
            for value in values:
                marker = _spec_marker_id(value, aliases, mark_aliases)
                if marker is not None:
                    return marker
    return None


def _scan_python_markers(path: Path, display: str, required: bool) -> tuple[list[str], set[str], int, int]:
    """Return (failures, marker ids, tagged tests, untagged tests) for one file."""
    failures: list[str] = []
    marker_ids: set[str] = set()
    tagged = 0
    untagged = 0
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    pytest_mods, pytest_marks, pytest_direct_skips, _, _ = _collect_skip_aliases(tree)
    aliases = pytest_mods | pytest_marks | pytest_direct_skips
    module_marker = _module_pytestmark_spec(tree, aliases, pytest_marks)
    if module_marker is not None:
        marker_ids.add(module_marker)

    def visit(node: ast.AST, inherited: list[str]) -> None:
        nonlocal tagged, untagged
        if isinstance(node, ast.ClassDef):
            class_ids = [
                marker
                for decorator in node.decorator_list
                if (marker := _spec_marker_id(decorator, aliases, pytest_marks)) is not None
            ]
            for marker in class_ids:
                marker_ids.add(marker)
            for child in node.body:
                visit(child, inherited + class_ids)
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            own_ids = [
                marker
                for decorator in node.decorator_list
                if (marker := _spec_marker_id(decorator, aliases, pytest_marks)) is not None
            ]
            marker_ids.update(own_ids)
            if node.name.startswith("test_") or node.name == "test":
                effective = own_ids or inherited or ([module_marker] if module_marker else [])
                distinct = set(effective)
                if not effective:
                    untagged += 1
                    if required:
                        failures.append(f"{display}:{node.lineno}: protected test '{node.name}' has no spec marker")
                elif len(distinct) > 1:
                    failures.append(
                        f"{display}:{node.lineno}: test '{node.name}' has distinct primary spec markers "
                        f"{sorted(distinct)}"
                    )
                else:
                    tagged += 1
            for child in node.body:
                visit(child, inherited)
            return
        for child in ast.iter_child_nodes(node):
            visit(child, inherited)

    visit(tree, [])
    return failures, marker_ids, tagged, untagged


def _scan_ts_markers(path: Path, display: str) -> tuple[list[str], set[str], int, int]:
    failures: list[str] = []
    marker_ids: set[str] = set()
    tagged = 0
    untagged = 0
    lines = path.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        match = TS_CASE_RE.search(line)
        if match:
            title = next(group for group in match.groups() if group is not None)
            ids = TEST_ID_IN_TEXT_RE.findall(title)
            comment_ids: list[str] = []
            lookback = index - 1
            while lookback >= 0 and lines[lookback].strip().startswith("//"):
                comment_ids.extend(TS_SPEC_COMMENT_RE.findall(lines[lookback]))
                lookback -= 1
            ids.extend(comment_ids)
            distinct = set(ids)
            marker_ids.update(distinct)
            if not distinct:
                untagged += 1
                failures.append(f"{display}:{index + 1}: runtime test case has no [TEST-...] tag or // @spec comment")
            elif len(distinct) > 1:
                failures.append(f"{display}:{index + 1}: runtime test case has distinct spec ids {sorted(distinct)}")
            else:
                tagged += 1
        index += 1
    return failures, marker_ids, tagged, untagged


def run_trace(root: Path, *, update_baseline: bool = False) -> int:
    failures: list[str] = []
    marker_index = _spec_marker_index(root)
    spec_ids = set(marker_index)
    for spec_id in sorted(spec_ids):
        if not _valid_spec_id(spec_id):
            failures.append(f"openspec/specs: malformed spec id '{spec_id}'")

    tiers: dict[str, dict[str, object]] = {}

    def record_python_tier(name: str, relative: str, required: bool) -> None:
        ids: set[str] = set()
        tagged = 0
        untagged = 0
        directory = root / relative
        if directory.is_dir():
            for path in sorted(directory.rglob("*.py")):
                if "__pycache__" in path.parts or path.name == "conftest.py":
                    continue
                display = str(path.relative_to(root))
                file_failures, file_ids, file_tagged, file_untagged = _scan_python_markers(path, display, required)
                failures.extend(file_failures)
                for marker in sorted(file_ids):
                    if not _valid_spec_id(marker):
                        failures.append(f"{display}: malformed spec marker '{marker}'")
                    elif marker not in spec_ids:
                        failures.append(
                            f"{display}: orphan spec marker '{marker}' not in any *-testing or *-invariants spec"
                        )
                ids.update(file_ids)
                tagged += file_tagged
                untagged += file_untagged
        tiers[name] = {"ids": ids, "tagged": tagged, "untagged": untagged}

    record_python_tier("acceptance", "tests/acceptance", required=True)
    record_python_tier("invariants", "tests/invariants", required=True)
    record_python_tier("browser (tier-2)", "tests/browser", required=False)
    record_python_tier("e2e (tier-1)", "e2e", required=False)

    ts_ids: set[str] = set()
    ts_tagged = 0
    ts_untagged = 0
    ts_dir = root / TS_PROTECTED_DIR
    if ts_dir.is_dir():
        for path in sorted(ts_dir.rglob("*.ts")):
            display = str(path.relative_to(root))
            file_failures, file_ids, file_tagged, file_untagged = _scan_ts_markers(path, display)
            failures.extend(file_failures)
            for marker in sorted(file_ids):
                if not _valid_spec_id(marker):
                    failures.append(f"{display}: malformed spec marker '{marker}'")
                elif marker not in spec_ids:
                    failures.append(
                        f"{display}: orphan spec marker '{marker}' not in any *-testing or *-invariants spec"
                    )
            ts_ids.update(file_ids)
            ts_tagged += file_tagged
            ts_untagged += file_untagged
    tiers["runtime (ts)"] = {"ids": ts_ids, "tagged": ts_tagged, "untagged": ts_untagged}

    covered: set[str] = set()
    for name, info in tiers.items():
        ids = info["ids"]
        assert isinstance(ids, set)
        covered.update(ids)
        print(
            f"{name}: {len(ids)} distinct spec ids ({info['tagged']} tagged tests, {info['untagged']} untagged tests)"
        )

    uncovered = spec_ids - covered
    by_domain: Counter[str] = Counter()
    for spec_id in uncovered:
        parts = spec_id.split("-")
        domain = parts[1] if len(parts) > 1 else "?"
        if len(parts) > 2 and parts[2] == "FLOW":
            domain = parts[1]
        by_domain[domain] += 1
    print(f"spec ids total: {len(spec_ids)}")
    print(f"uncovered spec ids: {len(uncovered)}")
    for domain, count in by_domain.most_common():
        print(f"  uncovered {domain}: {count}")

    if update_baseline and not failures:
        written = _write_trace_baseline(root, uncovered)
        print(f"updated trace baseline: {len(uncovered)} uncovered ids -> {written.relative_to(root)}")
    elif not update_baseline:
        try:
            baseline = _load_trace_baseline(root)
        except (OSError, ValueError) as exc:
            failures.append(f"trace baseline unreadable: {exc}")
            baseline = set()
        new_uncovered = sorted(spec_id for spec_id in uncovered if spec_id not in baseline)
        for spec_id in new_uncovered:
            failures.append(
                f"new uncovered spec id '{spec_id}' is not in {TRACE_BASELINE_REL}; "
                "add a marker or refresh with --update-trace-baseline"
            )
        stale = sorted(spec_id for spec_id in baseline if spec_id not in uncovered)
        if stale:
            print(f"stale baseline ids now covered: {len(stale)} (tighten with --update-trace-baseline)")

    for failure in failures:
        print(failure, file=sys.stderr)
    if failures:
        print(f"\n{len(failures)} traceability failure(s) found.", file=sys.stderr)
        return 1
    print("OK: traceability markers are well-formed and resolvable")
    return 0


def _changed_capability_caps(changed: list[str]) -> set[str]:
    caps: set[str] = set()
    specs_re = re.compile(r"^openspec/specs/([^/]+)/spec\.md$")
    delta_re = re.compile(r"^openspec/changes/(?!archive/)[^/]+/specs/([^/]+)/spec\.md$")
    for path in changed:
        specs_match = specs_re.match(path)
        if specs_match:
            caps.add(specs_match.group(1))
            continue
        delta_match = delta_re.match(path)
        if delta_match:
            caps.add(delta_match.group(1))
    return caps


def _file_marker_ids(root: Path, relative: str) -> set[str]:
    path = root / relative
    if not path.is_file():
        return set()
    if path.suffix == ".py":
        _, ids, _, _ = _scan_python_markers(path, relative, required=False)
        return ids
    if path.suffix == ".ts":
        _, ids, _, _ = _scan_ts_markers(path, relative)
        return ids
    return set()


def _revision_exists(root: Path, revision: str) -> bool:
    result = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{revision}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0


def _read_base_file(root: Path, base_sha: str, relative: str) -> str | None:
    result = subprocess.run(
        ["git", "-C", str(root), "show", f"{base_sha}:{relative}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout


def _trace_baseline_regressions(base_text: str | None, current_text: str, relative: str) -> list[str]:
    try:
        current = _parse_trace_baseline_text(current_text, relative)
    except ValueError as exc:
        return [f"guard: trace baseline is unreadable in {relative}: {exc}"]
    base: set[str] = set()
    if base_text is not None:
        try:
            base = _parse_trace_baseline_text(base_text, f"{relative} at base revision")
        except ValueError as exc:
            return [f"guard: base trace baseline is unreadable for {relative}: {exc}"]
    added = sorted(current - base)
    if not added:
        return []
    sample = ", ".join(added[:5])
    suffix = ", ..." if len(added) > 5 else ""
    return [
        f"guard: {relative} adds {len(added)} uncovered id(s) ({sample}{suffix}); requires '{APPROVAL_LABEL}' label"
    ]


def _mutation_floor_map(data: Any) -> dict[str, float]:
    if not isinstance(data, dict):
        raise ValueError("mutation floor root must be a JSON object")
    floors: dict[str, float] = {}
    mutmut = data.get("mutmut")
    if mutmut is not None:
        if not isinstance(mutmut, dict):
            raise ValueError("mutmut section must be a JSON object")
        targets = mutmut.get("targets", [])
        if not isinstance(targets, list):
            raise ValueError("mutmut targets must be a list")
        for target in targets:
            if not isinstance(target, dict):
                raise ValueError("mutmut target must be a JSON object")
            name = str(target["name"])
            detected = int(target["detected"])
            total = int(target["total"])
            floors[f"mutmut target '{name}'"] = detected / total * 100.0 if total > 0 else 0.0
    stryker = data.get("stryker")
    if stryker is not None:
        if not isinstance(stryker, dict):
            raise ValueError("stryker section must be a JSON object")
        overall = stryker.get("overall")
        if overall is not None:
            if not isinstance(overall, dict):
                raise ValueError("stryker overall must be a JSON object")
            detected = int(overall["detected"])
            survived = int(overall["survived"])
            no_coverage = int(overall["no_coverage"])
            total_mutants = detected + survived + no_coverage
            covered_mutants = detected + survived
            floors["stryker overall total"] = detected / total_mutants * 100.0 if total_mutants else 0.0
            floors["stryker overall covered"] = detected / covered_mutants * 100.0 if covered_mutants else 0.0
        files = stryker.get("files", {})
        if not isinstance(files, dict):
            raise ValueError("stryker files must be a JSON object")
        for file_name, values in files.items():
            if not isinstance(values, dict):
                raise ValueError("stryker file entry must be a JSON object")
            floors[f"stryker file '{file_name}' total"] = float(values["total_percent"])
            floors[f"stryker file '{file_name}' covered"] = float(values["covered_percent"])
    return floors


def _mutation_floor_regressions(base_text: str | None, current_text: str, relative: str) -> list[str]:
    try:
        current = _mutation_floor_map(json.loads(current_text))
    except (ValueError, KeyError, TypeError) as exc:
        return [f"guard: mutation floors are unreadable in {relative}: {exc}"]
    if base_text is None:
        return []
    try:
        base = _mutation_floor_map(json.loads(base_text))
    except (ValueError, KeyError, TypeError) as exc:
        return [f"guard: base mutation floors are unreadable for {relative}: {exc}"]
    failures: list[str] = []
    for metric, base_value in base.items():
        if metric not in current:
            failures.append(f"guard: {relative} removes recorded floor for {metric}; requires '{APPROVAL_LABEL}' label")
            continue
        current_value = current[metric]
        if current_value + 1e-9 < base_value:
            failures.append(
                f"guard: {relative} lowers recorded floor for {metric} from "
                f"{base_value:.2f}% to {current_value:.2f}%; requires '{APPROVAL_LABEL}' label"
            )
    return failures


def _check_guarded_configs(root: Path, base_sha: str, changed_configs: list[str]) -> list[str]:
    if not _revision_exists(root, base_sha):
        return [f"guard: BASE_SHA '{base_sha}' is not a valid git commit"]
    failures: list[str] = []
    for relative in changed_configs:
        path = root / relative
        if not path.is_file():
            failures.append(f"guard: deleted or missing guarded config requires approval label: {relative}")
            continue
        try:
            current_text = path.read_text(encoding="utf-8")
        except OSError as exc:
            failures.append(f"guard: guarded config unreadable in {relative}: {exc}")
            continue
        base_text = _read_base_file(root, base_sha, relative)
        if relative == TRACE_BASELINE_PATH:
            failures.extend(_trace_baseline_regressions(base_text, current_text, relative))
        elif relative == MUTATION_FLOORS_PATH:
            failures.extend(_mutation_floor_regressions(base_text, current_text, relative))
    return failures


def run_guard(root: Path = REPO_ROOT) -> int:
    changed = [line.strip() for line in sys.stdin.read().splitlines() if line.strip()]
    protected = [path for path in changed if path.startswith(PROTECTED_PREFIXES)]
    guarded_configs = [path for path in changed if path in GUARDED_CONFIG_PATHS]
    if not protected and not guarded_configs:
        print("OK: no protected-layer changes")
        return 0
    labels = {label.strip() for label in os.environ.get("PROTECTION_LABELS", "").split(",") if label.strip()}
    if APPROVAL_LABEL in labels:
        print(f"OK: protected changes approved by label '{APPROVAL_LABEL}'")
        return 0

    changed_caps = _changed_capability_caps(changed)
    changed_families = {_capability_family(cap) for cap in changed_caps}
    marker_index = _spec_marker_index(root)
    failures: list[str] = []
    for relative in protected:
        path = root / relative
        if not path.is_file():
            failures.append(f"guard: deleted or missing protected file requires approval label: {relative}")
            continue
        marker_ids = _file_marker_ids(root, relative)
        if not marker_ids:
            failures.append(f"guard: protected file has no spec markers and requires approval label: {relative}")
            continue
        owner_families = {
            _capability_family(marker_index[spec_id]) for spec_id in marker_ids if spec_id in marker_index
        }
        if not owner_families:
            failures.append(f"guard: protected file markers resolve to no registered capability: {relative}")
            continue
        if not (owner_families & changed_families):
            failures.append(
                f"guard: protected file capability families {sorted(owner_families)} do not match "
                f"co-modified spec families {sorted(changed_families)}: {relative}"
            )

    if guarded_configs:
        base_sha = os.environ.get("BASE_SHA", "").strip()
        if not base_sha:
            print("guard: BASE_SHA is unset; skipping baseline and mutation floor regression comparison")
        else:
            failures.extend(_check_guarded_configs(root, base_sha, guarded_configs))

    if failures:
        for failure in failures:
            print(failure, file=sys.stderr)
        print(
            "guard: protected-layer, trace-baseline, or mutation-floor edits require a co-modified matching "
            "capability spec under openspec/specs/<cap>/ or openspec/changes/<id>/specs/<cap>/, or the "
            f"'{APPROVAL_LABEL}' PR label",
            file=sys.stderr,
        )
        return 1
    if protected:
        print(f"OK: protected changes match co-modified spec capabilities {sorted(changed_families)}")
    if guarded_configs:
        print("OK: guarded baseline and mutation floor changes do not weaken recorded gates")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--trace", action="store_true", help="run spec-id traceability verification instead")
    mode.add_argument(
        "--update-trace-baseline",
        action="store_true",
        help="run traceability and rewrite tests/.trace-baseline.json with the current uncovered ids",
    )
    mode.add_argument(
        "--guard",
        action="store_true",
        help=(
            "protected-edit approval guard: read changed files from stdin (one per line) "
            "and PR labels from the PROTECTION_LABELS env var (comma-joined)"
        ),
    )
    args = parser.parse_args(argv)
    if args.guard:
        return run_guard()
    if args.update_trace_baseline:
        return run_trace(REPO_ROOT, update_baseline=True)
    if args.trace:
        return run_trace(REPO_ROOT)
    return run_anti_tamper(REPO_ROOT)


if __name__ == "__main__":
    sys.exit(main())
