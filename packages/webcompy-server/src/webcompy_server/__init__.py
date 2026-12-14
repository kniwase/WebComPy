"""Server-side rendering entry points for WebComPy.

LLM-friendly documentation is published at https://webcompy.net/llms.txt
(compact: https://webcompy.net/llms-small.txt, full: https://webcompy.net/llms-full.txt).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from webcompy_server._asgi import WEBCOMPY_PREBUILT_DIR_ENV, create_prebuilt_asgi_app
from webcompy_server._context import ServerRenderContext
from webcompy_server._html import generate_html
from webcompy_server._plugin import (
    NextServerRpcCall,
    ServerPlugin,
    ServerRpcCall,
    ServerRpcCallKind,
    ServerRpcMiddleware,
    compose_server_lifespan,
)
from webcompy_server._prebuild import (
    PREBUILD_MANIFEST_FILENAME,
    PREBUILD_SCHEMA_VERSION,
    PrebuildManifest,
    PrebuildStaticRouteMeta,
    load_prebuild_manifest,
)
from webcompy_server._static_route import StaticRoute
from webcompy_server.ports._fetch import ServerFetchPort
from webcompy_server.ports._resource import InMemoryServerResourcePort, ServerResourcePort

if TYPE_CHECKING:
    from starlette.types import ASGIApp

    from webcompy.app import WebComPyApp
    from webcompy.ports._resource import ResourcePort


def configure_server_context(
    app: WebComPyApp,
    *,
    resource_port: ResourcePort | None = None,
    root_app: ASGIApp | None = None,
) -> None:
    """Switch a ``WebComPyApp`` to server-side rendering.

    Sets ``ServerRenderContext`` as the application's render context
    class and installs a fresh ``ServerFetchPort``, preserving any
    external HTTP client configured on a previously installed server
    fetch port.

    Args:
        app: Application to switch to server-side rendering.
        resource_port: Optional ``ResourcePort`` serving app-package
            resources; when ``None``, any existing resource port is left
            unchanged.
        root_app: Optional host ASGI application used for self-site
            fetches. When given, page routes under the configured base
            URL are blocked during SSR to prevent recursive self-fetches,
            and the fetch port is marked as embedded.

    """
    app._render_context_class = ServerRenderContext
    old_port = app._server_fetch_port
    fetch_port = ServerFetchPort(external_client=old_port._external_client if old_port is not None else None)
    app._server_fetch_port = fetch_port
    if resource_port is not None:
        app._server_resource_port = resource_port
    if root_app is not None:
        prefix = app.config.base_url.strip("/")
        blocked_paths = [
            f"{prefix}/{route[0].lstrip('/')}" if route[0] else prefix
            for route in (app.routes or [])
            if route[3] is not None
        ]
        fetch_port.configure(
            root_app,
            blocked_paths,
            base_url=app.config.base_url,
            embedded=True,
        )


__all__ = [
    "PREBUILD_MANIFEST_FILENAME",
    "PREBUILD_SCHEMA_VERSION",
    "WEBCOMPY_PREBUILT_DIR_ENV",
    "InMemoryServerResourcePort",
    "NextServerRpcCall",
    "PrebuildManifest",
    "PrebuildStaticRouteMeta",
    "ServerPlugin",
    "ServerRenderContext",
    "ServerResourcePort",
    "ServerRpcCall",
    "ServerRpcCallKind",
    "ServerRpcMiddleware",
    "StaticRoute",
    "compose_server_lifespan",
    "configure_server_context",
    "create_prebuilt_asgi_app",
    "generate_html",
    "load_prebuild_manifest",
]
