from __future__ import annotations

from typing import Literal

import prebuild_app.app as app_module
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from webcompy_cli.config import WebComPyBuildConfig
from webcompy_cli.config._server_config import WebComPyServerConfig


def _api_app() -> Starlette:
    return Starlette(routes=[Route("/ping", lambda _req: PlainTextResponse("api:ok"))])


def make_prebuild_config(
    prerender: Literal["none", "static", "all"] = "none",
    *,
    app_var: str = "app",
) -> WebComPyBuildConfig:
    return WebComPyBuildConfig(
        app_module,
        app_var=app_var,
        dependencies=[],
        serve_all_deps=False,
        prerender=prerender,
        server=WebComPyServerConfig(mounts=lambda: {"/api": _api_app()}),
    )


config = make_prebuild_config("none")
config_static = make_prebuild_config("static")
config_all = make_prebuild_config("all", app_var="app_all")
