from __future__ import annotations

from dataclasses import dataclass

from webcompy.worker import WebWorker
from webcompy.data import ArrowTableBytes, MutationContract, QueryContract


@dataclass(frozen=True)
class EmptyParams:
    pass


@dataclass(frozen=True)
class NoteFilter:
    min_score: int = 0


@dataclass(frozen=True)
class NoteRow:
    id: int
    label: str
    score: int


@dataclass(frozen=True)
class NotesList:
    items: list[NoteRow]
    total_score: int


@dataclass(frozen=True)
class AddNoteParams:
    label: str
    score: int


@dataclass(frozen=True)
class BumpNoteParams:
    id: int
    delta: int


@dataclass(frozen=True)
class SyncCursorParams:
    cursor: str | None = None


@dataclass(frozen=True)
class SyncBatch:
    rows: list[NoteRow]
    deleted_ids: list[int]
    cursor: str | None = None


@dataclass(frozen=True)
class SyncAck:
    applied: int = 0
    cursor: str | None = None


@dataclass(frozen=True)
class ArrowSeedPayload:
    arrow: ArrowTableBytes
    rows: list[NoteRow]
    cursor: str


@dataclass(frozen=True)
class DbImage:
    data: bytes


server_arrow_seed = QueryContract("e2e_data.server.arrow_seed", SyncCursorParams, ArrowSeedPayload)
server_delta_sync = QueryContract("e2e_data.server.delta_sync", SyncCursorParams, SyncBatch)

local_list_notes = QueryContract("e2e_data.local.list", NoteFilter, NotesList, tags=("notes",))
local_add_note = MutationContract("e2e_data.local.add", AddNoteParams, SyncAck, invalidates_tags=("notes",))
local_bump_note = MutationContract("e2e_data.local.bump", BumpNoteParams, SyncAck, invalidates_tags=("notes",))
local_apply_replace = MutationContract("e2e_data.local.apply_replace", SyncBatch, SyncAck)
local_apply_upsert = MutationContract("e2e_data.local.apply_upsert", SyncBatch, SyncAck)
local_build_seed = QueryContract("e2e_data.local.build_seed", EmptyParams, DbImage)

db_worker = WebWorker("data-db", entrypoint="data_layer_app.db_worker:db_worker")
