from webcompy.worker import inject_worker_peer

try:
    from local_sqlite_analytics.contracts import (
        RegionAggregate,
        SalesFilter,
        region_summary,
        sales_db_worker,
    )
except ImportError:
    from static._demos.local_sqlite_analytics.contracts import (  # type: ignore[import-not-found]
        RegionAggregate,
        SalesFilter,
        region_summary,
        sales_db_worker,
    )


async def aggregate_region_via_peer(region: str) -> RegionAggregate:
    peer = inject_worker_peer(sales_db_worker, shared=True)
    return await region_summary.procedure(peer, SalesFilter(region=region))
