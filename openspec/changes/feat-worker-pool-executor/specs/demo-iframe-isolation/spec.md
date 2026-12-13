## MODIFIED Requirements

### Requirement: Web Worker showcase demo SHALL execute in an isolated standard.html iframe without registering workers on the docs shell

`standard.html` SHALL whitelist `"web_workers": []` to run `/_demos/web_workers/app.py` in an isolated iframe spawning `WebWorker("compute", script="/_demos/web_workers/worker.py")`. `worker.py` SHALL add `"."` to `sys.path` and guard `run_worker(...)` under `if IS_WORKER:` for CPython `TestRenderer` unit tests, while `docs_app/app.py` registers no user-defined workers.

#### Scenario: Docs shell pages emit zero worker metadata while showcase spawns real PyWorker

- **WHEN** a user visits `/documents/advanced/web-workers` or `/documents/examples/web-workers`
- **THEN** the parent `docs_app` document SHALL NOT contain `/_webcompy-worker/` script tags and `<meta name="webcompy-workers">` SHALL contain only the built-in `"__webcompy_executor__"` entry with zero user-registered demo workers
- **AND** the embedded `/_demos/standard.html?app=web_workers` iframe SHALL spawn `/_demos/web_workers/worker.py` as a Pyodide Web Worker and execute Unary RPC, `StreamingProcedure`, and zero-copy transferable `bytes` calls cleanly

#### Scenario: Worker demo executes under CPython TestRenderer without starting worker loop

- **WHEN** `tests/test_docs_demos.py` imports `static._demos.web_workers.worker` under CPython and renders `WebWorkersDemo` with `TestRenderer`
- **THEN** `IS_WORKER` is `False` so module-level `run_worker()` is skipped
- **AND** `TestRenderer.worker_port` (`InProcessWorkerPort`) executes Unary, Streaming, and binary contracts in-process

### Requirement: Matplotlib in Worker demo shall boot zero-micropip in an isolated iframe and load Matplotlib in PyWorker

`docs_app/static/_demos/standard.html` SHALL whitelist `"worker_matplotlib": []` while keeping `"matplotlib_sample": ["numpy", "matplotlib"]` and `"web_workers": []` unchanged. `/_demos/worker_matplotlib/app.py` SHALL boot without `micropip` on the main thread and lazily spawn `/_demos/worker_matplotlib/worker.py` with layered `config={"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None}`, PNG `bytes` RPC, WCAG 2.1 AA tokens, and `if IS_WORKER:`.

#### Scenario: Main thread stays zero-micropip while lazy PyWorker renders Matplotlib PNG

- **WHEN** a user opens `/documents/examples/worker-matplotlib` and clicks to render the chart inside `/_demos/standard.html?app=worker_matplotlib`
- **THEN** the parent `docs_app` page SHALL NOT contain `/_webcompy-worker/` script tags and `<meta name="webcompy-workers">` SHALL contain only `"__webcompy_executor__"` with zero user-registered workers
- **AND** the iframe main thread SHALL report `"micropip" in sys.modules` as `False` both at mount and after worker chart rendering
- **AND** the worker SHALL inherit the iframe's framework `.zip` archive, load CDN `numpy` and `matplotlib`, and return PNG `bytes` rendered visibly in the iframe

#### Scenario: Worker Matplotlib demo executes under CPython TestRenderer and preserves existing demos

- **WHEN** `tests/test_docs_demos.py` imports `static._demos.worker_matplotlib.worker` under CPython and checks `standard.html`
- **THEN** `worker_matplotlib` SHALL run through `TestRenderer` + `InProcessWorkerPort` without starting a worker loop (when `numpy`/`matplotlib` are installed locally)
- **AND** `matplotlib_sample` (`["numpy", "matplotlib"]`) and `web_workers` (`[]`) SHALL remain intact in `standard.html`
