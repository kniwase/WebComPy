# Design Notes: Wave 12: Introduce Scoped Mutation Testing (mutmut & StrykerJS) for tier-2/tier-3 Calibration

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- **Python workspace scoping (`mutmut`)**: Configure `[tool.mutmut]` in root `pyproject.toml` with explicit `paths_to_mutate` targeting deterministic `tier-2`/`tier-3` modules across the 6-package uv workspace (e.g., `packages/webcompy/src/webcompy/signal/`, `packages/webcompy/src/webcompy/router/`, `packages/webcompy/src/webcompy/template/`, `packages/webcompy/src/webcompy/hydration/`, `packages/webcompy/src/webcompy/rpc/_binary_codec.py`, `packages/webcompy/src/webcompy/ajax/_sse.py`, `packages/webcompy/src/webcompy/ajax/_serde.py`, `packages/webcompy-data/src/webcompy_data/`) and `tests_dir = "tests/acceptance/"`, adding `mutmut` to `[dependency-groups] dev` and updating `uv.lock`.
- **TypeScript workspace wiring (`StrykerJS`)**: Install `@stryker-mutator/core` and `@stryker-mutator/vitest-runner` into the `runtime` npm workspace (`npm install -w runtime -D ...`, updating root `package-lock.json`) and verify compatibility with `vitest` `4.1.12` in `runtime/package.json`.
- **Triage policy**: Scope strictly to `tier-2`/`tier-3` modules + `tests/acceptance/` and `runtime/tests/` (exclude Playwright E2E) on a weekly Nightly / pre-release calibration cadence. If a surviving mutant exposes a real implementation bug, file a GitHub Discussion per `CONTRIBUTING.md` rather than silently altering product code; document equivalent mutants explicitly in calibration notes.

## Calibration Notes

### Tooling layout decisions (discovered during T1/T2)

- `mutmut` 3.10.0 derives mutant module names from file paths and only strips a leading `src.` prefix, and its import setup only recognizes `./`, `src/`, or `source/` roots. The deep monorepo paths in `paths_to_mutate` therefore produce mismatched module keys (`packages.webcompy.src...`) and zero test associations. Fix applied within root tooling files only: committed symlinks `src/webcompy` and `src/webcompy_data` pointing at the two package roots, `source_paths` set to those package roots, and `only_mutate` glob patterns restricting mutation to the design-listed subtrees/files. The design-listed `packages/...` paths are retained verbatim in `paths_to_mutate` (deprecated alias in 3.10, kept for traceability). `also_copy = ["e2e"]` is required because acceptance tests resolve `e2e/core` fixtures relative to the sandbox root. `mutate_only_covered_lines = true` keeps generation tractable.
- `npm install -w runtime -D @stryker-mutator/core @stryker-mutator/vitest-runner` (both 10.2.0) hoisted `vitest` 4.1.12 to the workspace root while leaving `happy-dom` nested under `runtime/node_modules`, which made every runtime test fail with `ERR_MODULE_NOT_FOUND` even under `npm ci`. Regenerating `package-lock.json` from a clean install produced a consistent hoisted layout; `npm ci -w runtime` + `npm -w runtime run test` verified green afterwards. The vitest-runner 10.2.0 declares peer `vitest >=2.0.0` with dev-pin 4.1.12, and `stryker run --dryRunOnly` passes against Vitest 4.1.12 (50 tests, 1768 mutants instrumented). `runtime/stryker.config.mjs` uses the vitest runner with `related: true` test selection and `coverageAnalysis: "off"`.

### Python baselines and after-strengthening scores (`mutmut` 3.10.0, `--max-children 6`)

Score = (killed + timeout) / generated mutants in scope. "No tests" mutants are generated (covered lines) but have no associated acceptance test in the stats mapping.

| Module | Before | After | Total |
| --- | --- | --- | --- |
| `webcompy/signal/` | 59.0% (338 killed+timeout) | 59.9% (343) | 573 (9 no-tests) |
| `webcompy/router/` | 41.6% (320) | 57.0% (438) | 769 (10 no-tests) |
| `webcompy/template/` | 78.0% (273) | 80.6% (282) | 350 (9 no-tests) |
| `webcompy/hydration/` | 80.7% (801) | 80.7% (801) | 992 (2 no-tests) |
| `webcompy/rpc/_binary_codec.py` | 78.2% (319) | 80.9% (330) | 408 |
| `webcompy/ajax/_sse.py` + `_serde.py` | 81.5% (194) | 81.5% (194) | 238 (3 no-tests) |
| `webcompy_data/` | undefined | undefined | 72, all "no tests" |

Assertions strengthened: `tests/acceptance/contracts/test_signal_graph_semantics.py` (new: effect cleanup/dynamic-branch/computed-cache/diamond/dispose semantics), `test_router_match_semantics.py` (new: first-match, nested per-level params, query parsing, percent-decoding, base_url/mode precedence, page-field validation, lazy validation/resolution, lazy preload caching incl. `force` and children recursion, RouterView SSR leaf/no-match/default rendering), `test_rpc_binary_codec.py` (exact leaf types, shared substructure, circular rejection, exact frame/JSON/buffer limit boundaries, crafted malformed headers/envelopes, unreferenced-buffer rejection), `tests/acceptance/api/test_css_parser.py` (comment stripping vs strings, escaped quotes, string-carried separators/braces, URL values, attribute-string selectors, nested rules/@media, duplicate properties), plus three compatibility fixes described below.

### TypeScript baselines and after-strengthening scores (StrykerJS 10.2.0, Vitest 4.1.12)

Before: all files 56.90% total / 63.51% covered (1002 killed, 4 timeout, 578 survived, 184 no-coverage). Per file (total / covered): `core/config-merge.ts` 89.36/93.33, `core/custom-element.ts` 95.56/95.56, `core/loading.ts` 53.95/55.03, `core/pre-paint.ts` 77.05/78.99, `core/pyodide-loader.ts` 55.36/64.58, `core/worker-host.ts` 59.80/65.12, `entries/main.ts` 34.84/43.50, `entries/pre-paint.ts` 0/0 (11 no-coverage), `entries/worker-entry.ts` 0/0 (23 no-coverage), `workers/worker-entry.ts` 62.50/66.12.

After: all files 69.80% total / 76.03% covered (1230 killed, 4 timeout, 389 survived, 145 no-coverage; 91 tests). Per file (total / covered): `core/config-merge.ts` 100.00/100.00, `core/custom-element.ts` 100.00/100.00, `core/loading.ts` 87.83/87.83, `core/pre-paint.ts` 84.43/86.55, `core/pyodide-loader.ts` 73.21/82.33, `core/worker-host.ts` 59.80/65.12 (unchanged; no new tests in this wave), `entries/main.ts` 59.28/69.68, `entries/pre-paint.ts` 45.45/45.45 (entrypoint-on-import test; remaining mutants are equivalent `typeof` guards in the happy-dom environment), `entries/worker-entry.ts` 0/0 (23 no-coverage; the worker-scope entrypoint is only reachable in a real WorkerGlobalScope), `workers/worker-entry.ts` 62.50/66.12 (unchanged). Strengthened files are `runtime/tests/loading.test.ts` (exact default messages/ceilings, selector/root variants, minimal-DOM guards, message/ceiling merges, fixed-ceiling fallback, atan trickle formula, rAF/timer/observer lifecycle, watchdog resets, dispose/no-op semantics), `pyodide-loader.test.ts` (exact loadOptions, scheme/fetch/HTTP-error handling, inline comma payloads, zip-magic exact boundaries, extract-dir normalization, micropip invalid-module matrix), `pre-paint.test.ts` (cookie segment/name edge cases, URI decoding, cookie-map caching, raw-vs-unwrapped storage precedence, exact case-insensitive variant, null-entry continuation, entrypoint-on-import), `config-merge.test.ts` (class-instance opacity, undefined-override skipping, null-prototype cloning), `custom-element.test.ts` (no-binding/no-callback and non-function-notify no-ops), `main.test.ts` (full `parseWcManifest` invalid-variant matrix, non-Error/empty-Error formatting, `sys_path_prepend` forwarding). All new TS test names preserve `[TEST-TSRT-*]` tags. Remaining below-target TS clusters are `worker-host.ts` defensive-condition branches (188 survived) and `entries/main.ts` bootstrap option-forwarding branches (57 survived), which need deeper WorkerHost/boot fakes as follow-up.

### Equivalent mutants (documented, no test contortion)

Python:
- `signal/_composable.py` `_auto_key` (59 survivors) and `_user_caller_frame` (12): auto-keys are derived from the first non-`webcompy` stack frame. Under mutmut's trampoline every user call collapses to the trampoline wrapper frame, so frame-selection/`lineno`/`col` mutants are masked and exact-key assertions would break mutmut's clean stats run. Payload values are unaffected; only the derived key string changes.
- `signal/_composable.py` `_try_resolve_payload_key` (9): hydration-restore path is browser-tier behavior; CPython acceptance tests cannot open a hydration payload without private APIs.
- `rpc/_binary_codec.py` `_FrameBuilder.extract` early-return mutants (e.g. `or`->`and` on the scalar/None guard): `None`/scalar values fall through the remaining `isinstance` checks to the same final `return value`.
- `rpc/_binary_codec.py` `_rehydrate_bin_map` default-value mutant (`require_all_referenced`): public `decode_wcpb` passes `True` explicitly; the default only affects the internal stream-unpack path.
- `template/_css_parser.py` loop-bound mutants (`i <= end` in `_find_colon`, `_read_braced` guards): callers always pass in-range bounds and undefined-index guards make the extra iteration unobservable.
- `signal/_graph.py` `_detach_*_edge` / `producer_notify_consumers` mutants partially overlap the dynamic-branch semantics below: stale producers may still notify, but observed values stay correct, so only rerun-count assertions could distinguish them.

TypeScript:
- `core/loading.ts` `timeoutSeconds <= 0` -> `< 0`: equivalent because the preceding `!timeoutSeconds` guard already excludes 0.
- `core/loading.ts` `manifest?.messages ?? {}` / `stage_ceilings ?? {}` logical-operator mutants: spreading `undefined` is a no-op in JS, identical to spreading `{}`.
- `core/loading.ts` interaction `?? ""` string-literal mutant: any non-`"inert"` fallback string is observably identical.
- `core/pre-paint.ts` loop `i <= length` mutants in `readCookieMap`/`matchVariant`/entry iteration and catch-block `BlockStatement` mutants whose bodies are `void 0`: extra iterations hit `undefined` guards; empty catch bodies are identical.
- `core/pyodide-loader.ts` `source.split(...)[0] ?? source` operator mutant (split always yields element 0), `if (parentDir)` conditional-true mutant (`dirname` never returns `""`), `installPackages` empty-list guard (unreachable via the `packages.length > 0` caller guard), and catch-block `void 0` mutant.

### Discussion candidates (real issues found; product code intentionally untouched)

1. **Signal auto-key stack fragility**: `_user_caller_frame` treats the mutmut trampoline frame as the user caller, collapsing distinct bare `use_state`/`use_reactive_list`/`use_reactive_dict` calls in one component onto one auto-key (second registration dropped with a collision warning). Any wrapper/profiler between user code and composables has the same effect. Acceptance workaround applied: `test_collects_reactive_list_and_dict` now uses explicit keys. Recommend a GitHub Discussion on frame-walking robustness (e.g. unwrapping/`functools.wraps`-aware caller resolution).
2. **Stale-producer notifications**: after a dynamic branch switch, setting a signal that was only read in an earlier run still re-runs effects and recomputes `Computed`s (verified with standalone `Signal`/`Computed`/`effect`). Values remain correct, so this is excess work rather than wrong results; specs pin destroyed-mid-sweep behavior (`REQ-REACT-017`) but are silent on stale-edge detachment for re-runs. Recommend a Discussion to confirm intended semantics before pinning rerun counts.
3. **Flaky Hypothesis strategy (test-side, already fixed)**: `test_transfer_codec_unknown_type_tag_decodes_to_none` could generate a known builtin tag (observed: `"path"` -> `PosixPath('1')`), exposed when mutmut's fresh sandbox hypothesis database changed the generated examples. Fixed test-side with `assume(tag not in known_tags)`; no product change.
4. **`webcompy_data` acceptance-tier gap**: all 72 generated mutants are "no tests" because acceptance tests never call data-layer constructors/hooks/cache at test time (coverage is import-time only, which mutmut's stats collector deliberately drops). The unit tier covers this package; calibrating it at tier-2 needs dedicated public-API acceptance tests (cache key canonicalization, constructor validation) as follow-up work.
5. **Router navigation-commit path**: `_normalize_app_path` (15 survivors), `_begin_view_swap` (15), and `RouterView._on_match_changed` (55) are only reachable by driving navigation (`__set_path__`/popstate), which has no public acceptance-tier trigger without private APIs; they remain covered by the unit tier (`tests/unit/test_router_view.py`, `test_router_async_guards.py`) and Playwright E2E. Router acceptance score therefore plateaus below target despite the matching/validation/lazy gains above.

### Nightly workflow

`.github/workflows/mutation-nightly.yml` runs both runners weekly (Mondays 06:00 UTC) and on `workflow_dispatch`, reuses the `setup-environment` composite action (setup-uv Python 3.14 + setup-node 24) and the `ci.yml` runtime-check Node setup, and uploads survived-mutant summaries (`mutation-mutmut-survived.txt`, full results, and Stryker `mutation.json`) as artifacts. Both mutation steps are `continue-on-error` so calibration failures surface as artifacts rather than blocking, while clean-run failures still appear in the uploaded logs.
