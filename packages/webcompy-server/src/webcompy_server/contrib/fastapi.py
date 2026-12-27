"""FastAPI integration providing typed JSON responses and lifespan composition."""

from __future__ import annotations

import contextlib
from collections.abc import AsyncGenerator, Callable
from contextlib import AbstractAsyncContextManager
from json import dumps as json_dumps
from typing import TYPE_CHECKING, Any, Literal

try:
    from starlette.responses import JSONResponse
except ImportError as err:
    raise ImportError(
        "webcompy_server.contrib.fastapi requires Starlette/FastAPI. Install it with: pip install fastapi"
    ) from err

from webcompy.hydration._transfer_meta import META_HEADER_NAME, encode_with_meta, merge_meta_into_body
from webcompy_server._plugin import ServerPlugin, ServerPluginRunner

if TYPE_CHECKING:
    from webcompy.di._scope import DIScope


class TypedJSONResponse(JSONResponse):
    """JSON response that encodes Python values with transfer metadata.

    Args:
        content: Value to serialize with metadata support.
        transfer_mode: Where to place metadata (``"header"`` or ``"body"``).
        **kwargs: Forwarded to ``JSONResponse``.

    """

    def __init__(
        self,
        content: Any,
        *,
        transfer_mode: Literal["header", "body"] = "header",
        **kwargs: Any,
    ) -> None:
        json_data, meta = encode_with_meta(content)
        if transfer_mode == "body":
            json_data = merge_meta_into_body(json_data, meta)
        elif meta:
            headers = dict(kwargs.pop("headers", None) or {})
            headers[META_HEADER_NAME] = json_dumps(meta, separators=(",", ":"))
            kwargs["headers"] = headers
        super().__init__(json_data, **kwargs)


class _FastAPILifespanCallable:
    def __init__(
        self,
        runner: ServerPluginRunner,
        host_lifespan: Callable[[Any], AbstractAsyncContextManager[Any]] | None,
    ) -> None:
        self.runner = runner
        self._host_lifespan = host_lifespan

    @property
    def server_scope(self) -> DIScope:
        return self.runner.server_scope

    @contextlib.asynccontextmanager
    async def __call__(self, app: Any) -> AsyncGenerator[Any]:
        await self.runner.startup()
        try:
            if self._host_lifespan is not None:
                async with self._host_lifespan(app) as state:
                    yield state
            else:
                yield
        finally:
            await self.runner.shutdown()


def create_webcompy_lifespan(
    *plugins: ServerPlugin,
    host_lifespan: Callable[[Any], AbstractAsyncContextManager[Any]] | None = None,
    scope: DIScope | None = None,
) -> _FastAPILifespanCallable:
    """Compose WebComPy :class:`ServerPlugin` lifecycles with a FastAPI lifespan.

    WebComPy plugins start in declaration order before entering
    ``host_lifespan`` and shut down in reverse order after ``host_lifespan``
    exits. The returned callable exposes ``.server_scope`` and ``.runner``.

    Args:
        *plugins: Ordered :class:`ServerPlugin` instances to manage.
        host_lifespan: Optional host FastAPI/Starlette lifespan context
            manager factory to nest inside the WebComPy plugin lifecycle.
        scope: Optional pre-created ``DIScope`` to use as ``server_scope``.

    Returns:
        A lifespan factory suitable for ``FastAPI(lifespan=...)``.

    """
    runner = ServerPluginRunner(plugins, scope=scope)
    return _FastAPILifespanCallable(runner, host_lifespan)


__all__ = ["TypedJSONResponse", "create_webcompy_lifespan"]
