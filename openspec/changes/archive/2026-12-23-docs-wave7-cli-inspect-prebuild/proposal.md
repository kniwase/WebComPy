# Proposal: Wave 7 (Batch 7A): Refresh CLI, Inspect, Prebuild, Lockfile, and Loading Screen Specs

- **Change ID**: `docs-wave7-cli-inspect-prebuild`
- **Wave / PR**: `wave-7` (PR 7-1)
- **Affected Behavior Boundaries**: `api`, `end-user`, `contract`

## Why

CLI, inspection subcommands, prebuild/lockfile, and active `loading-screen` specs carry 29 `>500`-char requirements, 21 impl leaks, 7 vague words, and 20 legacy PyScript references, and split `inspect` behavior across `inspect-cli` and `inspect-pyexec`.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `cli` | 813 / 51 / 126 | 16 | 13 | 4 | 11 | Refresh (`REQ-CLI-*`, `api`/`contract`) + `cli-testing` |
| `inspect-cli` | 185 / 11 / 27 | 5 | 0 | 1 | 0 | Refresh (`REQ-INSPECT-*`, `api`/`contract`) + `inspect-cli-testing` (absorb `inspect-pyexec`, preserving `PyExec Harness Confinement`) |
| `inspect-pyexec` | 31 / 1 / 5 | 1 | 1 | 0 | 5 | Merge into `inspect-cli` & Retire (repointing `PyExec Harness Confinement` invariant & `AGENTS.md` to `inspect-cli/spec.md`) |
| `prebuild` | 156 / 7 / 24 | 4 | 6 | 1 | 0 | Refresh (`REQ-PREBUILD-*`, `api`/`contract`) + `prebuild-testing` |
| `lockfile` | 388 / 21 / 68 | 0 | 1 | 0 | 3 | Refresh (`REQ-LOCK-*`, `api`/`contract`) + `lockfile-testing` |
| `loading-screen` | 220 / 12 / 34 | 3 | 0 | 1 | 1 | Refresh (`REQ-LOADING-*`, `end-user`/`api`) + `loading-screen-testing` |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only cli cli-testing inspect-cli inspect-cli-testing prebuild prebuild-testing lockfile lockfile-testing loading-screen loading-screen-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Run `python3 scripts/check-doc-spec-refs.py` and `python3 scripts/check_llms_docs.py` after retiring `inspect-pyexec` and repointing `PyExec Harness Confinement` and `AGENTS.md:93` to `inspect-cli/spec.md`.
