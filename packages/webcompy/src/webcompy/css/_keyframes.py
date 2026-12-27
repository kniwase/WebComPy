"""Deterministic CSS keyframe animation registration."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

from webcompy.css._compiler import _format_declarations, _format_scalar, _normalize_property_name

_KEYFRAMES_BY_NAME: dict[str, str] = {}
_KEYFRAME_NAME_RE = re.compile(r"wc-kf-[0-9a-f]{8}")


def keyframes(frames: Mapping[str, Mapping[str, Any]]) -> str:
    """Register deterministic keyframe stops and return the animation name.

    May be called at module scope without an active render context. The
    compiled ``@keyframes`` rule is only emitted when a rendered rule
    references the returned name.

    Args:
        frames: Mapping of keyframe stop selectors (for example ``from``,
            ``to``, or ``50%``) to CSS declaration mappings.

    Returns:
        The deterministic ``wc-kf-<hash8>`` animation name.

    Raises:
        TypeError: If ``frames`` or a stop declaration mapping is not a
            mapping, or if a declaration key/value has an invalid type.
        ValueError: If ``frames`` is empty or a stop selector is blank.

    """
    if not isinstance(frames, Mapping):
        raise TypeError(f"keyframes() expects a mapping of frames (got {type(frames).__name__})")
    if not frames:
        raise ValueError("keyframes() requires at least one keyframe stop")
    canonical: dict[str, dict[str, str]] = {}
    for raw_stop, raw_declarations in frames.items():
        if not isinstance(raw_stop, str) or not raw_stop.strip():
            raise ValueError("keyframes() stop selectors must be non-empty strings")
        if not isinstance(raw_declarations, Mapping):
            raise TypeError(
                f"keyframes() declarations for {raw_stop!r} must be a mapping (got {type(raw_declarations).__name__})"
            )
        declarations: dict[str, str] = {}
        for raw_key, raw_value in raw_declarations.items():
            if not isinstance(raw_key, str):
                raise TypeError(f"keyframes() property keys must be str (got {type(raw_key).__name__})")
            prop = _normalize_property_name(raw_key)
            declarations[prop] = _format_scalar(raw_value, context=f"keyframes() property {prop!r}")
        canonical[raw_stop.strip()] = {key: declarations[key] for key in sorted(declarations)}
    canonical_ordered = {stop: canonical[stop] for stop in sorted(canonical)}
    digest = hashlib.sha256(
        json.dumps(canonical_ordered, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:8]
    name = f"wc-kf-{digest}"
    stops = " ".join(
        f"{stop} {{ {_format_declarations(declarations)} }}" for stop, declarations in canonical_ordered.items()
    )
    _KEYFRAMES_BY_NAME[name] = f"@keyframes {name} {{ {stops} }}"
    return name


def _collect_referenced_keyframes(css_text: str) -> list[tuple[str, str]]:
    """Return registered keyframe rules referenced by ``css_text``.

    Args:
        css_text: Compiled CSS text to scan.

    Returns:
        Ordered ``(name, css_body)`` pairs for referenced registered
        keyframes, deduplicated in first-seen order.

    """
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for match in _KEYFRAME_NAME_RE.findall(css_text):
        if match in seen:
            continue
        seen.add(match)
        body = _KEYFRAMES_BY_NAME.get(match)
        if body is not None:
            found.append((match, body))
    return found


__all__ = ["keyframes"]
