"""Static type stubs for ``webcompy.elements.raw``."""

from collections.abc import Mapping
from typing import Any, Protocol, TypeAlias

from webcompy.elements.raw._factory import (
    DomNodeRefKey as DomNodeRefKey,
)
from webcompy.elements.raw._factory import (
    EventKey as EventKey,
)
from webcompy.elements.raw._factory import (
    PreserveChildrenKey as PreserveChildrenKey,
)
from webcompy.elements.raw._factory import (
    break_line as break_line,
)
from webcompy.elements.raw._factory import (
    create_element as create_element,
)
from webcompy.elements.raw._factory import (
    event as event,
)
from webcompy.elements.raw._factory import (
    noderef as noderef,
)
from webcompy.elements.raw._factory import (
    preserve_children_key as preserve_children_key,
)
from webcompy.elements.typealias._element_property import AttrValue, ElementChildren, EventHandler
from webcompy.elements.types._element import Element
from webcompy.elements.types._refference import DomNodeRef
from webcompy.elements.types._repeat import MultiLineTextElement
from webcompy.elements.types._text import NewLine, TextElement
from webcompy.signal import SignalBase

_RawAttrs: TypeAlias = Mapping[
    str | EventKey | DomNodeRefKey | PreserveChildrenKey,
    AttrValue | EventHandler | DomNodeRef | None,
]

class _RawFactory(Protocol):
    def __call__(self, attributes: _RawAttrs, *children: ElementChildren) -> Element: ...

def BR() -> NewLine: ...
def TEXT(text: str | SignalBase[Any], enable_multiline: bool = True) -> MultiLineTextElement | TextElement: ...

A: _RawFactory
ABBR: _RawFactory
ADDRESS: _RawFactory
AREA: _RawFactory
ARTICLE: _RawFactory
ASIDE: _RawFactory
AUDIO: _RawFactory
B: _RawFactory
BDI: _RawFactory
BDO: _RawFactory
BLOCKQUOTE: _RawFactory
BUTTON: _RawFactory
CANVAS: _RawFactory
CAPTION: _RawFactory
CITE: _RawFactory
CODE: _RawFactory
COL: _RawFactory
COLGROUP: _RawFactory
DATA: _RawFactory
DATALIST: _RawFactory
DD: _RawFactory
DEL: _RawFactory
DETAILS: _RawFactory
DFN: _RawFactory
DIALOG: _RawFactory
DIV: _RawFactory
DL: _RawFactory
DT: _RawFactory
EM: _RawFactory
EMBED: _RawFactory
FIELDSET: _RawFactory
FIGCAPTION: _RawFactory
FIGURE: _RawFactory
FOOTER: _RawFactory
FORM: _RawFactory
H1: _RawFactory
H2: _RawFactory
H3: _RawFactory
H4: _RawFactory
H5: _RawFactory
H6: _RawFactory
HEADER: _RawFactory
HR: _RawFactory
I: _RawFactory
IFRAME: _RawFactory
IMG: _RawFactory
INPUT: _RawFactory
INS: _RawFactory
KBD: _RawFactory
LABEL: _RawFactory
LEGEND: _RawFactory
LI: _RawFactory
MAIN: _RawFactory
MAP: _RawFactory
MARK: _RawFactory
MATH: _RawFactory
MENU: _RawFactory
METER: _RawFactory
NAV: _RawFactory
OBJECT: _RawFactory
OL: _RawFactory
OPTGROUP: _RawFactory
OPTION: _RawFactory
OUTPUT: _RawFactory
P: _RawFactory
PARAM: _RawFactory
PICTURE: _RawFactory
PORTAL: _RawFactory
PRE: _RawFactory
PROGRESS: _RawFactory
Q: _RawFactory
RP: _RawFactory
RT: _RawFactory
RUBY: _RawFactory
S: _RawFactory
SAMP: _RawFactory
SECTION: _RawFactory
SELECT: _RawFactory
SMALL: _RawFactory
SOURCE: _RawFactory
SPAN: _RawFactory
STRONG: _RawFactory
SUB: _RawFactory
SUMMARY: _RawFactory
SUP: _RawFactory
SVG: _RawFactory
TABLE: _RawFactory
TBODY: _RawFactory
TD: _RawFactory
TEXTAREA: _RawFactory
TFOOT: _RawFactory
TH: _RawFactory
THEAD: _RawFactory
TIME: _RawFactory
TR: _RawFactory
TRACK: _RawFactory
U: _RawFactory
UL: _RawFactory
VAR: _RawFactory
VIDEO: _RawFactory
WBR: _RawFactory

__all__: list[str]
