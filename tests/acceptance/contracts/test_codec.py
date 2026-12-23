from __future__ import annotations

import dataclasses
import enum
import json
import subprocess
import sys
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest

from webcompy.hydration import (
    decode,
    encode,
    has_resolved_data,
    register_type_handler,
)


class Color(enum.Enum):
    RED = "red"
    BLUE = "blue"
    GREEN = "green"


class Priority(enum.IntEnum):
    LOW = 1
    HIGH = 10


class Status(enum.StrEnum):
    OK = "ok"
    FAIL = "fail"


@dataclasses.dataclass
class CodecTestAddress:
    city: str
    zip: str


@dataclasses.dataclass
class CodecTestUser:
    name: str
    age: int
    address: CodecTestAddress


class TestEncodePassthrough:
    @pytest.mark.spec("TEST-CODEC-001")
    def test_int_passthrough(self):
        assert encode(42) == 42

    @pytest.mark.spec("TEST-HYDRATE-004")
    def test_string_passthrough(self):
        assert encode("hello") == "hello"

    @pytest.mark.spec("TEST-CODEC-001")
    def test_none_passthrough(self):
        assert encode(None) is None

    @pytest.mark.spec("TEST-CODEC-001")
    def test_bool_passthrough(self):
        assert encode(True) is True
        assert encode(False) is False

    @pytest.mark.spec("TEST-CODEC-001")
    def test_float_passthrough(self):
        assert encode(3.14) == 3.14

    @pytest.mark.spec("TEST-CODEC-005")
    def test_list_passthrough(self):
        assert encode([1, 2, 3]) == [1, 2, 3]

    @pytest.mark.spec("TEST-CODEC-002")
    def test_dict_passthrough(self):
        assert encode({"a": 1, "b": "c"}) == {"a": 1, "b": "c"}

    @pytest.mark.spec("TEST-CODEC-003")
    def test_nested_dict_passthrough(self):
        nested = {"key": "value", "count": 42, "list": [1, 2, "x"]}
        assert encode(nested) == nested


class TestDecodePassthrough:
    @pytest.mark.spec("TEST-CODEC-001")
    def test_int_passthrough(self):
        assert decode(42) == 42

    @pytest.mark.spec("TEST-HYDRATE-004")
    def test_string_passthrough(self):
        assert decode("hello") == "hello"

    @pytest.mark.spec("TEST-CODEC-001")
    def test_none_passthrough(self):
        assert decode(None) is None

    @pytest.mark.spec("TEST-CODEC-005")
    def test_list_passthrough(self):
        assert decode([1, 2, 3]) == [1, 2, 3]

    @pytest.mark.spec("TEST-CODEC-002")
    def test_dict_passthrough(self):
        assert decode({"a": 1, "b": "c"}) == {"a": 1, "b": "c"}

    @pytest.mark.spec("TEST-CODEC-002")
    def test_user_dict_without_reserved_key_is_not_a_type_tag(self):
        result = decode({"name": "Alice", "age": 30})
        assert result == {"name": "Alice", "age": 30}


class TestDatetime:
    @pytest.mark.spec("TEST-CODEC-003")
    def test_datetime_round_trip(self):
        dt = datetime(2026, 7, 4, 12, 0, 0)
        encoded = encode(dt)
        assert encoded == {
            "__webcompy_type__": "datetime",
            "__webcompy_value__": "2026-07-04T12:00:00",
        }
        decoded = decode(encoded)
        assert decoded == dt
        assert isinstance(decoded, datetime)

    @pytest.mark.spec("TEST-CODEC-003")
    def test_datetime_with_timezone_round_trip(self):
        dt = datetime(2026, 7, 4, 12, 0, tzinfo=UTC)
        encoded = encode(dt)
        decoded = decode(encoded)
        assert decoded == dt
        assert decoded.tzinfo is not None

    @pytest.mark.spec("TEST-CODEC-003")
    def test_date_round_trip(self):
        d = date(2026, 7, 4)
        encoded = encode(d)
        assert encoded["__webcompy_type__"] == "date"
        assert encoded["__webcompy_value__"] == "2026-07-04"
        decoded = decode(encoded)
        assert decoded == d
        assert isinstance(decoded, date)

    @pytest.mark.spec("TEST-CODEC-003")
    def test_time_round_trip(self):
        t = time(14, 30, 45)
        encoded = encode(t)
        assert encoded["__webcompy_type__"] == "time"
        decoded = decode(encoded)
        assert decoded == t
        assert isinstance(decoded, time)


class TestCollections:
    @pytest.mark.spec("TEST-CODEC-003")
    def test_set_round_trip(self):
        original = {1, 2, 3}
        encoded = encode(original)
        assert encoded["__webcompy_type__"] == "set"
        assert isinstance(encoded["__webcompy_value__"], list)
        decoded = decode(encoded)
        assert decoded == original
        assert isinstance(decoded, set)

    @pytest.mark.spec("TEST-CODEC-003")
    def test_empty_set_round_trip(self):
        original = set()
        decoded = decode(encode(original))
        assert decoded == original

    @pytest.mark.spec("TEST-CODEC-003")
    def test_frozenset_round_trip(self):
        original = frozenset([1, 2, 3])
        encoded = encode(original)
        assert encoded["__webcompy_type__"] == "frozenset"
        decoded = decode(encoded)
        assert decoded == original
        assert isinstance(decoded, frozenset)

    @pytest.mark.spec("TEST-CODEC-003")
    def test_tuple_round_trip_preserves_tuple_type(self):
        original = (1, 2, 3)
        encoded = encode(original)
        assert encoded["__webcompy_type__"] == "tuple"
        decoded = decode(encoded)
        assert decoded == original
        assert isinstance(decoded, tuple)
        assert not isinstance(decoded, list)


class TestEnum:
    @pytest.mark.spec("TEST-CODEC-003")
    def test_enum_round_trip(self):
        encoded = encode(Color.RED)
        assert encoded["__webcompy_type__"] == "enum"
        assert encoded["__webcompy_value__"]["module"] == __name__
        assert encoded["__webcompy_value__"]["name"] == "Color"
        assert encoded["__webcompy_value__"]["value"] == "red"
        decoded = decode(encoded)
        assert decoded == Color.RED
        assert isinstance(decoded, Color)

    @pytest.mark.spec("TEST-CODEC-003")
    def test_enum_by_value_lookup(self):
        encoded = encode(Color.GREEN)
        decoded = decode(encoded)
        assert decoded is Color.GREEN


class TestBytes:
    @pytest.mark.spec("TEST-CODEC-003")
    def test_bytes_round_trip(self):
        original = b"hello"
        encoded = encode(original)
        assert encoded["__webcompy_type__"] == "bytes"
        assert encoded["__webcompy_value__"] == "aGVsbG8="
        decoded = decode(encoded)
        assert decoded == original
        assert isinstance(decoded, bytes)


class TestDecimal:
    @pytest.mark.spec("TEST-CODEC-003")
    def test_decimal_round_trip(self):
        original = Decimal("3.14159")
        encoded = encode(original)
        assert encoded["__webcompy_type__"] == "decimal"
        assert encoded["__webcompy_value__"] == "3.14159"
        decoded = decode(encoded)
        assert decoded == original
        assert isinstance(decoded, Decimal)

    @pytest.mark.spec("TEST-CODEC-003")
    def test_decimal_precision_preserved(self):
        original = Decimal("0.123456789012345678901234567890")
        decoded = decode(encode(original))
        assert decoded == original


class TestDataclass:
    @pytest.mark.spec("TEST-CODEC-003")
    def test_dataclass_round_trip(self):
        original = CodecTestUser(name="Alice", age=30, address=CodecTestAddress(city="NYC", zip="10001"))
        encoded = encode(original)
        assert encoded["__webcompy_type__"] == "dataclass"
        decoded = decode(encoded)
        assert decoded == original
        assert isinstance(decoded, CodecTestUser)

    @pytest.mark.spec("TEST-CODEC-003")
    def test_nested_dataclass_preserves_inner_type(self):
        original = CodecTestUser(name="Bob", age=42, address=CodecTestAddress(city="LA", zip="90001"))
        encoded = encode(original)
        assert isinstance(encoded["__webcompy_value__"]["fields"]["address"], dict)
        assert encoded["__webcompy_value__"]["fields"]["address"]["__webcompy_type__"] == "dataclass"
        decoded = decode(encoded)
        assert isinstance(decoded.address, CodecTestAddress)
        assert not isinstance(decoded.address, dict)
        assert decoded.address.city == "LA"


class TestPath:
    @pytest.mark.spec("TEST-CODEC-003")
    def test_path_round_trip(self):
        original = Path("/tmp/foo/bar")
        encoded = encode(original)
        assert encoded["__webcompy_type__"] == "path"
        decoded = decode(encoded)
        assert decoded == original
        assert isinstance(decoded, Path)


class TestUUID:
    @pytest.mark.spec("TEST-CODEC-003")
    def test_uuid_round_trip(self):
        original = UUID("12345678-1234-5678-1234-567812345678")
        encoded = encode(original)
        assert encoded["__webcompy_type__"] == "uuid"
        decoded = decode(encoded)
        assert decoded == original
        assert isinstance(decoded, UUID)


class TestNestedStructures:
    @pytest.mark.spec("TEST-CODEC-002")
    def test_dict_containing_set_containing_datetime(self):
        original = {"when": {datetime(2026, 7, 4, 12, 0), datetime(2026, 7, 5, 13, 0)}}
        decoded = decode(encode(original))
        assert decoded == original
        for v in decoded["when"]:
            assert isinstance(v, datetime)

    @pytest.mark.spec("TEST-CODEC-001")
    def test_list_of_mixed_types(self):
        original = [
            datetime(2026, 7, 4),
            {1, 2, 3},
            Decimal("1.5"),
            frozenset([4, 5, 6]),
            Path("/x"),
            UUID("12345678-1234-5678-1234-567812345678"),
        ]
        decoded = decode(encode(original))
        assert decoded == original

    @pytest.mark.spec("TEST-CODEC-001")
    def test_deeply_nested_structure(self):
        original = {
            "level1": {
                "level2": [
                    {"level3": {datetime(2026, 7, 4)}},
                    {"level3": {frozenset([1, 2])}},
                ]
            }
        }
        decoded = decode(encode(original))
        assert decoded == original


class TestCircularReferences:
    @pytest.mark.spec("TEST-CODEC-005")
    def test_self_referential_dict(self, caplog):
        d: dict = {"a": 1}
        d["self"] = d
        with caplog.at_level("WARNING"):
            encoded = encode(d)
        assert encoded == {"a": 1, "self": None}
        assert any("Circular reference" in msg for msg in caplog.messages)

    @pytest.mark.spec("TEST-CODEC-005")
    def test_transitively_circular(self, caplog):
        a: dict = {"name": "a"}
        b: dict = {"name": "b", "ref": a}
        a["ref"] = b
        encoded = encode(a)
        assert encoded["ref"]["ref"] is None

    @pytest.mark.spec("TEST-CODEC-005")
    def test_list_with_self_reference(self):
        lst: list = [1, 2]
        lst.append(lst)
        encoded = encode(lst)
        assert encoded == [1, 2, None]

    @pytest.mark.spec("TEST-CODEC-005")
    def test_self_referential_dataclass(self, caplog):
        @dataclasses.dataclass
        class Node:
            next: object = None

        n = Node()
        n.next = n
        with caplog.at_level("WARNING"):
            encoded = encode(n)
        assert encoded["__webcompy_value__"]["fields"]["next"] is None
        assert any("Circular reference" in msg for msg in caplog.messages)

    @pytest.mark.spec("TEST-CODEC-005")
    def test_circular_reference_through_tuple_element(self, caplog):
        d: dict = {"key": "val"}
        inner = (d,)
        d["ref"] = inner
        with caplog.at_level("WARNING"):
            encoded = encode(d)
        assert encoded["key"] == "val"
        assert encoded["ref"]["__webcompy_type__"] == "tuple"
        assert encoded["ref"]["__webcompy_value__"] == [None]
        assert any("Circular reference" in msg for msg in caplog.messages)


class TestPluginAPI:
    @pytest.mark.spec("TEST-CODEC-004")
    def test_register_and_use_custom_handler(self):
        class MyType:
            def __init__(self, x):
                self.x = x

            def __eq__(self, other):
                return isinstance(other, MyType) and self.x == other.x

        def my_encoder(obj):
            return {"x": obj.x}

        def my_decoder(payload):
            return MyType(payload["x"])

        register_type_handler(MyType, my_encoder, my_decoder)

        original = MyType(42)
        encoded = encode(original)
        assert "__webcompy_type__" in encoded
        assert "MyType" in encoded["__webcompy_type__"]
        decoded = decode(encoded)
        assert decoded == original
        assert isinstance(decoded, MyType)

    @pytest.mark.spec("TEST-CODEC-004")
    def test_custom_handler_takes_precedence_over_builtin(self):
        # Run in a subprocess: overriding the built-in datetime handler is
        # process-global and the public registry offers no unregister, so
        # isolation keeps later datetime round-trips unaffected.
        script = "\n".join(
            [
                "import json",
                "from datetime import datetime",
                "from webcompy.hydration import decode, encode, register_type_handler",
                "register_type_handler(datetime, lambda obj: {'marker': 'custom_datetime_marker'}, lambda p: p.get('marker'))",
                "encoded = encode(datetime(2026, 7, 4, 12, 0))",
                "print(json.dumps({'encoded_value': encoded['__webcompy_value__'], 'decoded': decode(encoded)}))",
            ]
        )
        proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True)
        data = json.loads(proc.stdout.strip())
        assert data["encoded_value"] == {"marker": "custom_datetime_marker"}
        assert data["decoded"] == "custom_datetime_marker"


class TestReservedKeyViolation:
    @pytest.mark.spec("TEST-CODEC-002")
    def test_reserved_key_emits_warning(self, caplog):
        with caplog.at_level("WARNING"):
            encode({"__webcompy_type__": "custom", "data": 123})
        assert any("Reserved key" in msg for msg in caplog.messages)


class TestBackwardCompat:
    @pytest.mark.spec("TEST-CODEC-006")
    def test_v1_payload_without_type_tags_decodes_correctly(self):
        v1_structure = {
            "async_results": {"cmp-1": {"state": "success", "data": {"name": "Alice"}}},
            "fetches": {},
        }
        assert decode(v1_structure) == v1_structure

    @pytest.mark.spec("TEST-CODEC-001")
    def test_encode_passthrough_for_plain_values(self):
        assert encode({"key": "value", "count": 42}) == {"key": "value", "count": 42}


class TestPublicApiExports:
    @pytest.mark.spec("TEST-CODEC-001")
    def test_public_api_includes_encode(self):
        assert encode is not None

    @pytest.mark.spec("TEST-CODEC-001")
    def test_public_api_includes_decode(self):
        assert decode is not None

    @pytest.mark.spec("TEST-CODEC-004")
    def test_public_api_includes_register_type_handler(self):
        assert register_type_handler is not None

    @pytest.mark.spec("TEST-HYDRATE-002")
    def test_has_resolved_data_still_exported(self):
        assert has_resolved_data is not None


class TestDecodeFailurePaths:
    @pytest.mark.spec("TEST-CODEC-001")
    def test_unknown_type_tag_returns_none(self):
        result = decode({"__webcompy_type__": "nonexistent", "__webcompy_value__": "x"})
        assert result is None

    @pytest.mark.spec("TEST-HYDRATE-005")
    def test_invalid_qualified_payload_returns_none(self):
        result = decode({"__webcompy_type__": "dataclass", "__webcompy_value__": "not a dict"})
        assert result is None

    @pytest.mark.spec("TEST-CODEC-002")
    def test_missing_module_or_name(self):
        result = decode(
            {
                "__webcompy_type__": "dataclass",
                "__webcompy_value__": {"module": "definitely_nonexistent_module_xyz"},
            }
        )
        assert result is None

    @pytest.mark.spec("TEST-CODEC-001")
    def test_invalid_enum_value_returns_none(self):
        encoded = encode(Color.RED)
        encoded["__webcompy_value__"]["value"] = "purple"
        assert decode(encoded) is None

    @pytest.mark.spec("TEST-CODEC-004")
    def test_custom_handler_decoder_exception_swallowed(self, caplog):
        class Flaky:
            pass

        def good_encoder(obj):
            return {"x": 1}

        def bad_decoder(payload):
            raise RuntimeError("decoder boom")

        register_type_handler(Flaky, good_encoder, bad_decoder)

        encoded = encode(Flaky())
        with caplog.at_level("ERROR"):
            result = decode(encoded)
        assert result is None
        assert any("Failed to decode" in msg for msg in caplog.messages)


class TestLayer2EncoderExceptionSafety:
    @pytest.mark.spec("TEST-CODEC-005")
    def test_encoder_exception_does_not_propagate(self, caplog):
        class BadCustom:
            pass

        def bad_encoder(obj):
            raise RuntimeError("encoder boom")

        register_type_handler(BadCustom, bad_encoder, lambda p: None)

        with caplog.at_level("ERROR"):
            result = encode(BadCustom())

        assert result is None
        assert any("Custom encoder for BadCustom failed" in msg for msg in caplog.messages)


class TestIntEnumStrEnum:
    @pytest.mark.spec("TEST-CODEC-003")
    def test_int_enum_preserves_type(self):
        encoded = encode(Priority.HIGH)
        assert encoded["__webcompy_type__"] == "enum"
        assert encoded["__webcompy_value__"]["value"] == 10
        decoded = decode(encoded)
        assert isinstance(decoded, Priority)
        assert decoded is Priority.HIGH

    @pytest.mark.spec("TEST-CODEC-003")
    def test_str_enum_preserves_type(self):
        encoded = encode(Status.OK)
        assert encoded["__webcompy_type__"] == "enum"
        assert encoded["__webcompy_value__"]["value"] == "ok"
        decoded = decode(encoded)
        assert isinstance(decoded, Status)
        assert decoded is Status.OK
