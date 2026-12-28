"""Unit tests for unified ``cls`` / ``cls_*`` hooks across ``webcompy.ui`` and ``CodeBlock``."""

from __future__ import annotations

from typing import Any, ClassVar, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet
from webcompy.elements import ClassValue, div
from webcompy.signal import Signal
from webcompy.ui.code_block import CodeBlock
from webcompy_testing import TestRenderer, create_test_app


class _UiStyles(StyleSheet):
    root: ClassVar[dict[str, str]] = {"outline": "1px solid red"}
    part: ClassVar[dict[str, str]] = {"opacity": "0.9"}


ROOT_CLS = cast("ClassValue", _UiStyles.root)
PART_CLS = cast("ClassValue", _UiStyles.part)


def _find_all(node: Any, predicate: Any) -> list[Any]:
    found: list[Any] = []
    stack = [node]
    while stack:
        current = stack.pop()
        if predicate(current):
            found.append(current)
        children = getattr(current, "childNodes", None)
        if children:
            for index in range(children.length - 1, -1, -1):
                stack.append(children[index])
    return found


def _node_with_class(node: Any, token: str) -> Any | None:
    matches = _find_all(node, lambda n: token in (getattr(n, "getAttribute", lambda _: None)("class") or "").split())
    return matches[0] if matches else None


class TestLegacyClassPropRejection:
    def test_all_headless_and_themed_components_reject_legacy_class_name(self) -> None:
        import webcompy.ui.components as themed_ns
        import webcompy.ui.headless as headless_ns

        index = 0
        for namespace in (headless_ns, themed_ns):
            for name in sorted(namespace.__all__):
                if name.endswith("Props"):
                    continue
                component = getattr(namespace, name)
                if not callable(component) or isinstance(component, type):
                    continue
                index += 1

                @define_component(custom_element_name=f"legacy-reject-{index}")
                def Page(context: ComponentContext[None], _component: Any = component) -> Any:
                    return _component(cast("Any", {"class_name": "legacy"}))

                with pytest.raises(TypeError, match="class_name"), TestRenderer.render(Page):
                    pass

    def test_part_legacy_prop_rejected_on_multipart_and_code_block(self) -> None:
        from webcompy.ui.components import Card, Modal
        from webcompy.ui.headless import Card as HeadlessCard

        for index, (component, key) in enumerate(
            ((Card, "class_panel"), (Modal, "class_panel"), (HeadlessCard, "class_header"), (CodeBlock, "class_pre"))
        ):

            @define_component(custom_element_name=f"legacy-part-reject-{index}")
            def Page(context: ComponentContext[None], _component: Any = component, _key: str = key) -> Any:
                return _component(cast("Any", {_key: "legacy"}))

            with pytest.raises(TypeError, match=key), TestRenderer.render(Page):
                pass


class TestUnifiedClsHooks:
    def test_single_part_headless_and_themed_cls_order_and_reactive_update(self) -> None:
        from webcompy.ui.components import Badge as ThemedBadge
        from webcompy.ui.headless import Badge as HeadlessBadge

        hot = Signal(False)
        app = create_test_app(
            root_component=define_component(custom_element_name="ui-cls-root")(lambda _c: div["ok"]),
            base_url="/",
        )
        ctx = app.create_render_context("/")
        try:

            @define_component(custom_element_name="ui-cls-badge-page")
            def HeadlessPage(context: ComponentContext[None]) -> Any:
                return HeadlessBadge({"cls": [ROOT_CLS, {"is-hot": hot}]}, slots={"default": lambda: "H"})

            with TestRenderer.render(HeadlessPage, parent_scope=ctx.di_scope) as result:
                root = _node_with_class(result.body_node, "webcompy-headless-badge")
                assert root is not None
                classes = (root.getAttribute("class") or "").split()
                assert classes == ["webcompy-headless-badge", str(ROOT_CLS)]
                assert str(ROOT_CLS) in ctx._critical_css.render_css()
                hot.value = True
                assert root.getAttribute("class").split() == ["webcompy-headless-badge", str(ROOT_CLS), "is-hot"]

            @define_component(custom_element_name="ui-cls-themed-badge-page")
            def ThemedPage(context: ComponentContext[None]) -> Any:
                return ThemedBadge({"cls": ROOT_CLS}, slots={"default": lambda: "T"})

            with TestRenderer.render(ThemedPage, parent_scope=ctx.di_scope) as result:
                root = _node_with_class(result.body_node, "webcompy-badge")
                assert root is not None
                classes = (root.getAttribute("class") or "").split()
                assert classes == [
                    "webcompy-headless-badge",
                    "webcompy-badge",
                    "webcompy-badge--neutral",
                    str(ROOT_CLS),
                ]
        finally:
            ctx.dispose()

    def test_multipart_card_and_tabs_part_cls_order(self) -> None:
        from webcompy.ui.components import Card as ThemedCard
        from webcompy.ui.components import Tabs as ThemedTabs
        from webcompy.ui.headless import Card as HeadlessCard
        from webcompy.ui.headless import Tabs as HeadlessTabs

        @define_component(custom_element_name="ui-card-cls-page")
        def CardPage(context: ComponentContext[None]) -> Any:
            return HeadlessCard(
                {
                    "cls": ROOT_CLS,
                    "cls_header": PART_CLS,
                    "cls_body": "custom-body",
                    "cls_footer": "custom-footer",
                },
                slots={"header": lambda: "H", "default": lambda: "B", "footer": lambda: "F"},
            )

        with TestRenderer.render(CardPage) as result:
            html = result.to_html()
            assert f"webcompy-headless-card-header {PART_CLS}" in html
            assert "webcompy-headless-card-body custom-body" in html
            assert "webcompy-headless-card-footer custom-footer" in html
            assert f"webcompy-headless-card {ROOT_CLS}" in html

        @define_component(custom_element_name="ui-themed-card-cls-page")
        def ThemedCardPage(context: ComponentContext[None]) -> Any:
            return ThemedCard(
                {
                    "cls": ROOT_CLS,
                    "cls_header": PART_CLS,
                },
                slots={"header": lambda: "H", "default": lambda: "B"},
            )

        with TestRenderer.render(ThemedCardPage) as result:
            html = result.to_html()
            assert f"webcompy-headless-card-header webcompy-card-header {PART_CLS}" in html
            assert f"webcompy-headless-card webcompy-card {ROOT_CLS}" in html

        def _tabs() -> list[Any]:
            return [{"key": "a", "label": "A", "content": lambda: "Panel"}]

        @define_component(custom_element_name="ui-tabs-cls-page")
        def TabsPage(context: ComponentContext[None]) -> Any:
            return HeadlessTabs(
                {
                    "tabs": _tabs(),
                    "cls": ROOT_CLS,
                    "cls_tablist": "custom-tablist",
                    "cls_tab": PART_CLS,
                    "cls_panel": "custom-panel",
                }
            )

        with TestRenderer.render(TabsPage) as result:
            html = result.to_html()
            assert f"webcompy-headless-tabs {ROOT_CLS}" in html
            assert "webcompy-headless-tabs-tablist custom-tablist" in html
            assert f"webcompy-headless-tabs-tab {PART_CLS}" in html
            assert "webcompy-headless-tabs-panel custom-panel" in html

        @define_component(custom_element_name="ui-themed-tabs-cls-page")
        def ThemedTabsPage(context: ComponentContext[None]) -> Any:
            return ThemedTabs({"tabs": _tabs(), "cls": ROOT_CLS, "cls_tab": PART_CLS})

        with TestRenderer.render(ThemedTabsPage) as result:
            html = result.to_html()
            assert f"webcompy-headless-tabs-tab webcompy-tabs-tab {PART_CLS}" in html

    def test_file_controls_namespace_parity_and_part_cls(self) -> None:
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        for name in ("FileInput", "FileDropzone"):
            assert getattr(headless_ns, name) is not getattr(components_ns, name)
            assert getattr(ui_ns, name) is getattr(components_ns, name)

        @define_component(custom_element_name="ui-file-cls-page")
        def Page(context: ComponentContext[None]) -> Any:
            return div[
                headless_ns.FileInput({"cls": ROOT_CLS, "cls_trigger": PART_CLS, "cls_button": "custom-button"}),
                headless_ns.FileDropzone(
                    {"cls": ROOT_CLS, "cls_prompt": PART_CLS, "cls_hint": "custom-hint", "hint": "Hint text"}
                ),
            ]

        with TestRenderer.render(Page) as result:
            html = result.to_html()
            assert "headless-file-input" in html
            assert "headless-file-dropzone" in html
            assert f"webcompy-headless-file-input-trigger {PART_CLS}" in html
            assert "webcompy-headless-file-input-button custom-button" in html
            assert f"webcompy-headless-file-dropzone-prompt {PART_CLS}" in html
            assert "webcompy-headless-file-dropzone-hint custom-hint" in html

        @define_component(custom_element_name="ui-themed-file-cls-page")
        def ThemedPage(context: ComponentContext[None]) -> Any:
            return div[
                components_ns.FileInput({"cls": ROOT_CLS, "cls_button": "custom-button"}),
                components_ns.FileDropzone({"cls": ROOT_CLS, "cls_prompt": PART_CLS}),
            ]

        with TestRenderer.render(ThemedPage) as result:
            html = result.to_html()
            assert f"webcompy-headless-file-input webcompy-file-input {ROOT_CLS}" in html
            assert "webcompy-headless-file-input-button webcompy-file-input-button custom-button" in html
            assert f"webcompy-headless-file-dropzone webcompy-file-dropzone {ROOT_CLS}" in html
            assert f"webcompy-headless-file-dropzone-prompt webcompy-file-dropzone-prompt {PART_CLS}" in html

    def test_all_headless_and_themed_pairs_render_with_cls(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import webcompy.ui.components as themed_ns
        import webcompy.ui.headless as headless_ns
        from webcompy.forms import use_field

        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        minimal_props: dict[str, dict[str, Any]] = {
            "Accordion": {},
            "Alert": {},
            "Badge": {},
            "Card": {},
            "Checkbox": {},
            "Collapse": {},
            "Drawer": {"open": True},
            "Dropdown": {"open": True},
            "FileDropzone": {},
            "FileInput": {},
            "FormField": {},
            "Input": {},
            "Modal": {"open": True},
            "Progress": {},
            "Radio": {},
            "RadioGroup": {},
            "Select": {},
            "Skeleton": {},
            "Spinner": {},
            "Switch": {},
            "Tabs": {"tabs": []},
            "Textarea": {},
            "ToastHost": {"toasts": []},
        }
        for namespace in (headless_ns, themed_ns):
            for name, base_props in minimal_props.items():
                component = getattr(namespace, name)

                @define_component(custom_element_name=f"smoke-{namespace.__name__.split('.')[-1]}-{name.lower()}")
                def Page(
                    context: ComponentContext[None],
                    _component: Any = component,
                    _props: Any = base_props,
                    _name: str = name,
                ) -> Any:
                    props = {**_props, "cls": "user-cls"}
                    if _name == "FormField":
                        props["field"] = use_field(Signal(""))
                    elif _name == "Radio":
                        props.update({"field": use_field(Signal("")), "name": "group", "option_value": "a"})
                    elif _name == "RadioGroup":
                        props.update({"field": use_field(Signal("")), "options": [{"value": "a", "label": "A"}]})
                    return _component(props)

                with TestRenderer.render(Page) as result:
                    matches = _find_all(
                        result.body_node,
                        lambda n: "user-cls" in (getattr(n, "getAttribute", lambda _: None)("class") or "").split(),
                    )
                    assert matches, f"{namespace.__name__}.{name} missing user cls"


class TestCodeBlockClsHooks:
    def test_codeblock_accepts_cls_pre_and_copy_composable_hooks(self) -> None:
        compact = Signal(False)

        @define_component(custom_element_name="codeblock-cls-page")
        def Page(context: ComponentContext[None]) -> Any:
            return div[
                CodeBlock(
                    {
                        "code": "x = 1",
                        "lang": "python",
                        "cls": ROOT_CLS,
                        "cls_pre": PART_CLS,
                    }
                ),
                CodeBlock(
                    {
                        "code": "y = 2",
                        "lang": "python",
                        "copyable": True,
                        "cls": ROOT_CLS,
                        "cls_pre": PART_CLS,
                        "cls_copy": "custom-copy",
                    }
                ),
            ]

        with TestRenderer.render(Page) as result:
            html = result.to_html()
            pre_count = html.count('class="code-block')
            assert pre_count >= 2
            assert f"code-block {PART_CLS} {ROOT_CLS}" in html
            assert f"code-block {PART_CLS}" in html
            assert f"code-block-container {ROOT_CLS}" in html
            assert "code-block-copy custom-copy" in html

        @define_component(custom_element_name="codeblock-reactive-cls-page")
        def ReactivePage(context: ComponentContext[None]) -> Any:
            return CodeBlock(
                {
                    "code": "z = 3",
                    "lang": "python",
                    "cls_pre": {"is-compact": compact},
                }
            )

        with TestRenderer.render(ReactivePage) as result:
            pre = result.query_selector("pre")
            assert pre is not None
            assert (pre.getAttribute("class") or "").split() == ["code-block"]
            compact.value = True
            assert (pre.getAttribute("class") or "").split() == ["code-block", "is-compact"]

    def test_codeblock_registers_css_classes_and_rejects_legacy_class_name(self) -> None:
        app = create_test_app(
            root_component=define_component(custom_element_name="codeblock-cls-root")(lambda _c: div["ok"]),
            base_url="/",
        )
        ctx = app.create_render_context("/")
        try:

            @define_component(custom_element_name="codeblock-css-page")
            def Page(context: ComponentContext[None]) -> Any:
                return CodeBlock({"code": "a = 1", "lang": "python", "cls": ROOT_CLS, "cls_pre": PART_CLS})

            with TestRenderer.render(Page, parent_scope=ctx.di_scope):
                css_text = ctx._critical_css.render_css()
                assert str(ROOT_CLS) in css_text
                assert str(PART_CLS) in css_text
                assert "@layer app" in css_text
        finally:
            ctx.dispose()

        @define_component(custom_element_name="codeblock-legacy-page")
        def LegacyPage(context: ComponentContext[None]) -> Any:
            return CodeBlock(cast("Any", {"code": "a", "lang": "python", "class_name": "old"}))

        with pytest.raises(TypeError, match="class_name"), TestRenderer.render(LegacyPage):
            pass
