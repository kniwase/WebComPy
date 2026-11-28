import docs_app.app as app_module
from docs_app._llms import build_llms_static_routes
from webcompy_cli.config import LockfileSyncConfig, WebComPyBuildConfig, WebComPyServerConfig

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
    static_routes=build_llms_static_routes,
)
