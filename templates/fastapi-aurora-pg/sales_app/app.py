from typing import Any

from sales_app.contracts import CreateOrderParams, OrderFilter, create_order, list_orders
from webcompy.aio import AsyncWrapper
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import button, h1, li, main, p, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import use_computed, use_state
from webcompy_data import ServerDataSource, provide_data_source, use_mutation, use_query


@define_component()
def SalesApp(_: ComponentContext[None]):
    region = use_state(lambda: "all")
    orders = use_query(list_orders, lambda: OrderFilter(region=region.value))
    creator = use_mutation(create_order)

    @AsyncWrapper()
    async def _add_sample(_ev: Any) -> None:
        target_region = "emea" if region.value == "all" else region.value
        await creator.mutate(CreateOrderParams(region=target_region, total_cents=4900))

    rows = use_computed(lambda: orders.data.value.items if orders.data.value is not None else [])

    with reactive_view() as body_view:
        if orders.is_loading.value:
            body_view.set(p["Loading orders..."])
        else:
            body_view.set(
                ul[[li(key=row.id)[f"#{row.id} [{row.region}] ${row.total_cents / 100:.2f}"] for row in rows.value]]
            )

    return main[
        h1["Sales Portal"],
        button(type="button", on_click=_add_sample, disabled=creator.is_pending)["Create Sample Order"],
        body_view,
    ]


app = WebComPyApp(root_component=SalesApp)
provide_data_source(ServerDataSource(transport="http"), app=app)
