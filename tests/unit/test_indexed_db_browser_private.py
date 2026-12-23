from __future__ import annotations

import pytest

from webcompy.exception import WebComPyException
from webcompy.ports._browser._indexed_db import BrowserIndexedDBPort


def test_browser_indexed_db_port_rejects_cpython() -> None:
    with pytest.raises(WebComPyException):
        BrowserIndexedDBPort()
