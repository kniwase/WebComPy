from __future__ import annotations

from data_layer_app.contracts import (
    AddNoteParams,
    NoteFilter,
    db_worker,
    local_add_note,
    local_list_notes,
)
from webcompy.worker import inject_worker_peer


async def p2p_insert_and_sum(label: str, score: int) -> int:
    peer = inject_worker_peer(db_worker, shared=True)
    await local_add_note.procedure(peer, AddNoteParams(label=label, score=score))
    res = await local_list_notes.procedure(peer, NoteFilter(min_score=0))
    return res.total_score
