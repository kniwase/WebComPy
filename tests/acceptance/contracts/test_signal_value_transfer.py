from __future__ import annotations

import dataclasses
import enum
import html as html_module
import json
from decimal import Decimal

import pytest

from webcompy.components import define_component
from webcompy.di import HYDRATION_SIGNAL_DATA_KEY, DIScope
from webcompy.elements import raw as html
from webcompy.hydration import decode
from webcompy.signal import use_computed, use_reactive_dict, use_reactive_list, use_state
from webcompy_testing import TestRenderer, create_test_app, render_app_html


def _render_payload(root) -> dict:
    app = create_test_app(root_component=root)
    html_str = render_app_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
    )
    marker = 'id="__webcompy_data__">'
    start = html_str.index(marker) + len(marker)
    end = html_str.index("</script>", start)
    return json.loads(html_module.unescape(html_str[start:end]))


def _single_signals_entry(payload: dict) -> tuple[str, dict]:
    signals = payload["signals"]
    assert len(signals) == 1
    key = next(iter(signals))
    return key, signals[key]


def _bare_key(transfer_key: str) -> str:
    return transfer_key.split("#")[0]


class _SignalColor(enum.Enum):
    RED = "red"
    BLUE = "blue"


@dataclasses.dataclass
class _SignalPoint:
    x: int
    y: int


class TestSignalCollectionSsr:
    @pytest.mark.spec("TEST-SIGXFER-001")
    def test_collects_signal_values_into_payload(self):
        @define_component()
        def SignalCollectRoot(context):
            count = use_state("count", lambda: 7)
            name = use_state("name", lambda: "Alice")
            return html.DIV({}, f"{count.value}:{name.value}")

        payload = _render_payload(SignalCollectRoot)
        _key, entry = _single_signals_entry(payload)
        assert entry == {"count": 7, "name": "Alice"}

    @pytest.mark.spec("TEST-SIGXFER-001")
    def test_excludes_computed_cached_value(self):
        @define_component()
        def SignalComputedRoot(context):
            source = use_state("source", lambda: 5)
            doubled = use_computed(lambda: source.value * 2)
            return html.DIV({}, f"{source.value}:{doubled.value}")

        payload = _render_payload(SignalComputedRoot)
        _key, entry = _single_signals_entry(payload)
        assert entry == {"source": 5}

    @pytest.mark.spec("TEST-SIGXFER-001")
    def test_collects_reactive_list_and_dict(self):
        @define_component()
        def SignalCollectionsRoot(context):
            use_reactive_list("items", lambda: [1, 2, 3])
            use_reactive_dict("attrs", lambda: {"a": 1, "b": 2})
            return html.DIV({}, "collections")

        payload = _render_payload(SignalCollectionsRoot)
        _key, entry = _single_signals_entry(payload)
        assert sorted(entry.values(), key=repr) == sorted([[1, 2, 3], {"a": 1, "b": 2}], key=repr)

    @pytest.mark.spec("TEST-SIGXFER-004")
    def test_payload_version_is_current(self):
        @define_component()
        def SignalVersionRoot(context):
            count = use_state("count", lambda: 5)
            return html.DIV({}, f"{count.value}")

        payload = _render_payload(SignalVersionRoot)
        assert payload["__webcompy_transfer_version__"] == 3
        assert "signals" in payload
        _key, entry = _single_signals_entry(payload)
        assert entry == {"count": 5}

    @pytest.mark.spec("TEST-SIGXFER-005")
    def test_per_instance_transfer_identity(self):
        produced = iter([10, 20])

        @define_component()
        def SignalLeaf(context):
            value = use_state("value", lambda: next(produced))
            return html.DIV({}, f"leaf:{value.value}")

        @define_component()
        def SignalLeafRoot(context):
            return html.DIV({}, SignalLeaf(None), SignalLeaf(None))

        payload = _render_payload(SignalLeafRoot)
        signals = payload["signals"]
        assert len(signals) == 2
        keys = sorted(signals)
        suffixes = sorted(k.rsplit("#", 1)[1] for k in keys)
        assert suffixes == ["0", "1"]
        assert keys[0].split("#")[0] == keys[1].split("#")[0]
        assert sorted(entry["value"] for entry in signals.values()) == [10, 20]


class TestSignalRestoreBrowser:
    @pytest.mark.spec("TEST-SIGXFER-002")
    def test_restores_value_without_calling_factory(self):
        factory_calls: list[str] = []

        def make_count() -> int:
            factory_calls.append("count")
            return 0

        @define_component()
        def SignalRestoreRoot(context):
            count = use_state("count", make_count)
            return html.DIV({}, f"count:{count.value}")

        payload = _render_payload(SignalRestoreRoot)
        key, _entry = _single_signals_entry(payload)

        factory_calls.clear()
        scope = DIScope()
        scope.provide(HYDRATION_SIGNAL_DATA_KEY, {_bare_key(key): {"count": 42}})
        with TestRenderer.render(SignalRestoreRoot, parent_scope=scope) as result:
            assert "count:42" in result.to_html()
        assert factory_calls == []

    @pytest.mark.spec("TEST-SIGXFER-002")
    def test_missing_entry_uses_factory_value(self):
        @define_component()
        def SignalMissingRoot(context):
            count = use_state("count", lambda: 3)
            return html.DIV({}, f"count:{count.value}")

        scope = DIScope()
        scope.provide(HYDRATION_SIGNAL_DATA_KEY, {"unrelated-key": {"count": 99}})
        with TestRenderer.render(SignalMissingRoot, parent_scope=scope) as result:
            assert "count:3" in result.to_html()

    @pytest.mark.spec("TEST-CODEC-003")
    def test_datetime_signal_round_trip(self):
        from datetime import datetime

        when = datetime(2025, 6, 1, 12, 30, 0)

        @define_component()
        def SignalDatetimeRoot(context):
            last_seen = use_state("last_seen", lambda: when)
            return html.DIV({}, f"seen:{last_seen.value.isoformat()}")

        payload = _render_payload(SignalDatetimeRoot)
        key, entry = _single_signals_entry(payload)
        decoded = decode(entry["last_seen"])
        assert decoded == when

        scope = DIScope()
        scope.provide(HYDRATION_SIGNAL_DATA_KEY, {_bare_key(key): {"last_seen": decoded}})
        with TestRenderer.render(SignalDatetimeRoot, parent_scope=scope) as result:
            assert "seen:2025-06-01T12:30:00" in result.to_html()

    @pytest.mark.spec("TEST-CODEC-001")
    def test_typed_values_round_trip_through_payload(self):
        @define_component()
        def SignalTypedRoot(context):
            tags = use_state("tags", lambda: {"a", "b"})
            price = use_state("price", lambda: Decimal("19.99"))
            color = use_state("color", lambda: _SignalColor.RED)
            origin = use_state("origin", lambda: _SignalPoint(3, 4))
            return html.DIV(
                {},
                f"tags:{','.join(sorted(tags.value))} price:{price.value} color:{color.value.name} origin:{origin.value.x},{origin.value.y}",
            )

        payload = _render_payload(SignalTypedRoot)
        key, entry = _single_signals_entry(payload)
        restored = {name: decode(value) for name, value in entry.items()}
        assert restored["tags"] == {"a", "b"}
        assert restored["price"] == Decimal("19.99")
        assert restored["color"] is _SignalColor.RED
        assert restored["origin"] == _SignalPoint(3, 4)

        scope = DIScope()
        scope.provide(HYDRATION_SIGNAL_DATA_KEY, {_bare_key(key): restored})
        with TestRenderer.render(SignalTypedRoot, parent_scope=scope) as result:
            html_str = result.to_html()
        assert "tags:a,b" in html_str
        assert "price:19.99" in html_str
        assert "color:RED" in html_str
        assert "origin:3,4" in html_str

    @pytest.mark.spec("TEST-SIGXFER-001")
    def test_no_reserved_key_warning_during_round_trip(self, caplog):
        from datetime import datetime

        when = datetime(2025, 1, 1)

        @define_component()
        def SignalNoWarnRoot(context):
            seen = use_state("when", lambda: when)
            return html.DIV({}, f"when:{seen.value.isoformat()}")

        with caplog.at_level("WARNING"):
            payload = _render_payload(SignalNoWarnRoot)
        assert [m for m in caplog.messages if "Reserved key" in m] == []
        _key, entry = _single_signals_entry(payload)
        assert decode(entry["when"]) == when

    @pytest.mark.spec("TEST-SIGXFER-001")
    def test_preserves_and_restores_none_signal_without_warning(self, caplog):
        factory_calls = 0

        @define_component()
        def SignalNoneRoot(context):
            nonlocal factory_calls

            def _init():
                nonlocal factory_calls
                factory_calls += 1
                return None

            selected = use_state("selected", _init)
            return html.DIV({}, "none" if selected.value is None else str(selected.value))

        with caplog.at_level("WARNING"):
            payload = _render_payload(SignalNoneRoot)
        assert [m for m in caplog.messages if "not encodable" in m] == []
        key, entry = _single_signals_entry(payload)
        assert entry == {"selected": None}
        assert factory_calls == 1

        scope = DIScope()
        scope.provide(HYDRATION_SIGNAL_DATA_KEY, {_bare_key(key): {"selected": None}})
        with TestRenderer.render(SignalNoneRoot, parent_scope=scope) as result:
            html_str = result.to_html()
        assert "none" in html_str
        assert factory_calls == 1
