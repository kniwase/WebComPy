from __future__ import annotations

from typing import Any

from data_layer_app.contracts import (
    AddNoteParams,
    BumpNoteParams,
    DbImage,
    EmptyParams,
    NoteFilter,
    NoteRow,
    NotesList,
    SyncAck,
    db_worker,
    local_add_note,
    local_apply_replace,
    local_apply_upsert,
    local_build_seed,
    local_bump_note,
    local_list_notes,
)
from webcompy_data import SqliteWorkerConnection
from webcompy_data.testing import build_seed_bytes

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL,
    score INTEGER NOT NULL
);
"""

db_conn = SqliteWorkerConnection(
    db_worker,
    storage_key="e2e-data-layer-v1",
    schema_sql=SCHEMA_SQL,
    durability="debounced",
    debounce_ms=200,
)


@db_conn.bind_query(local_list_notes)
def _list_notes(conn: Any, params: NoteFilter) -> NotesList:
    rows = conn.execute(
        "SELECT id, label, score FROM notes WHERE score >= ? ORDER BY id",
        (params.min_score,),
    ).fetchall()
    items = [NoteRow(id=int(r[0]), label=str(r[1]), score=int(r[2])) for r in rows]
    return NotesList(items=items, total_score=sum(r.score for r in items))


@db_conn.bind_mutation(local_add_note)
def _add_note(conn: Any, params: AddNoteParams) -> SyncAck:
    conn.execute("INSERT INTO notes (label, score) VALUES (?, ?)", (params.label, params.score))
    return SyncAck(applied=1)


@db_conn.bind_mutation(local_bump_note)
def _bump_note(conn: Any, params: BumpNoteParams) -> SyncAck:
    cur = conn.execute("UPDATE notes SET score = score + ? WHERE id = ?", (params.delta, params.id))
    return SyncAck(applied=int(cur.rowcount))


db_conn.bind_table_sync(
    local_apply_replace,
    dataset="notes",
    table="notes",
    columns=("id", "label", "score"),
    mode="replace",
    primary_key="id",
    result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
)

db_conn.bind_table_sync(
    local_apply_upsert,
    dataset="notes",
    table="notes",
    columns=("id", "label", "score"),
    mode="upsert",
    primary_key="id",
    result_factory=lambda count, cursor: SyncAck(applied=count, cursor=cursor),
)


@db_worker.bind(local_build_seed.procedure)
def _build_seed(_params: EmptyParams) -> DbImage:
    def _seed(conn: Any) -> None:
        conn.execute("INSERT INTO notes (id, label, score) VALUES (1, 'seed-alpha', 10)")
        conn.execute("INSERT INTO notes (id, label, score) VALUES (2, 'seed-beta', 30)")

    return DbImage(data=build_seed_bytes(SCHEMA_SQL, _seed))
