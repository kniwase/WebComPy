import edge_app.app as app_module
from webcompy_cli.config import WebComPyBuildConfig, WorkerBuildConfig

config = WebComPyBuildConfig(
    app_module,
    dependencies=["webcompy-data"],
    wheel_mode="split",
    workers={"edge-db": WorkerBuildConfig(dependencies=["sqlite3"])},
)
