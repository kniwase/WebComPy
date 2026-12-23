from __future__ import annotations

import dataclasses
import enum
import json
from datetime import datetime

from webcompy.hydration import (
    encode,
    register_type_handler,
)
from webcompy.hydration._payload import (
    TransferAsyncResultEntry,
    TransferFetchEntry,
    TransferPayload,
    deserialize_payload,
    serialize_payload,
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


@dataclasses.dataclass
class PayloadUserProfile:
    name: str
    age: int


class TestPayloadIntegration:
    def test_async_result_with_datetime_round_trip(self):
        payload = TransferPayload(
            async_results={
                "cmp-1": TransferAsyncResultEntry(
                    state="success",
                    data={"created": datetime(2026, 7, 4), "name": "Alice"},
                ),
            },
        )
        serialized = serialize_payload(payload)
        result = deserialize_payload(serialized)
        assert result is not None
        assert "cmp-1" in result.async_results
        data = result.async_results["cmp-1"].data
        assert isinstance(data["created"], datetime)
        assert data["created"] == datetime(2026, 7, 4)

    def test_async_result_with_dataclass_round_trip(self):
        payload = TransferPayload(
            async_results={
                "cmp-1": TransferAsyncResultEntry(
                    state="success",
                    data=PayloadUserProfile(name="Alice", age=30),
                ),
            },
        )
        serialized = serialize_payload(payload)
        result = deserialize_payload(serialized)
        assert result is not None
        data = result.async_results["cmp-1"].data
        assert isinstance(data, PayloadUserProfile)
        assert data.name == "Alice"
        assert data.age == 30

    def test_payload_version_is_current(self):
        payload = TransferPayload(
            async_results={
                "cmp-1": TransferAsyncResultEntry(state="success", data={"x": 1}),
            },
        )
        serialized = serialize_payload(payload)
        result = deserialize_payload(serialized)
        assert result is not None
        assert result.__webcompy_transfer_version__ == 3

    def test_non_serializable_value_dropped_with_warning(self, caplog):
        class NonSerializable:
            pass

        payload = TransferPayload(
            async_results={
                "cmp-1": TransferAsyncResultEntry(
                    state="success",
                    data={"obj": NonSerializable()},
                ),
            },
        )
        with caplog.at_level("WARNING"):
            serialized = serialize_payload(payload)
        result = deserialize_payload(serialized)
        assert result is not None
        assert "cmp-1" not in result.async_results
        assert any("Cannot encode" in msg or "Excluding" in msg for msg in caplog.messages)

    def test_existing_async_result_plain_json_still_works(self):
        payload = TransferPayload(
            fetches={
                "/api/x": TransferFetchEntry(status_code=200, headers={"a": "b"}, body="hello"),
            },
            async_results={
                "cmp-1": TransferAsyncResultEntry(state="success", data={"name": "Alice", "count": 42}),
            },
        )
        serialized = serialize_payload(payload)
        result = deserialize_payload(serialized)
        assert result is not None
        assert result.async_results["cmp-1"].data == {"name": "Alice", "count": 42}
        assert result.fetches["/api/x"].body == "hello"

    def test_serialized_payload_is_valid_json_after_unescape(self):
        import html

        payload = TransferPayload(
            fetches={"/test": TransferFetchEntry(status_code=200, headers={}, body="ok")},
        )
        serialized = serialize_payload(payload)
        parsed = json.loads(html.unescape(serialized))
        assert parsed["__webcompy_transfer_version__"] == 3


class TestNoDoubleEncodeWarning:
    def test_payload_serialize_does_not_warn_on_reserved_keys(self, caplog):
        payload = TransferPayload(
            async_results={
                "cmp-1": TransferAsyncResultEntry(
                    state="success",
                    data={"when": datetime(2026, 7, 4), "name": "Alice"},
                ),
            },
        )
        with caplog.at_level("WARNING"):
            serialized = serialize_payload(payload)
        assert "Reserved key" not in caplog.text
        result = deserialize_payload(serialized)
        assert result is not None
        assert result.async_results["cmp-1"].data["when"] == datetime(2026, 7, 4)

    def test_collect_then_serialize_does_not_warn_on_reserved_keys(self, caplog):
        async_results = {
            "cmp-1": TransferAsyncResultEntry(
                state="success",
                data={"when": datetime(2026, 7, 4)},
            ),
        }

        with caplog.at_level("WARNING"):
            serialize_payload(
                TransferPayload(
                    __webcompy_transfer_version__=1,
                    async_results=async_results,
                )
            )
        assert "Reserved key" not in caplog.text


class TestEntryGranularBestEffort:
    def test_single_unencodable_subvalue_drops_whole_entry(self, caplog):
        class Unencodable:
            pass

        payload = TransferPayload(
            async_results={
                "cmp-good": TransferAsyncResultEntry(
                    state="success",
                    data={"x": 1},
                ),
                "cmp-bad": TransferAsyncResultEntry(
                    state="success",
                    data={"bad": Unencodable()},
                ),
            },
        )
        with caplog.at_level("WARNING"):
            serialized = serialize_payload(payload)
        result = deserialize_payload(serialized)
        assert result is not None
        assert "cmp-good" in result.async_results
        assert "cmp-bad" not in result.async_results
        assert any("Cannot encode" in m or "Excluding" in m for m in caplog.messages)

    def test_nested_failure_in_dataclass_field_drops_entry(self, caplog):
        @dataclasses.dataclass
        class Box:
            item: object = None

        class Unencodable:
            pass

        payload = TransferPayload(
            async_results={
                "cmp-1": TransferAsyncResultEntry(state="success", data=Box(item=Unencodable())),
            },
        )
        with caplog.at_level("WARNING"):
            serialized = serialize_payload(payload)
        result = deserialize_payload(serialized)
        assert result is not None
        assert "cmp-1" not in result.async_results
        assert any("Cannot encode" in m or "Excluding" in m for m in caplog.messages)

    def test_unencodable_element_in_set_drops_entry(self, caplog):
        class HashableUnencodable:
            def __hash__(self):
                return 1

            def __eq__(self, other):
                return isinstance(other, HashableUnencodable)

        payload = TransferPayload(
            async_results={
                "cmp-1": TransferAsyncResultEntry(
                    state="success",
                    data={HashableUnencodable()},
                ),
            },
        )
        with caplog.at_level("WARNING"):
            serialized = serialize_payload(payload)
        result = deserialize_payload(serialized)
        assert result is not None
        assert "cmp-1" not in result.async_results
        assert any("Cannot encode" in m or "Excluding" in m for m in caplog.messages)


class TestEncoderFailureFlagPrivate:
    def test_encoder_exception_marks_failure_flag(self):
        from webcompy.hydration._codec import _FailureFlag

        class BadCustom:
            pass

        def bad_encoder(obj):
            raise RuntimeError("encoder boom")

        register_type_handler(BadCustom, bad_encoder, lambda p: None)

        flag = _FailureFlag()
        result = encode(BadCustom(), _flag=flag)

        assert result is None
        assert flag.failed is True
