"""Deterministic CSS keyframe animation registration."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def keyframes(frames: Mapping[str, Mapping[str, Any]]) -> str:
    """Register deterministic keyframe stops and return the animation name.

    Args:
        frames: Mapping of keyframe stop selectors to declaration mappings.

    Returns:
        The deterministic ``wc-kf-<hash8>`` animation name.

    Raises:
        NotImplementedError: Always in the unimplemented stub.

    """
    raise NotImplementedError


def _collect_referenced_keyframes(css_text: str) -> list[tuple[str, str]]:
    """Return registered keyframe rules referenced by ``css_text``.

    Args:
        css_text: Compiled CSS text to scan.

    Returns:
        Ordered ``(rule_key, css_body)`` pairs for referenced keyframes.

    Raises:
        NotImplementedError: Always in the unimplemented stub.

    """
    raise NotImplementedError


__all__ = ["keyframes"]
