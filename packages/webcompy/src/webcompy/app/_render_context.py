"""Per-render context abstraction: ``RenderContext`` and its browser implementation."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar

from webcompy.app._config import WebComPyAppConfig
from webcompy.components._component import (
    _active_app_context,
    _get_app_instance,
    _set_app_instance,
)
from webcompy.components._generator import (
    ComponentStore,
    _register_deferred_components,
)
from webcompy.css._collector import CriticalCssCollector
from webcompy.di._keys import (
    _APP_KEY,
    _COMPONENT_STORE_KEY,
    _CRITICAL_CSS_KEY,
    _PRE_PAINT_SIGNALS_KEY,
    _TELEPORT_REGISTRY_KEY,
    _WORKER_CLIENT_POOL_KEY,
    RPC_REGISTRY_KEY,
)
from webcompy.di._scope import (
    DIScope,
    _active_di_scope,
    _get_app_di_scope,
    _set_app_di_scope,
)
from webcompy.elements.types._teleport import _TeleportTargetRegistry
from webcompy.exception import WebComPyException
from webcompy.hydration._report import HydrationMismatchRecord, HydrationReporter
from webcompy.router import Router
from webcompy.utils import IS_BROWSER_MAIN, is_live_client
from webcompy.utils._environment import _live_client_cv, _set_live_client_fallback

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from webcompy.app._app import WebComPyApp
    from webcompy.app._root_component import AppDocumentRoot
    from webcompy.app.styles import PrePaintStyle
    from webcompy.signal import Computed


def _detect_prerendered_theme(style_css: str) -> Any:
    from webcompy.ui.theme._theme import Theme

    if "@media (prefers-color-scheme: dark)" in style_css:
        return Theme.SYSTEM
    if "color-scheme: light" in style_css or style_css.strip() == "":
        return Theme.LIGHT
    if "color-scheme: dark" in style_css or "--color-bg:" in style_css:
        return Theme.DARK
    return None


def _provide_if_absent(scope: Any, key: object, factory: Callable[[], Any]) -> None:
    parent_scope = getattr(scope, "_parent", None)
    while isinstance(parent_scope, DIScope):
        if key in parent_scope._providers:
            return
        parent_scope = parent_scope._parent
    local_providers = getattr(scope, "_providers", None)
    if isinstance(local_providers, dict) and key in local_providers:
        return
    scope.provide(key, factory)


class RenderContext(ABC):
    """Per-render context encapsulating one application render operation.

    Owns the DI scope, component store, router clone, and document root
    used for a single render. Head management and HTML mutation calls are
    forwarded to the document root, and ``dispose`` releases all bound
    resources. ``BrowserRenderContext`` is the default implementation;
    server deployments provide their own subclass for SSR/SSG.

    Args:
        app: Application this context renders for.
        path: Initial route path to open.
        initial_theme: Initial theme override.
        cookie_header: Raw ``Cookie`` header used to resolve the initial
            theme.
        request_headers: Optional incoming HTTP request headers to forward
            on self-site SSR fetches.

    Attributes:
        hydration_report: Hydration mismatch records collected during
            this render.
        is_live_client: Whether this context drives a live interactive
            client session rather than SSR, SSG, or headless testing.
        routes: Routes exposed by the context's router, or ``None``
            when there is no router.
        router_mode: Mode of the context's router, or ``None`` when
            there is no router.
        head: Reactive head data aggregated for this context.
        scripts: Script tuples appended through this context.
        html_attrs: Document-level attributes managed by this context.
        config: The application configuration this context renders with.
        di_scope: The context's ``DIScope``.

    """

    _is_live_client: ClassVar[bool] = False
    _root: AppDocumentRoot | None
    _di_scope: DIScope | None
    _component_store: ComponentStore | None
    _router: Router | None

    @property
    def is_live_client(self) -> bool:
        """Return whether this context drives a live interactive client.

        Returns:
            ``True`` for browser or live-client worker contexts, ``False``
            for server-side or headless test rendering contexts.

        """
        return self._is_live_client

    def __init__(
        self,
        app: WebComPyApp,
        path: str | None = None,
        *,
        initial_theme: Any = None,
        cookie_header: str | None = None,
        request_headers: Mapping[str, str] | None = None,
    ) -> None:
        self._app = app
        self._config = app._config
        self._disposed = False
        self._defer_depth: int = 0
        self._deferred_callbacks: list = []
        self._hydration_in_progress: bool = False
        self._hydration_payload_closed: bool = False
        self._hydration_reporter = HydrationReporter()
        self._post_hydration_callbacks: list[Callable[[], None]] = []
        self._transfer_ordinal_counters: dict[str, int] = {}
        self._transfer_probe_depth: int = 0
        self._prev_app_instance: Any = None
        self._prev_app_di_scope: DIScope | None = None
        self._prev_active_app_context: Any = None
        self._prev_render_context_cv: Any = None
        self._prev_active_di_scope: DIScope | None = None
        self._prev_live_client_cv: bool | None = None
        self._active_app_token: Any = None
        self._render_context_cv_token: Any = None
        self._di_scope_token: Any = None
        self._live_client_token: Any = None
        self._initial_theme = initial_theme
        self._cookie_header = cookie_header or ""
        self._request_headers: dict[str, str] = dict(request_headers) if request_headers else {}

        app._record_phase("init_start")

        self._di_scope = DIScope()
        self._component_store = ComponentStore()
        self._critical_css = CriticalCssCollector()
        self._di_scope.provide(_CRITICAL_CSS_KEY, self._critical_css)
        for global_css in app._global_style_sheet_css():
            self._critical_css.collect_global(global_css)
        self._di_scope.provide(_APP_KEY, app)
        self._di_scope.provide(_COMPONENT_STORE_KEY, self._component_store)
        self._di_scope.provide(RPC_REGISTRY_KEY, lambda: app.rpc)
        self._di_scope.provide(_TELEPORT_REGISTRY_KEY, _TeleportTargetRegistry())
        self._di_scope.provide(_PRE_PAINT_SIGNALS_KEY, {})

        def _make_worker_pool():
            from webcompy.worker._composable import _WorkerClientPool

            return _WorkerClientPool(di_scope=self._di_scope)

        self._di_scope.provide(_WORKER_CLIENT_POOL_KEY, _make_worker_pool)

        self._router = None
        if app._router:
            self._router = app._router._clone_for_request()
        self._root = None

        self._prev_active_di_scope = _active_di_scope.get(None)
        self._di_scope.__enter__()
        self._di_scope_token = self._di_scope._token

        self._prev_active_app_context = _active_app_context.get()
        self._active_app_token = _active_app_context.set(self)
        self._prev_render_context_cv = self._app._render_context_cv.get()
        self._render_context_cv_token = self._app._render_context_cv.set(self)
        self._prev_live_client_cv = _live_client_cv.get()
        self._live_client_token = _live_client_cv.set(self.is_live_client)

        completed = False
        try:
            if self.is_live_client:
                self._prev_app_instance = _get_app_instance()
                self._prev_app_di_scope = _get_app_di_scope()
                _set_app_di_scope(self._di_scope)
                _set_app_instance(self)
                _set_live_client_fallback(True)

            self._register_ports()

            _register_deferred_components()

            app._plugin_manager.init_render_context(self)

            self._assemble_fetch_middleware()

            from webcompy.ui.theme._manager import ThemeManager
            from webcompy.ui.theme._theme import THEME_KEY, Theme

            theme_value = self._initial_theme
            if theme_value is None:
                if is_live_client():
                    from webcompy.ui.theme._cookie import read_theme_cookie_value

                    theme_value = read_theme_cookie_value()
                if theme_value is None:
                    config_theme = self._config.theme
                    if config_theme is not None and "default" in config_theme:
                        theme_value = Theme(config_theme["default"])
                    else:
                        theme_value = Theme.SYSTEM
            if not isinstance(theme_value, Theme):
                try:
                    theme_value = Theme(str(theme_value).lower())
                except ValueError:
                    theme_value = Theme.SYSTEM
            initial_for_manager = theme_value
            pending_theme: Any = None
            if is_live_client() and self._app._hydrate and self._initial_theme is None:
                from webcompy.ports._keys import DOM_PORT_KEY

                dom_port = self._di_scope.inject(DOM_PORT_KEY, default=None)
                if dom_port is not None:
                    style_el = dom_port.query_selector('style[data-webcompy-dynamic="0"]')
                    if style_el is not None:
                        raw_ssr = style_el.getAttribute("data-webcompy-ssr-variant")
                        prerendered: Any = None
                        if isinstance(raw_ssr, str) and raw_ssr:
                            try:
                                prerendered = Theme(raw_ssr.lower())
                            except ValueError:
                                prerendered = None
                        if prerendered is None:
                            prerendered = _detect_prerendered_theme(str(style_el.textContent or ""))
                        if prerendered is not None and prerendered is not theme_value:
                            pending_theme = theme_value
                            initial_for_manager = prerendered
            manager = ThemeManager(self._app, self, initial_for_manager)
            self._di_scope.provide(THEME_KEY, manager)
            if pending_theme is not None:
                self._add_post_hydration_callback(lambda _m=manager, _t=pending_theme: _m._apply_without_persist(_t))

            self._app._record_phase("imports_done")

            from webcompy.app._root_component import AppDocumentRoot

            def _before_root_setup(root: AppDocumentRoot) -> None:
                self._root = root
                manager.register_style()
                app._apply_deferred_ops(self)

            self._root = AppDocumentRoot(
                app._root_component_def,
                self._router,
                self._di_scope,
                app=self._app,
                _before_setup=_before_root_setup,
            )

            if self._router and path is not None:
                self._root.set_path(path)

            self._app._record_phase("init_done")
            completed = True
        finally:
            if not completed:
                self.dispose()

    def _add_global_style_sheet(self, css_text: str) -> None:
        self._critical_css.collect_global(css_text)

    @abstractmethod
    def _register_ports(self) -> None: ...

    def _assemble_fetch_middleware(self) -> None:
        """Wrap the fetch port in the registry's middleware chain lazily."""
        from webcompy.ports._keys import FETCH_MIDDLEWARE_KEY, FETCH_PORT_KEY

        scope = self._di_scope
        assert scope is not None
        if FETCH_PORT_KEY not in scope._providers or FETCH_MIDDLEWARE_KEY not in scope._providers:
            return
        raw_port_provider = scope._providers[FETCH_PORT_KEY]

        def _make_wrapped_fetch_port() -> Any:
            from webcompy.ports._middleware import _MiddlewareFetchPort

            base_port = (
                raw_port_provider()
                if (callable(raw_port_provider) and not isinstance(raw_port_provider, type))
                else raw_port_provider
            )
            if base_port is None:
                return None
            registry = scope.inject(FETCH_MIDDLEWARE_KEY, default=None)  # type: ignore[type-var]
            if registry is None:
                return base_port
            return _MiddlewareFetchPort(base_port, registry)  # type: ignore[arg-type]

        scope.provide(FETCH_PORT_KEY, _make_wrapped_fetch_port)  # type: ignore[type-var]

    async def render_html(self, **kwargs: Any) -> str:
        """Render the document into an HTML string.

        Args:
            **kwargs: Keyword arguments forwarded through the render pipeline.

        Returns:
            The generated HTML string.

        Raises:
            WebComPyException: Always, because the browser context cannot
                produce an HTML string.

        """
        raise WebComPyException("render_html() is not available in the browser render context")

    @property
    def hydration_report(self) -> tuple[HydrationMismatchRecord, ...]:
        """Return the hydration mismatch records collected during this render.

        Returns:
            Tuple of hydration mismatch records.

        """
        return tuple(self._hydration_reporter.records)

    @property
    def routes(self):
        """Return the routes of this context.

        Returns:
            The routes exposed by the context's router, or ``None`` when
            there is no router.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.routes

    @property
    def router_mode(self):
        """Return the router mode of this context.

        Returns:
            The mode of the context's router, or ``None`` when there is
            no router.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.router_mode

    def set_path(self, path: str):
        """Open the given route path.

        Args:
            path: The route path to open.

        Returns:
            The result of the underlying navigation of the document root.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.set_path(path)

    @property
    def head(self):
        """Return the reactive head data of the document.

        Returns:
            The head data aggregated for this context.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.head

    @property
    def scripts(self):
        """Return the scripts appended to the document body.

        Returns:
            List of script tuples appended through this context.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.scripts

    def set_title(self, title: str) -> None:
        """Set the document title.

        Args:
            title: The document title to set.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.set_title(title)

    def set_meta(self, key: str, attributes: dict[str, str]) -> None:
        """Add or replace a meta tag in the document head.

        Args:
            key: Identifier of the meta tag.
            attributes: HTML attributes of the meta tag.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.set_meta(key, attributes)

    def append_link(self, attributes: dict[str, str]) -> None:
        """Append a link element to the document head.

        Args:
            attributes: HTML attributes of the link element.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.append_link(attributes)

    def append_script(
        self,
        attributes: dict[str, str],
        script: str | None = None,
        in_head: bool = False,
        pre_paint: bool = False,
    ) -> None:
        """Append a script element.

        Args:
            attributes: HTML attributes of the script element.
            script: Inline script body when the script is inlined.
            in_head: Whether the script goes in ``<head>`` instead of ``<body>``.
            pre_paint: Whether to schedule the script synchronously in the
                ``<head>`` pre-paint slot before stylesheets.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.append_script(attributes, script, in_head, pre_paint=pre_paint)

    def _add_post_hydration_callback(self, callback: Callable[[], None]) -> None:
        self._post_hydration_callbacks.append(callback)

    def _flush_post_hydration_callbacks(self) -> None:
        callbacks = list(self._post_hydration_callbacks)
        self._post_hydration_callbacks.clear()
        for callback in callbacks:
            callback()

    def append_style(self, content: Any) -> None:
        """Inject an app-level style.

        Args:
            content: CSS content, a reactive ``Computed`` producing it, a
                declarative ``PrePaintStyle`` descriptor, or a
                ``GlobalStyleSheet`` subclass or instance.

        Raises:
            TypeError: If ``content`` is not one of the accepted style types.

        """
        self._check_disposed()
        from webcompy.app.styles import PrePaintStyle
        from webcompy.css._stylesheet import GlobalStyleSheet, _compile_global_stylesheet
        from webcompy.signal import Computed

        is_global_sheet = (isinstance(content, type) and issubclass(content, GlobalStyleSheet)) or isinstance(
            content, GlobalStyleSheet
        )
        if is_global_sheet:
            css_text = _compile_global_stylesheet(content)
            self._app._register_global_style_sheet(content)
            if css_text:
                self._critical_css.collect_global(css_text)
            return None
        if not isinstance(content, (str, Computed, PrePaintStyle)):
            raise TypeError(
                "append_style() expects str, Computed[str], PrePaintStyle, or GlobalStyleSheet "
                f"(got {type(content).__name__})"
            )
        assert self._root is not None
        return self._root.append_style(content)

    def _attach_pre_paint_binding_for_style(
        self,
        target_style: str | Computed[str],
        spec: PrePaintStyle,
        ssr_variant: str,
    ) -> None:
        self._check_disposed()
        if self._root is not None:
            self._root._attach_pre_paint_binding_for_style(target_style, spec, ssr_variant)

    def set_head(self, head: Any) -> None:
        """Replace the head VDOM of the document.

        Args:
            head: The new head data.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.set_head(head)

    def update_head(self, head: Any) -> None:
        """Merge data into the head VDOM of the document.

        Args:
            head: Head data merged into the current head.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.update_head(head)

    def set_html_attr(self, key: str, value: Any) -> None:
        """Set an attribute on the document element.

        Args:
            key: Attribute name.
            value: Attribute value.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.set_html_attr(key, value)

    def remove_html_attr(self, key: str) -> None:
        """Remove an attribute from the document element.

        Args:
            key: Attribute name.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.remove_html_attr(key)

    @property
    def html_attrs(self):
        """Return the attributes managed on the document element.

        Returns:
            The document-level attributes of this context.

        """
        self._check_disposed()
        assert self._root is not None
        return self._root.html_attrs

    def dispose(self) -> None:
        """Release all resources bound to this render context.

        Restores any previously active contexts, exits and disposes the
        DI scope, and cleans up head consumers. Calling ``dispose`` more
        than once is a no-op.

        """
        if self._disposed:
            return
        self._disposed = True

        def _next_live_ctx(start):
            cur = start
            while cur is not None and getattr(cur, "_disposed", False):
                nxt = getattr(cur, "_prev_active_app_context", None)
                if nxt is None:
                    nxt = getattr(cur, "_prev_app_instance", None)
                cur = nxt
            return cur

        def _next_live_render_ctx(start):
            cur = start
            while cur is not None and getattr(cur, "_disposed", False):
                nxt = getattr(cur, "_prev_render_context_cv", None)
                if nxt is None:
                    nxt = getattr(cur, "_prev_app_instance", None)
                cur = nxt
            return cur

        def _find_next_live_di(start_ctx):
            cur = start_ctx
            while cur is not None:
                di = getattr(cur, "_prev_active_di_scope", None)
                if di is not None and not getattr(di, "_disposed", False):
                    return di
                if not getattr(cur, "_disposed", False):
                    di = getattr(cur, "_di_scope", None)
                    if di is not None and not getattr(di, "_disposed", False):
                        return di
                nxt = getattr(cur, "_prev_active_app_context", None) or getattr(cur, "_prev_app_instance", None)
                cur = nxt
            return None

        di_scope = self._di_scope
        root = self._root
        if root is not None and di_scope is not None:
            cleanup_di_token = _active_di_scope.set(di_scope)
            cleanup_lc_token = _live_client_cv.set(self.is_live_client)
            try:
                root._head_element._cleanup_consumers()
            finally:
                _live_client_cv.reset(cleanup_lc_token)
                _active_di_scope.reset(cleanup_di_token)

        if _active_app_context.get() is self:
            if self._active_app_token is not None:
                try:
                    _active_app_context.reset(self._active_app_token)
                except (RuntimeError, ValueError):
                    _active_app_context.set(self._prev_active_app_context)
            cur = _active_app_context.get()
            live = _next_live_ctx(cur)
            if live is not cur:
                _active_app_context.set(live)
            if live is not None:
                _live_client_cv.set(live.is_live_client)
            else:
                outermost = self
                walk = cur
                while walk is not None and getattr(walk, "_disposed", False):
                    outermost = walk
                    nxt = getattr(walk, "_prev_active_app_context", None)
                    if nxt is None:
                        nxt = getattr(walk, "_prev_app_instance", None)
                    walk = nxt
                if outermost is self and self._live_client_token is not None:
                    try:
                        _live_client_cv.reset(self._live_client_token)
                    except (RuntimeError, ValueError):
                        _live_client_cv.set(self._prev_live_client_cv)
                else:
                    _live_client_cv.set(getattr(outermost, "_prev_live_client_cv", None))
        if self._app._render_context_cv.get() is self:
            if self._render_context_cv_token is not None:
                try:
                    self._app._render_context_cv.reset(self._render_context_cv_token)
                except (RuntimeError, ValueError):
                    self._app._render_context_cv.set(self._prev_render_context_cv)
            cur = self._app._render_context_cv.get()
            live = _next_live_render_ctx(cur)
            if live is not cur:
                self._app._render_context_cv.set(live)
        self._restore_browser_fallback()
        assert di_scope is not None
        active_di = _active_di_scope.get(None)
        node = active_di
        while node is not None and node is not di_scope:
            node = getattr(node, "_parent", None)
        if node is not None and self._di_scope_token is not None:
            try:
                _active_di_scope.reset(self._di_scope_token)
            except (RuntimeError, ValueError):
                _active_di_scope.set(None)  # type: ignore[arg-type]
            cur_di = _active_di_scope.get(None)
            if cur_di is not None and getattr(cur_di, "_disposed", False):
                live_di = _find_next_live_di(self._prev_active_app_context)
                _active_di_scope.set(live_di)  # type: ignore[arg-type]
        self._di_scope_token = None
        if di_scope._token is not None:
            di_scope._token = None
        from webcompy.di._keys import _STORAGE_SYNC_REGISTRY_KEY
        from webcompy.ports._keys import INDEXED_DB_PORT_KEY, STORAGE_PORT_KEY

        raw_worker_pool = di_scope._providers.get(_WORKER_CLIENT_POOL_KEY)
        if raw_worker_pool is not None and not callable(raw_worker_pool):
            dispose_fn = getattr(raw_worker_pool, "dispose", None)
            if callable(dispose_fn):
                dispose_fn()
        for cleanup_key in (STORAGE_PORT_KEY, _STORAGE_SYNC_REGISTRY_KEY):
            raw_provider = di_scope._providers.get(cleanup_key)
            if raw_provider is not None and not callable(raw_provider):
                dispose_fn = getattr(raw_provider, "dispose", None)
                if callable(dispose_fn):
                    dispose_fn()
        raw_idb = di_scope._providers.get(INDEXED_DB_PORT_KEY)
        if raw_idb is not None and not callable(raw_idb):
            close_fn = getattr(raw_idb, "close", None)
            if callable(close_fn):
                close_fn()
        di_scope.__exit__(None, None, None)
        di_scope.dispose()
        self._post_hydration_callbacks.clear()
        self._root = None
        self._di_scope = None
        self._component_store = None
        self._router = None

    def _restore_browser_fallback(self) -> None:
        """Restore the previous live-client fallback when disposing the current one.

        The module-level fallbacks (``_app_instance``, ``_app_di_scope``, and
        the live-client fallback flag) hold only the most recently created live
        context. When a context that is no longer the current fallback is
        disposed, the surviving fallback is left untouched. When the disposed
        context IS the current fallback (or still holds ``_app_di_scope``),
        the previously registered context (walking past any already-disposed
        contexts) is restored so overlapping live-client contexts keep working
        after disposal in any order.
        """
        is_current_app = _get_app_instance() is self
        is_current_scope = self._di_scope is not None and _get_app_di_scope() is self._di_scope
        if not is_current_app and not is_current_scope:
            return
        candidate = self._prev_app_instance
        candidate_scope = self._prev_app_di_scope
        while candidate is not None and getattr(candidate, "_disposed", False):
            candidate_scope = candidate._prev_app_di_scope
            candidate = candidate._prev_app_instance
        if is_current_app:
            _set_app_instance(candidate)
            _set_app_di_scope(candidate_scope)
            _set_live_client_fallback(bool(candidate is not None and candidate.is_live_client))
        else:
            _set_app_di_scope(candidate_scope)
            if _get_app_instance() is None:
                _set_live_client_fallback(bool(candidate is not None and candidate.is_live_client))

    def _check_disposed(self) -> None:
        if self._disposed:
            raise RuntimeError("RenderContext has been disposed")

    @property
    def config(self) -> WebComPyAppConfig:
        """Return the application configuration.

        Returns:
            The ``WebComPyAppConfig`` of the application.

        """
        return self._config

    def _next_transfer_id(self, component_name: str) -> str:
        from webcompy.components._libs import generate_id

        if self._transfer_probe_depth > 0:
            return generate_id(component_name)
        ordinal = self._transfer_ordinal_counters.get(component_name, 0)
        self._transfer_ordinal_counters[component_name] = ordinal + 1
        return f"{generate_id(component_name)}#{ordinal}"

    @property
    def di_scope(self) -> DIScope:
        """Return the DI scope of this context.

        Returns:
            The ``DIScope`` owning this context's provided values.

        """
        self._check_disposed()
        assert self._di_scope is not None
        return self._di_scope

    def provide(self, key: object, value: Any) -> None:
        """Provide a value in the DI scope of this context.

        Args:
            key: Injection key the value is registered under.
            value: Value provided under ``key``.

        """
        self._check_disposed()
        assert self._di_scope is not None
        self._di_scope.provide(key, value)


class BrowserRenderContext(RenderContext):
    _is_live_client: ClassVar[bool] = True

    def _register_ports(self) -> None:
        from webcompy.di._keys import RPC_MIDDLEWARE_KEY
        from webcompy.ports._browser._async_scheduler import BrowserAsyncSchedulerPort
        from webcompy.ports._browser._dom import BrowserDOMPort
        from webcompy.ports._browser._ffi import BrowserFFIPort
        from webcompy.ports._browser._history import BrowserHistoryPort
        from webcompy.ports._browser._host import BrowserHostPort
        from webcompy.ports._keys import (
            ASYNC_SCHEDULER_PORT_KEY,
            BLOB_URL_PORT_KEY,
            CLIPBOARD_PORT_KEY,
            COOKIE_PORT_KEY,
            CUSTOM_ELEMENT_PORT_KEY,
            DOM_PORT_KEY,
            DOWNLOAD_PORT_KEY,
            EVENT_SOURCE_PORT_KEY,
            FETCH_MIDDLEWARE_KEY,
            FETCH_PORT_KEY,
            FFI_PORT_KEY,
            FILE_PORT_KEY,
            HISTORY_PORT_KEY,
            HOST_PORT_KEY,
            INDEXED_DB_PORT_KEY,
            MARKDOWN_PORT_KEY,
            MEDIA_QUERY_PORT_KEY,
            RESOURCE_PORT_KEY,
            STORAGE_PORT_KEY,
            TRANSITION_PORT_KEY,
            WEBSOCKET_PORT_KEY,
            WORKER_PORT_KEY,
        )

        assert self._di_scope is not None
        router_mode = self._router.__mode__ if self._router else "history"
        self._di_scope.provide(ASYNC_SCHEDULER_PORT_KEY, BrowserAsyncSchedulerPort())
        dom_port = BrowserDOMPort()
        self._di_scope.provide(DOM_PORT_KEY, dom_port)
        self._di_scope.provide(FFI_PORT_KEY, BrowserFFIPort())
        history_port = BrowserHistoryPort(mode=router_mode, base_url=self._config.base_url)
        self._di_scope.provide(HISTORY_PORT_KEY, history_port)
        host_port = BrowserHostPort()
        self._di_scope.provide(HOST_PORT_KEY, host_port)

        def _make_cookie_port():
            from webcompy.ports._browser._cookie import BrowserCookiePort

            return BrowserCookiePort()

        def _make_storage_port():
            from webcompy.ports._browser._storage import BrowserStoragePort

            return BrowserStoragePort()

        def _make_custom_element_port():
            from webcompy.ports._browser._custom_element import BrowserCustomElementPort

            return BrowserCustomElementPort()

        def _make_event_source_port():
            from webcompy.ports._browser._event_source import BrowserEventSourcePort

            return BrowserEventSourcePort()

        def _make_fetch_port():
            from webcompy.ports._browser._fetch import BrowserFetchPort

            return BrowserFetchPort()

        def _make_resource_port():
            from webcompy.ports._browser._resource import BrowserResourcePort

            resource_version: str | None = None
            from webcompy.ports._browser._raw import browser as _raw_browser

            if _raw_browser is not None:
                host = getattr(_raw_browser.globalThis, "__webcompy_host__", None)
                raw_host_version = getattr(host, "resourceVersion", None) if host is not None else None
                if isinstance(raw_host_version, str) and raw_host_version.strip():
                    resource_version = raw_host_version.strip()
            if resource_version is None:
                try:
                    meta_el = dom_port.query_selector('meta[name="webcompy-resource-version"]')
                except ValueError:
                    meta_el = None
                if meta_el is not None:
                    raw_version = meta_el.getAttribute("content")
                    if isinstance(raw_version, str) and raw_version.strip():
                        resource_version = raw_version.strip()
            return BrowserResourcePort(self._config.base_url, resource_version=resource_version)

        def _make_media_query_port():
            from webcompy.ports._browser._media_query import BrowserMediaQueryPort

            return BrowserMediaQueryPort()

        def _make_markdown_port():
            from webcompy.template._markdown_default import DefaultMarkdownParser

            return DefaultMarkdownParser()

        def _make_transition_port():
            from webcompy.ports._browser._transition import BrowserTransitionPort

            return BrowserTransitionPort()

        def _make_websocket_port():
            from webcompy.ports._browser._websocket import BrowserWebSocketPort

            return BrowserWebSocketPort()

        def _make_worker_port():
            from webcompy.ports._browser._worker import BrowserWorkerPort

            return BrowserWorkerPort()

        def _make_blob_url_port():
            from webcompy.ports._browser._blob_url import BrowserBlobUrlPort

            return BrowserBlobUrlPort()

        def _make_file_port():
            from webcompy.ports._browser._file import BrowserFilePort

            return BrowserFilePort()

        def _make_download_port():
            from webcompy.ports._browser._download import BrowserDownloadPort

            return BrowserDownloadPort()

        def _make_clipboard_port():
            from webcompy.ports._browser._clipboard import BrowserClipboardPort

            return BrowserClipboardPort()

        def _make_indexed_db_port():
            from webcompy.ports._browser._indexed_db import BrowserIndexedDBPort

            return BrowserIndexedDBPort()

        def _make_fetch_middleware():
            from webcompy.ports._middleware import FetchMiddlewareRegistry

            return FetchMiddlewareRegistry()

        def _make_rpc_middleware():
            from webcompy.rpc._middleware import RpcMiddlewareRegistry

            return RpcMiddlewareRegistry()

        self._di_scope.provide(COOKIE_PORT_KEY, _make_cookie_port)
        self._di_scope.provide(STORAGE_PORT_KEY, _make_storage_port)
        self._di_scope.provide(CUSTOM_ELEMENT_PORT_KEY, _make_custom_element_port)
        self._di_scope.provide(EVENT_SOURCE_PORT_KEY, _make_event_source_port)
        self._di_scope.provide(FETCH_PORT_KEY, _make_fetch_port)
        self._di_scope.provide(RESOURCE_PORT_KEY, _make_resource_port)
        self._di_scope.provide(MEDIA_QUERY_PORT_KEY, _make_media_query_port)
        self._di_scope.provide(MARKDOWN_PORT_KEY, _make_markdown_port)
        self._di_scope.provide(TRANSITION_PORT_KEY, _make_transition_port)
        self._di_scope.provide(WEBSOCKET_PORT_KEY, _make_websocket_port)
        self._di_scope.provide(WORKER_PORT_KEY, _make_worker_port)
        self._di_scope.provide(BLOB_URL_PORT_KEY, _make_blob_url_port)
        self._di_scope.provide(FILE_PORT_KEY, _make_file_port)
        self._di_scope.provide(DOWNLOAD_PORT_KEY, _make_download_port)
        _provide_if_absent(self._di_scope, CLIPBOARD_PORT_KEY, _make_clipboard_port)
        self._di_scope.provide(INDEXED_DB_PORT_KEY, _make_indexed_db_port)
        self._di_scope.provide(FETCH_MIDDLEWARE_KEY, _make_fetch_middleware)
        self._di_scope.provide(RPC_MIDDLEWARE_KEY, _make_rpc_middleware)

        if self._config.scroll_restoration and IS_BROWSER_MAIN:
            from webcompy.ports._browser._raw import browser as _raw_browser
            from webcompy.router._scroll import BrowserScrollManager

            assert _raw_browser is not None
            history_port.set_scroll_manager(
                BrowserScrollManager(host_port, _raw_browser.window, router=self._router),
            )

        self._load_static_asset_manifest()
        self._load_hydration_payload()

    def _load_static_asset_manifest(self) -> None:
        import json
        from types import MappingProxyType

        from webcompy.di._keys import STATIC_ASSET_MANIFEST_KEY
        from webcompy.ports._keys import DOM_PORT_KEY

        assert self._di_scope is not None
        manifest_map: dict[str, str] = {}
        dom_port = self._di_scope.inject(DOM_PORT_KEY, default=None)
        if dom_port is not None:
            try:
                manifest_el = dom_port.query_selector("#wc-manifest")
            except ValueError:
                manifest_el = None
            if manifest_el is not None:
                raw_text = str(manifest_el.textContent or "")
                if raw_text:
                    try:
                        parsed = json.loads(raw_text)
                        static_assets = parsed.get("static_assets") if isinstance(parsed, dict) else None
                        if isinstance(static_assets, dict):
                            manifest_map = {
                                k: v for k, v in static_assets.items() if isinstance(k, str) and isinstance(v, str)
                            }
                    except Exception:
                        manifest_map = {}
        self._di_scope.provide(STATIC_ASSET_MANIFEST_KEY, MappingProxyType(manifest_map))

    def _load_hydration_payload(self) -> None:
        from webcompy.di._keys import (
            HYDRATION_DATA_KEY,
            HYDRATION_SIGNAL_DATA_KEY,
            RESOURCE_DATA_KEY,
        )
        from webcompy.hydration._payload import deserialize_payload
        from webcompy.ports._keys import DOM_PORT_KEY, FETCH_PORT_KEY

        assert self._di_scope is not None
        dom_port = self._di_scope.inject(DOM_PORT_KEY, default=None)
        if dom_port is None:
            return
        data_el = dom_port.query_selector("#__webcompy_data__")
        if data_el is None:
            return
        try:
            payload = deserialize_payload(str(data_el.textContent))
            if payload is not None:
                if payload.fetches:
                    fetch_port = self._di_scope.inject(FETCH_PORT_KEY, default=None)
                    if fetch_port is not None and hasattr(fetch_port, "populate_from_transfer"):
                        fetch_port.populate_from_transfer(payload.fetches)
                self._di_scope.provide(HYDRATION_DATA_KEY, payload.async_results)
                self._di_scope.provide(HYDRATION_SIGNAL_DATA_KEY, payload.signals)
                self._di_scope.provide(RESOURCE_DATA_KEY, payload.resources)
        except Exception as exc:
            logging.getLogger(__name__).warning("Failed to load hydration payload: %s", exc)
        finally:
            data_el.remove()
