from __future__ import annotations

import worker_app.app as app_module

from webcompy_cli.config import WebComPyBuildConfig

config = WebComPyBuildConfig(
    app_module,
    dependencies=[],
    serve_all_deps=False,
    wheel_mode="split",
)
