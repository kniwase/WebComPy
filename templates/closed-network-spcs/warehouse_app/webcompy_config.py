import warehouse_app.app as app_module
from webcompy_cli.config import WebComPyBuildConfig

config = WebComPyBuildConfig(
    app_module,
    dependencies=[],
    standalone=True,
    wheel_mode="split",
)
