# Spec Delta: demo-iframe-isolation

## ADDED Requirements

### Requirement: Matplotlib in Worker demo shall boot zero-micropip in an isolated iframe and load Matplotlib in PyWorker

`docs_app/static/_demos/standard.html` SHALL whitelist `"worker_matplotlib": []` while keeping `"matplotlib_sample": ["numpy", "matplotlib"]` and `"web_workers": []` unchanged. `/_demos/worker_matplotlib/app.py` SHALL boot without `micropip` on the main thread and lazily spawn `/_demos/worker_matplotlib/worker.py` with layered `config={"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None}`, PNG `bytes` RPC, WCAG 2.1 AA tokens, and `if IS_WORKER:`.

#### Scenario: Main thread stays zero-micropip while lazy PyWorker renders Matplotlib PNG
- **WHEN** a user opens `/documents/examples/worker-matplotlib` and clicks to render the chart inside `/_demos/standard.html?app=worker_matplotlib`
- **THEN** the parent `docs_app` page SHALL NOT contain `<meta name="webcompy-workers">` or `/_webcompy-worker/` tags
- **AND** the iframe main thread SHALL report `"micropip" in sys.modules` as `False` both at mount and after worker chart rendering
- **AND** the worker SHALL inherit the iframe's framework `.zip` archive, load CDN `numpy` and `matplotlib`, and return PNG `bytes` rendered visibly in the iframe

#### Scenario: Worker Matplotlib demo executes under CPython TestRenderer and preserves existing demos
- **WHEN** `tests/test_docs_demos.py` imports `static._demos.worker_matplotlib.worker` under CPython and checks `standard.html`
- **THEN** `worker_matplotlib` SHALL run through `TestRenderer` + `InProcessWorkerPort` without starting a worker loop (when `numpy`/`matplotlib` are installed locally)
- **AND** `matplotlib_sample` (`["numpy", "matplotlib"]`) and `web_workers` (`[]`) SHALL remain intact in `standard.html`
