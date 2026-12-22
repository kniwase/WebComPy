# Proposal: Wave 5 (Batch 5A): Refresh SSG/SSR, Hydration Data Transfer, Transfer Codec, and Payload Compression

- **Change ID**: `docs-wave5-ssr-ssg-hydration`
- **Wave / PR**: `wave-5` (PR 5-1)
- **Affected Behavior Boundaries**: `contract`, `api`, `end-user`

## Why

SSR/SSG rendering and binary/JSON hydration transfer (`transfer-codec`, `hydration-data-transfer`, `payload-compression`) are `tier-3` cross-runtime contracts where corruption or mismatch breaks hydration; their specs need strict round-trip error contracts and 1-to-1 `-testing` specs.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `ssg-via-ssr` | 270 / 16 / 38 | 0 | 0 | 0 | 0 | Refresh (`REQ-SSG-*`, `api`/`contract`) + `ssg-via-ssr-testing` |
| `hydration-data-transfer` | 404 / 19 / 56 | 0 | 0 | 0 | 0 | Refresh (`REQ-HYDRATE-*`, `contract`, `tier-3`) + `hydration-data-transfer-testing` |
| `transfer-codec` | 128 / 6 / 20 | 0 | 0 | 0 | 0 | Refresh (`REQ-CODEC-*`, `contract`, `tier-3`) + `transfer-codec-testing` |
| `payload-compression` | 87 / 5 / 11 | 0 | 0 | 0 | 0 | Refresh (`REQ-COMPRESS-*`, `contract`) + `payload-compression-testing` |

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
