from dataclasses import dataclass

from webcompy.data import MutationContract, QueryContract


@dataclass(frozen=True)
class OrderFilter:
    region: str = "all"


@dataclass(frozen=True)
class OrderRow:
    id: int
    region: str
    total_cents: int


@dataclass(frozen=True)
class OrderList:
    items: list[OrderRow]


@dataclass(frozen=True)
class CreateOrderParams:
    region: str
    total_cents: int


@dataclass(frozen=True)
class CreateOrderResult:
    id: int


list_orders = QueryContract("orders.list", OrderFilter, OrderList, stale_time=10.0, tags=("orders",))
create_order = MutationContract("orders.create", CreateOrderParams, CreateOrderResult, invalidates_tags=("orders",))
