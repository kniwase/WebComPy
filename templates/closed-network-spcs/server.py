from __future__ import annotations

import os
from pathlib import Path

import snowflake.connector
from warehouse_app.app import app as webcompy_app
from warehouse_app.contracts import stream_warehouse_arrow

from webcompy.rpc import RpcRequestContext
from webcompy_data_server import DataServerPlugin, DBAPIConnection
from webcompy_server import create_prebuilt_asgi_app


def _open_spcs_snowflake(ctx: RpcRequestContext):
    user_token = ctx.headers.get("sf-context-current-user-token", "")
    token_path = Path(os.environ.get("SNOWFLAKE_SESSION_TOKEN_FILE", "/snowflake/session/token"))
    spcs_token = token_path.read_text(encoding="utf-8").strip() if token_path.is_file() else ""
    oauth_token = f"{spcs_token}.{user_token}" if spcs_token and user_token else spcs_token or user_token
    return snowflake.connector.connect(
        host=os.environ["SNOWFLAKE_HOST"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        authenticator="oauth",
        token=oauth_token,
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
    )


snowflake_conn = DBAPIConnection(
    name="snowflake",
    factory=_open_spcs_snowflake,
    scope="request",
    cache_scope="user",
    max_workers=4,
    chunk_size=5000,
    timeout_seconds=60.0,
)

data_plugin = DataServerPlugin(
    connections={"snowflake": snowflake_conn},
    rpc_registries=[webcompy_app.rpc],
    file_path=None,
    principal_resolver=lambda ctx: ctx.headers.get("sf-context-current-user"),
)

data_plugin.bind_streaming_query(
    webcompy_app.rpc,
    stream_warehouse_arrow,
    "SELECT region, revenue_usd, order_date FROM mart.daily_sales WHERE region = %(region)s",
    connection="snowflake",
    chunk_size=5000,
)

asgi_app = create_prebuilt_asgi_app(webcompy_app, server_plugins=[data_plugin])
