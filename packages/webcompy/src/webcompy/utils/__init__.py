"""Utility helpers: environment detection, serialization checks, and text helpers."""

from webcompy.utils._environment import (
    ENVIRONMENT,
    IS_BROWSER,
    IS_BROWSER_MAIN,
    IS_EMSCRIPTEN,
    IS_SERVER,
    IS_WORKER,
    is_live_client,
)
from webcompy.utils._serialize import is_json_seriarizable
from webcompy.utils._text import strip_multiline_text

__all__ = [
    "ENVIRONMENT",
    "IS_BROWSER",
    "IS_BROWSER_MAIN",
    "IS_EMSCRIPTEN",
    "IS_SERVER",
    "IS_WORKER",
    "is_json_seriarizable",
    "is_live_client",
    "strip_multiline_text",
]
