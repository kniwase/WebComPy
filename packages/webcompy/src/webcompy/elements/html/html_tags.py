"""HTML element factory constants.

Each ``NAME`` below is a callable that builds the corresponding HTML element.
Lowercase factories expose the call-and-subscript expression DSL alongside
the legacy uppercase factories.
"""

from functools import partial

from webcompy.elements.generators import break_line, create_element, text
from webcompy.elements.html._dsl import ElementFactory

TEXT = text
BR = lambda: break_line()
"""HTML ``<br>`` element factory."""
ADDRESS = partial(create_element, "address")
"""HTML ``<address>`` element factory."""
ARTICLE = partial(create_element, "article")
"""HTML ``<article>`` element factory."""
ASIDE = partial(create_element, "aside")
"""HTML ``<aside>`` element factory."""
FOOTER = partial(create_element, "footer")
"""HTML ``<footer>`` element factory."""
HEADER = partial(create_element, "header")
"""HTML ``<header>`` element factory."""
H1 = partial(create_element, "h1")
"""HTML ``<h1>`` element factory."""
H2 = partial(create_element, "h2")
"""HTML ``<h2>`` element factory."""
H3 = partial(create_element, "h3")
"""HTML ``<h3>`` element factory."""
H4 = partial(create_element, "h4")
"""HTML ``<h4>`` element factory."""
H5 = partial(create_element, "h5")
"""HTML ``<h5>`` element factory."""
H6 = partial(create_element, "h6")
"""HTML ``<h6>`` element factory."""
MAIN = partial(create_element, "main")
"""HTML ``<main>`` element factory."""
NAV = partial(create_element, "nav")
"""HTML ``<nav>`` element factory."""
SECTION = partial(create_element, "section")
"""HTML ``<section>`` element factory."""
BLOCKQUOTE = partial(create_element, "blockquote")
"""HTML ``<blockquote>`` element factory."""
DD = partial(create_element, "dd")
"""HTML ``<dd>`` element factory."""
DIV = partial(create_element, "div")
"""HTML ``<div>`` element factory."""
DL = partial(create_element, "dl")
"""HTML ``<dl>`` element factory."""
DT = partial(create_element, "dt")
"""HTML ``<dt>`` element factory."""
FIGCAPTION = partial(create_element, "figcaption")
"""HTML ``<figcaption>`` element factory."""
FIGURE = partial(create_element, "figure")
"""HTML ``<figure>`` element factory."""
HR = partial(create_element, "hr")
"""HTML ``<hr>`` element factory."""
LI = partial(create_element, "li")
"""HTML ``<li>`` element factory."""
MENU = partial(create_element, "menu")
"""HTML ``<menu>`` element factory."""
OL = partial(create_element, "ol")
"""HTML ``<ol>`` element factory."""
P = partial(create_element, "p")
"""HTML ``<p>`` element factory."""
PRE = partial(create_element, "pre")
"""HTML ``<pre>`` element factory."""
UL = partial(create_element, "ul")
"""HTML ``<ul>`` element factory."""
A = partial(create_element, "a")
"""HTML ``<a>`` element factory."""
ABBR = partial(create_element, "abbr")
"""HTML ``<abbr>`` element factory."""
B = partial(create_element, "b")
"""HTML ``<b>`` element factory."""
BDI = partial(create_element, "bdi")
"""HTML ``<bdi>`` element factory."""
BDO = partial(create_element, "bdo")
"""HTML ``<bdo>`` element factory."""
CITE = partial(create_element, "cite")
"""HTML ``<cite>`` element factory."""
CODE = partial(create_element, "code")
"""HTML ``<code>`` element factory."""
DATA = partial(create_element, "data")
"""HTML ``<data>`` element factory."""
DFN = partial(create_element, "dfn")
"""HTML ``<dfn>`` element factory."""
EM = partial(create_element, "em")
"""HTML ``<em>`` element factory."""
I = partial(create_element, "i")  # noqa: E741
"""HTML ``<i>`` element factory."""
KBD = partial(create_element, "kbd")
"""HTML ``<kbd>`` element factory."""
MARK = partial(create_element, "mark")
"""HTML ``<mark>`` element factory."""
Q = partial(create_element, "q")
"""HTML ``<q>`` element factory."""
RP = partial(create_element, "rp")
"""HTML ``<rp>`` element factory."""
RT = partial(create_element, "rt")
"""HTML ``<rt>`` element factory."""
RUBY = partial(create_element, "ruby")
"""HTML ``<ruby>`` element factory."""
S = partial(create_element, "s")
"""HTML ``<s>`` element factory."""
SAMP = partial(create_element, "samp")
"""HTML ``<samp>`` element factory."""
SMALL = partial(create_element, "small")
"""HTML ``<small>`` element factory."""
SPAN = partial(create_element, "span")
"""HTML ``<span>`` element factory."""
STRONG = partial(create_element, "strong")
"""HTML ``<strong>`` element factory."""
SUB = partial(create_element, "sub")
"""HTML ``<sub>`` element factory."""
SUP = partial(create_element, "sup")
"""HTML ``<sup>`` element factory."""
TIME = partial(create_element, "time")
"""HTML ``<time>`` element factory."""
U = partial(create_element, "u")
"""HTML ``<u>`` element factory."""
VAR = partial(create_element, "var")
"""HTML ``<var>`` element factory."""
WBR = partial(create_element, "wbr")
"""HTML ``<wbr>`` element factory."""
AREA = partial(create_element, "area")
"""HTML ``<area>`` element factory."""
AUDIO = partial(create_element, "audio")
"""HTML ``<audio>`` element factory."""
IMG = partial(create_element, "img")
"""HTML ``<img>`` element factory."""
MAP = partial(create_element, "map")
"""HTML ``<map>`` element factory."""
TRACK = partial(create_element, "track")
"""HTML ``<track>`` element factory."""
VIDEO = partial(create_element, "video")
"""HTML ``<video>`` element factory."""
EMBED = partial(create_element, "embed")
"""HTML ``<embed>`` element factory."""
IFRAME = partial(create_element, "iframe")
"""HTML ``<iframe>`` element factory."""
OBJECT = partial(create_element, "object")
"""HTML ``<object>`` element factory."""
PARAM = partial(create_element, "param")
"""HTML ``<param>`` element factory."""
PICTURE = partial(create_element, "picture")
"""HTML ``<picture>`` element factory."""
PORTAL = partial(create_element, "portal")
"""HTML ``<portal>`` element factory."""
SOURCE = partial(create_element, "source")
"""HTML ``<source>`` element factory."""
SVG = partial(create_element, "svg")
"""HTML ``<svg>`` element factory."""
MATH = partial(create_element, "math")
"""HTML ``<math>`` element factory."""
CANVAS = partial(create_element, "canvas")
"""HTML ``<canvas>`` element factory."""
DEL = partial(create_element, "del")
"""HTML ``<del>`` element factory."""
INS = partial(create_element, "ins")
"""HTML ``<ins>`` element factory."""
CAPTION = partial(create_element, "caption")
"""HTML ``<caption>`` element factory."""
COL = partial(create_element, "col")
"""HTML ``<col>`` element factory."""
COLGROUP = partial(create_element, "colgroup")
"""HTML ``<colgroup>`` element factory."""
TABLE = partial(create_element, "table")
"""HTML ``<table>`` element factory."""
TBODY = partial(create_element, "tbody")
"""HTML ``<tbody>`` element factory."""
TD = partial(create_element, "td")
"""HTML ``<td>`` element factory."""
TFOOT = partial(create_element, "tfoot")
"""HTML ``<tfoot>`` element factory."""
TH = partial(create_element, "th")
"""HTML ``<th>`` element factory."""
THEAD = partial(create_element, "thead")
"""HTML ``<thead>`` element factory."""
TR = partial(create_element, "tr")
"""HTML ``<tr>`` element factory."""
BUTTON = partial(create_element, "button")
"""HTML ``<button>`` element factory."""
DATALIST = partial(create_element, "datalist")
"""HTML ``<datalist>`` element factory."""
FIELDSET = partial(create_element, "fieldset")
"""HTML ``<fieldset>`` element factory."""
FORM = partial(create_element, "form")
"""HTML ``<form>`` element factory."""
INPUT = partial(create_element, "input")
"""HTML ``<input>`` element factory."""
LABEL = partial(create_element, "label")
"""HTML ``<label>`` element factory."""
LEGEND = partial(create_element, "legend")
"""HTML ``<legend>`` element factory."""
METER = partial(create_element, "meter")
"""HTML ``<meter>`` element factory."""
OPTGROUP = partial(create_element, "optgroup")
"""HTML ``<optgroup>`` element factory."""
OPTION = partial(create_element, "option")
"""HTML ``<option>`` element factory."""
OUTPUT = partial(create_element, "output")
"""HTML ``<output>`` element factory."""
PROGRESS = partial(create_element, "progress")
"""HTML ``<progress>`` element factory."""
SELECT = partial(create_element, "select")
"""HTML ``<select>`` element factory."""
TEXTAREA = partial(create_element, "textarea")
"""HTML ``<textarea>`` element factory."""
DETAILS = partial(create_element, "details")
"""HTML ``<details>`` element factory."""
DIALOG = partial(create_element, "dialog")
"""HTML ``<dialog>`` element factory."""
SUMMARY = partial(create_element, "summary")
"""HTML ``<summary>`` element factory."""

a = ElementFactory("a")
"""Lowercase HTML ``<a>`` element factory."""
abbr = ElementFactory("abbr")
"""Lowercase HTML ``<abbr>`` element factory."""
address = ElementFactory("address")
"""Lowercase HTML ``<address>`` element factory."""
area = ElementFactory("area")
"""Lowercase HTML ``<area>`` element factory."""
article = ElementFactory("article")
"""Lowercase HTML ``<article>`` element factory."""
aside = ElementFactory("aside")
"""Lowercase HTML ``<aside>`` element factory."""
audio = ElementFactory("audio")
"""Lowercase HTML ``<audio>`` element factory."""
b = ElementFactory("b")
"""Lowercase HTML ``<b>`` element factory."""
bdi = ElementFactory("bdi")
"""Lowercase HTML ``<bdi>`` element factory."""
bdo = ElementFactory("bdo")
"""Lowercase HTML ``<bdo>`` element factory."""
blockquote = ElementFactory("blockquote")
"""Lowercase HTML ``<blockquote>`` element factory."""
br = ElementFactory("br")
"""Lowercase HTML ``<br>`` element factory."""
button = ElementFactory("button")
"""Lowercase HTML ``<button>`` element factory."""
canvas = ElementFactory("canvas")
"""Lowercase HTML ``<canvas>`` element factory."""
caption = ElementFactory("caption")
"""Lowercase HTML ``<caption>`` element factory."""
cite = ElementFactory("cite")
"""Lowercase HTML ``<cite>`` element factory."""
code = ElementFactory("code")
"""Lowercase HTML ``<code>`` element factory."""
col = ElementFactory("col")
"""Lowercase HTML ``<col>`` element factory."""
colgroup = ElementFactory("colgroup")
"""Lowercase HTML ``<colgroup>`` element factory."""
data = ElementFactory("data")
"""Lowercase HTML ``<data>`` element factory."""
datalist = ElementFactory("datalist")
"""Lowercase HTML ``<datalist>`` element factory."""
dd = ElementFactory("dd")
"""Lowercase HTML ``<dd>`` element factory."""
del_ = ElementFactory("del")
"""Lowercase HTML ``<del>`` element factory."""
details = ElementFactory("details")
"""Lowercase HTML ``<details>`` element factory."""
dfn = ElementFactory("dfn")
"""Lowercase HTML ``<dfn>`` element factory."""
dialog = ElementFactory("dialog")
"""Lowercase HTML ``<dialog>`` element factory."""
div = ElementFactory("div")
"""Lowercase HTML ``<div>`` element factory."""
dl = ElementFactory("dl")
"""Lowercase HTML ``<dl>`` element factory."""
dt = ElementFactory("dt")
"""Lowercase HTML ``<dt>`` element factory."""
em = ElementFactory("em")
"""Lowercase HTML ``<em>`` element factory."""
embed = ElementFactory("embed")
"""Lowercase HTML ``<embed>`` element factory."""
fieldset = ElementFactory("fieldset")
"""Lowercase HTML ``<fieldset>`` element factory."""
figcaption = ElementFactory("figcaption")
"""Lowercase HTML ``<figcaption>`` element factory."""
figure = ElementFactory("figure")
"""Lowercase HTML ``<figure>`` element factory."""
footer = ElementFactory("footer")
"""Lowercase HTML ``<footer>`` element factory."""
form = ElementFactory("form")
"""Lowercase HTML ``<form>`` element factory."""
h1 = ElementFactory("h1")
"""Lowercase HTML ``<h1>`` element factory."""
h2 = ElementFactory("h2")
"""Lowercase HTML ``<h2>`` element factory."""
h3 = ElementFactory("h3")
"""Lowercase HTML ``<h3>`` element factory."""
h4 = ElementFactory("h4")
"""Lowercase HTML ``<h4>`` element factory."""
h5 = ElementFactory("h5")
"""Lowercase HTML ``<h5>`` element factory."""
h6 = ElementFactory("h6")
"""Lowercase HTML ``<h6>`` element factory."""
header = ElementFactory("header")
"""Lowercase HTML ``<header>`` element factory."""
hr = ElementFactory("hr")
"""Lowercase HTML ``<hr>`` element factory."""
i = ElementFactory("i")
"""Lowercase HTML ``<i>`` element factory."""
iframe = ElementFactory("iframe")
"""Lowercase HTML ``<iframe>`` element factory."""
img = ElementFactory("img")
"""Lowercase HTML ``<img>`` element factory."""
input_ = ElementFactory("input")
"""Lowercase HTML ``<input>`` element factory."""
ins = ElementFactory("ins")
"""Lowercase HTML ``<ins>`` element factory."""
kbd = ElementFactory("kbd")
"""Lowercase HTML ``<kbd>`` element factory."""
label = ElementFactory("label")
"""Lowercase HTML ``<label>`` element factory."""
legend = ElementFactory("legend")
"""Lowercase HTML ``<legend>`` element factory."""
li = ElementFactory("li")
"""Lowercase HTML ``<li>`` element factory."""
main = ElementFactory("main")
"""Lowercase HTML ``<main>`` element factory."""
map_ = ElementFactory("map")
"""Lowercase HTML ``<map>`` element factory."""
mark = ElementFactory("mark")
"""Lowercase HTML ``<mark>`` element factory."""
math = ElementFactory("math")
"""Lowercase HTML ``<math>`` element factory."""
menu = ElementFactory("menu")
"""Lowercase HTML ``<menu>`` element factory."""
meter = ElementFactory("meter")
"""Lowercase HTML ``<meter>`` element factory."""
nav = ElementFactory("nav")
"""Lowercase HTML ``<nav>`` element factory."""
object_ = ElementFactory("object")
"""Lowercase HTML ``<object>`` element factory."""
ol = ElementFactory("ol")
"""Lowercase HTML ``<ol>`` element factory."""
optgroup = ElementFactory("optgroup")
"""Lowercase HTML ``<optgroup>`` element factory."""
option = ElementFactory("option")
"""Lowercase HTML ``<option>`` element factory."""
output = ElementFactory("output")
"""Lowercase HTML ``<output>`` element factory."""
p = ElementFactory("p")
"""Lowercase HTML ``<p>`` element factory."""
param = ElementFactory("param")
"""Lowercase HTML ``<param>`` element factory."""
picture = ElementFactory("picture")
"""Lowercase HTML ``<picture>`` element factory."""
portal = ElementFactory("portal")
"""Lowercase HTML ``<portal>`` element factory."""
pre = ElementFactory("pre")
"""Lowercase HTML ``<pre>`` element factory."""
progress = ElementFactory("progress")
"""Lowercase HTML ``<progress>`` element factory."""
q = ElementFactory("q")
"""Lowercase HTML ``<q>`` element factory."""
rp = ElementFactory("rp")
"""Lowercase HTML ``<rp>`` element factory."""
rt = ElementFactory("rt")
"""Lowercase HTML ``<rt>`` element factory."""
ruby = ElementFactory("ruby")
"""Lowercase HTML ``<ruby>`` element factory."""
s = ElementFactory("s")
"""Lowercase HTML ``<s>`` element factory."""
samp = ElementFactory("samp")
"""Lowercase HTML ``<samp>`` element factory."""
section = ElementFactory("section")
"""Lowercase HTML ``<section>`` element factory."""
select = ElementFactory("select")
"""Lowercase HTML ``<select>`` element factory."""
small = ElementFactory("small")
"""Lowercase HTML ``<small>`` element factory."""
source = ElementFactory("source")
"""Lowercase HTML ``<source>`` element factory."""
span = ElementFactory("span")
"""Lowercase HTML ``<span>`` element factory."""
strong = ElementFactory("strong")
"""Lowercase HTML ``<strong>`` element factory."""
sub = ElementFactory("sub")
"""Lowercase HTML ``<sub>`` element factory."""
summary = ElementFactory("summary")
"""Lowercase HTML ``<summary>`` element factory."""
sup = ElementFactory("sup")
"""Lowercase HTML ``<sup>`` element factory."""
svg = ElementFactory("svg")
"""Lowercase HTML ``<svg>`` element factory."""
table = ElementFactory("table")
"""Lowercase HTML ``<table>`` element factory."""
tbody = ElementFactory("tbody")
"""Lowercase HTML ``<tbody>`` element factory."""
td = ElementFactory("td")
"""Lowercase HTML ``<td>`` element factory."""
textarea = ElementFactory("textarea")
"""Lowercase HTML ``<textarea>`` element factory."""
tfoot = ElementFactory("tfoot")
"""Lowercase HTML ``<tfoot>`` element factory."""
th = ElementFactory("th")
"""Lowercase HTML ``<th>`` element factory."""
thead = ElementFactory("thead")
"""Lowercase HTML ``<thead>`` element factory."""
time = ElementFactory("time")
"""Lowercase HTML ``<time>`` element factory."""
tr = ElementFactory("tr")
"""Lowercase HTML ``<tr>`` element factory."""
track = ElementFactory("track")
"""Lowercase HTML ``<track>`` element factory."""
u = ElementFactory("u")
"""Lowercase HTML ``<u>`` element factory."""
ul = ElementFactory("ul")
"""Lowercase HTML ``<ul>`` element factory."""
var = ElementFactory("var")
"""Lowercase HTML ``<var>`` element factory."""
video = ElementFactory("video")
"""Lowercase HTML ``<video>`` element factory."""
wbr = ElementFactory("wbr")
"""Lowercase HTML ``<wbr>`` element factory."""

input = input_
"""Attribute alias for the lowercase HTML ``<input>`` element factory."""
map = map_
"""Attribute alias for the lowercase HTML ``<map>`` element factory."""
object = object_
"""Attribute alias for the lowercase HTML ``<object>`` element factory."""
