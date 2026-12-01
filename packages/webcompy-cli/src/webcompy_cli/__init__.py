"""Public entry points for the ``webcompy_cli`` package.

LLM-friendly documentation is published at https://webcompy.net/llms.txt
(compact: https://webcompy.net/llms-small.txt, full: https://webcompy.net/llms-full.txt).
"""

from webcompy_cli._generate import generate_static_site
from webcompy_cli._inspect import run_inspect
from webcompy_cli._prebuild import prebuild_app
from webcompy_cli._server import create_asgi_app, run_server
from webcompy_cli._utils import discover_config

__all__ = [
    "create_asgi_app",
    "discover_config",
    "generate_static_site",
    "prebuild_app",
    "run_inspect",
    "run_server",
]
