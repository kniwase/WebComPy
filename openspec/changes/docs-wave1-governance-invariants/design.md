# Design Notes: Wave 1 (Batch 1A): Convert Governance Specs to -invariants and Retire Obsolete/Duplicate Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- `meta-package-extras` (6 reqs) is absorbed into `package-topology-invariants` to keep packaging rules in one place.
- `internal-naming` (2 reqs) consists of historical typo fixes; only the single-underscore internal naming guideline is retained in `architecture-invariants` / `AGENTS.md`.
- `config-separation` duplicates `app-config` / `project-config` (Wave 2A) and architectural separation rules (`architecture-invariants`); retiring it eliminates dual maintenance.
- `overview` contains non-falsifiable vision statements better suited for `README.md` and `docs_app/`.
- `css-architecture` currently has `Purpose: TBD`; this change completes its purpose and scopes it to permanent `@layer` ordering invariants.
