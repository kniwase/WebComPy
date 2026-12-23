# Proposal: Wave 14: Refresh `-testing` Boundary-Classes (Batch 2 — Remaining State, Router, Server, RPC, Realtime, UI, CLI, Packaging, Testing)

- **Change ID**: `docs-wave14-testing-bc-batch2`
- **Wave / PR**: `wave-14` (PR 14-8)
- **Affected Behavior Boundaries**: `end-user`, `api`, `contract` (37 `-testing` specifications)

## Why

Check 11 (`testing_structure`) of `scripts/audit_specs.py --extended` still flags 387 requirements across the remaining 37 `-testing` specifications whose `- **Boundary-Classes**:` field contains only a bare boundary label (`api`, `contract`, or `end-user`). Additionally, `router-testing/spec.md` `## Purpose` still references `router-hooks` even though hook requirements moved to `router-hooks-testing`.

## What Changes

- Author `## MODIFIED Requirements` deltas for all 37 remaining `-testing` specs: `asgi-embed-testing`, `hydration-data-transfer-testing`, `payload-compression-testing`, `transfer-codec-testing`, `server-fetch-asgi-testing`, `ssg-via-ssr-testing`, `json-rpc-testing`, `rpc-streaming-testing`, `typed-response-testing`, `typed-realtime-testing`, `sse-composable-testing`, `sse-parser-testing`, `websocket-composable-testing`, `signal-value-transfer-testing`, `signal-stream-testing`, `readonly-signal-testing`, `reactive-testing`, `effect-testing`, `router-hooks-testing`, `scroll-restoration-testing`, `i18n-testing`, `forms-testing`, `design-tokens-testing`, `markdown-document-testing`, `syntax-highlight-lexers-testing`, `ui-disclosure-testing`, `ui-overlay-testing`, `cli-testing`, `inspect-cli-testing`, `prebuild-testing`, `lockfile-testing`, `loading-screen-testing`, `dependency-resolver-testing`, `package-kind-testing`, `project-local-cache-testing`, `pwa-testing`, `testing-module-testing`.
- Update `router-testing/spec.md` `## Purpose` directly to remove the stale `router-hooks` reference.

## Known Issues Addressed

None (verification metadata and Purpose hygiene only).

## Non-goals

- No production code, `docs_app/`, or test file changes (`git diff --stat -- packages/ runtime/src/ docs_app/ tests/` stays empty).
- No OpenSpec `schema fork`.

## Verification Strategy

- `npx --no-install openspec validate docs-wave14-testing-bc-batch2 --type change --strict` passes.
- Virtual-merge preview audit passes `python3 scripts/audit_specs.py --specs-root /tmp/opencode/spec-preview/docs-wave14-testing-bc-batch2/specs --strict --only <all 37 caps + router-testing> --check-legacy --extended` with 0 issues across all 13 checks, and a global `--extended` run over all 202 specs reaches 0 issues total.
- `python3 scripts/check_protected_tests.py`, `python3 scripts/check_protected_tests.py --trace`, `python3 scripts/check-doc-spec-refs.py`, `uv run ruff check .`, and `uv run pyright` pass.
