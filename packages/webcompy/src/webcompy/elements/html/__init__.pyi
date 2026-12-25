"""Static type stubs for ``webcompy.elements.html``."""

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, Literal, NoReturn, Protocol, TypeAlias, overload

from webcompy.elements.generators import DomNodeRefKey, EventKey
from webcompy.elements.typealias._element_property import AttrValue, ElementChildren, EventHandler
from webcompy.elements.types._element import Element
from webcompy.elements.types._refference import DomNodeRef
from webcompy.elements.types._repeat import MultiLineTextElement
from webcompy.elements.types._text import NewLine, TextElement
from webcompy.signal import SignalBase

StrAttr: TypeAlias = str | SignalBase[Any] | None
IntAttr: TypeAlias = int | str | SignalBase[Any] | None
BoolAttr: TypeAlias = bool | SignalBase[bool] | None
ClassValue: TypeAlias = (
    str
    | SignalBase[Any]
    | Sequence[str | SignalBase[Any] | Literal[False] | None]
    | Mapping[str, bool | SignalBase[Any]]
    | Literal[False]
    | None
)
StyleScalar: TypeAlias = str | int | float | Literal[False] | None
StyleValue: TypeAlias = str | SignalBase[Any] | Mapping[str, StyleScalar | SignalBase[Any]] | Literal[False] | None
ChildInput: TypeAlias = Any
_LegacyAttrs: TypeAlias = dict[str | EventKey | DomNodeRefKey, AttrValue | EventHandler | DomNodeRef]
_LegacyFactory: TypeAlias = Callable[..., Element]

class ElementFactory:
    tag_name: str
    is_void: bool
    def __init__(self, tag_name: str) -> None: ...
    def __call__(
        self,
        *,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        title: StrAttr = ...,
        lang: StrAttr = ...,
        dir: StrAttr = ...,
        hidden: BoolAttr = ...,
        tabindex: IntAttr = ...,
        role: StrAttr = ...,
        draggable: StrAttr | BoolAttr = ...,
        contenteditable: StrAttr | BoolAttr = ...,
        spellcheck: BoolAttr | StrAttr = ...,
        translate: StrAttr = ...,
        slot: StrAttr = ...,
        accesskey: StrAttr = ...,
        autocapitalize: StrAttr = ...,
        autofocus: BoolAttr = ...,
        enterkeyhint: StrAttr = ...,
        inert: BoolAttr = ...,
        inputmode: StrAttr = ...,
        nonce: StrAttr = ...,
        popover: StrAttr | BoolAttr = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        bind: Any = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> Element: ...

class _VoidFactory(Protocol):
    tag_name: str
    is_void: bool
    def __call__(
        self,
        *,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        title: StrAttr = ...,
        lang: StrAttr = ...,
        dir: StrAttr = ...,
        hidden: BoolAttr = ...,
        tabindex: IntAttr = ...,
        role: StrAttr = ...,
        slot: StrAttr = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> NoReturn: ...

class _BrFactory(Protocol):
    tag_name: str
    is_void: bool
    @overload
    def __call__(self) -> NewLine: ...
    @overload
    def __call__(
        self,
        *,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        ref: DomNodeRef | None = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> NoReturn: ...

class _InputFactory(Protocol):
    tag_name: str
    is_void: bool
    def __call__(
        self,
        *,
        type: StrAttr = ...,
        name: StrAttr = ...,
        value: StrAttr | IntAttr = ...,
        checked: BoolAttr = ...,
        placeholder: StrAttr = ...,
        disabled: BoolAttr = ...,
        readonly: BoolAttr = ...,
        required: BoolAttr = ...,
        multiple: BoolAttr = ...,
        accept: StrAttr = ...,
        min: IntAttr = ...,
        max: IntAttr = ...,
        step: IntAttr | float = ...,
        minlength: IntAttr = ...,
        maxlength: IntAttr = ...,
        pattern: StrAttr = ...,
        autocomplete: StrAttr = ...,
        autofocus: BoolAttr = ...,
        size: IntAttr = ...,
        list: StrAttr = ...,
        form: StrAttr = ...,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        title: StrAttr = ...,
        tabindex: IntAttr = ...,
        role: StrAttr = ...,
        hidden: BoolAttr = ...,
        inputmode: StrAttr = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        bind: Any = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> NoReturn: ...

class _ButtonFactory(Protocol):
    tag_name: str
    is_void: bool
    def __call__(
        self,
        *,
        type: StrAttr = ...,
        name: StrAttr = ...,
        value: StrAttr = ...,
        disabled: BoolAttr = ...,
        autofocus: BoolAttr = ...,
        form: StrAttr = ...,
        formaction: StrAttr = ...,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        title: StrAttr = ...,
        tabindex: IntAttr = ...,
        role: StrAttr = ...,
        hidden: BoolAttr = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> Element: ...

class _AFactory(Protocol):
    tag_name: str
    is_void: bool
    def __call__(
        self,
        *,
        href: StrAttr = ...,
        target: StrAttr = ...,
        rel: StrAttr = ...,
        download: StrAttr | BoolAttr = ...,
        hreflang: StrAttr = ...,
        type: StrAttr = ...,
        referrerpolicy: StrAttr = ...,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        title: StrAttr = ...,
        tabindex: IntAttr = ...,
        role: StrAttr = ...,
        hidden: BoolAttr = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> Element: ...

class _FormFactory(Protocol):
    tag_name: str
    is_void: bool
    def __call__(
        self,
        *,
        action: StrAttr = ...,
        method: StrAttr = ...,
        enctype: StrAttr = ...,
        target: StrAttr = ...,
        novalidate: BoolAttr = ...,
        autocomplete: StrAttr = ...,
        name: StrAttr = ...,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        role: StrAttr = ...,
        hidden: BoolAttr = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> Element: ...

class _ImgFactory(Protocol):
    tag_name: str
    is_void: bool
    def __call__(
        self,
        *,
        src: StrAttr = ...,
        alt: StrAttr = ...,
        width: IntAttr = ...,
        height: IntAttr = ...,
        loading: StrAttr = ...,
        decoding: StrAttr = ...,
        srcset: StrAttr = ...,
        sizes: StrAttr = ...,
        crossorigin: StrAttr = ...,
        referrerpolicy: StrAttr = ...,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        title: StrAttr = ...,
        hidden: BoolAttr = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> NoReturn: ...

class _LabelFactory(Protocol):
    tag_name: str
    is_void: bool
    def __call__(
        self,
        *,
        for_: StrAttr = ...,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        title: StrAttr = ...,
        hidden: BoolAttr = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> Element: ...

class _SelectFactory(Protocol):
    tag_name: str
    is_void: bool
    def __call__(
        self,
        *,
        name: StrAttr = ...,
        value: StrAttr = ...,
        multiple: BoolAttr = ...,
        disabled: BoolAttr = ...,
        required: BoolAttr = ...,
        size: IntAttr = ...,
        autocomplete: StrAttr = ...,
        autofocus: BoolAttr = ...,
        form: StrAttr = ...,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        title: StrAttr = ...,
        tabindex: IntAttr = ...,
        hidden: BoolAttr = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        bind: Any = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> Element: ...

class _OptionFactory(Protocol):
    tag_name: str
    is_void: bool
    def __call__(
        self,
        *,
        value: StrAttr = ...,
        selected: BoolAttr = ...,
        disabled: BoolAttr = ...,
        label: StrAttr = ...,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> Element: ...

class _TextareaFactory(Protocol):
    tag_name: str
    is_void: bool
    def __call__(
        self,
        *,
        name: StrAttr = ...,
        value: StrAttr = ...,
        rows: IntAttr = ...,
        cols: IntAttr = ...,
        placeholder: StrAttr = ...,
        disabled: BoolAttr = ...,
        readonly: BoolAttr = ...,
        required: BoolAttr = ...,
        minlength: IntAttr = ...,
        maxlength: IntAttr = ...,
        wrap: StrAttr = ...,
        autocomplete: StrAttr = ...,
        autofocus: BoolAttr = ...,
        form: StrAttr = ...,
        id: StrAttr = ...,
        cls: ClassValue = ...,
        class_: ClassValue = ...,
        style: StyleValue = ...,
        title: StrAttr = ...,
        tabindex: IntAttr = ...,
        hidden: BoolAttr = ...,
        on_click: EventHandler | None = ...,
        on_dblclick: EventHandler | None = ...,
        on_input: EventHandler | None = ...,
        on_change: EventHandler | None = ...,
        on_submit: EventHandler | None = ...,
        on_reset: EventHandler | None = ...,
        on_focus: EventHandler | None = ...,
        on_blur: EventHandler | None = ...,
        on_focusin: EventHandler | None = ...,
        on_focusout: EventHandler | None = ...,
        on_keydown: EventHandler | None = ...,
        on_keyup: EventHandler | None = ...,
        on_keypress: EventHandler | None = ...,
        on_mouseenter: EventHandler | None = ...,
        on_mouseleave: EventHandler | None = ...,
        on_mousedown: EventHandler | None = ...,
        on_mouseup: EventHandler | None = ...,
        on_mousemove: EventHandler | None = ...,
        on_mouseover: EventHandler | None = ...,
        on_mouseout: EventHandler | None = ...,
        on_pointerdown: EventHandler | None = ...,
        on_pointerup: EventHandler | None = ...,
        on_pointermove: EventHandler | None = ...,
        on_pointerenter: EventHandler | None = ...,
        on_pointerleave: EventHandler | None = ...,
        on_contextmenu: EventHandler | None = ...,
        on_scroll: EventHandler | None = ...,
        on_wheel: EventHandler | None = ...,
        on_dragstart: EventHandler | None = ...,
        on_drag: EventHandler | None = ...,
        on_dragenter: EventHandler | None = ...,
        on_dragover: EventHandler | None = ...,
        on_dragleave: EventHandler | None = ...,
        on_drop: EventHandler | None = ...,
        on_dragend: EventHandler | None = ...,
        on_touchstart: EventHandler | None = ...,
        on_touchmove: EventHandler | None = ...,
        on_touchend: EventHandler | None = ...,
        on_touchcancel: EventHandler | None = ...,
        on_load: EventHandler | None = ...,
        on_error: EventHandler | None = ...,
        bind: Any = ...,
        ref: DomNodeRef | None = ...,
        preserve_children: bool = ...,
        key: str | int | None = ...,
        attrs: Mapping[str, AttrValue] | None = ...,
        **kwargs: AttrValue | EventHandler | None,
    ) -> Element: ...
    def __getitem__(self, children: ChildInput) -> Element: ...

def BR() -> NewLine: ...
def TEXT(text: str | SignalBase[Any], enable_multiline: bool = True) -> MultiLineTextElement | TextElement: ...

A: _LegacyFactory
ABBR: _LegacyFactory
ADDRESS: _LegacyFactory
AREA: _LegacyFactory
ARTICLE: _LegacyFactory
ASIDE: _LegacyFactory
AUDIO: _LegacyFactory
B: _LegacyFactory
BDI: _LegacyFactory
BDO: _LegacyFactory
BLOCKQUOTE: _LegacyFactory
BUTTON: _LegacyFactory
CANVAS: _LegacyFactory
CAPTION: _LegacyFactory
CITE: _LegacyFactory
CODE: _LegacyFactory
COL: _LegacyFactory
COLGROUP: _LegacyFactory
DATA: _LegacyFactory
DATALIST: _LegacyFactory
DD: _LegacyFactory
DEL: _LegacyFactory
DETAILS: _LegacyFactory
DFN: _LegacyFactory
DIALOG: _LegacyFactory
DIV: _LegacyFactory
DL: _LegacyFactory
DT: _LegacyFactory
EM: _LegacyFactory
EMBED: _LegacyFactory
FIELDSET: _LegacyFactory
FIGCAPTION: _LegacyFactory
FIGURE: _LegacyFactory
FOOTER: _LegacyFactory
FORM: _LegacyFactory
H1: _LegacyFactory
H2: _LegacyFactory
H3: _LegacyFactory
H4: _LegacyFactory
H5: _LegacyFactory
H6: _LegacyFactory
HEADER: _LegacyFactory
HR: _LegacyFactory
I: _LegacyFactory
IFRAME: _LegacyFactory
IMG: _LegacyFactory
INPUT: _LegacyFactory
INS: _LegacyFactory
KBD: _LegacyFactory
LABEL: _LegacyFactory
LEGEND: _LegacyFactory
LI: _LegacyFactory
MAIN: _LegacyFactory
MAP: _LegacyFactory
MARK: _LegacyFactory
MATH: _LegacyFactory
MENU: _LegacyFactory
METER: _LegacyFactory
NAV: _LegacyFactory
OBJECT: _LegacyFactory
OL: _LegacyFactory
OPTGROUP: _LegacyFactory
OPTION: _LegacyFactory
OUTPUT: _LegacyFactory
P: _LegacyFactory
PARAM: _LegacyFactory
PICTURE: _LegacyFactory
PORTAL: _LegacyFactory
PRE: _LegacyFactory
PROGRESS: _LegacyFactory
Q: _LegacyFactory
RP: _LegacyFactory
RT: _LegacyFactory
RUBY: _LegacyFactory
S: _LegacyFactory
SAMP: _LegacyFactory
SECTION: _LegacyFactory
SELECT: _LegacyFactory
SMALL: _LegacyFactory
SOURCE: _LegacyFactory
SPAN: _LegacyFactory
STRONG: _LegacyFactory
SUB: _LegacyFactory
SUMMARY: _LegacyFactory
SUP: _LegacyFactory
SVG: _LegacyFactory
TABLE: _LegacyFactory
TBODY: _LegacyFactory
TD: _LegacyFactory
TEXTAREA: _LegacyFactory
TFOOT: _LegacyFactory
TH: _LegacyFactory
THEAD: _LegacyFactory
TIME: _LegacyFactory
TR: _LegacyFactory
TRACK: _LegacyFactory
U: _LegacyFactory
UL: _LegacyFactory
VAR: _LegacyFactory
VIDEO: _LegacyFactory
WBR: _LegacyFactory

a: _AFactory
abbr: ElementFactory
address: ElementFactory
area: _VoidFactory
article: ElementFactory
aside: ElementFactory
audio: ElementFactory
b: ElementFactory
bdi: ElementFactory
bdo: ElementFactory
blockquote: ElementFactory
br: _BrFactory
button: _ButtonFactory
canvas: ElementFactory
caption: ElementFactory
cite: ElementFactory
code: ElementFactory
col: _VoidFactory
colgroup: ElementFactory
data: ElementFactory
datalist: ElementFactory
dd: ElementFactory
del_: ElementFactory
details: ElementFactory
dfn: ElementFactory
dialog: ElementFactory
div: ElementFactory
dl: ElementFactory
dt: ElementFactory
em: ElementFactory
embed: _VoidFactory
fieldset: ElementFactory
figcaption: ElementFactory
figure: ElementFactory
footer: ElementFactory
form: _FormFactory
h1: ElementFactory
h2: ElementFactory
h3: ElementFactory
h4: ElementFactory
h5: ElementFactory
h6: ElementFactory
header: ElementFactory
hr: _VoidFactory
i: ElementFactory
iframe: ElementFactory
img: _ImgFactory
input: _InputFactory
input_: _InputFactory
ins: ElementFactory
kbd: ElementFactory
label: _LabelFactory
legend: ElementFactory
li: ElementFactory
main: ElementFactory
map: ElementFactory
map_: ElementFactory
mark: ElementFactory
math: ElementFactory
menu: ElementFactory
meter: ElementFactory
nav: ElementFactory
object: ElementFactory
object_: ElementFactory
ol: ElementFactory
optgroup: ElementFactory
option: _OptionFactory
output: ElementFactory
p: ElementFactory
param: _VoidFactory
picture: ElementFactory
portal: ElementFactory
pre: ElementFactory
progress: ElementFactory
q: ElementFactory
rp: ElementFactory
rt: ElementFactory
ruby: ElementFactory
s: ElementFactory
samp: ElementFactory
section: ElementFactory
select: _SelectFactory
small: ElementFactory
source: _VoidFactory
span: ElementFactory
strong: ElementFactory
sub: ElementFactory
summary: ElementFactory
sup: ElementFactory
svg: ElementFactory
table: ElementFactory
tbody: ElementFactory
td: ElementFactory
textarea: _TextareaFactory
tfoot: ElementFactory
th: ElementFactory
thead: ElementFactory
time: ElementFactory
tr: ElementFactory
track: _VoidFactory
u: ElementFactory
ul: ElementFactory
var: ElementFactory
video: ElementFactory
wbr: _VoidFactory

__all__: list[str]
_ = (ElementChildren, Iterable, _LegacyAttrs)
