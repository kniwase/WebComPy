from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

import docs_app.app as app_module
from docs_app._llms import build_llms_static_routes
from webcompy_cli._runtime_downloader import download_pyscript_bundle
from webcompy_cli._utils import get_webcompy_packge_dir
from webcompy_cli._wheel_builder import make_mpy_renderer_zip, make_worker_deps_zip
from webcompy_cli._workers import generate_worker_bootstrap_source
from webcompy_cli.config import LockfileSyncConfig, StaticRoute, WebComPyBuildConfig, WebComPyServerConfig
from webcompy_server._html import PYSCRIPT_VERSION

_HYBRID_DEMO_WORKER_BOOTSTRAP = (
    "import sys\n"
    "if '.' not in sys.path:\n"
    "    sys.path.insert(0, '.')\n"
    "from hybrid_runtime_app import app\n"
    "from webcompy.ports._remote._boot import run_app_worker\n"
    "run_app_worker(app)\n"
)


@lru_cache(maxsize=1)
def _build_hybrid_demo_mpy_zip_bytes() -> bytes:
    with TemporaryDirectory() as tmp_dir:
        zip_path = make_mpy_renderer_zip(get_webcompy_packge_dir(), Path(tmp_dir))
        return zip_path.read_bytes()


@lru_cache(maxsize=1)
def _build_sqlite_demo_data_zip_bytes() -> bytes:
    import webcompy_data

    assert webcompy_data.__file__ is not None
    data_pkg_dir = Path(webcompy_data.__file__).parent
    with TemporaryDirectory() as tmp_dir:
        zip_path = make_worker_deps_zip(Path(tmp_dir), "webcompy_data", [("webcompy_data", data_pkg_dir)])
        assert zip_path is not None
        return zip_path.read_bytes()


@lru_cache(maxsize=1)
def _build_sqlite_demo_executor_script() -> str:
    return generate_worker_bootstrap_source(
        "webcompy.worker._executor_worker",
        "executor_worker",
        use_files_zip=True,
    )


@lru_cache(maxsize=2)
def _load_hybrid_demo_micropython_asset(rel_path: str) -> bytes:
    bundle = download_pyscript_bundle(
        PYSCRIPT_VERSION,
        Path(__file__).parent / ".webcompy_modules",
        include_micropython=True,
    )
    asset_path, _ = bundle[rel_path]
    return asset_path.read_bytes()


def _build_docs_static_routes() -> list[StaticRoute]:
    return [
        *build_llms_static_routes(),
        StaticRoute(
            path="/_demos/hybrid_runtime/webcompy_mpy.zip",
            handler=_build_hybrid_demo_mpy_zip_bytes,
            media_type="application/zip",
            cache_control="public, max-age=300, must-revalidate",
        ),
        StaticRoute(
            path="/_demos/hybrid_runtime/micropython/micropython.mjs",
            handler=lambda: _load_hybrid_demo_micropython_asset("micropython/micropython.mjs"),
            media_type="application/javascript; charset=utf-8",
            cache_control="public, max-age=300, must-revalidate",
        ),
        StaticRoute(
            path="/_demos/hybrid_runtime/micropython/micropython.wasm",
            handler=lambda: _load_hybrid_demo_micropython_asset("micropython/micropython.wasm"),
            media_type="application/wasm",
            cache_control="public, max-age=300, must-revalidate",
        ),
        StaticRoute(
            path="/_demos/hybrid_runtime/_wc_app_worker.py",
            handler=lambda: _HYBRID_DEMO_WORKER_BOOTSTRAP,
            media_type="text/x-python; charset=utf-8",
        ),
        StaticRoute(
            path="/_demos/local_sqlite_analytics/webcompy_data.zip",
            handler=_build_sqlite_demo_data_zip_bytes,
            media_type="application/zip",
            cache_control="public, max-age=300, must-revalidate",
        ),
        StaticRoute(
            path="/_demos/local_sqlite_analytics/_wc_executor.py",
            handler=_build_sqlite_demo_executor_script,
            media_type="text/x-python; charset=utf-8",
            cache_control="public, max-age=300, must-revalidate",
        ),
    ]


config = WebComPyBuildConfig(
    app_module,
    dependencies=[],
    resource_exclude=["llms_preamble.md", "static/**", "dist/**"],
    standalone=True,
    wheel_mode="split",
    resource_transfer="used",
    dist="dist",
    static_files_dir="static",
    lockfile_sync_config=LockfileSyncConfig(sync_group="browser"),
    server=WebComPyServerConfig(port=8080),
    static_routes=_build_docs_static_routes,
)
