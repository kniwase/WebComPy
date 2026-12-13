## MODIFIED Requirements

### Requirement: Docs E2E suite shall verify Matplotlib in Worker demo under the docs-matplotlib group

`e2e/docs/test_examples_worker_matplotlib.py` SHALL run in the `docs-matplotlib` E2E group (`scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`), leaving `docs-fetch` unchanged. It SHALL verify `/documents/examples/worker-matplotlib`, zero-`micropip` main startup, lazy Matplotlib Worker PNG render and updates, WCAG 2.1 AA contrast, zero user-registered workers on the docs shell (`"__webcompy_executor__"` only), and zero console errors.

#### Scenario: Live worker-matplotlib demo passes in docs-matplotlib E2E group

- **WHEN** `scripts/run-e2e-tests.sh docs-matplotlib` runs against the static docs site
- **THEN** `e2e/docs/test_examples_worker_matplotlib.py` SHALL confirm the iframe boots with `"micropip"` absent on the main thread, renders a non-empty PNG chart after invoking the worker, updates the chart on parameter change, meets 4.5:1 light/dark contrast, and produces zero console errors
- **AND** `<meta name="webcompy-workers">` on the docs shell SHALL contain only `"__webcompy_executor__"` with no user-registered workers
- **AND** `docs-fetch` SHALL remain unchanged with no Matplotlib CDN wheel dependency
