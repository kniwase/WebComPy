#!/usr/bin/env python3
"""OpenSpec Wave 0-8 verifiability & hygiene auditor for WebComPy (v0.0.20+).

Implements the 8 core checks + optional legacy terminology check (Check 9):
  1. delta_headers       : Zero leftover ADDED/MODIFIED/REMOVED/RENAMED headers
  2. requirement_ids     : Unique [REQ|TEST|INV-<DOMAIN>-<NNN>] IDs
  3. body_length         : Requirement prose body <= 500 chars (tables/code excluded)
  4. boundary_alignment  : `- **Boundary**:` metadata & matching Scenario prefix
  5. impl_leaks          : Zero private `_symbol` or source file path leaks in {cap}
  6. vague_words         : Zero prohibited vague/subjective/open-ended words
  7. testing_trace_1to1  : Strict 1-to-1 REQ <-> TEST mapping (excl. Docs/Demo)
  8. deterministic_tests : Zero wall-clock ms/seconds or line-coverage % in -testing
  9. legacy_terminology  : (opt-in via --check-legacy) Obsolete PyScript/MicroPython/remote-dom terms

Usage:
  python3 scripts/audit_specs.py                          # Baseline summary (Checks 1-8)
  python3 scripts/audit_specs.py --check-legacy           # Include Check 9 (legacy PyScript terms)
  python3 scripts/audit_specs.py --strict                 # Exit 1 on any issue
  python3 scripts/audit_specs.py --strict --checks 1      # Gate only Check 1 (Wave 0)
  python3 scripts/audit_specs.py --only router ts-runtime # Audit specific capabilities
  python3 scripts/audit_specs.py --show-samples 5         # Inspect samples
  python3 scripts/audit_specs.py --json                   # Machine-readable output
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass

# ---------------------------------------------------------------------------
# Compiled patterns
# ---------------------------------------------------------------------------

DELTA_HEADER_RE = re.compile(r"^#{2,4}\s+(?:ADDED|MODIFIED|REMOVED|RENAMED)\b.*$", re.M)
REQUIREMENTS_SECTION_RE = re.compile(r"^##\s+Requirements\b", re.M)
REQ_HEADER_RE = re.compile(r"^###\s+Requirement:\s*(.+)$", re.M)
SCEN_HEADER_RE = re.compile(r"^####\s+Scenario:\s*(.+)$", re.M)

ID_RE = re.compile(r"\[(REQ|TEST|INV)-([A-Z][A-Z0-9]{1,11})-(?:(FLOW)-)?(\d{3})\]")
BOUNDARY_RE = re.compile(r"^-\s+\*\*Boundary\*\*:\s*`(end-user|api|contract)`\s*$", re.M)
BOUNDARY_TO_PREFIX = {
    "end-user": "[EndUser]",
    "api": "[API]",
    "contract": "[Contract]",
}

INLINE_CODE_RE = re.compile(r"`([^`]+)`")
PRIVATE_IDENT_RE = re.compile(r"(?:^|(?<=[\s.(]))(_[a-zA-Z][a-zA-Z0-9_]*)(?!__)")

FILE_PATH_RE = re.compile(
    r"(?:packages/|webcompy/|webcompy_server/|webcompy_cli/|webcompy_testing/|"
    r"webcompy_data/|webcompy_data_server/|runtime/|src/|tests/)"
    r"[A-Za-z0-9_./-]+\.(?:py|ts|mjs|js|json|toml|html|css)"
)

VAGUE_EN_RE = re.compile(
    r"\b(appropriately|properly|gracefully|cleanly|seamlessly|efficiently|"
    r"quickly|intuitively|safely|sensible|reasonable|etc\.|and so on|"
    r"as needed|as appropriate)\b",
    re.I,
)
VAGUE_JA_RE = re.compile(
    r"(適切に|うまく|高速に|安全に|直感的に|クリーンに|疎結合に|保守しやすく|など|その他|随時|適宜)"
)

NONDET_TIME_RE = re.compile(
    r"\b(?:under|within|less than|<|<=)\s*\d+(?:\.\d+)?\s*(?:ms|msec|milliseconds?|s|sec|seconds?)\b",
    re.I,
)
COVERAGE_PCT_RE = re.compile(
    r"\b(?:line\s+coverage|code\s+coverage|test\s+coverage|coverage\s*(?:>=|>|of))\s*\d+(?:\.\d+)?%",
    re.I,
)

LEGACY_TERM_RE = re.compile(r"\b(pyscript|py-script|micropython|remote[-_ ]dom)\b", re.I)

# Lightweight Docs/Demo/Harness specs exempt from mandatory 1-to-1 -testing
DOCS_DEMO_PREFIXES = ("docs-", "demo-")
LIGHTWEIGHT_EXEMPT_CAPS = {
    "overview",
    "e2e-testing",
    "browser-test-harness",
    "browser-dualrun",
    "browser-probes",
}

# Capabilities ending in `-testing` that are standalone behavior/contract specs
TESTING_SUFFIX_EXCEPTIONS = {"e2e-testing"}

# Known benign tokens that start with `_` (HTML targets + public HTTP namespaces)
BENIGN_PRIVATE_TOKENS = {
    "_blank",
    "_self",
    "_parent",
    "_top",
    "_webcompy",
    "_webcompy-runtime",
    "_webcompy-ui",
    "_webcompy-worker",
    "_webcompy-rpc",
    "_webcompy-resource",
    "_webcompy-app-package",
    "_webcompy-assets",
    "_webcompy-test",
    "_demos",
}

# Specs that intentionally mention legacy runtime for compatibility/fallback
LEGACY_EXEMPT_CAPS = {"ts-runtime", "ts-runtime-testing"}


@dataclass
class Issue:
    check: int
    code: str
    cap: str
    line: int
    message: str
    sample: str = ""


def strip_fenced_code(text: str) -> str:
    """Replace fenced code block bodies with blank lines to preserve line numbers."""
    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            out.append("")
            continue
        out.append("" if in_fence else line)
    return "\n".join(out)


def strip_quoted_strings(line: str) -> str:
    """Remove inline code and double-quoted literals for vague-word checking."""
    line = re.sub(r"`[^`]*`", "", line)
    line = re.sub(r'"[^"]*"', "", line)
    return line


def spec_kind(cap: str) -> str:
    if cap.endswith("-testing") and cap not in TESTING_SUFFIX_EXCEPTIONS:
        return "testing"
    if cap.endswith("-invariants"):
        return "invariants"
    return "behavior"


def is_docs_or_demo(cap: str) -> bool:
    return cap.startswith(DOCS_DEMO_PREFIXES) or cap in LIGHTWEIGHT_EXEMPT_CAPS


def expand_only_caps(only_caps: set[str] | None) -> set[str] | None:
    """Include paired -testing / -invariants / base capability names for --only."""
    if not only_caps:
        return None
    expanded = set(only_caps)
    for cap in list(only_caps):
        kind = spec_kind(cap)
        if kind == "behavior":
            expanded.add(f"{cap}-testing")
            expanded.add(f"{cap}-invariants")
        elif kind == "testing":
            base = cap[: -len("-testing")]
            expanded.add(base)
            expanded.add(f"{base}-invariants")
        elif kind == "invariants":
            base = cap[: -len("-invariants")]
            expanded.add(base)
            expanded.add(f"{base}-testing")
    return expanded


def load_registered_domains(specs_root: str) -> set[str] | None:
    """Extract registered <DOMAIN> prefixes from SPEC_INDEX.md if present."""
    index_path = os.path.join(os.path.dirname(os.path.abspath(specs_root)), "SPEC_INDEX.md")
    if not os.path.exists(index_path):
        return None
    with open(index_path, encoding="utf-8") as fp:
        content = fp.read()
    marker = "## Domain ID Prefix Registry"
    if marker not in content:
        return None
    section = content[content.index(marker) :]
    return set(re.findall(r"`([A-Z][A-Z0-9]{1,11})`", section))


def requirements_start_line(text: str) -> int:
    """Return 1-indexed line number of `## Requirements`, or 1 if absent."""
    m = REQUIREMENTS_SECTION_RE.search(text)
    if not m:
        return 1
    return text[: m.start()].count("\n") + 1


def audit_all(
    specs_root: str,
    only_caps: set[str] | None = None,
    check_legacy: bool = False,
) -> tuple[list[Issue], dict]:
    only_caps = expand_only_caps(only_caps)
    registered_domains = load_registered_domains(specs_root)
    spec_paths = sorted(glob.glob(os.path.join(specs_root, "*", "spec.md")))
    issues: list[Issue] = []

    seen_ids: dict[str, list[tuple[str, int]]] = defaultdict(list)
    req_ids_by_cap: dict[str, set[str]] = defaultdict(set)
    test_ids_by_base: dict[str, set[str]] = defaultdict(set)
    behavior_caps: set[str] = set()

    total_reqs = 0
    total_scens = 0

    for path in spec_paths:
        cap = os.path.basename(os.path.dirname(path))
        if only_caps and cap not in only_caps:
            continue
        kind = spec_kind(cap)
        with open(path, encoding="utf-8") as fp:
            raw_text = fp.read()

        if kind == "behavior":
            behavior_caps.add(cap)

        no_code = strip_fenced_code(raw_text)
        lines = no_code.splitlines()
        req_start = requirements_start_line(no_code)

        # --- Check 1: Delta header leaks (entire file) ---
        for idx, line in enumerate(lines, 1):
            if DELTA_HEADER_RE.match(line):
                issues.append(Issue(1, "delta_header", cap, idx, "Leftover delta header in main spec", line.strip()))

        # --- Check 5: Internal implementation leaks (behavior specs, Requirements section only) ---
        if kind == "behavior":
            for idx, line in enumerate(lines, 1):
                if idx < req_start:
                    continue
                for cm in INLINE_CODE_RE.finditer(line):
                    span = cm.group(1)
                    if FILE_PATH_RE.search(span):
                        continue
                    for pm in PRIVATE_IDENT_RE.finditer(span):
                        sym = pm.group(1)
                        if sym in BENIGN_PRIVATE_TOKENS or sym.startswith("__"):
                            continue
                        issues.append(
                            Issue(
                                5,
                                "private_symbol",
                                cap,
                                idx,
                                f"Private symbol `{sym}` in behavior spec",
                                line.strip()[:120],
                            )
                        )
                for m in FILE_PATH_RE.finditer(line):
                    issues.append(
                        Issue(
                            5,
                            "file_path",
                            cap,
                            idx,
                            f"Source file path `{m.group(0)}` in behavior spec",
                            line.strip()[:120],
                        )
                    )

        # --- Check 6: Prohibited vague words (Requirements section only) ---
        for idx, line in enumerate(lines, 1):
            if idx < req_start:
                continue
            cleaned = strip_quoted_strings(line)
            for m in VAGUE_EN_RE.finditer(cleaned):
                issues.append(Issue(6, "vague_word", cap, idx, f"Vague word '{m.group(0)}'", line.strip()[:120]))
            for m in VAGUE_JA_RE.finditer(cleaned):
                issues.append(Issue(6, "vague_word", cap, idx, f"Vague word '{m.group(0)}'", line.strip()[:120]))

        # --- Check 8: Deterministic pass criteria in -testing ---
        if kind == "testing":
            for idx, line in enumerate(lines, 1):
                if idx < req_start:
                    continue
                if NONDET_TIME_RE.search(line):
                    issues.append(
                        Issue(
                            8,
                            "wall_clock_threshold",
                            cap,
                            idx,
                            "Environment-dependent timing threshold in -testing",
                            line.strip()[:120],
                        )
                    )
                if COVERAGE_PCT_RE.search(line):
                    issues.append(
                        Issue(
                            8, "coverage_pct", cap, idx, "Line/code coverage percentage in -testing", line.strip()[:120]
                        )
                    )

        # --- Check 9 (opt-in): Obsolete PyScript/MicroPython/remote-dom terms ---
        if check_legacy and cap not in LEGACY_EXEMPT_CAPS:
            for idx, line in enumerate(lines, 1):
                if idx < req_start:
                    continue
                for m in LEGACY_TERM_RE.finditer(line):
                    issues.append(
                        Issue(9, "legacy_term", cap, idx, f"Obsolete runtime term '{m.group(0)}'", line.strip()[:120])
                    )

        # --- Split into Requirement blocks for Checks 2, 3, 4, 7 ---
        req_positions = [
            (m.start(), m.group(1), no_code[: m.start()].count("\n") + 1) for m in REQ_HEADER_RE.finditer(no_code)
        ]
        total_reqs += len(req_positions)

        for i, (start_pos, title, line_no) in enumerate(req_positions):
            end_pos = req_positions[i + 1][0] if i + 1 < len(req_positions) else len(no_code)
            block = no_code[start_pos:end_pos]

            m_id = ID_RE.search(title)
            expected_prefix = {"behavior": "REQ", "testing": "TEST", "invariants": "INV"}[kind]
            if not m_id:
                issues.append(
                    Issue(2, "missing_id", cap, line_no, f"Missing [{expected_prefix}-<DOMAIN>-<NNN>] ID", title[:100])
                )
            else:
                full_id = m_id.group(0).strip("[]")
                id_type, domain, flow_tag, num = m_id.groups()
                seen_ids[full_id].append((cap, line_no))
                if id_type != expected_prefix:
                    issues.append(
                        Issue(
                            2,
                            "wrong_id_prefix",
                            cap,
                            line_no,
                            f"Expected {expected_prefix}-* in {kind} spec, got {full_id}",
                            title[:100],
                        )
                    )
                if registered_domains is not None and domain not in registered_domains:
                    issues.append(
                        Issue(
                            2,
                            "unregistered_domain_prefix",
                            cap,
                            line_no,
                            f"Domain prefix '{domain}' is not registered in SPEC_INDEX.md",
                            title[:100],
                        )
                    )
                if kind == "behavior" and not flow_tag:
                    req_ids_by_cap[cap].add(f"{domain}-{num}")
                elif kind == "testing" and not flow_tag:
                    base_cap = cap[: -len("-testing")]
                    test_ids_by_base[base_cap].add(f"{domain}-{num}")

            scen_match = SCEN_HEADER_RE.search(block)
            body_part = block[: scen_match.start()] if scen_match else block
            body_lines = body_part.splitlines()[1:]

            if kind == "behavior":
                prose_lines = []
                for bl in body_lines:
                    s = bl.strip()
                    if not s:
                        continue
                    if s.startswith("|") or re.match(r"^-\s+\*\*[A-Za-z-]+\*\*:", s):
                        continue
                    prose_lines.append(s)
                prose_len = len(" ".join(prose_lines))
                if prose_len > 500:
                    issues.append(
                        Issue(
                            3,
                            "body_over_500",
                            cap,
                            line_no,
                            f"Requirement prose body is {prose_len} chars (>500)",
                            title[:100],
                        )
                    )

            scens = list(SCEN_HEADER_RE.finditer(block))
            total_scens += len(scens)
            if kind == "behavior":
                m_bound = BOUNDARY_RE.search(body_part)
                if not m_bound:
                    issues.append(
                        Issue(
                            4,
                            "missing_boundary",
                            cap,
                            line_no,
                            "Missing `- **Boundary**: `end-user` | `api` | `contract``",
                            title[:100],
                        )
                    )
                    expected_scen_prefix = None
                else:
                    expected_scen_prefix = BOUNDARY_TO_PREFIX[m_bound.group(1)]

                for sm in scens:
                    stitle = sm.group(1).strip()
                    sline = line_no + block[: sm.start()].count("\n")
                    if expected_scen_prefix and not stitle.startswith(expected_scen_prefix):
                        issues.append(
                            Issue(
                                4,
                                "scenario_prefix_mismatch",
                                cap,
                                sline,
                                f"Scenario must start with {expected_scen_prefix}",
                                stitle[:100],
                            )
                        )
                    elif not expected_scen_prefix and not any(
                        stitle.startswith(p) for p in BOUNDARY_TO_PREFIX.values()
                    ):
                        issues.append(
                            Issue(
                                4,
                                "missing_scenario_prefix",
                                cap,
                                sline,
                                "Scenario missing [EndUser]/[API]/[Contract] prefix",
                                stitle[:100],
                            )
                        )

    for full_id, locs in seen_ids.items():
        if len(locs) > 1:
            for cap, line_no in locs:
                issues.append(
                    Issue(2, "duplicate_id", cap, line_no, f"Duplicate ID [{full_id}] across {len(locs)} locations")
                )

    for cap in sorted(behavior_caps):
        if is_docs_or_demo(cap):
            continue
        reqs = req_ids_by_cap.get(cap, set())
        tests = test_ids_by_base.get(cap, set())
        if not reqs:
            testing_path = os.path.join(specs_root, f"{cap}-testing", "spec.md")
            if not os.path.exists(testing_path):
                issues.append(Issue(7, "missing_testing_spec", cap, 1, f"Missing paired {cap}-testing/spec.md"))
        else:
            for r in sorted(reqs - tests):
                issues.append(
                    Issue(7, "unmatched_req", cap, 1, f"REQ-{r} has no matching TEST-{r} in {cap}-testing/spec.md")
                )
            for t in sorted(tests - reqs):
                issues.append(
                    Issue(7, "orphan_test", f"{cap}-testing", 1, f"TEST-{t} has no matching REQ-{t} in {cap}/spec.md")
                )

    summary = {
        "specs_scanned": len(
            [p for p in spec_paths if not only_caps or os.path.basename(os.path.dirname(p)) in only_caps]
        ),
        "total_reqs": total_reqs,
        "total_scens": total_scens,
        "by_check": dict(sorted(Counter(i.check for i in issues).items())),
        "by_code": dict(sorted(Counter(i.code for i in issues).items())),
        "total_issues": len(issues),
    }
    return issues, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit WebComPy OpenSpec files (Wave 0-8, v0.0.20+).")
    parser.add_argument("--specs-root", default="openspec/specs", help="Path to openspec/specs")
    parser.add_argument("--only", nargs="*", help="Only audit specific capability names")
    parser.add_argument("--checks", nargs="*", type=int, help="Filter to specific check numbers (1-9)")
    parser.add_argument(
        "--check-legacy", action="store_true", help="Enable Check 9 (obsolete PyScript/MicroPython terms)"
    )
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any matching issue is found")
    parser.add_argument("--show-samples", type=int, default=0, help="Print N sample issues per check code")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    only_caps = set(args.only) if args.only else None
    enable_legacy = args.check_legacy or (args.checks is not None and 9 in args.checks)
    issues, summary = audit_all(args.specs_root, only_caps=only_caps, check_legacy=enable_legacy)

    if args.checks:
        allowed = set(args.checks)
        issues = [i for i in issues if i.check in allowed]
        summary["by_check"] = dict(sorted(Counter(i.check for i in issues).items()))
        summary["by_code"] = dict(sorted(Counter(i.code for i in issues).items()))
        summary["total_issues"] = len(issues)

    if args.as_json:
        print(json.dumps({"summary": summary, "issues": [asdict(i) for i in issues]}, indent=2, ensure_ascii=False))
    else:
        print(
            f"Scanned {summary['specs_scanned']} specs ({summary['total_reqs']} reqs, {summary['total_scens']} scenarios)"
        )
        print(f"Total issues: {summary['total_issues']}")
        print("\nBy Check:")
        labels = {
            1: "Delta header leaks",
            2: "Requirement ID format/dup",
            3: "Prose body > 500 chars",
            4: "Boundary & Scenario prefix",
            5: "Impl leaks (private/path)",
            6: "Prohibited vague words",
            7: "1-to-1 REQ<->TEST trace",
            8: "Non-deterministic -testing",
            9: "Obsolete runtime terms",
        }
        max_k = 9 if enable_legacy else 8
        for k in range(1, max_k + 1):
            if args.checks and k not in args.checks:
                continue
            print(f"  Check {k} ({labels[k]:28s}): {summary['by_check'].get(k, 0):5d}")
        print("\nBy Code:")
        for code, cnt in summary["by_code"].items():
            print(f"  {code:28s}: {cnt:5d}")

        if args.show_samples > 0:
            print(f"\nSamples (up to {args.show_samples} per code):")
            grouped: dict[str, list[Issue]] = defaultdict(list)
            for i in issues:
                grouped[i.code].append(i)
            for code in sorted(grouped):
                print(f"\n  [{code}] ({len(grouped[code])} total)")
                for item in grouped[code][: args.show_samples]:
                    print(f"    - {item.cap}:L{item.line}: {item.message} | {item.sample}")

    return 1 if (args.strict and issues) else 0


if __name__ == "__main__":
    sys.exit(main())
