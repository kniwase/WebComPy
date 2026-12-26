from __future__ import annotations

import os
from contextlib import AsyncExitStack
from typing import Any

from fastapi import FastAPI
from sales_app.app import app as webcompy_app
from sales_app.contracts import (
    CreateOrderParams,
    CreateOrderResult,
    OrderFilter,
    OrderList,
    OrderRow,
    create_order,
    list_orders,
)
from sales_app.webcompy_config import config as build_config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from webcompy.rpc import RpcRequestContext
from webcompy_cli import create_asgi_app
from webcompy_server import compose_server_lifespan, configure_server_context
from webcompy_server.data import AsyncClientConnection, DataServerPlugin
from webcompy_server.rpc import create_dispatcher_app


def _open_sqlalchemy() -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    dsn = os.environ["DATABASE_URL"]
    engine = create_async_engine(dsn, pool_pre_ping=True, pool_size=10, max_overflow=10)
    return engine, async_sessionmaker(engine, expire_on_commit=False)


async def _close_sqlalchemy(pair: tuple[AsyncEngine, async_sessionmaker[AsyncSession]]) -> None:
    engine, _ = pair
    await engine.dispose()


async def _healthcheck_sqlalchemy(pair: tuple[AsyncEngine, async_sessionmaker[AsyncSession]]) -> bool:
    engine, _ = pair
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return True


async def _request_scope_sqlalchemy(
    pair: tuple[AsyncEngine, async_sessionmaker[AsyncSession]],
    ctx: RpcRequestContext,
    stack: AsyncExitStack,
) -> AsyncSession:
    _, session_factory = pair
    session = await stack.enter_async_context(session_factory())
    tenant_id = ctx.headers.get("x-tenant-id", "")
    if tenant_id:
        await session.execute(text("SELECT set_config('app.tenant_id', :tid, true)"), {"tid": tenant_id})
    return session


aurora_conn = AsyncClientConnection(
    name="aurora",
    open_fn=_open_sqlalchemy,
    close_fn=_close_sqlalchemy,
    healthcheck_fn=_healthcheck_sqlalchemy,
    request_scope_fn=_request_scope_sqlalchemy,
    scope="request",
    cache_scope="user",
)

data_plugin = DataServerPlugin(
    connections={"aurora": aurora_conn},
    rpc_registries=[webcompy_app.rpc],
    principal_resolver=lambda ctx: ctx.headers.get("x-user-id"),
)


@data_plugin.bind_query(webcompy_app.rpc, list_orders, connection="aurora")
async def _handle_list_orders(session: AsyncSession, params: OrderFilter) -> OrderList:
    if params.region == "all":
        rows = (await session.execute(text("SELECT id, region, total_cents FROM orders ORDER BY id"))).all()
    else:
        rows = (
            await session.execute(
                text("SELECT id, region, total_cents FROM orders WHERE region = :region ORDER BY id"),
                {"region": params.region},
            )
        ).all()
    return OrderList(items=[OrderRow(id=int(r[0]), region=str(r[1]), total_cents=int(r[2])) for r in rows])


@data_plugin.bind_mutation(webcompy_app.rpc, create_order, connection="aurora")
async def _handle_create_order(session: AsyncSession, params: CreateOrderParams) -> CreateOrderResult:
    row = (
        await session.execute(
            text("INSERT INTO orders (region, total_cents) VALUES (:region, :total_cents) RETURNING id"),
            {"region": params.region, "total_cents": params.total_cents},
        )
    ).one()
    await session.commit()
    return CreateOrderResult(id=int(row[0]))


lifespan = compose_server_lifespan([data_plugin])
host = FastAPI(title="Sales Portal", lifespan=lifespan)


@host.get("/api/health")
async def health() -> dict[str, Any]:
    return {"status": "ok"}


serving = create_asgi_app(webcompy_app, build_config, mode="prod")
host.add_route(
    webcompy_app.rpc.path,
    create_dispatcher_app(webcompy_app.rpc, plugin_runner=lifespan.runner),
    methods=["POST"],
)
host.mount("/", serving.asgi)
configure_server_context(webcompy_app, root_app=host)
