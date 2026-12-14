import sys

if "." not in sys.path:
    sys.path.insert(0, ".")

import random
import time
from dataclasses import dataclass

from webcompy.rpc import Procedure
from webcompy.utils import IS_WORKER
from webcompy.worker import WebWorker, run_worker


@dataclass
class MonteCarloParams:
    samples: int
    seed: int = 42


@dataclass
class MonteCarloResult:
    samples: int
    inside: int
    pi_estimate: float
    duration_ms: int


estimate_pi = Procedure("hybrid.estimate_pi", MonteCarloParams, MonteCarloResult)

hybrid_compute = WebWorker("hybrid-compute", script="/_demos/hybrid_runtime/worker.py")


@hybrid_compute.bind(estimate_pi)
def _estimate_pi(params: MonteCarloParams) -> MonteCarloResult:
    started = time.perf_counter()
    rng = random.Random(params.seed)
    inside = 0
    for _ in range(params.samples):
        x = rng.random()
        y = rng.random()
        if x * x + y * y <= 1.0:
            inside += 1
    pi_estimate = 4.0 * inside / max(params.samples, 1)
    duration_ms = int((time.perf_counter() - started) * 1000)
    return MonteCarloResult(
        samples=params.samples,
        inside=inside,
        pi_estimate=round(pi_estimate, 5),
        duration_ms=duration_ms,
    )


if IS_WORKER:
    run_worker(hybrid_compute)
