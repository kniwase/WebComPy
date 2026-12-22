# Proposal: Wave 7 (Batch 7A): Refresh CLI, Inspect, Prebuild, Lockfile, and Loading Screen Specs

- **Change ID**: `docs-wave7-cli-inspect-prebuild`
- **Wave / PR**: `wave-7` (PR 7-1)
- **Affected Behavior Boundaries**: `api`, `end-user`, `contract`

## Why

CLI, inspection subcommands, prebuild/lockfile, and active `loading-screen` specs still carry legacy PyScript wording and split `inspect` behavior across `inspect-cli` and `inspect-pyexec`.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `cli` | 813 / 51 / 126 | 0 | 0 | 0 | 0 | Refresh (`REQ-CLI-*`, `api`) + `cli-testing` |
| `inspect-cli` | 185 / 11 / 27 | 0 | 0 | 0 | 0 | Refresh (`REQ-INSPECT-*`, `api`) + `inspect-cli-testing` (absorb `inspect-pyexec`) |
| `inspect-pyexec` | 31 / 1 / 5 | 0 | 0 | 0 | 0 | Merge into `inspect-cli` & Retire |
| `prebuild` | 156 / 7 / 24 | 0 | 0 | 0 | 0 | Refresh (`REQ-PREBUILD-*`, `api`/`contract`) + `prebuild-testing` |
| `lockfile` | 388 / 21 / 68 | 0 | 0 | 0 | 0 | Refresh (`REQ-LOCK-*`, `api`/`contract`) + `lockfile-testing` |
| `loading-screen` | 220 / 12 / 34 | 0 | 0 | 0 | 0 | Refresh (`REQ-LOADING-*`, `end-user`/`api`) + `loading-screen-testing` |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
