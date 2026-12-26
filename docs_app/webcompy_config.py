from functools import lru_cache

import docs_app.app as app_module
from docs_app._llms import build_llms_static_routes
from webcompy_cli._workers import generate_worker_bootstrap_source
from webcompy_cli.config import LockfileSyncConfig, StaticRoute, WebComPyBuildConfig, WebComPyServerConfig


@lru_cache(maxsize=1)
def _build_sqlite_demo_executor_script() -> str:
    return generate_worker_bootstrap_source(
        "webcompy.worker._executor_worker",
        "executor_worker",
        use_files_zip=True,
    )


def _build_docs_static_routes() -> list[StaticRoute]:
    return [
        *build_llms_static_routes(),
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
