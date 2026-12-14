from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

import docs_app.app as app_module
from docs_app._llms import build_llms_static_routes
from webcompy_cli._utils import get_webcompy_packge_dir
from webcompy_cli._wheel_builder import make_mpy_renderer_zip
from webcompy_cli.config import LockfileSyncConfig, StaticRoute, WebComPyBuildConfig, WebComPyServerConfig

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
            path="/_demos/hybrid_runtime/_wc_app_worker.py",
            handler=lambda: _HYBRID_DEMO_WORKER_BOOTSTRAP,
            media_type="text/x-python; charset=utf-8",
        ),
    ]


config = WebComPyBuildConfig(
    app_module,
    dependencies=[],
    resource_exclude=["llms_preamble.md", "static/**", "dist/**"],
    standalone=True,
    wheel_mode="split",
    runtime_mode="micropython-worker",
    resource_transfer="used",
    dist="dist",
    static_files_dir="static",
    lockfile_sync_config=LockfileSyncConfig(sync_group="browser"),
    server=WebComPyServerConfig(port=8080),
    static_routes=_build_docs_static_routes,
)
