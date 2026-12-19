import sales_app.app as app_module
from webcompy_cli.config import WebComPyBuildConfig

config = WebComPyBuildConfig(
    app_module,
    dependencies=["webcompy-data"],
    wheel_mode="split",
)
