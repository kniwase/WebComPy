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
  attribute names (including ``builtins`` aliases, local rebindings,
  dotted calls, and ``name=`` keyword arguments) in acceptance tests.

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
protected files require the label. Changes to ``tests/.trace-baseline.json``,
``scripts/mutation_floors.json``, ``pyproject.toml`` (``[tool.mutmut]``), and
``runtime/stryker.config.mjs`` are compared with the pull request base commit
from the ``BASE_SHA`` environment variable: added uncovered ids, lowered or
removed mutation floors, changed mutmut target ``prefixes``, lowered
recorded mutant counts, or narrowed mutation runner scopes require the label,
while tightening baselines, raising floors, widening scopes, or editing
unrelated ``pyproject.toml`` sections passes. When ``BASE_SHA`` is unset
locally, that comparison is skipped.
"""

from __future__ import annotations

import argparse
import ast
import json
import math
import os
import re
import subprocess
import sys
import tokenize
import tomllib
from collections import Counter
from pathlib import Path
from typing import Any, NamedTuple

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
PYPROJECT_PATH = "pyproject.toml"
STRYKER_CONFIG_PATH = "runtime/stryker.config.mjs"
TRACE_BASELINE_REL = Path(TRACE_BASELINE_PATH)
GUARDED_CONFIG_PATHS = frozenset({TRACE_BASELINE_PATH, MUTATION_FLOORS_PATH, PYPROJECT_PATH, STRYKER_CONFIG_PATH})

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


def _collect_attr_accessor_aliases(tree: ast.Module) -> set[str]:
    names = {"getattr", "setattr"}
    rebindings: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == "builtins":
            for alias in node.names:
                if alias.name in {"getattr", "setattr"}:
                    names.add(alias.asname or alias.name)
        elif isinstance(node, ast.Assign):
            rhs = _dotted(node.value)
            if rhs:
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        rebindings.append((target.id, rhs))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            rhs = _dotted(node.value)
            if rhs:
                rebindings.append((node.target.id, rhs))
    changed = True
    while changed:
        changed = False
        for target_name, rhs in rebindings:
            if target_name in names:
                continue
            if rhs in names or rhs.split(".")[-1] in {"getattr", "setattr"}:
                names.add(target_name)
                changed = True
    return names


def _literal_private_attr_call(
    node: ast.Call,
    dotted: str,
    attr_accessors: set[str] | None = None,
) -> str | None:
    accessors = attr_accessors if attr_accessors is not None else {"getattr", "setattr"}
    parts = dotted.split(".") if dotted else []
    leaf = parts[-1] if parts else ""
    is_accessor = dotted in accessors or leaf in {"getattr", "setattr"}
    if not is_accessor:
        return None
    if len(node.args) >= 2:
        attr_arg: ast.AST = node.args[1]
    else:
        kw_match = next((kw.value for kw in node.keywords if kw.arg == "name"), None)
        if kw_match is None:
            return None
        attr_arg = kw_match
    if isinstance(attr_arg, ast.Constant) and isinstance(attr_arg.value, str) and _is_private(attr_arg.value):
        return attr_arg.value
    return None


def _check_python_file(path: Path, display: str, *, is_acceptance: bool = False) -> list[str]:
    """Run static anti-tamper AST checks on a protected Python test file.

    Static AST inspection checks literal ``import`` and ``from ... import``
    statements and does not evaluate dynamic ``importlib.import_module(...)``
    calls.

    Args:
        path: Filesystem path to the Python file to scan.
        display: Repository-relative path used in diagnostic messages.
        is_acceptance: Whether to enforce acceptance-layer isolation rules.

    Returns:
        List of diagnostic messages for violations found in the file.

    """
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
    attr_accessors = _collect_attr_accessor_aliases(tree) if is_acceptance else set()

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
                private_attr = _literal_private_attr_call(node, dotted, attr_accessors)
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


class _MutmutTargetFloor(NamedTuple):
    prefixes: frozenset[str]
    detected: int
    total: int
    percent: float


class _StrykerOverallFloor(NamedTuple):
    detected: int
    total: int
    total_percent: float
    covered_percent: float


class _MutationFloors(NamedTuple):
    mutmut_targets: dict[str, _MutmutTargetFloor]
    stryker_overall: _StrykerOverallFloor | None
    stryker_files: dict[str, tuple[float, float]]


def _require_non_neg_int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label} must be a non-negative integer")
    return value


def _require_percent(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite non-negative number")
    result = float(value)
    if not math.isfinite(result) or result < 0.0:
        raise ValueError(f"{label} must be a finite non-negative number")
    return result


def _require_non_empty_str_list(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{label} must be a non-empty list of strings")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item:
            raise ValueError(f"{label} must contain only non-empty strings")
        result.append(item)
    return result


def _optional_str_list(section: dict[str, Any], key: str, label: str) -> list[str] | None:
    if key not in section:
        return None
    raw = section[key]
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise ValueError(f"{label} must be a list of strings")
    return list(raw)


def _parse_mutation_floors(data: Any) -> _MutationFloors:
    if not isinstance(data, dict):
        raise ValueError("mutation floor root must be a JSON object")
    mutmut_targets: dict[str, _MutmutTargetFloor] = {}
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
            raw_name = target["name"]
            if not isinstance(raw_name, str) or not raw_name:
                raise ValueError("mutmut target name must be a non-empty string")
            if raw_name in mutmut_targets:
                raise ValueError(f"duplicate mutmut target name '{raw_name}'")
            prefixes = frozenset(
                _require_non_empty_str_list(target["prefixes"], f"mutmut target '{raw_name}' prefixes")
            )
            detected = _require_non_neg_int(target["detected"], f"mutmut target '{raw_name}' detected")
            total = _require_non_neg_int(target["total"], f"mutmut target '{raw_name}' total")
            if detected > total:
                raise ValueError(f"mutmut target '{raw_name}' detected ({detected}) exceeds total ({total})")
            percent = detected / total * 100.0 if total > 0 else 0.0
            mutmut_targets[raw_name] = _MutmutTargetFloor(
                prefixes=prefixes,
                detected=detected,
                total=total,
                percent=percent,
            )
    stryker_overall: _StrykerOverallFloor | None = None
    stryker_files: dict[str, tuple[float, float]] = {}
    stryker = data.get("stryker")
    if stryker is not None:
        if not isinstance(stryker, dict):
            raise ValueError("stryker section must be a JSON object")
        overall = stryker.get("overall")
        if overall is not None:
            if not isinstance(overall, dict):
                raise ValueError("stryker overall must be a JSON object")
            detected = _require_non_neg_int(overall["detected"], "stryker overall detected")
            survived = _require_non_neg_int(overall["survived"], "stryker overall survived")
            no_coverage = _require_non_neg_int(overall["no_coverage"], "stryker overall no_coverage")
            total_mutants = detected + survived + no_coverage
            covered_mutants = detected + survived
            stryker_overall = _StrykerOverallFloor(
                detected=detected,
                total=total_mutants,
                total_percent=detected / total_mutants * 100.0 if total_mutants else 0.0,
                covered_percent=detected / covered_mutants * 100.0 if covered_mutants else 0.0,
            )
        files = stryker.get("files", {})
        if not isinstance(files, dict):
            raise ValueError("stryker files must be a JSON object")
        for file_name, values in files.items():
            if not isinstance(values, dict):
                raise ValueError("stryker file entry must be a JSON object")
            total_pct = _require_percent(values["total_percent"], f"stryker file '{file_name}' total_percent")
            covered_pct = _require_percent(values["covered_percent"], f"stryker file '{file_name}' covered_percent")
            stryker_files[str(file_name)] = (total_pct, covered_pct)
    return _MutationFloors(
        mutmut_targets=mutmut_targets,
        stryker_overall=stryker_overall,
        stryker_files=stryker_files,
    )


def _mutation_floor_regressions(base_text: str | None, current_text: str, relative: str) -> list[str]:
    try:
        current = _parse_mutation_floors(json.loads(current_text))
    except (ValueError, KeyError, TypeError) as exc:
        return [f"guard: mutation floors are unreadable in {relative}: {exc}"]
    if base_text is None:
        return []
    try:
        base = _parse_mutation_floors(json.loads(base_text))
    except (ValueError, KeyError, TypeError) as exc:
        return [f"guard: base mutation floors are unreadable for {relative}: {exc}"]
    failures: list[str] = []
    for name, base_target in base.mutmut_targets.items():
        cur_target = current.mutmut_targets.get(name)
        if cur_target is None:
            failures.append(
                f"guard: {relative} removes recorded floor for mutmut target '{name}'; "
                f"requires '{APPROVAL_LABEL}' label"
            )
            continue
        if cur_target.prefixes != base_target.prefixes:
            failures.append(
                f"guard: {relative} changes prefixes for mutmut target '{name}' from "
                f"{sorted(base_target.prefixes)} to {sorted(cur_target.prefixes)}; requires '{APPROVAL_LABEL}' label"
            )
        if cur_target.percent + 1e-9 < base_target.percent:
            failures.append(
                f"guard: {relative} lowers recorded floor for mutmut target '{name}' from "
                f"{base_target.percent:.2f}% to {cur_target.percent:.2f}%; requires '{APPROVAL_LABEL}' label"
            )
        if cur_target.detected < base_target.detected:
            failures.append(
                f"guard: {relative} lowers recorded detected count for mutmut target '{name}' from "
                f"{base_target.detected} to {cur_target.detected}; requires '{APPROVAL_LABEL}' label"
            )
        if cur_target.total < base_target.total:
            failures.append(
                f"guard: {relative} lowers recorded total count for mutmut target '{name}' from "
                f"{base_target.total} to {cur_target.total}; requires '{APPROVAL_LABEL}' label"
            )
    if base.stryker_overall is not None:
        cur_overall = current.stryker_overall
        if cur_overall is None:
            failures.append(
                f"guard: {relative} removes recorded floor for stryker overall; requires '{APPROVAL_LABEL}' label"
            )
        else:
            if cur_overall.total_percent + 1e-9 < base.stryker_overall.total_percent:
                failures.append(
                    f"guard: {relative} lowers recorded floor for stryker overall total from "
                    f"{base.stryker_overall.total_percent:.2f}% to {cur_overall.total_percent:.2f}%; "
                    f"requires '{APPROVAL_LABEL}' label"
                )
            if cur_overall.covered_percent + 1e-9 < base.stryker_overall.covered_percent:
                failures.append(
                    f"guard: {relative} lowers recorded floor for stryker overall covered from "
                    f"{base.stryker_overall.covered_percent:.2f}% to {cur_overall.covered_percent:.2f}%; "
                    f"requires '{APPROVAL_LABEL}' label"
                )
            if cur_overall.detected < base.stryker_overall.detected:
                failures.append(
                    f"guard: {relative} lowers recorded detected count for stryker overall from "
                    f"{base.stryker_overall.detected} to {cur_overall.detected}; requires '{APPROVAL_LABEL}' label"
                )
            if cur_overall.total < base.stryker_overall.total:
                failures.append(
                    f"guard: {relative} lowers recorded total count for stryker overall from "
                    f"{base.stryker_overall.total} to {cur_overall.total}; requires '{APPROVAL_LABEL}' label"
                )
    for file_name, (base_total_pct, base_cov_pct) in base.stryker_files.items():
        if file_name not in current.stryker_files:
            failures.append(
                f"guard: {relative} removes recorded floor for stryker file '{file_name}'; "
                f"requires '{APPROVAL_LABEL}' label"
            )
            continue
        cur_total_pct, cur_cov_pct = current.stryker_files[file_name]
        if cur_total_pct + 1e-9 < base_total_pct:
            failures.append(
                f"guard: {relative} lowers recorded floor for stryker file '{file_name}' total from "
                f"{base_total_pct:.2f}% to {cur_total_pct:.2f}%; requires '{APPROVAL_LABEL}' label"
            )
        if cur_cov_pct + 1e-9 < base_cov_pct:
            failures.append(
                f"guard: {relative} lowers recorded floor for stryker file '{file_name}' covered from "
                f"{base_cov_pct:.2f}% to {cur_cov_pct:.2f}%; requires '{APPROVAL_LABEL}' label"
            )
    return failures


def _extract_pyproject_mutmut(text: str, source: str) -> dict[str, Any] | None:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"invalid TOML in {source}: {exc}") from exc
    tool = data.get("tool")
    if tool is None:
        return None
    if not isinstance(tool, dict):
        raise ValueError(f"[tool] must be a table in {source}")
    mutmut = tool.get("mutmut")
    if mutmut is None:
        return None
    if not isinstance(mutmut, dict):
        raise ValueError(f"[tool.mutmut] must be a table in {source}")
    _optional_str_list(mutmut, "source_paths", "[tool.mutmut].source_paths")
    _optional_str_list(mutmut, "only_mutate", "[tool.mutmut].only_mutate")
    _optional_str_list(mutmut, "do_not_mutate", "[tool.mutmut].do_not_mutate")
    _optional_str_list(
        mutmut,
        "pytest_add_cli_args_test_selection",
        "[tool.mutmut].pytest_add_cli_args_test_selection",
    )
    if "mutate_only_covered_lines" in mutmut and not isinstance(mutmut["mutate_only_covered_lines"], bool):
        raise ValueError("[tool.mutmut].mutate_only_covered_lines must be a boolean")
    return mutmut


def _strict_config_equal(base_val: Any, cur_val: Any) -> bool:
    if type(base_val) is not type(cur_val):
        return False
    if isinstance(base_val, dict):
        return set(base_val) == set(cur_val) and all(_strict_config_equal(base_val[k], cur_val[k]) for k in base_val)
    if isinstance(base_val, list):
        return len(base_val) == len(cur_val) and all(
            _strict_config_equal(a, b) for a, b in zip(base_val, cur_val, strict=True)
        )
    return base_val == cur_val


_MUTMUT_ALLOWLIST_KEYS = frozenset({"source_paths", "only_mutate", "do_not_mutate", "mutate_only_covered_lines"})


def _pyproject_mutmut_regressions(base_text: str | None, current_text: str, relative: str) -> list[str]:
    try:
        current_mutmut = _extract_pyproject_mutmut(current_text, relative)
    except ValueError as exc:
        return [f"guard: {exc}"]
    if base_text is None:
        return []
    try:
        base_mutmut = _extract_pyproject_mutmut(base_text, f"{relative} at base revision")
    except ValueError as exc:
        return [f"guard: base {exc}"]
    if base_mutmut is None:
        return []
    if current_mutmut is None:
        return [f"guard: {relative} removes [tool.mutmut] section; requires '{APPROVAL_LABEL}' label"]

    failures: list[str] = []
    base_sp = set(_optional_str_list(base_mutmut, "source_paths", "[tool.mutmut].source_paths") or [])
    cur_sp = set(_optional_str_list(current_mutmut, "source_paths", "[tool.mutmut].source_paths") or [])
    removed_sp = sorted(base_sp - cur_sp)
    if removed_sp:
        failures.append(
            f"guard: {relative} removes [tool.mutmut].source_paths entries {removed_sp}; "
            f"requires '{APPROVAL_LABEL}' label"
        )

    base_om = _optional_str_list(base_mutmut, "only_mutate", "[tool.mutmut].only_mutate")
    cur_om = _optional_str_list(current_mutmut, "only_mutate", "[tool.mutmut].only_mutate")
    if base_om is None and cur_om is not None:
        failures.append(
            f"guard: {relative} adds [tool.mutmut].only_mutate restriction {cur_om}; requires '{APPROVAL_LABEL}' label"
        )
    elif base_om is not None and cur_om is not None:
        if base_om and not cur_om:
            failures.append(f"guard: {relative} empties [tool.mutmut].only_mutate; requires '{APPROVAL_LABEL}' label")
        else:
            removed_om = sorted(set(base_om) - set(cur_om))
            if removed_om:
                failures.append(
                    f"guard: {relative} removes [tool.mutmut].only_mutate entries {removed_om}; "
                    f"requires '{APPROVAL_LABEL}' label"
                )

    base_dnm = set(_optional_str_list(base_mutmut, "do_not_mutate", "[tool.mutmut].do_not_mutate") or [])
    cur_dnm = set(_optional_str_list(current_mutmut, "do_not_mutate", "[tool.mutmut].do_not_mutate") or [])
    added_dnm = sorted(cur_dnm - base_dnm)
    if added_dnm:
        failures.append(
            f"guard: {relative} adds [tool.mutmut].do_not_mutate entries {added_dnm}; requires '{APPROVAL_LABEL}' label"
        )

    base_cov = bool(base_mutmut.get("mutate_only_covered_lines", False))
    cur_cov = bool(current_mutmut.get("mutate_only_covered_lines", False))
    if cur_cov and not base_cov:
        failures.append(
            f"guard: {relative} enables [tool.mutmut].mutate_only_covered_lines; requires '{APPROVAL_LABEL}' label"
        )

    other_keys = sorted((set(base_mutmut) | set(current_mutmut)) - _MUTMUT_ALLOWLIST_KEYS)
    for key in other_keys:
        in_base = key in base_mutmut
        in_cur = key in current_mutmut
        if in_base != in_cur:
            action = "adds" if in_cur else "removes"
            failures.append(f"guard: {relative} {action} [tool.mutmut].{key}; requires '{APPROVAL_LABEL}' label")
        elif not _strict_config_equal(base_mutmut[key], current_mutmut[key]):
            failures.append(
                f"guard: {relative} modifies [tool.mutmut].{key} from "
                f"{base_mutmut[key]!r} to {current_mutmut[key]!r}; requires '{APPROVAL_LABEL}' label"
            )
    return failures


_JS_SIMPLE_ESCAPES = {
    "\\": "\\",
    '"': '"',
    "'": "'",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "b": "\b",
    "f": "\f",
}
_JS_PUNCT = frozenset("{}[]:,;")


def _tokenize_js_literal(text: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    i = 0
    length = len(text)
    while i < length:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "/" and i + 1 < length and text[i + 1] == "/":
            newline = text.find("\n", i + 2)
            i = length if newline == -1 else newline + 1
            continue
        if ch == "/" and i + 1 < length and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            if end == -1:
                raise ValueError("unterminated block comment")
            i = end + 2
            continue
        if ch in {'"', "'"}:
            quote = ch
            i += 1
            chars: list[str] = []
            while i < length and text[i] != quote:
                c = text[i]
                if c in {"\n", "\r"}:
                    raise ValueError("unterminated string literal")
                if c == "\\":
                    i += 1
                    if i >= length:
                        raise ValueError("unterminated escape sequence")
                    esc = text[i]
                    if esc in _JS_SIMPLE_ESCAPES:
                        chars.append(_JS_SIMPLE_ESCAPES[esc])
                        i += 1
                    elif esc == "u":
                        hex_digits = text[i + 1 : i + 5]
                        if len(hex_digits) != 4 or not all(d in "0123456789abcdefABCDEF" for d in hex_digits):
                            raise ValueError(f"invalid unicode escape '\\u{hex_digits}'")
                        chars.append(chr(int(hex_digits, 16)))
                        i += 5
                    else:
                        raise ValueError(f"unsupported string escape '\\{esc}'")
                else:
                    chars.append(c)
                    i += 1
            if i >= length or text[i] != quote:
                raise ValueError("unterminated string literal")
            i += 1
            tokens.append(("STRING", "".join(chars)))
            continue
        if ch in _JS_PUNCT:
            tokens.append((ch, ch))
            i += 1
            continue
        if ch.isdigit() or (ch == "-" and i + 1 < length and text[i + 1].isdigit()):
            start = i
            if ch == "-":
                i += 1
            while i < length and text[i].isdigit():
                i += 1
            if i < length and text[i] == ".":
                i += 1
                if i >= length or not text[i].isdigit():
                    raise ValueError(f"invalid number literal near '{text[start:i]}'")
                while i < length and text[i].isdigit():
                    i += 1
            if i < length and (text[i].isalnum() or text[i] in {"_", "$", "."}):
                raise ValueError(f"invalid number literal near '{text[start : i + 1]}'")
            tokens.append(("NUMBER", text[start:i]))
            continue
        if ch.isalpha() or ch in {"_", "$"}:
            start = i
            i += 1
            while i < length and (text[i].isalnum() or text[i] in {"_", "$"}):
                i += 1
            tokens.append(("IDENT", text[start:i]))
            continue
        raise ValueError(f"unsupported character {ch!r} in Stryker config")
    return tokens


def _parse_stryker_config(text: str) -> dict[str, Any]:
    tokens = _tokenize_js_literal(text)
    pos = 0

    def peek() -> tuple[str, str] | None:
        return tokens[pos] if pos < len(tokens) else None

    def consume(expected_kind: str | None = None, expected_val: str | None = None) -> tuple[str, str]:
        nonlocal pos
        if pos >= len(tokens):
            raise ValueError(f"unexpected end of Stryker config (expected {expected_val or expected_kind})")
        tok = tokens[pos]
        if expected_kind is not None and tok[0] != expected_kind:
            raise ValueError(f"expected {expected_kind}, got {tok[0]} ({tok[1]!r})")
        if expected_val is not None and tok[1] != expected_val:
            raise ValueError(f"expected {expected_val!r}, got {tok[1]!r}")
        pos += 1
        return tok

    def parse_object() -> dict[str, Any]:
        consume("{")
        obj: dict[str, Any] = {}
        while True:
            nxt = peek()
            if nxt is None:
                raise ValueError("unterminated object literal")
            if nxt[0] == "}":
                consume("}")
                return obj
            key_tok = consume()
            if key_tok[0] not in {"IDENT", "STRING"}:
                raise ValueError(f"expected object key, got {key_tok[0]} ({key_tok[1]!r})")
            key = key_tok[1]
            if key in obj:
                raise ValueError(f"duplicate object key {key!r}")
            consume(":")
            obj[key] = parse_value()
            sep = peek()
            if sep is None:
                raise ValueError("unterminated object literal")
            if sep[0] == ",":
                consume(",")
            elif sep[0] != "}":
                raise ValueError(f"expected ',' or '}}', got {sep[0]} ({sep[1]!r})")

    def parse_array() -> list[Any]:
        consume("[")
        arr: list[Any] = []
        while True:
            nxt = peek()
            if nxt is None:
                raise ValueError("unterminated array literal")
            if nxt[0] == "]":
                consume("]")
                return arr
            arr.append(parse_value())
            sep = peek()
            if sep is None:
                raise ValueError("unterminated array literal")
            if sep[0] == ",":
                consume(",")
            elif sep[0] != "]":
                raise ValueError(f"expected ',' or ']', got {sep[0]} ({sep[1]!r})")

    def parse_value() -> Any:
        tok = peek()
        if tok is None:
            raise ValueError("unexpected end of Stryker config while parsing value")
        kind, val = tok
        if kind == "{":
            return parse_object()
        if kind == "[":
            return parse_array()
        if kind == "STRING":
            consume()
            return val
        if kind == "NUMBER":
            consume()
            return float(val) if "." in val else int(val)
        if kind == "IDENT":
            if val == "true":
                consume()
                return True
            if val == "false":
                consume()
                return False
            if val == "null":
                consume()
                return None
        raise ValueError(f"unsupported expression token {kind}:{val!r}")

    consume("IDENT", "export")
    consume("IDENT", "default")
    config = parse_object()
    nxt = peek()
    if nxt is not None and nxt[0] == ";":
        consume(";")
    if peek() is not None:
        tok = peek()
        assert tok is not None
        raise ValueError(f"unexpected trailing token {tok[0]}:{tok[1]!r}")
    return config


def _validate_stryker_config(config: dict[str, Any], source: str) -> None:
    _require_non_empty_str_list(config.get("mutate"), f"{source} mutate")
    _optional_str_list(config, "ignorePatterns", f"{source} ignorePatterns")
    _optional_str_list(config, "reporters", f"{source} reporters")
    if "ignoreStatic" in config and not isinstance(config["ignoreStatic"], bool):
        raise ValueError(f"{source} ignoreStatic must be a boolean")
    mutator = config.get("mutator")
    if mutator is not None:
        if not isinstance(mutator, dict):
            raise ValueError(f"{source} mutator must be an object")
        _optional_str_list(mutator, "excludedMutations", f"{source} mutator.excludedMutations")
    vitest = config.get("vitest")
    if vitest is not None and not isinstance(vitest, dict):
        raise ValueError(f"{source} vitest must be an object")
    json_reporter = config.get("jsonReporter")
    if json_reporter is not None and not isinstance(json_reporter, dict):
        raise ValueError(f"{source} jsonReporter must be an object")


_STRYKER_ALLOWLIST_KEYS = frozenset({"mutate", "ignorePatterns", "mutator", "ignoreStatic", "reporters"})


def _stryker_config_regressions(base_text: str | None, current_text: str, relative: str) -> list[str]:
    try:
        current = _parse_stryker_config(current_text)
        _validate_stryker_config(current, relative)
    except ValueError as exc:
        return [f"guard: Stryker config is unreadable or unsupported in {relative}: {exc}"]
    if base_text is None:
        return []
    try:
        base = _parse_stryker_config(base_text)
        _validate_stryker_config(base, f"{relative} at base revision")
    except ValueError as exc:
        return [f"guard: base Stryker config is unreadable or unsupported for {relative}: {exc}"]

    failures: list[str] = []
    base_mutate = list(base["mutate"])
    cur_mutate = list(current["mutate"])
    base_pos = {g for g in base_mutate if not g.startswith("!")}
    cur_pos = {g for g in cur_mutate if not g.startswith("!")}
    base_neg = {g for g in base_mutate if g.startswith("!")}
    cur_neg = {g for g in cur_mutate if g.startswith("!")}
    removed_pos = sorted(base_pos - cur_pos)
    if removed_pos:
        failures.append(
            f"guard: {relative} removes positive mutate glob(s) {removed_pos}; requires '{APPROVAL_LABEL}' label"
        )
    added_neg = sorted(cur_neg - base_neg)
    if added_neg:
        failures.append(
            f"guard: {relative} adds mutate exclusion glob(s) {added_neg}; requires '{APPROVAL_LABEL}' label"
        )

    base_ignore = set(_optional_str_list(base, "ignorePatterns", "ignorePatterns") or [])
    cur_ignore = set(_optional_str_list(current, "ignorePatterns", "ignorePatterns") or [])
    added_ignore = sorted(cur_ignore - base_ignore)
    if added_ignore:
        failures.append(
            f"guard: {relative} adds ignorePatterns entries {added_ignore}; requires '{APPROVAL_LABEL}' label"
        )

    base_mutator = base.get("mutator") or {}
    cur_mutator = current.get("mutator") or {}
    base_excl = set(_optional_str_list(base_mutator, "excludedMutations", "mutator.excludedMutations") or [])
    cur_excl = set(_optional_str_list(cur_mutator, "excludedMutations", "mutator.excludedMutations") or [])
    added_excl = sorted(cur_excl - base_excl)
    if added_excl:
        failures.append(
            f"guard: {relative} adds mutator.excludedMutations entries {added_excl}; requires '{APPROVAL_LABEL}' label"
        )
    for key in sorted((set(base_mutator) | set(cur_mutator)) - {"excludedMutations"}):
        in_base = key in base_mutator
        in_cur = key in cur_mutator
        if in_base != in_cur:
            action = "adds" if in_cur else "removes"
            failures.append(f"guard: {relative} {action} mutator.{key}; requires '{APPROVAL_LABEL}' label")
        elif not _strict_config_equal(base_mutator[key], cur_mutator[key]):
            failures.append(
                f"guard: {relative} modifies mutator.{key} from {base_mutator[key]!r} to "
                f"{cur_mutator[key]!r}; requires '{APPROVAL_LABEL}' label"
            )

    if bool(current.get("ignoreStatic", False)) and not bool(base.get("ignoreStatic", False)):
        failures.append(f"guard: {relative} enables ignoreStatic; requires '{APPROVAL_LABEL}' label")

    base_reporters = _optional_str_list(base, "reporters", "reporters") or []
    cur_reporters = _optional_str_list(current, "reporters", "reporters") or []
    removed_reporters = sorted(set(base_reporters) - set(cur_reporters))
    if removed_reporters:
        failures.append(f"guard: {relative} removes reporter(s) {removed_reporters}; requires '{APPROVAL_LABEL}' label")

    other_keys = sorted((set(base) | set(current)) - _STRYKER_ALLOWLIST_KEYS)
    for key in other_keys:
        in_base = key in base
        in_cur = key in current
        if in_base != in_cur:
            action = "adds" if in_cur else "removes"
            failures.append(f"guard: {relative} {action} {key}; requires '{APPROVAL_LABEL}' label")
        elif not _strict_config_equal(base[key], current[key]):
            failures.append(
                f"guard: {relative} modifies {key} from {base[key]!r} to {current[key]!r}; "
                f"requires '{APPROVAL_LABEL}' label"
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
        elif relative == PYPROJECT_PATH:
            failures.extend(_pyproject_mutmut_regressions(base_text, current_text, relative))
        elif relative == STRYKER_CONFIG_PATH:
            failures.extend(_stryker_config_regressions(base_text, current_text, relative))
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
            print("guard: BASE_SHA is unset; skipping baseline and mutation guard regression comparison")
        else:
            failures.extend(_check_guarded_configs(root, base_sha, guarded_configs))

    if failures:
        for failure in failures:
            print(failure, file=sys.stderr)
        print(
            "guard: protected-layer, trace-baseline, mutation-floor, or mutation-config edits require a "
            "co-modified matching capability spec under openspec/specs/<cap>/ or "
            f"openspec/changes/<id>/specs/<cap>/, or the '{APPROVAL_LABEL}' PR label",
            file=sys.stderr,
        )
        return 1
    if protected:
        print(f"OK: protected changes match co-modified spec capabilities {sorted(changed_families)}")
    if guarded_configs:
        print("OK: guarded baseline, mutation floor, and mutation config changes do not weaken recorded gates")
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
