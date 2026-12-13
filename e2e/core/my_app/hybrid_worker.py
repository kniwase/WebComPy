from __future__ import annotations

from dataclasses import dataclass

from webcompy.rpc import Procedure
from webcompy.worker import WebWorker


@dataclass(frozen=True)
class UpperReq:
    text: str


upper_proc = Procedure("hybrid.upper", UpperReq, str)

hybrid_worker = WebWorker("hybrid_compute", entrypoint="my_app.hybrid_worker:hybrid_worker")


@hybrid_worker.bind(upper_proc)
async def handle_upper(req: UpperReq) -> str:
    return req.text.strip().upper()
