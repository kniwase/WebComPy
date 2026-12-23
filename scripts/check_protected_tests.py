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
protected files require the label.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
import tokenize
from collections import Counter
from pathlib import Path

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
TRACE_BASELINE_REL = Path("tests/.trace-baseline.json")

TEST_ID_RE = re.compile(r"^TEST-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d+$")
INV_ID_RE = re.compile(r"^INV-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d+$")
SPEC_ID_IN_TEXT_RE = re.compile(r"(?:TEST|INV)-[A-Za-z0-9-]+")
TEST_ID_IN_TEXT_RE = re.compile(r"TEST-[A-Za-z0-9-]+")
TYPE_IGNORE_RE = re.compile(r"#\s*type:\s*ignore\b")
TS_FORBIDDEN_RES = (
    (re.compile(r"\.(?:skip|todo)\s*\("), "skipped/todo test case"),
    (re.compile(r"\.(?:only)\s*\("), "focused (.only) test case"),
    (re.compile(r"@ts-ignore\b"), "@ts-ignore directive"),
    (re.compile(r"@ts-expect-error\b"), "@ts-expect-error directive"),
)
TS_CASE_RE = re.compile(
    r"""(?<![\w.])
    (?:it|test)
    (?:\.(?:only|each|skip|todo))?\s*\(\s*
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


def _pytest_aliases(tree: ast.Module) -> set[str]:
    """Local names bound to the pytest module or its mark/skip members."""
    aliases = {"pytest"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "pytest":
                    aliases.add(alias.asname or "pytest")
        elif isinstance(node, ast.ImportFrom) and node.module == "pytest" and node.level == 0:
            for alias in node.names:
                if alias.name in {"skip", "skipif", "xfail", "mark"}:
                    aliases.add(alias.asname or alias.name)
    return aliases


def _is_pytest_skip_dotted(dotted: str, aliases: set[str]) -> bool:
    if not dotted:
        return False
    parts = dotted.split(".")
    if parts[0] not in aliases:
        return False
    tail = parts[1:]
    if tail in (["skip"], ["xfail"]):
        return True
    if len(tail) == 2 and tail[0] == "mark" and tail[1] in {"skip", "skipif", "xfail"}:
        return True
    return parts[0] == "mark" and len(tail) == 1 and tail[0] in {"skip", "skipif", "xfail"}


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
    pytest_aliases = _pytest_aliases(tree)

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
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("assert_called"):
                findings.append(f"{display}:{node.lineno}: forbidden '.{node.attr}' mock assertion")
            elif _is_private(node.attr):
                root_name = _root_name(node.value)
                if root_name not in {"self", "cls"} and root_name not in local_privates:
                    findings.append(
                        f"{display}:{node.lineno}: private attribute access '.{node.attr}' on '{root_name or '?'}'"
                    )
        elif isinstance(node, ast.Call):
            dotted = _dotted(node.func)
            parts = dotted.split(".")
            is_direct_skip = dotted in {"skip", "xfail"} and dotted in pytest_aliases
            is_module_skip = len(parts) == 2 and parts[0] in pytest_aliases and parts[1] in {"skip", "xfail"}
            if is_direct_skip or is_module_skip or _is_pytest_skip_dotted(dotted, pytest_aliases):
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
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for decorator in node.decorator_list:
                target = decorator.func if isinstance(decorator, ast.Call) else decorator
                dotted = _dotted(target)
                is_bare_skip = dotted in {"skip", "skipif", "xfail"} and dotted in pytest_aliases
                if is_bare_skip or _is_pytest_skip_dotted(dotted, pytest_aliases):
                    findings.append(f"{display}:{decorator.lineno}: forbidden skip/xfail decorator '{dotted}'")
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


def _load_trace_baseline(root: Path) -> set[str]:
    path = _trace_baseline_path(root)
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    uncovered = data.get("uncovered", [])
    if not isinstance(uncovered, list) or not all(isinstance(item, str) for item in uncovered):
        raise ValueError(f"Invalid trace baseline format in {path}")
    return set(uncovered)


def _write_trace_baseline(root: Path, uncovered: set[str]) -> Path:
    path = _trace_baseline_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"uncovered": sorted(uncovered)}, indent=2) + "\n", encoding="utf-8")
    return path


def _spec_marker_id(decorator: ast.AST, aliases: set[str]) -> str | None:
    if not isinstance(decorator, ast.Call):
        return None
    dotted = _dotted(decorator.func)
    parts = dotted.split(".")
    if len(parts) < 2 or parts[-1] != "spec" or "mark" not in parts[:-1]:
        return None
    if parts[0] not in aliases and parts[0] != "pytest":
        return None
    if not decorator.args or not isinstance(decorator.args[0], ast.Constant):
        return None
    value = decorator.args[0].value
    return value if isinstance(value, str) else None


def _module_pytestmark_spec(tree: ast.Module, aliases: set[str]) -> str | None:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "pytestmark" for target in node.targets
        ):
            values = node.value.elts if isinstance(node.value, (ast.List, ast.Tuple)) else [node.value]
            for value in values:
                marker = _spec_marker_id(value, aliases)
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
    aliases = _pytest_aliases(tree)
    module_marker = _module_pytestmark_spec(tree, aliases)
    if module_marker is not None:
        marker_ids.add(module_marker)

    def visit(node: ast.AST, inherited: list[str]) -> None:
        nonlocal tagged, untagged
        if isinstance(node, ast.ClassDef):
            class_ids = [
                marker
                for decorator in node.decorator_list
                if (marker := _spec_marker_id(decorator, aliases)) is not None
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
                if (marker := _spec_marker_id(decorator, aliases)) is not None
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


def run_guard(root: Path = REPO_ROOT) -> int:
    changed = [line.strip() for line in sys.stdin.read().splitlines() if line.strip()]
    protected = [path for path in changed if path.startswith(PROTECTED_PREFIXES)]
    if not protected:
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

    if failures:
        for failure in failures:
            print(failure, file=sys.stderr)
        print(
            "guard: protected-layer edits require a co-modified matching capability spec under "
            f"openspec/specs/<cap>/ or openspec/changes/<id>/specs/<cap>/, or the '{APPROVAL_LABEL}' PR label",
            file=sys.stderr,
        )
        return 1
    print(f"OK: protected changes match co-modified spec capabilities {sorted(changed_families)}")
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
