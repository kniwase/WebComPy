from typing import Any

from sales_app.contracts import CreateOrderParams, OrderFilter, create_order, list_orders
from webcompy.aio import AsyncWrapper
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html, repeat, switch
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

    return html.MAIN(
        {},
        html.H1({}, "Sales Portal"),
        html.BUTTON({"type": "button", "@click": _add_sample, "disabled": creator.is_pending}, "Create Sample Order"),
        switch(
            {"case": orders.is_loading, "generator": lambda: html.P({}, "Loading orders...")},
            default=lambda: html.UL(
                {},
                repeat(
                    rows,
                    lambda row, _k: html.LI({}, f"#{row.id} [{row.region}] ${row.total_cents / 100:.2f}"),
                    key=lambda row: row.id,
                ),
            ),
        ),
    )


app = WebComPyApp(root_component=SalesApp)
provide_data_source(ServerDataSource(transport="http"), app=app)
