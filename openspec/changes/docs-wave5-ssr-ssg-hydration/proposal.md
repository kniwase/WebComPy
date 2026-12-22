# Proposal: Wave 5 (Batch 5A): Refresh SSG/SSR, Hydration Data Transfer, Transfer Codec, and Payload Compression

- **Change ID**: `docs-wave5-ssr-ssg-hydration`
- **Wave / PR**: `wave-5` (PR 5-1)
- **Affected Behavior Boundaries**: `contract`, `api`

## Why

SSR/SSG rendering and binary/JSON hydration transfer (`transfer-codec`, `hydration-data-transfer`, `payload-compression`) are `tier-3` cross-runtime contracts where corruption or mismatch breaks hydration; their specs carry 55 private symbol leaks, 17 `>500`-char requirements, 4 legacy PyScript refs, a missing `WHEN/GIVEN` step in `ssg-via-ssr`, and stale `feat/*` references, requiring strict round-trip error contracts and 1-to-1 `-testing` specs.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `ssg-via-ssr` | 270 / 16 / 38 | 6 | 22 | 1 | 0 | Refresh (`REQ-SSG-*`, `api`/`contract`) + `ssg-via-ssr-testing` (fix missing `WHEN/GIVEN` scenario step & strip stale `feat/*` refs) |
| `hydration-data-transfer` | 404 / 19 / 56 | 7 | 31 | 0 | 2 | Refresh (`REQ-HYDRATE-*`, `contract`, `tier-3`) + `hydration-data-transfer-testing` |
| `transfer-codec` | 128 / 6 / 20 | 2 | 1 | 0 | 1 | Refresh (`REQ-CODEC-*`, `contract`, `tier-3`) + `transfer-codec-testing` |
| `payload-compression` | 87 / 5 / 11 | 2 | 1 | 0 | 1 | Refresh (`REQ-COMPRESS-*`, `contract`) + `payload-compression-testing` |

## Known Issues Addressed

`hydration-data-transfer` relies on the `_app_instance` module-level fallback (`packages/webcompy/src/webcompy/components/_component.py:36`, managed by `app/_render_context.py`) during `app.run()` hydration; this change documents verified current behavior only without altering code.

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only ssg-via-ssr ssg-via-ssr-testing hydration-data-transfer hydration-data-transfer-testing transfer-codec transfer-codec-testing payload-compression payload-compression-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized and verify via `python3 scripts/check-doc-spec-refs.py`.
