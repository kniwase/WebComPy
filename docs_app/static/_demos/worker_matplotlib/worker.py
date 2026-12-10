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
