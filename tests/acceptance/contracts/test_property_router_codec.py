"""Hypothesis property tests for router matching and transfer/WCPB codecs (tier-3)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from webcompy.components import define_component
from webcompy.elements import html
from webcompy.hydration import decode, encode
from webcompy.router import Router
from webcompy.rpc import WcpbDecodeError, decode_wcpb, encode_wcpb
from webcompy_testing import FakeHistoryPort

PROP_SETTINGS = settings(max_examples=60, deadline=None)


@define_component()
def HomePage(ctx):
    return html.DIV({}, "home")


@define_component()
def UserPostPage(ctx):
    return html.DIV({}, "user-post")


_SEGMENT = st.text(alphabet="abcdefgh123", min_size=1, max_size=4)
_PARAM = st.text(alphabet="abcxyz019", min_size=1, max_size=5)


def _reference_match(template: str, path: str) -> dict[str, str] | None:
    template_parts = [p for p in template.split("/") if p]
    path_parts = [p for p in path.split("/") if p]
    if len(template_parts) != len(path_parts):
        return None
    params: dict[str, str] = {}
    for want, got in zip(template_parts, path_parts, strict=True):
        if want.startswith("{") and want.endswith("}"):
            params[want[1:-1]] = got
        elif want != got:
            return None
    return params


def _match_for(template: str, path: str) -> Any:
    history = FakeHistoryPort(mode="history", initial_path=path)
    router = Router({"path": template, "component": UserPostPage}, history=history, mode="history", preload=False)
    current = router.current_match
    return current.value if hasattr(current, "value") else current


@given(user=st.text(alphabet="abcxyz019", min_size=1, max_size=5), post=_PARAM)
@PROP_SETTINGS
@pytest.mark.spec("TEST-ROUTER-001")
def test_router_two_param_extraction_matches_reference(user: str, post: str) -> None:
    template = "/users/{id}/posts/{pid}"
    path = f"/users/{user}/posts/{post}"
    match = _match_for(template, path)
    expected = _reference_match(template, path)
    assert expected is not None
    assert match is not None
    assert match.path_params == expected


@given(
    template_segment=_SEGMENT,
    path_segment=_SEGMENT,
    param=_PARAM,
    extra=_SEGMENT,
)
@PROP_SETTINGS
@pytest.mark.spec("TEST-ROUTER-002")
def test_router_generated_paths_match_reference_oracle(
    template_segment: str, path_segment: str, param: str, extra: str
) -> None:
    template = f"/{template_segment}/{{id}}"
    candidates = [
        f"/{template_segment}/{param}",
        f"/{path_segment}/{param}",
        f"/{template_segment}/{param}/{extra}",
        f"/{template_segment}",
    ]
    for path in candidates:
        match = _match_for(template, path)
        expected = _reference_match(template, path)
        if expected is None:
            assert match is None
        else:
            assert match is not None
            assert match.path_params == expected


@given(
    pairs=st.lists(
        st.tuples(
            st.text(alphabet="abcxyz", min_size=1, max_size=3),
            st.text(alphabet="abc019", min_size=1, max_size=4),
        ),
        min_size=1,
        max_size=4,
        unique_by=lambda pair: pair[0],
    )
)
@PROP_SETTINGS
@pytest.mark.spec("TEST-ROUTER-003")
def test_router_query_parsing_matches_reference(pairs: list[tuple[str, str]]) -> None:
    query = "&".join(f"{name}={value}" for name, value in pairs)
    match = _match_for("/users/{id}", f"/users/42?{query}")
    assert match is not None
    assert match.query == dict(pairs)


_json_native = st.recursive(
    st.one_of(
        st.none(),
        st.booleans(),
        st.integers(min_value=-(10**6), max_value=10**6),
        st.floats(allow_nan=False, allow_infinity=False),
        st.text(alphabet="abc ", max_size=8),
    ),
    lambda children: st.one_of(
        st.lists(children, max_size=4),
        st.dictionaries(st.text(alphabet="abcxyz", min_size=1, max_size=3), children, max_size=4).filter(
            lambda d: all("__webcompy_type__" not in k for k in d)
        ),
    ),
)


@given(value=_json_native)
@PROP_SETTINGS
@pytest.mark.spec("TEST-CODEC-001")
def test_transfer_codec_json_native_round_trip(value: Any) -> None:
    encoded = encode(value)
    json.dumps(encoded)
    assert decode(encoded) == value


@given(
    value=st.one_of(
        st.binary(max_size=16),
        st.sets(st.integers(min_value=-100, max_value=100), max_size=6),
        st.frozensets(st.text(max_size=4), max_size=5),
        st.datetimes(min_value=datetime(2000, 1, 1), max_value=datetime(2030, 1, 1)).map(
            lambda naive: naive.replace(tzinfo=UTC)
        ),
    )
)
@PROP_SETTINGS
@pytest.mark.spec("TEST-CODEC-003")
def test_transfer_codec_typed_values_round_trip(value: Any) -> None:
    assert decode(encode(value)) == value


_KNOWN_TYPE_TAGS = frozenset(
    {
        "datetime",
        "date",
        "time",
        "set",
        "frozenset",
        "bytes",
        "decimal",
        "tuple",
        "path",
        "uuid",
        "enum",
        "dataclass",
    }
)


@given(tag=st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=12))
@PROP_SETTINGS
@pytest.mark.spec("TEST-CODEC-005")
def test_transfer_codec_unknown_type_tag_decodes_to_none(tag: str) -> None:
    assume(tag not in _KNOWN_TYPE_TAGS)
    assert decode({"__webcompy_type__": tag, "__webcompy_value__": 1}) is None


@given(
    payload=_json_native.filter(lambda v: not isinstance(v, (dict, list)) or True),
    blob=st.binary(max_size=16),
    number=st.integers(min_value=-(10**6), max_value=10**6),
)
@PROP_SETTINGS
@pytest.mark.spec("TEST-JRPC-012")
def test_wcpb_round_trip_preserves_payload_and_binary(payload: Any, blob: bytes, number: int) -> None:
    frame = {"jsonrpc": "2.0", "id": number, "result": {"value": payload, "blob": blob}}
    assert decode_wcpb(encode_wcpb(frame)) == frame


@given(data=st.binary(min_size=0, max_size=48))
@PROP_SETTINGS
@pytest.mark.spec("TEST-JRPC-016")
def test_wcpb_decode_rejects_malformed_frames(data: bytes) -> None:
    valid = encode_wcpb({"jsonrpc": "2.0", "id": 1, "result": {"b": b"abc"}})
    candidates = [data, valid[:5], valid[:-2], bytes([valid[0] ^ 0xFF]) + valid[1:] if valid else data]
    for candidate in candidates:
        try:
            decoded = decode_wcpb(candidate)
        except WcpbDecodeError:
            continue
        assert candidate == valid
        assert decoded == {"jsonrpc": "2.0", "id": 1, "result": {"b": b"abc"}}
