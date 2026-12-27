from dataclasses import dataclass
from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.aio import AsyncWrapper
from webcompy.ajax import HttpClient
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import code, div, h5, li, pre, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import use_reactive_list, use_state


@dataclass
class User:
    id: int
    name: str


@dataclass
class UsersResponse:
    data: list[User]


class FetchSampleStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".fetch-sample": {"padding": "var(--space-3)", "color": "var(--color-fg)"},
        ".user-data": {
            "margin": "var(--space-2) 0",
            "padding": "var(--space-3)",
            "background-color": "var(--color-bg-card)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "color": "var(--color-fg)",
        },
        ".user-data ul": {"margin": "0", "padding-left": "var(--space-4)"},
    }


@define_component("fetch-sample-app", cls=FetchSampleStyles.root)
def FetchSample(context: ComponentContext[None]):
    users = use_reactive_list(lambda: [])
    scalar_text = use_state(lambda: "")
    raw_text = use_state(lambda: "")

    @AsyncWrapper()
    async def fetch_object():
        res = await HttpClient.get("/_demos/fetch_sample/sample_object.json", response_type=UsersResponse)
        users.value = res.data

    @AsyncWrapper()
    async def fetch_array():
        res = await HttpClient.get("/_demos/fetch_sample/sample_array.json", response_type=list[User])
        users.value = res

    @AsyncWrapper()
    async def fetch_scalar():
        count = await HttpClient.get("/_demos/fetch_sample/sample_scalar.json", response_type=int)
        scalar_text.value = f"Total users: {count}"

    @AsyncWrapper()
    async def async_test():
        res = await HttpClient.get("/_demos/fetch_sample/sample_array.json")
        raw_text.value = res.text

    @context.on_after_rendering
    def _():
        fetch_object()
        fetch_array()
        fetch_scalar()
        async_test()

    with reactive_view() as users_view:
        users_view.set(
            [
                div(cls="user-data")[
                    ul[
                        li["User ID: " + str(user_data.id)],
                        li["User Name: " + user_data.name],
                    ]
                ]
                for user_data in users.value
            ]
        )

    return div(cls="fetch-sample")[
        div[
            h5["User Data"],
            users_view,
        ],
        div[
            h5["Scalar Data"],
            pre[code[scalar_text]],
        ],
        div[
            h5["Response Data"],
            pre[code[raw_text]],
        ],
    ]


app = WebComPyApp(root_component=FetchSample)
app.run()
