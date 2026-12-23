from __future__ import annotations

import re
from pathlib import Path

import pytest

_BROWSER_TARGET_RE = re.compile(r"(^|/)tests/browser(/|$)")
_TESTS_DIR = Path(__file__).resolve().parent


def _invocation_targets_browser_tier(args: list[str]) -> bool:
    return any(_BROWSER_TARGET_RE.search(arg.replace("\\", "/").rstrip("/")) for arg in args)


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    """Exclude the browser tier unless the invocation explicitly targets it.

    Default discovery (``uv run pytest``, no path arguments) never collects
    ``tests/browser/**`` — even when ``WEBCOMPY_RUN_BROWSER=1`` is set — so a
    gated bare run stays on the unit tier. Explicitly selecting the directory,
    one of its files, or a node id inside it bypasses the exclusion.
    """
    try:
        relative = collection_path.relative_to(_TESTS_DIR)
    except ValueError:
        return None
    if relative.parts[:1] == ("browser",) and not _invocation_targets_browser_tier(list(config.args)):
        return True
    return None


@pytest.fixture(autouse=True)
def reset_di_scope():
    from webcompy.components._generator import _all_component_generators
    from webcompy.utils._environment import _live_client_cv, _set_live_client_fallback

    saved = _all_component_generators[:]
    _all_component_generators.clear()
    _live_client_cv.set(None)
    _set_live_client_fallback(False)
    yield
    _live_client_cv.set(None)
    _set_live_client_fallback(False)
    _all_component_generators.clear()
    _all_component_generators.extend(saved)
