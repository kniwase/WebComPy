# Design Notes: Wave 1 (Batch 1A): Convert Governance Specs to -invariants and Retire Obsolete/Duplicate Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- `meta-package-extras` (6 reqs) is absorbed into `package-topology-invariants` (`INV-PKGTOP-*`) to keep packaging rules in one place.
- `internal-naming` (2 reqs) consists of historical typo fixes; only the single-underscore internal naming guideline is retained in `architecture-invariants` / `AGENTS.md`.
- `config-separation` is intentionally **not** retired in Wave 1A because it holds unique observable requirements (`WorkerBuildConfig`, `WebComPyBuildConfig.allow_secret_like_files`, `WebComPyServerConfig.plugins`); it stays active until Wave 2A (`docs-wave2-app-config-lifecycle`) absorbs those contracts and retires `config-separation`.
- `overview` contains non-falsifiable vision statements better suited for `README.md` and `docs_app/`; retiring it also retires the `No Overview Gap List` invariant and requires updating mandatory-reading pointers in `AGENTS.md`, `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `.github/workflows/ci.yml`.
- `css-architecture` currently has `Purpose: TBD`; converting it to `css-architecture-invariants` (`INV-CSSARCH-*`) establishes an explicit Purpose section and scopes it to permanent `@layer` ordering invariants while updating cross-spec links in `app-styles` and `head-vdom`.
