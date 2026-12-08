import sys

if "." not in sys.path:
    sys.path.insert(0, ".")

import asyncio
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass

from webcompy.rpc import Procedure, StreamingProcedure
from webcompy.utils import IS_WORKER
from webcompy.worker import WebWorker, run_worker


@dataclass
class PrimeParams:
    limit: int


@dataclass
class PrimeResult:
    limit: int
    count: int
    largest: int
    duration_ms: int


@dataclass
class StepParams:
    steps: int
    delay_ms: int


@dataclass
class StepChunk:
    step: int
    total: int
    value: int


@dataclass
class MaskJob:
    payload: bytes
    mask: int


@dataclass
class MaskResult:
    payload: bytes
    length: int
    checksum: int


count_primes = Procedure("compute.primes", PrimeParams, PrimeResult)
stream_steps = StreamingProcedure("compute.stream_steps", StepParams, StepChunk)
xor_mask = Procedure("compute.xor_mask", MaskJob, MaskResult)

compute_worker = WebWorker("compute", script="/_demos/web_workers/worker.py")


def _is_prime(n: int) -> bool:
    if n < 4:
        return n >= 2
    if n % 2 == 0:
        return False
    return all(n % d for d in range(3, int(n**0.5) + 1, 2))


@compute_worker.bind(count_primes)
def _count_primes(params: PrimeParams) -> PrimeResult:
    started = time.perf_counter()
    count = 0
    largest = 0
    for n in range(2, params.limit + 1):
        if _is_prime(n):
            count += 1
            largest = n
    duration_ms = int((time.perf_counter() - started) * 1000)
    return PrimeResult(limit=params.limit, count=count, largest=largest, duration_ms=duration_ms)


@compute_worker.bind(stream_steps)
async def _stream_steps(params: StepParams) -> AsyncIterator[StepChunk]:
    total = 0
    for step in range(1, params.steps + 1):
        await asyncio.sleep(params.delay_ms / 1000)
        total += step * step
        yield StepChunk(step=step, total=params.steps, value=total)


@compute_worker.bind(xor_mask)
def _xor_mask(job: MaskJob) -> MaskResult:
    out = bytes(b ^ job.mask for b in job.payload)
    return MaskResult(payload=out, length=len(out), checksum=sum(out) % 65536)


if IS_WORKER:
    run_worker(compute_worker)
