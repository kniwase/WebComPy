from __future__ import annotations

import os
from pathlib import Path

import httpx
from edge_app.app import app as webcompy_app
from edge_app.contracts import CatalogItem, SyncDeltaBatch, SyncDeltaParams, fetch_catalog_delta
from edge_app.webcompy_config import config as build_config

from webcompy_cli import create_asgi_app
from webcompy_data_server import AsyncClientConnection, DataServerPlugin, load_secret_file


def _open_d1_client() -> httpx.AsyncClient:
    token_file = os.environ.get("D1_PROXY_TOKEN_FILE")
    if token_file and Path(token_file).is_file():
        token = load_secret_file(token_file, strict_permissions=True).get_secret_str()
    else:
        token = os.environ["D1_PROXY_TOKEN"]
    return httpx.AsyncClient(
        base_url=os.environ["D1_PROXY_URL"],
        headers={"Authorization": f"Bearer {token}"},
        timeout=10.0,
    )


async def _healthcheck_d1(client: httpx.AsyncClient) -> bool:
    resp = await client.post("/", json={"sqlKey": "catalog.health", "params": []})
    return resp.status_code == 200


d1_conn = AsyncClientConnection(
    name="d1",
    open_fn=_open_d1_client,
    close_fn=lambda client: client.aclose(),
    healthcheck_fn=_healthcheck_d1,
    scope="singleton",
    cache_scope="user",
)

data_plugin = DataServerPlugin(
    connections={"d1": d1_conn},
    rpc_registries=[webcompy_app.rpc],
    file_path=None,
    principal_resolver=lambda ctx: ctx.headers.get("x-user-id"),
)


@data_plugin.bind_query(webcompy_app.rpc, fetch_catalog_delta, connection="d1")
async def _handle_delta(client: httpx.AsyncClient, params: SyncDeltaParams) -> SyncDeltaBatch:
    cursor_num = int(params.cursor) if params.cursor else 0
    resp = await client.post("/", json={"sqlKey": "catalog.delta", "params": [cursor_num]})
    resp.raise_for_status()
    rows_raw = resp.json().get("results", [])
    items = [
        CatalogItem(
            id=int(r["id"]),
            sku=str(r["sku"]),
            title=str(r["title"]),
            price_cents=int(r["price_cents"]),
        )
        for r in rows_raw
    ]
    next_cursor = str(max((int(r["cursor_seq"]) for r in rows_raw), default=cursor_num))
    return SyncDeltaBatch(rows=items, deleted_ids=[], cursor=next_cursor)


build_config.server.plugins = [data_plugin]
serving = create_asgi_app(webcompy_app, build_config, mode="prod")
asgi_app = serving.asgi
