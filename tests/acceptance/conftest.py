"""Acceptance-tier conftest: public APIs only.

This module intentionally defines no fixtures. Acceptance tests must rely
solely on public APIs (for example ``webcompy_testing`` public helpers) and
must not use the private-import fixtures that live in
``tests/unit/conftest.py``.
"""

from __future__ import annotations
