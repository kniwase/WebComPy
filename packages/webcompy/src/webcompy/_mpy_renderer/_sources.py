"""Source manifest and CPython packaging helpers for MicroPython renderer modules."""

import os

MPY_RENDERER_MODULES = (
    "_gate.py",
    "_security.py",
    "_loading.py",
    "_phase1.py",
    "_patch.py",
    "_broker.py",
    "boot.py",
)
"""Ordered tuple of MicroPython runtime module filenames."""


def iter_mpy_renderer_sources() -> list:
    """Return ordered ``(filename, source_text)`` pairs for MicroPython runtime modules.

    Returns:
        List of ``(filename, source_text)`` pairs in dependency order.

    """
    base_dir = os.path.dirname(os.path.abspath(__file__))
    results = []
    for name in MPY_RENDERER_MODULES:
        path = os.path.join(base_dir, name)
        with open(path, encoding="utf-8") as fh:
            results.append((name, fh.read()))
    return results
