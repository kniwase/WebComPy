# Proposal: Wave 1 (Batch 1A): Convert Governance Specs to -invariants and Retire Obsolete/Duplicate Specs

- **Change ID**: `docs-wave1-governance-invariants`
- **Wave / PR**: `wave-1` (PR 1-1)
- **Affected Behavior Boundaries**: `contract (invariants only)`

## Why

Governance and structural policy specs currently live alongside behavioral specs without clear separation, triggering false positives for missing 1-to-1 `-testing` specs and mixing historical notes or non-falsifiable prose into normative requirements. Separating permanent structural invariants (`-invariants`) and retiring superseded or duplicate specs establishes a clean baseline before refreshing behavioral specs in Waves 2-7.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `architecture` | 199 / 14 / 29 | 0 | 0 | 0 | 0 | Convert → `architecture-invariants` (`INV-ARCH-*`) |
| `package-topology` | 119 / 9 / 16 | 0 | 0 | 0 | 0 | Convert → `package-topology-invariants` (`INV-PKGTOP-*`) |
| `meta-package-extras` | 61 / 6 / 6 | 0 | 0 | 0 | 0 | Merge into `package-topology-invariants` & Retire |
| `internal-naming` | 36 / 2 / 5 | 0 | 0 | 0 | 0 | Retire (move 1-line `_` rule to `architecture-invariants` / `AGENTS.md`) |
| `api-docstrings` | 91 / 6 / 12 | 0 | 0 | 0 | 0 | Convert → `api-docstrings-invariants` (`INV-DOCSTR-*`) |
| `css-architecture` | 91 / 7 / 10 | 0 | 0 | 0 | 0 | Convert → `css-architecture-invariants` (`INV-CSS-*`) & fix `Purpose: TBD` |
| `config-separation` | 196 / 9 / 31 | 0 | 0 | 0 | 0 | Merge rules into `architecture-invariants` / Wave 2A & Retire |
| `release-process` | 140 / 7 / 21 | 0 | 0 | 0 | 0 | Convert → `release-process-invariants` (`INV-RELEASE-*`) |
| `doc-spec-references` | 106 / 6 / 17 | 0 | 0 | 0 | 0 | Convert → `doc-spec-references-invariants` (`INV-DOCREF-*`) & strip 11 legacy PyScript refs |
| `overview` | 74 / 7 / 8 | 0 | 0 | 0 | 0 | Retire (non-falsifiable vision prose belongs in `README.md`) |

## Known Issues Addressed

None directly addressed (spec-refresh only; architectural constraints formalized as invariants).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
