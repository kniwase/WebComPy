from __future__ import annotations

import contextvars
from typing import Any, ClassVar, cast

from webcompy.components._component import _active_app_context, _get_app_instance, _set_app_instance
from webcompy.components._generator import define_component
from webcompy.di._scope import _active_di_scope, _get_app_di_scope
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.utils import is_live_client
from webcompy.utils._environment import _get_live_client_fallback, _live_client_cv
from webcompy_server._context import ServerRenderContext
from webcompy_testing import FakeBrowserDOMPort, TestRenderer, create_test_app


class _LiveClientServerRenderContext(ServerRenderContext):
    _is_live_client: ClassVar[bool] = True

    def _register_ports(self) -> None:
        super()._register_ports()
        assert self._di_scope is not None
        self._di_scope.provide(DOM_PORT_KEY, FakeBrowserDOMPort())


@define_component()
def DisposeTestRoot(context):
    from webcompy.elements import raw as html

    return html.DIV({}, "hello")


class TestRenderContextDispose:
    def test_dispose_clears_references(self):
        app = create_test_app(root_component=DisposeTestRoot)
        ctx = app.create_render_context()
        assert ctx._root is not None
        assert ctx._di_scope is not None
        assert ctx._component_store is not None

        ctx.dispose()

        assert ctx._root is None
        assert ctx._di_scope is None
        assert ctx._component_store is None
        assert ctx._router is None

    def test_dispose_disposes_di_scope(self):
        app = create_test_app(root_component=DisposeTestRoot)
        ctx = app.create_render_context()
        di_scope = ctx._di_scope

        ctx.dispose()
        assert di_scope is not None
        assert di_scope._disposed is True

    def test_di_scope_children_disposed(self):
        app = create_test_app(root_component=DisposeTestRoot)
        ctx = app.create_render_context()
        di_scope = ctx._di_scope
        assert di_scope is not None
        child = di_scope.create_child()

        ctx.dispose()
        assert di_scope is not None
        assert di_scope._disposed is True
        assert child._disposed is True

    def test_dispose_marks_di_scope_disposed(self):
        app = create_test_app(root_component=DisposeTestRoot)
        ctx = app.create_render_context()
        ctx.dispose()

    def test_overlapping_contexts_disposed_lifo_leave_no_active_context(self):
        app = create_test_app(root_component=DisposeTestRoot)
        ctx1 = app.create_render_context()
        ctx2 = app.create_render_context()
        ctx2.dispose()
        assert _active_app_context.get() is ctx1
        assert _active_di_scope.get(None) is ctx1._di_scope
        assert app._render_context_cv.get() is ctx1
        ctx1.dispose()
        assert _active_app_context.get() is None
        assert _active_di_scope.get(None) is None
        assert app._render_context_cv.get() is None

    def test_overlapping_contexts_disposed_creation_order_leave_context_vars_clear(self):
        app = create_test_app(root_component=DisposeTestRoot)
        ctx1 = app.create_render_context()
        ctx2 = app.create_render_context()
        ctx1.dispose()
        assert _active_app_context.get() is ctx2
        assert _active_di_scope.get(None) is ctx2._di_scope
        assert app._render_context_cv.get() is ctx2
        ctx2.dispose()
        assert _active_app_context.get() is None
        assert _active_di_scope.get(None) is None
        assert app._render_context_cv.get() is None


class TestDisposeUnwindsActiveDescendant:
    def test_dispose_with_active_child_scope_clears_context_var(self):
        app = create_test_app(root_component=DisposeTestRoot)
        app._render_context_class = _LiveClientServerRenderContext
        ctx = app.create_render_context()
        child = cast("Any", ctx._di_scope).create_child()
        child.provide("probe-key", "probe-value")
        _active_di_scope.set(child)

        ctx.dispose()

        assert _active_di_scope.get(None) is None
        assert _get_app_di_scope() is None
        assert child._disposed is True

    def test_dispose_with_active_grandchild_scope_clears_context_var(self):
        app = create_test_app(root_component=DisposeTestRoot)
        app._render_context_class = _LiveClientServerRenderContext
        ctx = app.create_render_context()
        child = cast("Any", ctx._di_scope).create_child()
        grandchild = child.create_child()
        _active_di_scope.set(grandchild)

        ctx.dispose()

        assert _active_di_scope.get(None) is None

    def test_inject_after_dispose_ignores_disposed_scope(self):
        from webcompy.di import inject

        app = create_test_app(root_component=DisposeTestRoot)
        app._render_context_class = _LiveClientServerRenderContext
        ctx = app.create_render_context()
        child = cast("Any", ctx._di_scope).create_child()
        _active_di_scope.set(child)

        ctx.dispose()

        assert inject("probe-key", default="fallback") == "fallback"

    def test_dispose_keeps_foreign_active_scope_untouched(self):
        app = create_test_app(root_component=DisposeTestRoot)
        app._render_context_class = _LiveClientServerRenderContext
        ctx1 = app.create_render_context()
        assert ctx1._di_scope is not None
        child1 = ctx1._di_scope.create_child()
        ctx2 = app.create_render_context()
        _active_di_scope.set(child1)

        ctx2.dispose()

        assert _active_di_scope.get(None) is child1
        ctx1.dispose()


class TestBrowserFallbackRestore:
    def test_newest_disposed_restores_previous_fallback(self):
        app = create_test_app(root_component=DisposeTestRoot)
        app._render_context_class = _LiveClientServerRenderContext
        ctx1 = app.create_render_context()
        ctx2 = app.create_render_context()
        assert _get_app_instance() is ctx2
        assert _get_app_di_scope() is ctx2._di_scope
        assert _get_live_client_fallback() is True
        ctx2.dispose()
        assert _get_app_instance() is ctx1
        assert _get_app_di_scope() is ctx1._di_scope
        assert _get_live_client_fallback() is True
        assert is_live_client() is True
        ctx1.dispose()
        assert _get_app_instance() is None
        assert _get_app_di_scope() is None
        assert _get_live_client_fallback() is False
        assert is_live_client() is False

    def test_oldest_disposed_keeps_surviving_fallback(self):
        app = create_test_app(root_component=DisposeTestRoot)
        app._render_context_class = _LiveClientServerRenderContext
        ctx1 = app.create_render_context()
        ctx2 = app.create_render_context()
        ctx1.dispose()
        assert _get_app_instance() is ctx2
        assert _get_app_di_scope() is ctx2._di_scope
        assert _get_live_client_fallback() is True
        assert is_live_client() is True
        ctx2.dispose()
        assert _get_app_instance() is None
        assert _get_app_di_scope() is None
        assert _get_live_client_fallback() is False
        assert is_live_client() is False

    def test_last_dispose_walks_past_disposed_fallback_chain(self):
        app = create_test_app(root_component=DisposeTestRoot)
        app._render_context_class = _LiveClientServerRenderContext
        ctx1 = app.create_render_context()
        ctx2 = app.create_render_context()
        ctx1.dispose()
        ctx2.dispose()
        assert _get_app_instance() is None
        assert _get_app_di_scope() is None
        assert _get_live_client_fallback() is False
        assert is_live_client() is False

    def test_disposing_after_manual_app_instance_clear_clears_di_scope_and_fallback(self):
        app = create_test_app(root_component=DisposeTestRoot)
        app._render_context_class = _LiveClientServerRenderContext
        ctx = app.create_render_context()
        assert _get_app_di_scope() is ctx._di_scope
        assert _get_live_client_fallback() is True

        _set_app_instance(None)
        ctx.dispose()

        assert _get_app_instance() is None
        assert _get_app_di_scope() is None
        assert _get_live_client_fallback() is False
        assert is_live_client() is False


class TestLiveClientIsolation:
    def test_server_context_and_test_renderer_isolate_from_active_live_client(self):
        observed_in_component: list[bool] = []

        @define_component()
        def ProbeComp(context):
            from webcompy.elements import raw as html

            observed_in_component.append(is_live_client())
            return html.DIV({}, "probe")

        live_app = create_test_app(root_component=DisposeTestRoot)
        live_app._render_context_class = _LiveClientServerRenderContext
        live_ctx = live_app.create_render_context()
        try:
            assert live_ctx.is_live_client is True
            assert is_live_client() is True

            with TestRenderer.render(ProbeComp):
                assert observed_in_component == [False]
                assert is_live_client() is True

            assert is_live_client() is True

            server_app = create_test_app(root_component=DisposeTestRoot)

            def _run_server_ctx() -> bool:
                s_ctx = server_app.create_render_context()
                try:
                    assert s_ctx.is_live_client is False
                    return is_live_client()
                finally:
                    s_ctx.dispose()

            isolated_ctx = contextvars.copy_context()
            assert isolated_ctx.run(_run_server_ctx) is False
            assert is_live_client() is True
        finally:
            live_ctx.dispose()

        assert is_live_client() is False
        assert _live_client_cv.get() is None
