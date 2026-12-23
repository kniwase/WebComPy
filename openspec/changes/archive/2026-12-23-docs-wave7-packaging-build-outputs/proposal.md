# Proposal: Wave 7 (Batch 7B): Refresh Dependency Resolver, PackageKind, Local Cache, Wheel Builder, PWA, and Single-File HTML

- **Change ID**: `docs-wave7-packaging-build-outputs`
- **Wave / PR**: `wave-7` (PR 7-2)
- **Affected Behavior Boundaries**: `api`, `contract`, `end-user`

## Why

Build-output and packaging specs—including `package-kind` and `project-local-cache` reclassified from Wave 1 and `single-file-html-output` added in `v0.0.20`—carry 11 `>500`-char requirements, 12 leaks, 5 vague words, and 16 legacy PyScript references (`{pyscript_version}`, `core.js`/`core.css`, `py-config.packages`, `in_pyodide_cdn`), and must be refreshed with Direct Pyodide contracts and 1-to-1 `-testing` specs.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `dependency-resolver` | 204 / 11 / 30 | 2 | 0 | 2 | 9 | Refresh (`REQ-DEPRES-*`, `contract`/`api`) + `dependency-resolver-testing` |
| `package-kind` | 65 / 4 / 10 | 0 | 0 | 0 | 0 | Refresh (`REQ-PKGKIND-*`, `contract`/`api`) + `package-kind-testing` (moved from Wave 1) |
| `project-local-cache` | 93 / 6 / 12 | 0 | 0 | 0 | 2 | Refresh (`REQ-CACHE-*`, `api`/`contract`) + `project-local-cache-testing` (moved from Wave 1) |
| `wheel-builder` | 185 / 13 / 24 | 5 | 9 | 0 | 3 | Refresh (`REQ-WHEEL-*`, `api`/`contract`) + `wheel-builder-testing` |
| `pwa` | 113 / 9 / 15 | 4 | 3 | 0 | 2 | Refresh (`REQ-PWA-*`, `api`/`end-user`) + `pwa-testing` |
| `single-file-html-output` | 35 / 4 / 4 | 0 | 0 | 3 | 0 | Refresh (`REQ-SINGLEHTML-*`, `api`/`end-user`) + `single-file-html-output-testing` |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only dependency-resolver dependency-resolver-testing package-kind package-kind-testing project-local-cache project-local-cache-testing wheel-builder wheel-builder-testing pwa pwa-testing single-file-html-output single-file-html-output-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized and verify via `python3 scripts/check-doc-spec-refs.py`.
