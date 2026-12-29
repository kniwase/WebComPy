"""Testing utilities for WebComPy applications.

LLM-friendly documentation is published at https://webcompy.net/llms.txt
(compact: https://webcompy.net/llms-small.txt, full: https://webcompy.net/llms-full.txt).
"""

from __future__ import annotations

from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing._app import mock_app_run
from webcompy_testing._asgi import (
    create_test_asgi_app,
    format_html,
)
from webcompy_testing._asgi import (
    render_app_html_sync as render_app_html,
)
from webcompy_testing._dom import FakeDOMNode
from webcompy_testing._ports import (
    DownloadRecord,
    FakeAsyncSchedulerPort,
    FakeBlobUrlPort,
    FakeBrowserDOMPort,
    FakeBrowserFFIPort,
    FakeBrowserHostPort,
    FakeClipboardPort,
    FakeCustomElementPort,
    FakeDownloadPort,
    FakeEventSourcePort,
    FakeFetchPort,
    FakeFilePort,
    FakeHistoryPort,
    FakeIndexedDBPort,
    FakeMediaQueryPort,
    FakeStoragePort,
    FakeTransitionPort,
    FakeWebSocketPort,
    RecordedRequest,
)
from webcompy_testing._renderer import TestRenderer, TestRendererResult
from webcompy_testing._restore import restore_signal_values
from webcompy_testing._rpc import RpcTestContextHandle, test_rpc_context
from webcompy_testing._scope import create_test_app
from webcompy_testing._utils import run_sync
from webcompy_testing._worker import InProcessWorkerConnection, InProcessWorkerPort

__all__ = [
    "DownloadRecord",
    "FakeAsyncSchedulerPort",
    "FakeBlobUrlPort",
    "FakeBrowserDOMPort",
    "FakeBrowserFFIPort",
    "FakeBrowserHostPort",
    "FakeClipboardPort",
    "FakeCustomElementPort",
    "FakeDOMNode",
    "FakeDownloadPort",
    "FakeEventSourcePort",
    "FakeFetchPort",
    "FakeFilePort",
    "FakeHistoryPort",
    "FakeIndexedDBPort",
    "FakeMediaQueryPort",
    "FakeStoragePort",
    "FakeTransitionPort",
    "FakeWebSocketPort",
    "InProcessWorkerConnection",
    "InProcessWorkerPort",
    "RecordedRequest",
    "RpcTestContextHandle",
    "TestRenderer",
    "TestRendererResult",
    "VirtualDOMEvent",
    "create_test_app",
    "create_test_asgi_app",
    "format_html",
    "mock_app_run",
    "render_app_html",
    "restore_signal_values",
    "run_sync",
    "test_rpc_context",
]
