# Proposal: Wave 1 (Batch 1A): Convert Governance Specs to -invariants and Retire Obsolete/Duplicate Specs

- **Change ID**: `docs-wave1-governance-invariants`
- **Wave / PR**: `wave-1` (PR 1-1)
- **Affected Behavior Boundaries**: `contract (invariants only)`

## Why

Governance and structural policy specs currently live alongside behavioral specs without clear separation, triggering false positives for missing 1-to-1 `-testing` specs and mixing historical notes or non-falsifiable prose into normative requirements. Separating permanent structural invariants (`-invariants`) and retiring superseded or duplicate specs establishes a clean baseline before refreshing behavioral specs in Waves 2-7.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `architecture` | 199 / 14 / 29 | 1 | 20 | 0 | 0 | Convert → `architecture-invariants` (`INV-ARCH-*`) |
| `package-topology` | 119 / 9 / 16 | 1 | 1 | 1 | 1 | Convert → `package-topology-invariants` (`INV-PKGTOP-*`) & strip vague/legacy terms |
| `meta-package-extras` | 61 / 6 / 6 | 0 | 0 | 0 | 0 | Merge into `package-topology-invariants` & Retire |
| `internal-naming` | 36 / 2 / 5 | 1 | 9 | 0 | 0 | Retire (move 1-line `_` rule to `architecture-invariants` / `AGENTS.md`) |
| `api-docstrings` | 91 / 6 / 12 | 3 | 0 | 0 | 0 | Convert → `api-docstrings-invariants` (`INV-DOCSTR-*`) |
| `css-architecture` | 91 / 7 / 10 | 2 | 2 | 0 | 0 | Convert → `css-architecture-invariants` (`INV-CSSARCH-*`) & fix `Purpose: TBD` |
| `release-process` | 140 / 7 / 21 | 3 | 7 | 0 | 0 | Convert → `release-process-invariants` (`INV-RELEASE-*`) |
| `doc-spec-references` | 106 / 6 / 17 | 2 | 0 | 0 | 11 | Convert → `doc-spec-references-invariants` (`INV-DOCREF-*`) & strip 11 legacy PyScript refs |
| `overview` | 74 / 7 / 8 | 0 | 0 | 0 | 0 | Retire (non-falsifiable vision prose belongs in `README.md`; retire `No Overview Gap List` invariant) |

> **Note**: `config-separation` remains active through Wave 1A and is absorbed and retired in Wave 2A (`docs-wave2-app-config-lifecycle`) so `WorkerBuildConfig` and `WebComPyBuildConfig.allow_secret_like_files` rules remain governed without an unprotected gap.

## Known Issues Addressed

None directly addressed (spec-refresh only; architectural constraints formalized as invariants).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only architecture-invariants package-topology-invariants api-docstrings-invariants css-architecture-invariants release-process-invariants doc-spec-references-invariants --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Run `python3 scripts/check-doc-spec-refs.py` and `python3 scripts/check_llms_docs.py` after updating all universal doc, CI workflow, and cross-spec references.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
