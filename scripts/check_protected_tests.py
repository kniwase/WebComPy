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
  test-local helpers defined in the same file.
- ``.assert_called*`` mock assertions.

TypeScript (line-based):

- ``.skip(`` / ``.todo(``, ``@ts-ignore``, ``@ts-expect-error``.

Usage:
    python3 scripts/check_protected_tests.py            # anti-tamper scan
    python3 scripts/check_protected_tests.py --trace    # TEST-id traceability
    python3 scripts/check_protected_tests.py --guard    # protected-edit guard

``--trace`` verifies 1-to-1 traceability: every ``TEST-<DOMAIN>-<NNN>`` id in
``openspec/specs/*-testing/spec.md`` files is a valid marker target, every
acceptance test carries exactly one primary ``@pytest.mark.spec("TEST-...")``
marker (browser/e2e markers are validated when present but untagged tests are
only counted there for now), and every runtime ``it``/``test`` case carries a
``[TEST-...]`` title tag or ``// @spec TEST-...`` comment. Orphan, malformed,
duplicate-distinct, or missing-required markers fail. Spec ids without any
marker are reported per tier/domain as coverage information, not failures:
tier-2 (``tests/browser/``) and tier-1 (``e2e/``) ids are traced in their own
tiers in later work.

``--guard`` reads changed file paths from stdin (one per line) and the
comma-joined PR label names from the ``PROTECTION_LABELS`` environment
variable. It fails when protected-layer files changed without any
``openspec/specs/`` co-change and without the
``approved-protected-test-edit`` label.
"""

from __future__ import annotations

import argparse
import ast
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
TS_PROTECTED_DIR = "runtime/tests"
PROTECTED_PREFIXES = ("tests/acceptance/", "tests/invariants/", "runtime/tests/")
APPROVAL_LABEL = "approved-protected-test-edit"

TEST_ID_RE = re.compile(r"^TEST-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d+$")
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
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if _is_private(node.name):
                names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                for sub in ast.walk(target):
                    if isinstance(sub, ast.Name) and _is_private(sub.id):
                        names.add(sub.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and _is_private(node.target.id):
            names.add(node.target.id)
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


def _check_python_file(path: Path, display: str) -> list[str]:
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
            for alias in node.names:
                segments = alias.name.split(".")
                if segments[0] in FRAMEWORK_PACKAGES and any(_is_private(segment) for segment in segments):
                    findings.append(
                        f"{display}:{node.lineno}: private import of '{alias.name}' from a framework package"
                    )
        elif isinstance(node, ast.ImportFrom):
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
        findings.extend(_check_python_file(path, str(path.relative_to(root))))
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


def _spec_ids(root: Path) -> set[str]:
    ids: set[str] = set()
    specs_dir = root / "openspec" / "specs"
    if specs_dir.is_dir():
        for path in sorted(specs_dir.glob("*-testing/spec.md")):
            for match in re.finditer(r"\[(TEST-[A-Za-z0-9-]+)\]", path.read_text(encoding="utf-8")):
                ids.add(match.group(1))
    return ids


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
                        failures.append(f"{display}:{node.lineno}: acceptance test '{node.name}' has no spec marker")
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


def run_trace(root: Path) -> int:
    failures: list[str] = []
    spec_ids = _spec_ids(root)
    for spec_id in sorted(spec_ids):
        if not TEST_ID_RE.match(spec_id):
            failures.append(f"openspec/specs: malformed spec TEST id '{spec_id}'")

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
                    if not TEST_ID_RE.match(marker):
                        failures.append(f"{display}: malformed spec marker '{marker}'")
                    elif marker not in spec_ids:
                        failures.append(f"{display}: orphan spec marker '{marker}' not in any *-testing spec")
                ids.update(file_ids)
                tagged += file_tagged
                untagged += file_untagged
        tiers[name] = {"ids": ids, "tagged": tagged, "untagged": untagged}

    record_python_tier("acceptance", "tests/acceptance", required=True)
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
                if not TEST_ID_RE.match(marker):
                    failures.append(f"{display}: malformed spec marker '{marker}'")
                elif marker not in spec_ids:
                    failures.append(f"{display}: orphan spec marker '{marker}' not in any *-testing spec")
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
            f"{name}: {len(ids)} distinct TEST ids ({info['tagged']} tagged tests, {info['untagged']} untagged tests)"
        )

    uncovered = spec_ids - covered
    by_domain: Counter[str] = Counter()
    for spec_id in uncovered:
        parts = spec_id.split("-")
        domain = parts[1] if len(parts) > 1 else "?"
        if len(parts) > 2 and parts[2] == "FLOW":
            domain = parts[1]
        by_domain[domain] += 1
    print(f"spec TEST ids total: {len(spec_ids)}")
    print(f"uncovered spec TEST ids: {len(uncovered)} (reported, not a failure)")
    for domain, count in by_domain.most_common():
        print(f"  uncovered {domain}: {count}")

    for failure in failures:
        print(failure, file=sys.stderr)
    if failures:
        print(f"\n{len(failures)} traceability failure(s) found.", file=sys.stderr)
        return 1
    print("OK: traceability markers are well-formed and resolvable")
    return 0


def run_guard() -> int:
    changed = [line.strip() for line in sys.stdin.read().splitlines() if line.strip()]
    protected = [path for path in changed if path.startswith(PROTECTED_PREFIXES)]
    if not protected:
        print("OK: no protected-layer changes")
        return 0
    if any(path.startswith("openspec/specs/") for path in changed):
        print("OK: protected changes co-occur with openspec/specs/ changes")
        return 0
    labels = {label.strip() for label in os.environ.get("PROTECTION_LABELS", "").split(",") if label.strip()}
    if APPROVAL_LABEL in labels:
        print(f"OK: protected changes approved by label '{APPROVAL_LABEL}'")
        return 0
    for path in protected:
        print(f"guard: protected file changed without approval: {path}", file=sys.stderr)
    print(
        f"guard: protected-layer edits require a co-modified openspec/specs/ file or the '{APPROVAL_LABEL}' PR label",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--trace", action="store_true", help="run TEST-id traceability verification instead")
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
    if args.trace:
        return run_trace(REPO_ROOT)
    return run_anti_tamper(REPO_ROOT)


if __name__ == "__main__":
    sys.exit(main())
