---
title: Matplotlib in Worker
description: Live demo that loads NumPy and Matplotlib only inside a background PyScript Web Worker, keeping the main thread free of micropip and scientific packages, with zero-copy PNG transfer and production CLI wiring for per-worker dependencies.
---

# Matplotlib in Worker

This example renders a Fourier square wave with Matplotlib, but **inside a Web Worker**. The page itself starts with no third-party packages and no `micropip`. When you click `"Render chart in Worker"`, a background worker starts, downloads NumPy and Matplotlib, draws the chart, and sends the PNG back as raw `bytes`.

Compare it with the [Matplotlib](/documents/examples/matplotlib) example, which loads the same libraries on the main thread before the first paint.

## What this demonstrates

- **Zero-`micropip` main thread**: The iframe's package list is empty (`APP_PACKAGES.worker_matplotlib = []`). The `"Main micropip at mount"` and `"numpy/matplotlib loaded on main"` lines read `False` at startup and the `"after worker RPC"` lines still read `False` after the chart arrives.
- **Lazy worker startup**: `ChartPanel` calls `use_worker(chart_worker)` and is only mounted on the first click, so the page pays no worker cost until you ask for a chart.
- **Per-worker package configuration**: `WebWorker("chart", script=..., config={"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None})` appends the two packages to the worker's inherited configuration and drops the page's local interpreter and lock file, so the worker resolves them from the default PyScript runtime. The inherited archive mapping still provides `webcompy` inside the worker.
- **Zero-copy binary result & `blob:` URL rendering**: `ChartResult.png` is a `bytes` field, so the PNG travels as a transferable buffer instead of a base64 string. The main thread passes it to [`use_blob_url()`](/documents/basic/files-and-blobs) to mint a `blob:` Object URL (with zero Base64 overhead and automatic revocation) and offers a **Download PNG** button powered by `download_bytes()`.
- **Responsive main thread**: Click `"+1 on main thread"` while the first render downloads packages; the counter keeps updating.

## How it works

The demo consists of two files:

- `app.py` runs on the main thread. It declares the contracts, the `WebWorker` with its `config`, and the UI. It never imports `numpy` or `matplotlib`. Because the iframe demo cannot import `worker.py` on the main thread, `app.py` repeats the small contract definitions that `worker.py` contains; a real application keeps them in a single module, as shown below.
- `worker.py` runs inside the worker. It imports `numpy` and `matplotlib` at the top level, binds the handler with `@chart_worker.bind(render_chart)`, and calls `run_worker(chart_worker)` under `if IS_WORKER:` so the module stays importable in CPython tests.

Complete `worker.py`:

```python
import sys

if "." not in sys.path:
    sys.path.insert(0, ".")

import io
import time
from dataclasses import dataclass

import matplotlib

matplotlib.use("Agg")
import numpy as np
from matplotlib import pyplot as plt

from webcompy.rpc import Procedure
from webcompy.utils import IS_WORKER
from webcompy.worker import WebWorker, run_worker


@dataclass
class ChartParams:
    harmonics: int
    damping: float


@dataclass
class ChartResult:
    png: bytes
    render_ms: int
    numpy_version: str
    matplotlib_version: str


render_chart = Procedure("chart.render", ChartParams, ChartResult)

chart_worker = WebWorker("chart", script="/_demos/worker_matplotlib/worker.py")


@chart_worker.bind(render_chart)
def _render_chart(params: ChartParams) -> ChartResult:
    started = time.perf_counter()
    x = np.linspace(0, 4 * np.pi, 600)
    y = np.zeros_like(x)
    for k in range(params.harmonics):
        y += np.sin((2 * k + 1) * x) / (2 * k + 1)
    y *= np.exp(-params.damping * x)

    fig, ax = plt.subplots(figsize=(6, 3), dpi=100)
    ax.plot(x, y, color="#2563eb", linewidth=2)
    ax.set_ylim(-1.2, 1.2)
    ax.grid(True, alpha=0.3)
    ax.set_title(f"Square wave: {params.harmonics} harmonics, damping {params.damping:g}")
    fig.tight_layout()
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png")
    plt.close(fig)

    return ChartResult(
        png=buffer.getvalue(),
        render_ms=int((time.perf_counter() - started) * 1000),
        numpy_version=np.__version__,
        matplotlib_version=matplotlib.__version__,
    )


if IS_WORKER:
    run_worker(chart_worker)
```

## Production CLI wiring

The demo uses an explicit `script=` because it runs in an isolated iframe. In an application built with the CLI you declare the worker with an `entrypoint=` and let `WebComPyBuildConfig.workers` isolate its packages. The main application keeps empty `dependencies` and stays in the fast `.zip` startup mode.

### Split modules inside the application package

```python
# my_app/workers/contracts.py  (imported by components)
chart_worker = WebWorker("chart", entrypoint="my_app.workers.impl:chart_worker")

# my_app/workers/impl.py  (loaded only inside the worker; imports numpy and matplotlib)
@chart_worker.bind(render_chart)
def _render(params: ChartParams) -> ChartResult: ...

# my_app/webcompy_config.py
config = WebComPyBuildConfig(
    app_module,
    dependencies=[],
    workers={"chart": WorkerBuildConfig(dependencies_from="worker-chart")},
)
```

`dependencies_from="worker-chart"` reads the `[project.optional-dependencies] worker-chart` group of `pyproject.toml`. Use `dependencies=["numpy", "matplotlib"]` to list them inline instead.

### External worker package in a uv workspace

```python
# shared_contracts/__init__.py: contracts and the WebWorker declaration, no heavy imports
chart_worker = WebWorker("chart", entrypoint="chart_pkg.impl:chart_worker")

# workers/chart_pkg/src/chart_pkg/impl.py: binds the handler and imports numpy / matplotlib
# workers/chart_pkg/pyproject.toml: dependencies = ["numpy", "matplotlib"]

# main_app/webcompy_config.py
config = WebComPyBuildConfig(
    app_module,
    dependencies=["shared_contracts"],
    workers={"chart": WorkerBuildConfig(package_path="../workers/chart_pkg")},
)
```

In both layouts the CLI emits a `worker_chart_deps-0+sha.<hash8>.zip` archive (with the default `serve_all_deps=True`) and a `<meta name="webcompy-worker-configs">` entry that the worker applies when it spawns. See [Web Workers](/documents/advanced/web-workers) for the complete recipes and [Project Configuration](/documents/server/project-configuration) for the `WorkerBuildConfig` reference.

## Next steps

- Read the full guide, including per-worker dependencies, external packages, and testing, in [Web Workers](/documents/advanced/web-workers).
- See the unary, streaming, and binary-transfer demo in the [Web Worker Showcase](/documents/examples/web-workers).
- Run a full application in a Pyodide App Worker with MicroPython main-thread rendering in the [Hybrid Runtime Showcase](/documents/examples/hybrid-runtime).
- Compare with Matplotlib on the main thread in [Matplotlib](/documents/examples/matplotlib).
- Learn how per-worker archives are served in [Serving Modes](/documents/server/serving-modes#per-worker-dependency-archives).
