from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from webcompy.di import inject
from webcompy.exception import WebComPyException
from webcompy.forms import (
    email,
    max_length,
    max_value,
    min_length,
    min_value,
    pattern,
    required,
    use_field,
    use_form,
)
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.signal import Signal


class TestField:
    def test_creating_a_field(self):
        field = use_field(Signal(""), validators=[required()])
        assert field.valid.value is False
        assert field.errors.value == ["This field is required"]
        assert field.touched.value is False
        assert field.dirty.value is False

    def test_value_is_same_signal_object(self):
        sig = Signal("")
        field = use_field(sig, validators=[required()])
        assert field.value is sig

    def test_errors_react_to_value_changes(self):
        field = use_field(Signal(""), validators=[required()])
        assert field.errors.value == ["This field is required"]
        assert field.valid.value is False
        field.value.value = "alice"
        assert field.errors.value == []
        assert field.valid.value is True
        assert field.invalid.value is False

    def test_reset_restores_initial_state(self):
        field = use_field(Signal("initial"), validators=[required()])
        field.value.value = "changed"
        field.touched.value = True
        field.dirty.value = True
        field.reset()
        assert field.value.value == "initial"
        assert field.touched.value is False
        assert field.dirty.value is False

    def test_invalid_derived_from_errors(self):
        field = use_field(Signal(""), validators=[required()])
        assert field.invalid.value is True
        field.value.value = "x"
        assert field.invalid.value is False

    def test_name_attribute(self):
        field = use_field(Signal(""), name="email")
        assert field.name == "email"

    def test_not_a_signal_base(self):
        from webcompy.signal import SignalBase

        field = use_field(Signal("x"))
        assert not isinstance(field, SignalBase)


class TestValidators:
    def test_required_missing_values(self):
        validate = required()
        assert validate(None) is not None
        assert validate("") is not None
        assert validate("   ") is not None
        assert validate(False) is not None

    def test_required_accepts_values(self):
        validate = required()
        assert validate("x") is None
        assert validate(0) is None
        assert validate(True) is None

    def test_required_with_checkbox_false(self):
        assert required()(False) is not None

    def test_custom_message(self):
        assert min_length(8, message="Too short")("abc") == "Too short"

    def test_min_length(self):
        validate = min_length(8)
        assert validate("abc") is not None
        assert validate("12345678") is None

    def test_max_length(self):
        validate = max_length(4)
        assert validate("abcde") is not None
        assert validate("abcd") is None

    def test_min_length_non_sized_raises(self):
        validate = min_length(8)
        with pytest.raises(WebComPyException, match="sized"):
            validate(5)

    def test_max_length_non_sized_raises(self):
        validate = max_length(8)
        with pytest.raises(WebComPyException, match="sized"):
            validate(5)

    def test_pattern(self):
        validate = pattern(r"^[A-Z]+$")
        assert validate("ABC") is None
        assert validate("abc") is not None

    def test_pattern_non_str_raises(self):
        validate = pattern(r"^[A-Z]+$")
        with pytest.raises(WebComPyException, match="str"):
            validate(5)

    def test_email_valid(self):
        validate = email()
        assert validate("alice@example.com") is None

    def test_email_invalid(self):
        validate = email()
        assert validate("not-an-email") is not None
        assert validate("a@b") is not None

    def test_min_value(self):
        validate = min_value(10)
        assert validate(5) is not None
        assert validate(15) is None

    def test_max_value(self):
        validate = max_value(10)
        assert validate(15) is not None
        assert validate(5) is None

    def test_min_value_non_orderable_raises(self):
        validate = min_value(10)
        with pytest.raises(WebComPyException, match="orderable"):
            validate("abc")

    def test_max_value_non_orderable_raises(self):
        validate = max_value(10)
        with pytest.raises(WebComPyException, match="orderable"):
            validate("abc")

    def test_multiple_validators_accumulate(self):
        field = use_field(Signal(""), validators=[required(), min_length(8)])
        assert "This field is required" in field.errors.value


def _valid_form():
    return use_form(
        email=use_field(Signal("alice@example.com"), validators=[required(), email()]),
        password=use_field(Signal("secret123"), validators=[required(), min_length(8)]),
    )


class TestForm:
    def test_aggregate_valid(self):
        form = _valid_form()
        assert form.valid.value is True
        assert form.invalid.value is False
        form.fields["email"].value.value = "bad"
        assert form.valid.value is False
        assert form.invalid.value is True

    def test_aggregate_touched_any(self):
        form = _valid_form()
        assert form.touched.value is False
        form.fields["email"].touched.value = True
        assert form.touched.value is True

    def test_aggregate_dirty_any(self):
        form = _valid_form()
        assert form.dirty.value is False
        form.fields["password"].dirty.value = True
        assert form.dirty.value is True

    def test_touch_all(self):
        form = _valid_form()
        form.touch_all()
        assert all(f.touched.value for f in form.fields.values())

    def test_reset_resets_all_fields(self):
        form = _valid_form()
        form.fields["email"].value.value = "changed@example.com"
        form.fields["email"].touched.value = True
        form.fields["password"].dirty.value = True
        form.reset()
        assert form.fields["email"].value.value == "alice@example.com"
        assert form.fields["email"].touched.value is False
        assert form.fields["password"].dirty.value is False

    def test_values(self):
        form = _valid_form()
        assert form.values() == {"email": "alice@example.com", "password": "secret123"}

    def test_submit_blocked_when_invalid(self):
        form = _valid_form()
        form.fields["email"].value.value = ""
        handler = MagicMock()
        ev = MagicMock()
        form.submit(handler)(ev)
        ev.preventDefault.assert_called_once()
        assert all(f.touched.value for f in form.fields.values())
        handler.assert_not_called()
        assert form.submitting.value is False

    @pytest.mark.asyncio
    async def test_async_submit_success(self, fake_browser_full):
        form = _valid_form()
        seen: dict[str, object] = {}

        async def handler(values):
            seen["submitting_during"] = form.submitting.value
            seen["values"] = values

        ev = MagicMock()
        form.submit(handler)(ev)
        ev.preventDefault.assert_called_once()
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
        await scheduler.drain()
        assert seen["values"] == {"email": "alice@example.com", "password": "secret123"}
        assert seen["submitting_during"] is True
        assert form.submitting.value is False
        assert form.submit_error.value is None

    @pytest.mark.asyncio
    async def test_sync_submit_success(self, fake_browser_full):
        form = _valid_form()
        seen: dict[str, object] = {}

        def handler(values):
            seen["values"] = values

        form.submit(handler)(MagicMock())
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
        await scheduler.drain()
        assert seen["values"] == {"email": "alice@example.com", "password": "secret123"}
        assert form.submitting.value is False

    @pytest.mark.asyncio
    async def test_submit_exception_captured(self, fake_browser_full):
        form = _valid_form()

        def handler(values):
            raise ValueError("boom")

        form.submit(handler)(MagicMock())
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
        await scheduler.drain()
        assert isinstance(form.submit_error.value, ValueError)
        assert str(form.submit_error.value) == "boom"
        assert form.submitting.value is False


def _bind_number_field(field, input_type="number", events=None):
    from types import SimpleNamespace

    from webcompy.elements._bind import expand_bind_attr

    bound_events = {} if events is None else events
    expand_bind_attr("input", {"type": input_type, ":bind": field}, bound_events)
    return bound_events, SimpleNamespace


def _fire_input(events, raw):
    from types import SimpleNamespace

    events["input"](SimpleNamespace(target=SimpleNamespace(value=raw)))


@pytest.mark.spec("TEST-FORMS-001")
class TestFieldOptionCParseError:
    @pytest.mark.parametrize("raw", ["", "-"])
    def test_parse_error_surfaces_in_errors_and_invalid(self, raw):
        field = use_field(Signal(5))
        events, _ns = _bind_number_field(field)
        _fire_input(events, raw)
        assert field.value.value == 5
        assert field._parse_error.value is not None
        assert field.errors.value
        assert field.invalid.value is True
        assert field.valid.value is False

    def test_parse_error_clears_on_same_valid_value(self):
        field = use_field(Signal(5))
        events, _ns = _bind_number_field(field)
        _fire_input(events, "")
        assert field.invalid.value is True
        _fire_input(events, "5")
        assert field.value.value == 5
        assert field._parse_error.value is None
        assert field.errors.value == []
        assert field.valid.value is True
        assert field.invalid.value is False

    def test_reset_clears_parse_error_touched_and_dirty(self):
        field = use_field(Signal(5))
        events, _ns = _bind_number_field(field)
        _fire_input(events, "-")
        field.value.value = 9
        field.touched.value = True
        assert field._parse_error.value is not None
        field.reset()
        assert field.value.value == 5
        assert field._parse_error.value is None
        assert field.errors.value == []
        assert field.valid.value is True
        assert field.touched.value is False
        assert field.dirty.value is False

    def test_parse_error_excluded_from_ssr_transfer(self):
        from typing import Any, cast

        from webcompy.components._context_manager import ComponentRenderState, component_context
        from webcompy.signal import use_state
        from webcompy.signal._effect import EffectScope

        class _Ctx:
            _component_name = "TestComp"

            def __init__(self) -> None:
                self._transferable_signals: dict = {}

        ctx = _Ctx()
        state = ComponentRenderState(
            context=cast("Any", ctx),
            effect_scope=EffectScope(),
            framework_cleanup=lambda: None,
        )
        with component_context(state):
            sig = use_state(lambda: 5)
            field = use_field(sig)
            events, _ns = _bind_number_field(field)
            _fire_input(events, "")
        transferable = list(ctx._transferable_signals.values())
        assert field._parse_error.value is not None
        assert field.errors.value
        assert sig in transferable
        assert field._parse_error not in transferable
        assert field.touched not in transferable
        assert field.dirty not in transferable

    @pytest.mark.parametrize("raw", ["", "-"])
    def test_dirty_set_before_parse_attempt_on_unparseable_edit(self, raw):
        field = use_field(Signal(5))
        snapshots: list = []
        field.dirty.on_after_updating(lambda _: snapshots.append(field._parse_error.value))
        events, _ns = _bind_number_field(field)
        _fire_input(events, raw)
        assert snapshots == [None]
        assert field.dirty.value is True
        assert field._parse_error.value is not None
        assert field.value.value == 5


@pytest.mark.spec("TEST-FORMS-003")
class TestBindFieldOptionCInteraction:
    @pytest.mark.parametrize("raw", ["", "-"])
    def test_option_c_failure_marks_dirty_without_mutating_value(self, raw):
        field = use_field(Signal(5))
        events, _ns = _bind_number_field(field)
        _fire_input(events, raw)
        assert field.dirty.value is True
        assert field.value.value == 5
        assert field.errors.value
        assert field.invalid.value is True

    def test_blur_touched_runs_before_user_blur_handler(self):
        from types import SimpleNamespace

        field = use_field(Signal(5))
        seen: list = []
        events, _ns = _bind_number_field(field, events={"blur": lambda ev: seen.append(field.touched.value)})
        events["blur"](SimpleNamespace(target=SimpleNamespace()))
        assert field.touched.value is True
        assert seen == [True]
