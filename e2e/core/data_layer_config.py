from __future__ import annotations

import data_layer_app.app as app_module
from data_layer_app.contracts import (
    ArrowSeedPayload,
    NoteRow,
    SyncBatch,
    SyncCursorParams,
    server_arrow_seed,
    server_delta_sync,
)

from webcompy_cli.config import WebComPyBuildConfig, WebComPyServerConfig
from webcompy_data import ArrowTableBytes
from webcompy_data_server import DataServerPlugin, inject_connection
from webcompy_data_server.testing import InMemorySQLiteConnection

_SERVER_SCHEMA = """
CREATE TABLE notes (id INTEGER PRIMARY KEY, label TEXT NOT NULL, score INTEGER NOT NULL);
INSERT INTO notes (id, label, score) VALUES (1, 'srv-one', 10), (2, 'srv-two', 20);
"""


def _build_server_plugins():
    conn = InMemorySQLiteConnection(name="default", schema_sql=_SERVER_SCHEMA)
    plugin = DataServerPlugin(
        connections={"default": conn},
        rpc_registries=[app_module.app.rpc],
        file_path=None,
        load_env=False,
    )

    @plugin.bind_query(app_module.app.rpc, server_arrow_seed, connection="default")
    async def _arrow_seed(_client: object, _params: SyncCursorParams) -> ArrowSeedPayload:
        db = inject_connection("default")
        res = await db.execute_query_sql(
            "SELECT id, label, score FROM notes ORDER BY id",
            {},
            list[NoteRow],
        )
        arrow_bytes = ArrowTableBytes(
            data=b"ARROW" + b"\x01\x02\x03\x04", schema_hint="id,label,score", row_count=len(res)
        )
        return ArrowSeedPayload(arrow=arrow_bytes, rows=res, cursor="c1")

    @plugin.bind_query(app_module.app.rpc, server_delta_sync, connection="default")
    async def _delta_sync(_client: object, params: SyncCursorParams) -> SyncBatch:
        assert params.cursor == "c1"
        return SyncBatch(
            rows=[
                NoteRow(id=2, label="srv-two-updated", score=30),
                NoteRow(id=3, label="srv-three", score=40),
            ],
            deleted_ids=[1],
            cursor="c2",
        )

    return [plugin]


config = WebComPyBuildConfig(
    app_module,
    dependencies=["webcompy-data"],
    static_files_dir="../static",
    serve_all_deps=False,
    wheel_mode="split",
    server=WebComPyServerConfig(plugins=_build_server_plugins),
)
