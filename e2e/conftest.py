from __future__ import annotations

import os
import pathlib
import re
import tempfile
import weakref
from typing import TYPE_CHECKING, Any

import pytest

from webcompy_cli._runtime_downloader import _urlopen_with_retry

if TYPE_CHECKING:
    from collections.abc import Iterator

    from playwright.sync_api import Browser, BrowserContext, Page, Route

_INVALID_ARTIFACT_CHARS_RE = re.compile(r'[\\/:*?"<>|\r\n ]')
_PYODIDE_CDN_ROUTE_RE = re.compile(r"^https://cdn\.jsdelivr\.net/pyodide/v([^/]+)/full/(.+)$")
_PYODIDE_ROUTE_PATTERN = re.compile(r"^https://cdn\.jsdelivr\.net/pyodide/v[^/]+/full/")

_PYODIDE_CONTENT_TYPES = {
    ".mjs": "application/javascript",
    ".js": "application/javascript",
    ".wasm": "application/wasm",
    ".json": "application/json",
    ".zip": "application/octet-stream",
    ".whl": "application/octet-stream",
}


def sanitize_console_log_name(name: str) -> str:
    return _INVALID_ARTIFACT_CHARS_RE.sub("_", name.replace("::", "__"))


def _is_pyodide_cache_enabled(config: pytest.Config | None = None) -> bool:
    if not os.environ.get("WEBCOMPY_E2E_PYODIDE_CACHE_DIR", "").strip():
        return False
    if os.environ.get("WEBCOMPY_RUN_E2E_CDN") == "1":
        return False
    return not (config is not None and config.getoption("--include-cdn", default=False))


def _content_type_for_pyodide_asset(filename: str) -> str:
    suffix = pathlib.PurePosixPath(filename).suffix.lower()
    return _PYODIDE_CONTENT_TYPES.get(suffix, "application/octet-stream")


def _resolve_pyodide_cache_paths(
    cache_dir: pathlib.Path,
    version: str,
    rel_path: str,
) -> tuple[pathlib.Path, pathlib.Path]:
    rel = pathlib.PurePosixPath(rel_path)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"Unsafe Pyodide asset path: {rel_path!r}")
    cache_root = cache_dir.resolve()
    runtime_candidate = cache_dir / "runtime-assets" / version / "pyodide" / rel_path
    wheel_cache_dest = cache_dir / "pyodide-packages" / version / rel_path
    for candidate in (runtime_candidate, wheel_cache_dest):
        if not candidate.resolve().is_relative_to(cache_root):
            raise ValueError(f"Pyodide asset path escapes cache directory: {rel_path!r}")
    return runtime_candidate, wheel_cache_dest


def _load_or_fetch_pyodide_asset(
    url: str,
    cache_dir: pathlib.Path,
    version: str,
    rel_path: str,
) -> bytes:
    runtime_candidate, wheel_cache_dest = _resolve_pyodide_cache_paths(cache_dir, version, rel_path)
    if runtime_candidate.is_file():
        return runtime_candidate.read_bytes()
    if wheel_cache_dest.is_file():
        return wheel_cache_dest.read_bytes()

    data = _urlopen_with_retry(url, timeout=120)
    wheel_cache_dest.parent.mkdir(parents=True, exist_ok=True)
    temp_path: pathlib.Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=wheel_cache_dest.parent, delete=False) as temp_file:
            temp_file.write(data)
            temp_path = pathlib.Path(temp_file.name)
        os.replace(temp_path, wheel_cache_dest)
        temp_path = None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return data


def _handle_pyodide_route(route: Route, cache_dir: pathlib.Path) -> None:
    url = route.request.url.split("?", 1)[0]
    match = _PYODIDE_CDN_ROUTE_RE.match(url)
    if match is None:
        route.continue_()
        return
    version, rel_path = match.group(1), match.group(2)
    try:
        data = _load_or_fetch_pyodide_asset(url, cache_dir, version, rel_path)
    except ValueError:
        route.continue_()
        return
    except Exception:
        route.abort()
        return
    route.fulfill(
        status=200,
        content_type=_content_type_for_pyodide_asset(rel_path),
        headers={"Access-Control-Allow-Origin": "*"},
        body=data,
    )


def _install_pyodide_cache_interception(context: BrowserContext, cache_dir: pathlib.Path) -> None:
    def _route_handler(route: Route) -> None:
        _handle_pyodide_route(route, cache_dir)

    context.route(_PYODIDE_ROUTE_PATTERN, _route_handler)


@pytest.fixture(scope="session")
def browser(launch_browser: Any, pytestconfig: pytest.Config) -> Iterator[Browser]:
    browser_instance: Browser = launch_browser()
    if _is_pyodide_cache_enabled(pytestconfig):
        cache_dir = pathlib.Path(os.environ["WEBCOMPY_E2E_PYODIDE_CACHE_DIR"].strip())
        intercepted: weakref.WeakSet[BrowserContext] = weakref.WeakSet()
        original_new_context = browser_instance.new_context
        original_new_page = browser_instance.new_page

        def _ensure_intercepted(context: BrowserContext) -> None:
            if context in intercepted:
                return
            _install_pyodide_cache_interception(context, cache_dir)
            intercepted.add(context)

        def _new_context(*args: Any, **kwargs: Any) -> BrowserContext:
            context = original_new_context(*args, **kwargs)
            _ensure_intercepted(context)
            return context

        def _new_page(*args: Any, **kwargs: Any) -> Page:
            page = original_new_page(*args, **kwargs)
            _ensure_intercepted(page.context)
            return page

        browser_instance.new_context = _new_context
        browser_instance.new_page = _new_page
    yield browser_instance
    browser_instance.close()


def pytest_configure(config: pytest.Config) -> None:
    if os.environ.get("WEBCOMPY_RUN_E2E") != "1":
        raise pytest.UsageError(
            "E2E tests must be run via scripts/run-e2e-tests.sh\n"
            "Example: scripts/run-e2e-tests.sh components --serving-mode=static\n"
            "To run a single file: scripts/run-e2e-tests.sh --file e2e/core/test_overlay.py --serving-mode=static\n"
            "Or set WEBCOMPY_RUN_E2E=1 when invoking pytest directly.\n"
            "See scripts/run-e2e-tests.sh --help for details."
        )
