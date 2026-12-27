"""Unit tests for headless and themed FileInput and FileDropzone controls."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.files import LocalFile
from webcompy.forms import min_length, use_field
from webcompy.signal import Signal
from webcompy.ui import FileDropzone as TopFileDropzone
from webcompy.ui import FileInput as TopFileInput
from webcompy.ui.components import FileDropzone as ThemedFileDropzone
from webcompy.ui.components import FileInput as ThemedFileInput
from webcompy.ui.headless import FileDropzone, FileInput, FormField
from webcompy.ui.headless._file_utils import resolve_file_bind_target
from webcompy.ui.headless._form_field_context import FORM_FIELD_CONTEXT_KEY, FormFieldContext
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import FakeFilePort, TestRenderer

STYLES_DIR = (
    Path(__file__).resolve().parent.parent.parent / "packages" / "webcompy" / "src" / "webcompy" / "ui" / "_styles"
)


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found = []
    stack = [node]
    while stack:
        current = stack.pop()
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for i in range(children.length - 1, -1, -1):
                stack.append(children[i])
    return found


def _find_tag(node: Any, tag: str) -> Any:
    for found in _find_all(node, lambda n: getattr(n, "nodeName", "").upper() == tag):
        return found
    return None


def _find_by_class(node: Any, cls: str) -> Any:
    for found in _find_all(
        node,
        lambda n: callable(getattr(n, "getAttribute", None)) and cls in (n.getAttribute("class") or "").split(),
    ):
        return found
    return None


def _find_by_attr(node: Any, attr: str, value: str) -> Any:
    for found in _find_all(
        node,
        lambda n: callable(getattr(n, "getAttribute", None)) and n.getAttribute(attr) == value,
    ):
        return found
    return None


def _required_files_field(initial: list[LocalFile] | None = None) -> Any:
    return use_field(
        Signal(list(initial) if initial is not None else []),
        validators=[min_length(1, "Please select a file")],
    )


class TestResolveFileBindTarget:
    """1.2: Field, Signal, static seed, unbound, and conflict error modes."""

    def test_rejects_simultaneous_field_and_value(self) -> None:
        field = _required_files_field()
        with pytest.raises(WebComPyException, match="not both"):
            resolve_file_bind_target({"field": field, "value": []}, "FileInput")

    def test_field_mode_uses_field_signal(self) -> None:
        field = _required_files_field()
        cb = lambda files: None
        spec = resolve_file_bind_target({"field": field, "on_change": cb}, "FileInput")
        assert spec.field is field
        assert spec.signal is field.value
        assert spec.on_change is cb

    def test_signal_value_mode_reuses_signal(self) -> None:
        sig: Signal[list[LocalFile]] = Signal([])
        spec = resolve_file_bind_target({"value": sig}, "FileDropzone")
        assert spec.field is None
        assert spec.signal is sig

    def test_static_seed_and_unbound_modes(self) -> None:
        sample = LocalFile.from_text("a.csv", "col\n1\n")

        @define_component(custom_element_name="test-file-bind-modes")
        def Page(_: ComponentContext) -> Any:
            seeded = resolve_file_bind_target({"value": [sample]}, "FileInput")
            unbound = resolve_file_bind_target({}, "FileInput")
            assert seeded.signal.value == [sample]
            assert unbound.signal.value == []
            return html.DIV({})

        with TestRenderer.render(Page):
            pass


class TestFileInputBehavior:
    """2.3: FileInput selection, accept filtering, User Activation, and reset."""

    def test_field_bound_change_single_vs_multiple_and_value_reset(self) -> None:
        f1 = LocalFile.from_text("first.csv", "a,b\n1,2\n")
        f2 = LocalFile.from_text("second.csv", "a,b\n3,4\n")
        field = _required_files_field()

        @define_component(custom_element_name="test-fi-single")
        def Page(_: ComponentContext) -> Any:
            return FileInput({"field": field})

        with TestRenderer.render(Page) as result:
            assert isinstance(result.file_port, FakeFilePort)
            input_node = _find_tag(result.body_node, "INPUT")
            label_node = _find_tag(result.body_node, "LABEL")
            assert input_node is not None
            assert label_node is not None
            assert label_node.getAttribute("for") == input_node.getAttribute("id")

            cast("Any", result.file_port).stage_files([f1, f2])
            input_node.value = "C:\\fakepath\\first.csv"
            input_node.dispatchEvent(VirtualDOMEvent("change"))

            assert field.value.value == [f1]
            assert field.dirty.value is True
            assert field.touched.value is True
            assert input_node.value == ""
            assert "first.csv" in label_node.textContent

            clear_btn = _find_tag(result.body_node, "BUTTON")
            assert clear_btn is not None
            assert clear_btn.parentNode is not label_node

            input_node.value = "C:\\fakepath\\repopulated.csv"
            field.reset()
            assert field.value.value == []
            assert input_node.value == ""

    def test_clear_button_clears_files_and_input_value_without_removing_node(self) -> None:
        f1 = LocalFile.from_text("report.csv", "x\n1\n")
        sig: Signal[list[LocalFile]] = Signal([])
        observed: list[list[LocalFile]] = []

        @define_component(custom_element_name="test-fi-clear")
        def Page(_: ComponentContext) -> Any:
            return FileInput({"value": sig, "multiple": True, "on_change": observed.append})

        with TestRenderer.render(Page) as result:
            input_node = _find_tag(result.body_node, "INPUT")
            cast("Any", result.file_port).stage_files([f1])
            input_node.value = "C:\\fakepath\\report.csv"
            input_node.dispatchEvent(VirtualDOMEvent("change"))
            assert sig.value == [f1]

            clear_btn = _find_tag(result.body_node, "BUTTON")
            assert clear_btn is not None
            clear_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert sig.value == []
            assert input_node.value == ""
            assert observed[-1] == []

    def test_accept_filtering_and_on_reject_on_change(self) -> None:
        valid = LocalFile.from_text("data.csv", "a\n1\n", mime_type="text/csv")
        bad = LocalFile.from_bytes("photo.png", b"\x89PNG", mime_type="image/png")
        field = _required_files_field([valid])
        rejected: list[LocalFile] = []

        @define_component(custom_element_name="test-fi-accept")
        def Page(_: ComponentContext) -> Any:
            return FileInput({"field": field, "accept": ".csv", "on_reject": rejected.extend})

        with TestRenderer.render(Page) as result:
            input_node = _find_tag(result.body_node, "INPUT")
            cast("Any", result.file_port).stage_files([bad])
            input_node.dispatchEvent(VirtualDOMEvent("change"))
            assert rejected == [bad]
            assert field.value.value == [valid]
            assert field.touched.value is True

    def test_disabled_omits_for_and_sets_aria_disabled(self) -> None:
        @define_component(custom_element_name="test-fi-disabled")
        def Page(_: ComponentContext) -> Any:
            return FileInput({"disabled": True})

        with TestRenderer.render(Page) as result:
            root = _find_by_class(result.body_node, "webcompy-headless-file-input")
            label_node = _find_tag(result.body_node, "LABEL")
            input_node = _find_tag(result.body_node, "INPUT")
            assert root.getAttribute("data-disabled") == "true"
            assert label_node.getAttribute("for") is None
            assert label_node.getAttribute("aria-disabled") == "true"
            assert input_node.getAttribute("disabled") is not None


class TestFileDropzoneBehavior:
    """2.3: FileDropzone drag_depth, has_file_payload, accept filtering, and slot."""

    def test_nested_drag_depth_and_non_file_drag_ignored(self) -> None:
        sig: Signal[list[LocalFile]] = Signal([])

        @define_component(custom_element_name="test-fd-drag")
        def Page(_: ComponentContext) -> Any:
            return FileDropzone({"value": sig})

        with TestRenderer.render(Page) as result:
            root = _find_by_class(result.body_node, "webcompy-headless-file-dropzone")
            surface = _find_tag(result.body_node, "LABEL")
            assert root.getAttribute("data-dragging") is None

            non_file_enter = VirtualDOMEvent("dragenter", bubbles=True, cancelable=True)
            cast("Any", non_file_enter).has_files = False
            surface.dispatchEvent(non_file_enter)
            assert root.getAttribute("data-dragging") is None

            f_enter = FakeFilePort.create_drop_event([LocalFile.from_text("a.csv", "1")], event_type="dragenter")
            surface.dispatchEvent(f_enter)
            assert root.getAttribute("data-dragging") == "true"

            surface.dispatchEvent(
                FakeFilePort.create_drop_event([LocalFile.from_text("a.csv", "1")], event_type="dragenter")
            )
            assert root.getAttribute("data-dragging") == "true"

            surface.dispatchEvent(VirtualDOMEvent("dragleave", bubbles=True))
            assert root.getAttribute("data-dragging") == "true"

            surface.dispatchEvent(VirtualDOMEvent("dragleave", bubbles=True))
            assert root.getAttribute("data-dragging") is None

    def test_drop_filters_by_accept_and_notifies_on_reject(self) -> None:
        csv_file = LocalFile.from_text("data.csv", "a\n1\n", mime_type="text/csv")
        png_file = LocalFile.from_bytes("photo.png", b"\x89PNG", mime_type="image/png")
        files_sig: Signal[list[LocalFile]] = Signal([])
        rejected: list[LocalFile] = []

        @define_component(custom_element_name="test-fd-drop")
        def Page(_: ComponentContext) -> Any:
            return FileDropzone(
                {
                    "value": files_sig,
                    "accept": ".csv",
                    "multiple": True,
                    "on_reject": rejected.extend,
                }
            )

        with TestRenderer.render(Page) as result:
            root = _find_by_class(result.body_node, "webcompy-headless-file-dropzone")
            surface = _find_tag(result.body_node, "LABEL")

            surface.dispatchEvent(FakeFilePort.create_drop_event([csv_file], event_type="dragenter"))
            assert root.getAttribute("data-dragging") == "true"

            surface.dispatchEvent(FakeFilePort.create_drop_event([csv_file, png_file], event_type="drop"))
            assert files_sig.value == [csv_file]
            assert rejected == [png_file]
            assert root.getAttribute("data-dragging") is None
            assert root.getAttribute("data-has-files") == "true"

    def test_custom_slot_and_disabled_drag_reset(self) -> None:
        from webcompy.elements import switch

        mounted = Signal(True)
        disabled_sig = Signal(False)

        @define_component(custom_element_name="test-fd-slot")
        def Page(_: ComponentContext) -> Any:
            return switch(
                {
                    "case": mounted,
                    "generator": lambda: FileDropzone(
                        {"disabled": disabled_sig},
                        slots={
                            "default": lambda: html.DIV(
                                {},
                                html.SPAN({"class": "custom-drop-body"}, "Custom Drop Prompt"),
                                html.BUTTON({"type": "button", "class": "slot-help-btn"}, "Help"),
                            )
                        },
                    ),
                }
            )

        with TestRenderer.render(Page) as result:
            root = _find_by_class(result.body_node, "webcompy-headless-file-dropzone")
            surface = _find_tag(result.body_node, "LABEL")
            slot_btn = _find_by_class(result.body_node, "slot-help-btn")
            assert "Custom Drop Prompt" in surface.textContent
            assert slot_btn is not None

            key_ev = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
            cast("Any", key_ev).key = "Enter"
            slot_btn.dispatchEvent(key_ev)
            assert key_ev.defaultPrevented is False

            surface.dispatchEvent(
                FakeFilePort.create_drop_event([LocalFile.from_text("a.txt", "hi")], event_type="dragenter")
            )
            assert root.getAttribute("data-dragging") == "true"

            disabled_sig.value = True
            assert root.getAttribute("data-dragging") is None
            assert root.getAttribute("data-disabled") == "true"

            dragover_ev = FakeFilePort.create_drop_event([], event_type="dragover")
            surface.dispatchEvent(dragover_ev)
            assert dragover_ev.defaultPrevented is True

            from webcompy.signal._base import CallbackConsumerNode

            def _count_callbacks(sig: Signal[Any]) -> int:
                count = 0
                edge = sig.consumers
                while edge is not None:
                    if isinstance(edge.consumer, CallbackConsumerNode):
                        count += 1
                    edge = edge.next_consumer
                return count

            assert _count_callbacks(disabled_sig) == 2
            mounted.value = False
            assert _count_callbacks(disabled_sig) == 0

    def test_document_dragend_and_drop_reset_and_cleanup_on_destroy(self) -> None:
        from webcompy.elements import switch
        from webcompy.ports._keys import DOM_PORT_KEY

        mounted = Signal(True)
        sig: Signal[list[LocalFile]] = Signal([])

        @define_component(custom_element_name="test-fd-doc-reset")
        def Page(_: ComponentContext) -> Any:
            return switch({"case": mounted, "generator": lambda: FileDropzone({"value": sig})})

        with TestRenderer.render(Page) as result:
            dom_port = result._scope.inject(DOM_PORT_KEY)
            root = _find_by_class(result.body_node, "webcompy-headless-file-dropzone")
            surface = _find_tag(result.body_node, "LABEL")

            surface.dispatchEvent(
                FakeFilePort.create_drop_event([LocalFile.from_text("a.csv", "1")], event_type="dragenter")
            )
            assert root.getAttribute("data-dragging") == "true"

            dom_port.dispatch_document_event("dragend", VirtualDOMEvent("dragend"))
            assert root.getAttribute("data-dragging") is None

            surface.dispatchEvent(
                FakeFilePort.create_drop_event([LocalFile.from_text("a.csv", "1")], event_type="dragenter")
            )
            assert root.getAttribute("data-dragging") == "true"

            dom_port.dispatch_document_event("drop", VirtualDOMEvent("drop"))
            assert root.getAttribute("data-dragging") is None

            assert len(dom_port._document_listeners.get("dragend", [])) == 1
            assert len(dom_port._document_listeners.get("drop", [])) == 1

            mounted.value = False
            assert dom_port._document_listeners.get("dragend", []) == []
            assert dom_port._document_listeners.get("drop", []) == []


class TestFormFieldAssociationAndSiblingIsolation:
    """FormField ARIA wiring and sibling isolation for FileInput and FileDropzone."""

    def test_form_field_wires_id_aria_and_isolates_siblings(self) -> None:
        field = _required_files_field()
        sibling_field = _required_files_field()

        @define_component(custom_element_name="test-ff-file-controls")
        def Page(_: ComponentContext) -> Any:
            return html.DIV(
                {},
                FormField(
                    {"field": field, "label": "Dataset"},
                    slots={"default": lambda: FileDropzone({"field": field})},
                ),
                FileInput({"field": sibling_field}),
            )

        with TestRenderer.render(Page) as result:
            form_label = _find_tag(result.body_node, "LABEL")
            dropzone_root = _find_by_class(result.body_node, "webcompy-headless-file-dropzone")
            dropzone_input = _find_tag(dropzone_root, "INPUT")
            sibling_root = _find_by_class(result.body_node, "webcompy-headless-file-input")
            sibling_input = _find_tag(sibling_root, "INPUT")

            assert form_label.getAttribute("for") == dropzone_input.getAttribute("id")
            assert sibling_input.getAttribute("id") != dropzone_input.getAttribute("id")
            assert dropzone_root.getAttribute("data-state") == "valid"

            field.touched.value = True
            sibling_field.touched.value = True

            assert dropzone_root.getAttribute("data-state") == "invalid"
            assert dropzone_input.getAttribute("aria-invalid") == "true"
            error_el = _find_by_attr(result.body_node, "role", "alert")
            assert dropzone_input.getAttribute("aria-describedby") == error_el.getAttribute("id")
            assert sibling_input.getAttribute("aria-describedby") is None

    def test_explicit_context_override_respected(self) -> None:
        field = _required_files_field()

        @define_component(custom_element_name="test-ff-explicit-ctx")
        def Page(ctx: ComponentContext) -> Any:
            ctx.provide(
                FORM_FIELD_CONTEXT_KEY,
                FormFieldContext(control_id="ctx-file-1", error_id="ctx-err-1", label="Upload"),
            )
            return FileInput({"field": field})

        with TestRenderer.render(Page) as result:
            input_node = _find_tag(result.body_node, "INPUT")
            assert input_node.getAttribute("id") == "ctx-file-1"

    def test_empty_change_and_empty_drop_do_not_mark_field_touched(self) -> None:
        in_field = _required_files_field()
        drop_field = _required_files_field()

        @define_component(custom_element_name="test-empty-extraction-untouched")
        def Page(_: ComponentContext) -> Any:
            return html.DIV(
                {},
                FileInput({"field": in_field}),
                FileDropzone({"field": drop_field}),
            )

        with TestRenderer.render(Page) as result:
            fi_input = _find_tag(_find_by_class(result.body_node, "webcompy-headless-file-input"), "INPUT")
            fd_surface = _find_tag(_find_by_class(result.body_node, "webcompy-headless-file-dropzone"), "LABEL")

            fi_input.dispatchEvent(VirtualDOMEvent("change"))
            fd_surface.dispatchEvent(FakeFilePort.create_drop_event([], event_type="drop"))

            assert in_field.touched.value is False
            assert drop_field.touched.value is False

    def test_themed_form_field_association_and_custom_slot(self) -> None:
        from webcompy.ui import FormField as ThemedFormField

        in_field = _required_files_field()
        drop_field = _required_files_field()

        @define_component(custom_element_name="test-themed-ff-file-controls")
        def Page(_: ComponentContext) -> Any:
            return html.DIV(
                {},
                ThemedFormField(
                    {"field": in_field, "label": "Themed Input"},
                    slots={"default": lambda: TopFileInput({"field": in_field})},
                ),
                ThemedFormField(
                    {"field": drop_field, "label": "Themed Dropzone"},
                    slots={
                        "default": lambda: TopFileDropzone(
                            {"field": drop_field},
                            slots={"default": lambda: html.SPAN({"class": "themed-slot-text"}, "Themed Custom Slot")},
                        )
                    },
                ),
            )

        with TestRenderer.render(Page) as result:
            themed_input_root = _find_by_class(result.body_node, "webcompy-file-input")
            themed_input = _find_tag(themed_input_root, "INPUT")
            themed_drop_root = _find_by_class(result.body_node, "webcompy-file-dropzone")
            themed_drop_input = _find_tag(themed_drop_root, "INPUT")
            assert _find_by_class(themed_drop_root, "themed-slot-text") is not None

            labels = _find_all(result.body_node, lambda n: getattr(n, "nodeName", "").upper() == "LABEL")
            label_fors = [lbl.getAttribute("for") for lbl in labels]
            assert themed_input.getAttribute("id") in label_fors
            assert themed_drop_input.getAttribute("id") in label_fors

            in_field.touched.value = True
            drop_field.touched.value = True

            assert themed_input_root.getAttribute("data-state") == "invalid"
            assert themed_input.getAttribute("aria-invalid") == "true"
            assert themed_input.getAttribute("aria-describedby") is not None
            assert themed_drop_root.getAttribute("data-state") == "invalid"
            assert themed_drop_input.getAttribute("aria-invalid") == "true"
            assert themed_drop_input.getAttribute("aria-describedby") is not None

    def test_drop_on_clear_button_cancels_navigation_and_clears_dragging(self) -> None:
        initial = LocalFile.from_text("existing.csv", "a\n1\n")
        sig: Signal[list[LocalFile]] = Signal([initial])

        @define_component(custom_element_name="test-fd-clear-drop-guard")
        def Page(_: ComponentContext) -> Any:
            return FileDropzone({"value": sig})

        with TestRenderer.render(Page) as result:
            root = _find_by_class(result.body_node, "webcompy-headless-file-dropzone")
            surface = _find_tag(result.body_node, "LABEL")
            clear_btn = _find_tag(result.body_node, "BUTTON")
            assert clear_btn is not None

            surface.dispatchEvent(
                FakeFilePort.create_drop_event([LocalFile.from_text("new.csv", "b\n2\n")], event_type="dragenter")
            )
            assert root.getAttribute("data-dragging") == "true"

            dragover_ev = FakeFilePort.create_drop_event([], event_type="dragover")
            clear_btn.dispatchEvent(dragover_ev)
            assert dragover_ev.defaultPrevented is True

            drop_ev = FakeFilePort.create_drop_event([LocalFile.from_text("new.csv", "b\n2\n")], event_type="drop")
            clear_btn.dispatchEvent(drop_ev)
            assert drop_ev.defaultPrevented is True
            assert root.getAttribute("data-dragging") is None
            assert sig.value == [initial]

    def test_part_class_passthrough_on_button_prompt_and_hint(self) -> None:
        @define_component(custom_element_name="test-part-classes")
        def Page(_: ComponentContext) -> Any:
            return html.DIV(
                {},
                TopFileInput({"class_button": "custom-btn"}),
                TopFileDropzone({"hint": "Hint text", "class_prompt": "custom-prompt", "class_hint": "custom-hint"}),
            )

        with TestRenderer.render(Page) as result:
            assert _find_by_class(result.body_node, "webcompy-file-input-button") is not None
            assert _find_by_class(result.body_node, "custom-btn") is not None
            assert _find_by_class(result.body_node, "webcompy-file-dropzone-prompt") is not None
            assert _find_by_class(result.body_node, "custom-prompt") is not None
            assert _find_by_class(result.body_node, "webcompy-file-dropzone-hint") is not None
            assert _find_by_class(result.body_node, "custom-hint") is not None

    def test_required_prop_uses_aria_required_without_native_required(self) -> None:
        @define_component(custom_element_name="test-required-aria")
        def Page(_: ComponentContext) -> Any:
            return html.DIV(
                {},
                FileInput({"required": True}),
                FileDropzone({"required": True}),
            )

        with TestRenderer.render(Page) as result:
            fi_input = _find_tag(_find_by_class(result.body_node, "webcompy-headless-file-input"), "INPUT")
            fd_input = _find_tag(_find_by_class(result.body_node, "webcompy-headless-file-dropzone"), "INPUT")
            for node in (fi_input, fd_input):
                assert node.getAttribute("required") is None
                assert node.getAttribute("aria-required") == "true"


class TestExportsAndStyles:
    """3.x: Three import paths and primitives.css styling rules."""

    def test_three_import_paths_resolve_distinct_headless_and_themed(self) -> None:
        import webcompy.ui as ui_pkg
        import webcompy.ui.components as ui_components
        import webcompy.ui.headless as ui_headless

        assert TopFileInput is ThemedFileInput
        assert TopFileDropzone is ThemedFileDropzone
        assert FileInput is not ThemedFileInput
        assert FileDropzone is not ThemedFileDropzone
        for mod in (ui_pkg, ui_components, ui_headless):
            exported = dir(mod)
            for name in ("FileInput", "FileInputProps", "FileDropzone", "FileDropzoneProps"):
                assert name in exported
                assert getattr(mod, name) is not None

    def test_primitives_css_contains_file_control_tokens_and_reduced_motion(self) -> None:
        css = (STYLES_DIR / "primitives.css").read_text(encoding="utf-8")
        assert ".webcompy-file-input" in css
        assert ".webcompy-file-dropzone" in css
        assert '[data-dragging="true"]' in css
        assert '[data-state="invalid"]' in css
        assert "prefers-reduced-motion: reduce" in css
