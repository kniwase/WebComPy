"""Headless ParameterForm control staging draft edits until explicit Apply or Reset."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping
from typing import Any, TypedDict, cast

from webcompy.components import ComponentContext, define_component
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.elements import ClassValue
from webcompy.elements._bind import is_bind_target
from webcompy.elements.raw import create_element
from webcompy.exception import WebComPyException
from webcompy.forms._field import Field
from webcompy.signal import Computed, Signal, use_computed
from webcompy.signal._base import SignalBase
from webcompy.signal._graph import consumer_destroy
from webcompy.ui._class_utils import cls_attr, reject_legacy_class_props

__all__ = ["ParameterForm", "ParameterFormController", "ParameterFormProps"]


def _target_value(target: Field[Any] | SignalBase[Any]) -> Any:
    """Read the current value held by a field or signal target.

    Args:
        target: Committed or draft field or signal.

    Returns:
        The target's current unwrapped value.

    """
    if isinstance(target, Field):
        return target.value.value
    return target.value


def _set_target_value(target: Field[Any] | SignalBase[Any], value: Any) -> None:
    """Write a value into a field or signal target.

    Args:
        target: Committed or draft field or signal to update.
        value: New value to store.

    """
    if isinstance(target, Field):
        target.value.value = value
        return
    cast("Signal[Any]", target).value = value


class ParameterFormController:
    """Own the staged draft state handed to a ``ParameterForm`` builder.

    Instances are created by ``ParameterForm`` from its ``fields`` and
    ``on_apply`` props, or by callers and passed through the
    ``controller`` prop. Each committed ``fields`` entry gets a staged
    draft clone: a ``Field`` committed target produces a draft
    ``Field`` carrying the same validators, and a signal committed
    target produces a plain draft signal. Callers may also construct
    an empty controller and add committed and draft pairs later
    through :meth:`register`. Controls rendered by the builder bind
    to the drafts, so edits stay staged until Apply commits them back
    to the committed targets or Reset restores them.

    Args:
        fields: Committed ``Field`` or signal targets keyed by name, or
            ``None`` for an empty registry whose entries are added
            later through :meth:`register`.
        on_apply: Optional callback invoked once with the committed
            values mapping after a successful Apply.

    Attributes:
        drafts: Staged draft ``Field`` or signal per committed key.
        dirty: True while any draft value differs from its committed
            value.

    Raises:
        WebComPyException: When a committed target supplied through
            ``fields`` is neither a ``Field`` nor a plain writable
            ``Signal`` (for example a ``Computed`` or read-only
            signal).

    """

    drafts: dict[str, Field[Any] | SignalBase[Any]]
    dirty: Computed[bool]

    def __init__(
        self,
        fields: Mapping[str, Field[Any] | SignalBase[Any]] | None = None,
        on_apply: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self._version: Signal[int] = Signal(0)
        self._fields: dict[str, Field[Any] | SignalBase[Any]] = dict(fields) if fields is not None else {}
        for key, target in self._fields.items():
            if isinstance(target, Field):
                continue
            if not is_bind_target(target):
                raise WebComPyException(
                    f"ParameterForm field '{key}' must be a Field or writable Signal (got {type(target).__name__})"
                )
        self._on_apply: Callable[[dict[str, Any]], None] | None = on_apply
        self.drafts: dict[str, Field[Any] | SignalBase[Any]] = {}
        for key, target in self._fields.items():
            if isinstance(target, Field):
                validators = list(getattr(target, "_validators", []))
                draft_field: Field[Any] = Field(
                    Signal(_target_value(target)),
                    validators=validators,
                    name=target.name,
                )
                self.drafts[key] = draft_field
            else:
                draft_signal: Signal[Any] = Signal(_target_value(target))
                self.drafts[key] = draft_signal
        self.dirty: Computed[bool] = Computed(self._compute_dirty)

    def register(
        self,
        key: str,
        committed: Field[Any] | SignalBase[Any],
        draft: Field[Any] | SignalBase[Any],
    ) -> None:
        """Register a committed and staged draft pair under ``key``.

        The pair joins the staged registry used by Apply, Reset, and
        ``dirty`` tracking. Registering bumps a reactive version
        signal read by ``dirty`` so ``dirty`` reflects a newly
        registered pair immediately, even when the pair is already
        dirty at registration time.

        Args:
            key: Registration key for the committed and draft pair.
            committed: Committed ``Field`` or writable signal target.
            draft: Staged draft ``Field`` or writable signal target
                paired with ``committed``.

        Raises:
            WebComPyException: When ``key`` is already registered,
                when exactly one of ``committed`` and ``draft`` is a
                ``Field``, or when either target is not writable (a
                ``Field`` whose ``value`` fails ``is_bind_target``,
                or a non-``Field`` target that is not a plain writable
                ``Signal``).

        """
        if key in self._fields:
            raise WebComPyException(f"ParameterForm field '{key}' is already registered")
        if isinstance(committed, Field) != isinstance(draft, Field):
            raise WebComPyException(
                f"ParameterForm field '{key}' committed and draft targets must both be Field or both be Signal"
            )
        if isinstance(committed, Field):
            draft_field = cast("Field[Any]", draft)
            if not is_bind_target(getattr(committed, "value", None)) or not is_bind_target(
                getattr(draft_field, "value", None)
            ):
                raise WebComPyException(f"ParameterForm field '{key}' must be a Field or writable Signal")
        elif not is_bind_target(committed) or not is_bind_target(draft):
            raise WebComPyException(f"ParameterForm field '{key}' must be a Field or writable Signal")
        self._fields[key] = committed
        self.drafts[key] = draft
        self._version.value += 1

    def _compute_dirty(self) -> bool:
        """Return whether any draft differs from its committed value.

        Returns:
            True while any staged draft differs from its committed target.

        """
        _ = self._version.value
        for key, committed in self._fields.items():
            draft = self.drafts.get(key)
            if draft is None:
                continue
            if _target_value(draft) != _target_value(committed):
                return True
        return False

    def touch_all(self) -> None:
        """Mark every staged draft ``Field`` as touched."""
        for draft in self.drafts.values():
            if isinstance(draft, Field):
                draft.touched.value = True

    def apply(self) -> None:
        """Commit staged drafts when dirty and valid, otherwise block.

        Invalid drafts are checked first: when any staged draft field
        is invalid (including parse errors), Apply touches all draft
        fields to surface the errors and commits nothing, even when
        the draft value still equals the committed value. A clean
        (``dirty is False``) Apply is then a no-op. A dirty, valid
        Apply copies every draft value into its committed target and
        invokes the ``on_apply`` callback once with the committed
        values.

        """
        for draft in self.drafts.values():
            if isinstance(draft, Field) and bool(draft.invalid.value):
                self.touch_all()
                return
        if not self.dirty.value:
            return
        committed_values: dict[str, Any] = {}
        for key, committed in self._fields.items():
            value = _target_value(self.drafts[key])
            _set_target_value(committed, value)
            committed_values[key] = value
        for draft in self.drafts.values():
            if isinstance(draft, Field):
                with contextlib.suppress(Exception):
                    draft._clear_parse_error()
                draft.dirty.value = False
        for committed in self._fields.values():
            if isinstance(committed, Field):
                with contextlib.suppress(Exception):
                    committed._clear_parse_error()
        if self._on_apply is not None:
            self._on_apply(committed_values)

    def reset(self) -> None:
        """Restore every staged draft from its committed value.

        Draft touched and dirty state is cleared and the ``on_apply``
        callback is not invoked.

        """
        for key, committed in self._fields.items():
            draft = self.drafts[key]
            committed_value = _target_value(committed)
            if isinstance(draft, Field):
                draft.value.value = committed_value
                with contextlib.suppress(Exception):
                    draft._clear_parse_error()
                draft.touched.value = False
                draft.dirty.value = False
            else:
                _set_target_value(draft, committed_value)

    def dispose(self) -> None:
        """Destroy reactive subscriptions owned by this controller.

        Destroying the ``dirty`` computed detaches it from every
        committed target, and destroying draft ``Field`` computeds
        detaches them from their draft signals, so unmounting the
        form returns committed-signal consumer counts to their
        pre-mount baseline. Safe to call repeatedly.

        """
        with contextlib.suppress(Exception):
            consumer_destroy(self.dirty)
        for draft in self.drafts.values():
            if isinstance(draft, Field):
                for computed in (draft.errors, draft.valid, draft.invalid):
                    with contextlib.suppress(Exception):
                        consumer_destroy(computed)


class ParameterFormProps(TypedDict, total=False):
    """Props accepted by the headless ``ParameterForm`` component.

    The ``fields`` and ``on_apply`` props construct the form
    controller internally when no ``controller`` prop is given. A
    pre-constructed ``controller`` prop replaces both: supplying a
    non-``None`` ``fields`` (including an empty mapping) or a
    non-``None`` ``on_apply`` alongside a ``controller`` raises a
    ``WebComPyException``, while ``fields=None`` and ``on_apply=None``
    are accepted. The ``builder`` prop receives the controller, and
    the ``default`` slot renders the body when no builder is given.
    """

    fields: Mapping[str, Field[Any] | SignalBase[Any]] | None
    controller: ParameterFormController
    builder: Callable[[ParameterFormController], Any]
    on_apply: Callable[[dict[str, Any]], None] | None
    apply_label: str
    reset_label: str
    disabled: bool | SignalBase[bool]
    cls: ClassValue
    cls_body: ClassValue
    cls_actions: ClassValue
    cls_apply: ClassValue
    cls_reset: ClassValue


_FRAMEWORK_CLASS = "webcompy-headless-parameter-form"
_BODY_CLASS = "webcompy-headless-parameter-form-body"
_ACTIONS_CLASS = "webcompy-headless-parameter-form-actions"
_APPLY_CLASS = "webcompy-headless-parameter-form-apply"
_RESET_CLASS = "webcompy-headless-parameter-form-reset"


@define_component(custom_element_name="headless-parameter-form")
def ParameterForm(context: ComponentContext[ParameterFormProps]) -> Any:
    """Render staged parameter controls with explicit Apply and Reset actions.

    The ``fields`` prop registers committed ``Field`` or signal targets
    keyed by name. Alternatively, a pre-constructed ``controller``
    prop supplies the staged registry directly: its ``fields`` and
    ``on_apply`` are already bound, pairs may be added through
    ``controller.register``, and combining a non-``None`` ``controller``
    with a non-``None`` ``fields`` (including an empty mapping) or a
    non-``None`` ``on_apply`` raises. Staged drafts are handed to the
    ``builder`` prop as a ``ParameterFormController``; the builder's
    return value renders the control body, typically controls bound
    to ``controller.drafts`` entries. When no ``builder`` is given,
    the ``default`` slot renders the body instead. The controller
    tracks ``dirty`` (any draft differing from its committed value).
    Apply checks invalid drafts first (even untouched or value-equal
    drafts with parse errors) and calls ``touch_all()`` to surface
    the errors, commits nothing, and does not invoke ``on_apply``;
    Apply while clean is then a no-op; a dirty, valid Apply commits
    every draft and invokes ``on_apply`` once with the committed
    values mapping. Reset restores the drafts from the committed
    values and clears dirty state without invoking ``on_apply``. The
    action buttons use the ``apply_label`` and ``reset_label`` props,
    defaulting to ``"Apply"`` and ``"Reset"``. The controller is
    disposed when the form is destroyed, safe to call repeatedly.

    Args:
        context: Component context carrying the parameter-form props
            (``fields``, ``controller``, ``builder``, ``on_apply``,
            action labels, and ``disabled``) plus the ``cls``,
            ``cls_body``, ``cls_actions``, ``cls_apply``, and
            ``cls_reset`` props, and the ``default`` slot used when
            no ``builder`` prop is given.

    Returns:
        The rendered headless parameter-form element.

    Raises:
        WebComPyException: When a ``controller`` prop is combined
            with a non-``None`` ``fields`` or ``on_apply`` prop.

    """
    props = context.props or {}
    reject_legacy_class_props(props)
    passed_controller = props.get("controller")
    if passed_controller is not None:
        if props.get("fields") is not None or props.get("on_apply") is not None:
            raise WebComPyException(
                "ParameterForm accepts either a 'controller' prop or 'fields'/'on_apply' props, not both"
            )
        controller = passed_controller
    else:
        raw_fields = props.get("fields")
        fields_value: Mapping[str, Field[Any] | SignalBase[Any]] = raw_fields if raw_fields is not None else {}
        controller = ParameterFormController(fields_value, props.get("on_apply"))
    _register_before_destroy_chained(controller.dispose)
    disabled_raw = props.get("disabled", False)

    def _is_disabled() -> bool:
        if isinstance(disabled_raw, SignalBase):
            return bool(disabled_raw.value)
        return bool(disabled_raw)

    builder = props.get("builder")
    if builder is not None:
        content: Any = builder(controller)
    else:
        content = context.slots("default", fallback=lambda: None)

    body_children: list[Any] = []
    if content is not None:
        if isinstance(content, (list, tuple)):
            body_children.extend(content)
        else:
            body_children.append(content)

    apply_label = props.get("apply_label") or "Apply"
    reset_label = props.get("reset_label") or "Reset"

    def _on_apply_click(_ev: Any = None) -> None:
        if _is_disabled():
            return
        controller.apply()

    def _on_reset_click(_ev: Any = None) -> None:
        if _is_disabled():
            return
        controller.reset()

    apply_button = create_element(
        "button",
        {
            "type": "button",
            "class": cls_attr(_APPLY_CLASS, props.get("cls_apply", None)),
            "disabled": use_computed(_is_disabled),
            "@click": _on_apply_click,
        },
        str(apply_label),
    )
    reset_button = create_element(
        "button",
        {
            "type": "button",
            "class": cls_attr(_RESET_CLASS, props.get("cls_reset", None)),
            "disabled": use_computed(_is_disabled),
            "@click": _on_reset_click,
        },
        str(reset_label),
    )

    body_el = create_element(
        "div",
        {"class": cls_attr(_BODY_CLASS, props.get("cls_body", None))},
        *body_children,
    )
    actions_el = create_element(
        "div",
        {"class": cls_attr(_ACTIONS_CLASS, props.get("cls_actions", None))},
        apply_button,
        reset_button,
    )

    return create_element(
        "div",
        {"class": cls_attr(_FRAMEWORK_CLASS, props.get("cls", None))},
        body_el,
        actions_el,
    )
