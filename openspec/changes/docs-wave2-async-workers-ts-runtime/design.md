# Design Notes: Wave 2 (Batch 2D): Refresh Async, Scheduler, Web Workers, and TS Runtime Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Extract the codebase-wide "No bare `asyncio.create_task` / `ensure_future` outside `AsyncSchedulerPort`" rule and its explicit allowlisted exceptions (`_aio_run_worker`, `ClientQueryCache`) into `async-scheduler-invariants` (`INV-ASCHED-*`) so `async-scheduler/spec.md` has zero private-symbol leaks while preserving CI enforcement.
- Eliminate the 9 Check 5 `file_path` leaks in `ts-runtime/spec.md` (`runtime/scripts/build.mjs`, `webcompy_server/_runtime/`, `pyodide-loader.ts`, etc.) by expressing build-output verification as observable CLI/HTTP contracts (`npm -w runtime run build`, `/_webcompy-runtime/<entry>.<hash>.js` + SHA-256 manifest, `#wc-manifest`) or moving repository layout constraints to `ts-runtime-invariants` if needed.
- `ts-runtime` retains its explicit standalone `<script type="py">` fallback requirement as the sole permitted Check 9 legacy-tag exception (and `ts-runtime-testing` is paired in `LEGACY_EXEMPT_CAPS` / avoids matching legacy terms).
