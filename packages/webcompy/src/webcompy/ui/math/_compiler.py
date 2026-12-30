"""Pure-Python LaTeX-to-MathML Core compiler."""

from __future__ import annotations

import re
from typing import Any, cast

from webcompy.elements.raw import create_element
from webcompy.elements.types._abstract import ElementAbstract
from webcompy.elements.types._text import TextElement

__all__ = ["compile_latex_to_mathml"]

_MATHML_NS = "http://www.w3.org/1998/Math/MathML"
_MAX_DEPTH = 32
_RAW_HTML_RE = re.compile(r"<\s*/?\s*[A-Za-z][A-Za-z0-9-]*[\s/>]")
_FORBIDDEN_COMMAND_RE = re.compile(r"\\(href|url|htmlClass|htmlStyle|htmlData|htmlId|class|style|cssId)(?![A-Za-z])")
_EVENT_HANDLER_RE = re.compile(
    r"\bon(?:"
    r"abort|afterprint|animation|auxclick|before|blur|canplay|change|click|close|"
    r"contextmenu|copy|cuechange|cut|dblclick|drag|drop|durationchange|emptied|"
    r"ended|error|focus|formdata|fullscreen|gotpointer|hashchange|input|invalid|"
    r"key|load|lostpointer|message|mouse|offline|online|pagehide|pageshow|paste|"
    r"pause|play|pointer|popstate|progress|ratechange|reset|resize|scroll|search|"
    r"securitypolicy|seek|select|slotchange|stalled|storage|submit|suspend|"
    r"timeupdate|toggle|touch|transition|unload|volumechange|waiting|wheel"
    r")[a-z]*\s*=",
    re.IGNORECASE,
)
_DANGEROUS_SCHEMES = ("javascript:", "data:", "vbscript:")

_GREEK: dict[str, str] = {
    "alpha": "\u03b1",
    "beta": "\u03b2",
    "gamma": "\u03b3",
    "delta": "\u03b4",
    "epsilon": "\u03b5",
    "varepsilon": "\u03f5",
    "zeta": "\u03b6",
    "eta": "\u03b7",
    "theta": "\u03b8",
    "vartheta": "\u03d1",
    "iota": "\u03b9",
    "kappa": "\u03ba",
    "lambda": "\u03bb",
    "mu": "\u03bc",
    "nu": "\u03bd",
    "xi": "\u03be",
    "pi": "\u03c0",
    "rho": "\u03c1",
    "varrho": "\u03f1",
    "sigma": "\u03c3",
    "varsigma": "\u03c2",
    "tau": "\u03c4",
    "upsilon": "\u03c5",
    "phi": "\u03c6",
    "varphi": "\u03d5",
    "chi": "\u03c7",
    "psi": "\u03c8",
    "omega": "\u03c9",
    "Alpha": "\u0391",
    "Beta": "\u0392",
    "Gamma": "\u0393",
    "Delta": "\u0394",
    "Epsilon": "\u0395",
    "Zeta": "\u0396",
    "Eta": "\u0397",
    "Theta": "\u0398",
    "Iota": "\u0399",
    "Kappa": "\u039a",
    "Lambda": "\u039b",
    "Mu": "\u039c",
    "Nu": "\u039d",
    "Xi": "\u039e",
    "Pi": "\u03a0",
    "Rho": "\u03a1",
    "Sigma": "\u03a3",
    "Tau": "\u03a4",
    "Upsilon": "\u03a5",
    "Phi": "\u03a6",
    "Chi": "\u03a7",
    "Psi": "\u03a8",
    "Omega": "\u03a9",
}

_SYMBOLS: dict[str, tuple[str, str, bool]] = {
    "sum": ("\u2211", "mo", True),
    "prod": ("\u220f", "mo", True),
    "coprod": ("\u2210", "mo", True),
    "int": ("\u222b", "mo", False),
    "iint": ("\u222c", "mo", False),
    "iiint": ("\u222d", "mo", False),
    "oint": ("\u222e", "mo", False),
    "bigcup": ("\u22c3", "mo", True),
    "bigcap": ("\u22c2", "mo", True),
    "bigvee": ("\u22c1", "mo", True),
    "bigwedge": ("\u22c0", "mo", True),
    "bigoplus": ("\u2a01", "mo", True),
    "bigotimes": ("\u2a02", "mo", True),
    "pm": ("\u00b1", "mo", False),
    "mp": ("\u2213", "mo", False),
    "times": ("\u00d7", "mo", False),
    "div": ("\u00f7", "mo", False),
    "cdot": ("\u22c5", "mo", False),
    "cdots": ("\u22ef", "mo", False),
    "ldots": ("\u2026", "mo", False),
    "le": ("\u2264", "mo", False),
    "leq": ("\u2264", "mo", False),
    "ge": ("\u2265", "mo", False),
    "geq": ("\u2265", "mo", False),
    "ne": ("\u2260", "mo", False),
    "neq": ("\u2260", "mo", False),
    "approx": ("\u2248", "mo", False),
    "equiv": ("\u2261", "mo", False),
    "sim": ("\u223c", "mo", False),
    "simeq": ("\u2243", "mo", False),
    "cong": ("\u2245", "mo", False),
    "propto": ("\u221d", "mo", False),
    "infty": ("\u221e", "mi", False),
    "partial": ("\u2202", "mi", False),
    "nabla": ("\u2207", "mi", False),
    "forall": ("\u2200", "mo", False),
    "exists": ("\u2203", "mo", False),
    "in": ("\u2208", "mo", False),
    "notin": ("\u2209", "mo", False),
    "subset": ("\u2282", "mo", False),
    "subseteq": ("\u2286", "mo", False),
    "supset": ("\u2283", "mo", False),
    "supseteq": ("\u2287", "mo", False),
    "cup": ("\u222a", "mo", False),
    "cap": ("\u2229", "mo", False),
    "emptyset": ("\u2205", "mi", False),
    "varnothing": ("\u2205", "mi", False),
    "to": ("\u2192", "mo", False),
    "rightarrow": ("\u2192", "mo", False),
    "leftarrow": ("\u2190", "mo", False),
    "Rightarrow": ("\u21d2", "mo", False),
    "Leftarrow": ("\u21d0", "mo", False),
    "leftrightarrow": ("\u2194", "mo", False),
    "Leftrightarrow": ("\u21d4", "mo", False),
    "mapsto": ("\u21a6", "mo", False),
    "ell": ("\u2113", "mi", False),
    "hbar": ("\u0127", "mi", False),
    "neg": ("\u00ac", "mo", False),
    "land": ("\u2227", "mo", False),
    "lor": ("\u2228", "mo", False),
    "oplus": ("\u2295", "mo", False),
    "otimes": ("\u2297", "mo", False),
    "perp": ("\u22a5", "mo", False),
    "parallel": ("\u2225", "mo", False),
    "circ": ("\u2218", "mo", False),
    "bullet": ("\u2022", "mo", False),
    "setminus": ("\u2216", "mo", False),
    "mid": ("\u2223", "mo", False),
    "nmid": ("\u2224", "mo", False),
    "ll": ("\u226a", "mo", False),
    "gg": ("\u226b", "mo", False),
    "prec": ("\u227a", "mo", False),
    "succ": ("\u227b", "mo", False),
    "preceq": ("\u227c", "mo", False),
    "succeq": ("\u227d", "mo", False),
    "prime": ("\u2032", "mo", False),
}

_NAMED_FUNCTIONS: frozenset[str] = frozenset(
    {
        "sin",
        "cos",
        "tan",
        "log",
        "ln",
        "exp",
        "lim",
        "max",
        "min",
        "det",
    }
)

_DELIMITER_COMMANDS: dict[str, str] = {
    "langle": "\u27e8",
    "rangle": "\u27e9",
    "lfloor": "\u230a",
    "rfloor": "\u230b",
    "lceil": "\u2308",
    "rceil": "\u2309",
    "lbrace": "{",
    "rbrace": "}",
    "lbrack": "[",
    "rbrack": "]",
    "lparen": "(",
    "rparen": ")",
    "vert": "|",
    "Vert": "\u2016",
    "lvert": "|",
    "rvert": "|",
    "lVert": "\u2016",
    "rVert": "\u2016",
}

_ACCENTS: dict[str, tuple[str, bool]] = {
    "hat": ("\u0302", True),
    "widehat": ("\u0302", True),
    "bar": ("\u0304", True),
    "vec": ("\u2192", True),
    "tilde": ("\u0303", True),
    "widetilde": ("\u0303", True),
    "dot": ("\u0307", True),
    "ddot": ("\u0308", True),
    "acute": ("\u0301", True),
    "grave": ("\u0300", True),
    "check": ("\u030c", True),
    "breve": ("\u0306", True),
    "mathring": ("\u030a", True),
    "overline": ("\u0305", True),
    "underline": ("\u0332", False),
}

_FONT_VARIANTS: dict[str, str] = {
    "mathrm": "normal",
    "textnormal": "normal",
    "mathbf": "bold",
    "boldsymbol": "bold",
    "bm": "bold",
    "mathit": "italic",
    "mathsl": "italic",
    "mathsf": "sans-serif",
    "mathtt": "monospace",
    "mathcal": "script",
    "mathscr": "script",
    "mathfrak": "fraktur",
}

_TEXT_COMMANDS: frozenset[str] = frozenset({"text", "textrm", "textbf", "textit", "textsf", "texttt", "emph"})

_SPACING_COMMANDS: dict[str, str] = {
    "quad": "1em",
    "qquad": "2em",
    "enspace": "0.5em",
    "thinspace": "0.1667em",
    "negthinspace": "-0.1667em",
}

_SYMBOL_SPACING: dict[str, str] = {
    ",": "0.1667em",
    ";": "0.2778em",
    ":": "0.2222em",
    "!": "-0.1667em",
    " ": "0.25em",
}

_ENVIRONMENTS: dict[str, tuple[str | None, str | None]] = {
    "matrix": (None, None),
    "pmatrix": ("(", ")"),
    "bmatrix": ("[", "]"),
    "Bmatrix": ("{", "}"),
    "vmatrix": ("|", "|"),
    "Vmatrix": ("\u2016", "\u2016"),
    "cases": ("{", None),
    "aligned": (None, None),
    "align": (None, None),
    "smallmatrix": (None, None),
}

_DOUBLE_STRUCK: dict[str, str] = {
    "R": "\u211d",
    "N": "\u2115",
    "Z": "\u2124",
    "Q": "\u211a",
    "C": "\u2102",
    "E": "\U0001d53c",
    "P": "\u2119",
    "H": "\u210d",
    "A": "\U0001d538",
    "B": "\U0001d539",
    "D": "\U0001d53b",
    "F": "\U0001d53d",
    "G": "\U0001d53e",
    "I": "\U0001d540",
    "J": "\U0001d541",
    "K": "\U0001d542",
    "L": "\U0001d543",
    "M": "\U0001d544",
    "O": "\U0001d546",
    "S": "\U0001d54a",
    "T": "\U0001d54b",
    "U": "\U0001d54c",
    "V": "\U0001d54d",
    "W": "\U0001d54e",
    "X": "\U0001d54f",
    "Y": "\U0001d550",
}


class _MathParseError(Exception):
    """Internal failure raised when LaTeX source cannot be parsed."""


def _el(tag: str, attrs: dict[str, str] | None = None, *children: Any) -> ElementAbstract:
    """Create a MathML element without raw HTML handling.

    Args:
        tag: MathML tag name.
        attrs: Attribute mapping applied to the element.
        *children: Child elements or text values.

    Returns:
        The created element.

    """
    return create_element(cast("Any", tag), attrs or {}, *children)


def _wrap_nodes(nodes: list[ElementAbstract]) -> ElementAbstract:
    """Return a single node for a node list, wrapping multiples in ``mrow``.

    Args:
        nodes: Parsed nodes to wrap.

    Returns:
        The single node, or an ``mrow`` containing every node.

    """
    if len(nodes) == 1:
        return nodes[0]
    return _el("mrow", {}, *nodes)


def _contains_raw_html(text: str) -> bool:
    """Report whether text contains a raw HTML tag pattern.

    Args:
        text: LaTeX source to inspect.

    Returns:
        ``True`` when a tag-like pattern that is not a spaced single-letter
        inequality is present.

    """
    for match in _RAW_HTML_RE.finditer(text):
        matched = match.group(0)
        rest = matched[1:].lstrip()
        if rest.startswith("/"):
            return True
        name_match = re.match(r"[A-Za-z][A-Za-z0-9-]*", rest)
        tag_name = name_match.group(0) if name_match is not None else ""
        if len(matched) > 1 and matched[1].isspace() and len(tag_name) == 1:
            tail = text[match.end() :]
            if re.match(r"\s*[A-Za-z][A-Za-z0-9-]*\s*=", tail) is None:
                continue
        return True
    return False


def _normalized_for_scheme(text: str) -> tuple[str, list[int]]:
    """Strip ASCII whitespace and controls while retaining source indices.

    Args:
        text: LaTeX source to normalize.

    Returns:
        The normalized lowercase text and the original index of each char.

    """
    chars: list[str] = []
    indices: list[int] = []
    for index, char in enumerate(text):
        if char in " \t\n\r\x0b\x0c" or ord(char) < 0x20 or ord(char) == 0x7F:
            continue
        chars.append(char)
        indices.append(index)
    return "".join(chars).lower(), indices


def _contains_dangerous_scheme(text: str) -> bool:
    """Report whether normalized text contains a dangerous URL scheme.

    Args:
        text: LaTeX source to inspect.

    Returns:
        ``True`` when a dangerous scheme is present at a non-alphanumeric
        boundary after stripping ASCII whitespace and control characters.

    """
    normalized, _indices = _normalized_for_scheme(text)
    for scheme in _DANGEROUS_SCHEMES:
        pos = 0
        while pos < len(normalized):
            found = normalized.find(scheme, pos)
            if found < 0:
                break
            if found == 0 or not normalized[found - 1].isalnum():
                return True
            pos = found + len(scheme)
    return False


def _neutralize_dangerous_schemes(text: str) -> str:
    """Remove dangerous scheme tokens from source text.

    Args:
        text: LaTeX source containing dangerous schemes.

    Returns:
        Source text with every bounded dangerous scheme token removed.

    """
    normalized, indices = _normalized_for_scheme(text)
    remove: set[int] = set()
    position = 0
    while position < len(normalized):
        earliest: tuple[int, str] | None = None
        for scheme in _DANGEROUS_SCHEMES:
            search_pos = position
            while search_pos < len(normalized):
                found = normalized.find(scheme, search_pos)
                if found < 0:
                    break
                if found == 0 or not normalized[found - 1].isalnum():
                    if earliest is None or found < earliest[0]:
                        earliest = (found, scheme)
                    break
                search_pos = found + len(scheme)
        if earliest is None:
            break
        start, scheme = earliest
        colon = start + len(scheme) - 1
        for original_index in range(indices[start], indices[colon] + 1):
            remove.add(original_index)
        position = colon + 1
    if not remove:
        return text
    return "".join(char for index, char in enumerate(text) if index not in remove)


class _Parser:
    """Recursive-descent parser converting LaTeX tokens to MathML nodes.

    The parser is constructed with the LaTeX source text and a display
    flag that selects block-level rendering for big operators.
    """

    def __init__(self, text: str, display: bool) -> None:
        self._text = text
        self._display = display
        self._i = 0
        self._n = len(text)

    def parse(self) -> list[ElementAbstract]:
        """Parse the whole source into MathML nodes.

        Returns:
            The top-level MathML nodes.

        Raises:
            _MathParseError: If parsing fails or trailing input remains.

        """
        nodes = self._parse_sequence(0)
        self._skip_spaces()
        if self._i != self._n:
            raise _MathParseError("trailing input")
        return nodes

    def _check_depth(self, depth: int) -> None:
        """Raise when recursive parsing exceeds the maximum depth.

        Args:
            depth: Current recursion depth.

        Raises:
            _MathParseError: If ``depth`` exceeds the configured maximum.

        """
        if depth > _MAX_DEPTH:
            raise _MathParseError("maximum depth exceeded")

    def _skip_spaces(self) -> None:
        """Advance past ASCII whitespace in the source."""
        while self._i < self._n and self._text[self._i] in " \t\n\r\x0b\x0c":
            self._i += 1

    def _peek(self) -> str:
        """Return the current character, or an empty string at end of input.

        Returns:
            The current character.

        """
        return self._text[self._i] if self._i < self._n else ""

    def _peek_command_name(self) -> str:
        """Return the alphabetic command name at the cursor without consuming it.

        Returns:
            The command name, or an empty string when none is present.

        """
        if self._i >= self._n or self._text[self._i] != "\\":
            return ""
        start = self._i + 1
        if start >= self._n or not self._text[start].isalpha():
            return ""
        end = start
        while end < self._n and self._text[end].isalpha():
            end += 1
        return self._text[start:end]

    def _read_command(self) -> tuple[str, bool]:
        """Consume a command at the cursor.

        Returns:
            The command name or symbol and whether it is alphabetic.

        Raises:
            _MathParseError: If the cursor is not at a command or input ends.

        """
        if self._i >= self._n or self._text[self._i] != "\\":
            raise _MathParseError("expected command")
        self._i += 1
        if self._i >= self._n:
            raise _MathParseError("dangling backslash")
        if self._text[self._i].isalpha():
            start = self._i
            while self._i < self._n and self._text[self._i].isalpha():
                self._i += 1
            return self._text[start : self._i], True
        symbol = self._text[self._i]
        self._i += 1
        return symbol, False

    def _parse_sequence(
        self,
        depth: int,
        *,
        stop_chars: frozenset[str] = frozenset(),
        stop_commands: frozenset[str] = frozenset(),
        stop_row: bool = False,
    ) -> list[ElementAbstract]:
        """Parse a sequence of scripted atoms until a stop token.

        Args:
            depth: Current recursion depth.
            stop_chars: Characters that terminate the sequence unconsumed.
            stop_commands: Command names that terminate the sequence unconsumed.
            stop_row: Whether a row separator terminates the sequence.

        Returns:
            The parsed sequence nodes.

        Raises:
            _MathParseError: If parsing fails inside the sequence.

        """
        self._check_depth(depth)
        nodes: list[ElementAbstract] = []
        while True:
            self._skip_spaces()
            if self._i >= self._n:
                break
            char = self._text[self._i]
            if char in stop_chars:
                break
            if char == "}":
                raise _MathParseError("unexpected closing brace")
            if stop_row and self._text[self._i : self._i + 2] == "\\\\":
                break
            command = self._peek_command_name()
            if command and command in stop_commands:
                break
            node = self._parse_scripted(depth)
            if node is not None:
                nodes.append(node)
        return nodes

    def _parse_scripted(self, depth: int) -> ElementAbstract | None:
        """Parse one atom together with any super- or subscript scripts.

        Args:
            depth: Current recursion depth.

        Returns:
            The parsed node, or ``None`` for empty switch commands.

        Raises:
            _MathParseError: If the atom or a script argument fails to parse.

        """
        self._check_depth(depth)
        atom = self._parse_atom(depth)
        if atom is None:
            return None
        base, is_big = atom
        sub_node: ElementAbstract | None = None
        sup_node: ElementAbstract | None = None
        while True:
            self._skip_spaces()
            command = self._peek_command_name()
            if command in {"limits", "nolimits"}:
                self._read_command()
                continue
            char = self._peek()
            if char not in {"^", "_"}:
                break
            self._i += 1
            argument = _wrap_nodes(self._parse_argument(depth + 1))
            if char == "^":
                if sup_node is not None:
                    raise _MathParseError("duplicate superscript")
                sup_node = argument
            else:
                if sub_node is not None:
                    raise _MathParseError("duplicate subscript")
                sub_node = argument
        if sub_node is None and sup_node is None:
            return base
        if is_big and self._display:
            if sub_node is not None and sup_node is not None:
                return _el("munderover", {}, base, sub_node, sup_node)
            if sub_node is not None:
                return _el("munder", {}, base, sub_node)
            return _el("mover", {}, base, cast("Any", sup_node))
        if sub_node is not None and sup_node is not None:
            return _el("msubsup", {}, base, sub_node, sup_node)
        if sub_node is not None:
            return _el("msub", {}, base, sub_node)
        return _el("msup", {}, base, cast("Any", sup_node))

    def _parse_argument(self, depth: int, *, single_digit: bool = False) -> list[ElementAbstract]:
        """Parse a required argument as a braced group or a single token.

        Args:
            depth: Current recursion depth.
            single_digit: Whether a bare number argument is one digit only.

        Returns:
            The argument nodes.

        Raises:
            _MathParseError: If a required argument is missing or malformed.

        """
        self._check_depth(depth)
        self._skip_spaces()
        if self._i >= self._n:
            raise _MathParseError("missing argument")
        char = self._peek()
        if char == "{":
            self._i += 1
            nodes = self._parse_sequence(depth, stop_chars=frozenset({"}"}))
            if self._peek() != "}":
                raise _MathParseError("unterminated argument")
            self._i += 1
            return nodes
        if char in {"}", "&", "]"}:
            raise _MathParseError("missing argument")
        if single_digit and char.isdigit():
            self._i += 1
            return [_el("mn", {}, char)]
        atom = self._parse_atom(depth)
        if atom is None:
            raise _MathParseError("missing argument")
        node, _is_big = atom
        return [node]

    def _parse_atom(self, depth: int) -> tuple[ElementAbstract, bool] | None:
        """Parse a single unscripted atom.

        Args:
            depth: Current recursion depth.

        Returns:
            The node and whether it is a big operator, or ``None`` for
            empty switch commands.

        Raises:
            _MathParseError: If the atom is malformed.

        """
        self._check_depth(depth)
        self._skip_spaces()
        if self._i >= self._n:
            raise _MathParseError("unexpected end of input")
        char = self._text[self._i]
        if char == "{":
            self._i += 1
            nodes = self._parse_sequence(depth + 1, stop_chars=frozenset({"}"}))
            if self._peek() != "}":
                raise _MathParseError("unterminated group")
            self._i += 1
            return _wrap_nodes(nodes), False
        if char == "}":
            raise _MathParseError("unexpected closing brace")
        if char in {"^", "_"}:
            raise _MathParseError("script without base")
        if char.isdigit():
            start = self._i
            while self._i < self._n and self._text[self._i].isdigit():
                self._i += 1
            if (
                self._i < self._n
                and self._text[self._i] == "."
                and self._i + 1 < self._n
                and self._text[self._i + 1].isdigit()
            ):
                self._i += 1
                while self._i < self._n and self._text[self._i].isdigit():
                    self._i += 1
            return _el("mn", {}, self._text[start : self._i]), False
        if char.isalpha():
            self._i += 1
            return _el("mi", {}, char), False
        if char == "\\":
            return self._parse_command(depth)
        if char == "$":
            self._i += 1
            return None
        if char == "~":
            self._i += 1
            return _el("mspace", {"width": "0.25em"}), False
        if char == "'":
            self._i += 1
            return _el("mo", {}, "\u2032"), False
        self._i += 1
        return _el("mo", {}, char), False

    def _parse_command(self, depth: int) -> tuple[ElementAbstract, bool] | None:
        """Parse a backslash command atom.

        Args:
            depth: Current recursion depth.

        Returns:
            The node and whether it is a big operator, or ``None`` for
            empty switch commands.

        Raises:
            _MathParseError: If the command is unsupported or malformed.

        """
        self._check_depth(depth)
        name, is_letter = self._read_command()
        if not is_letter:
            return self._parse_symbol_command(name)
        if name in {"frac", "dfrac", "tfrac"}:
            numerator = _wrap_nodes(self._parse_argument(depth + 1, single_digit=True))
            denominator = _wrap_nodes(self._parse_argument(depth + 1, single_digit=True))
            return _el("mfrac", {}, numerator, denominator), False
        if name == "sqrt":
            return self._parse_sqrt(depth), False
        if name == "left":
            return self._parse_left_right(depth), False
        if name == "right":
            raise _MathParseError("unexpected right command")
        if name == "begin":
            return self._parse_environment(depth), False
        if name == "end":
            raise _MathParseError("unexpected end command")
        if name in {"limits", "nolimits", "displaystyle", "textstyle", "scriptstyle", "scriptscriptstyle"}:
            return None
        if name in _GREEK:
            return _el("mi", {}, _GREEK[name]), False
        if name in _SYMBOLS:
            symbol, tag, is_big = _SYMBOLS[name]
            return _el(tag, {}, symbol), is_big
        if name in _NAMED_FUNCTIONS:
            return _el("mi", {}, name), name == "lim"
        if name in _SPACING_COMMANDS:
            return _el("mspace", {"width": _SPACING_COMMANDS[name]}), False
        if name in _TEXT_COMMANDS:
            return self._parse_text_command(name), False
        if name == "mathbb":
            return self._parse_mathbb(depth), False
        if name in _FONT_VARIANTS:
            return self._parse_font_command(name, depth), False
        if name in _ACCENTS:
            return self._parse_accent_command(name, depth), False
        if name in _DELIMITER_COMMANDS:
            return _el("mo", {}, _DELIMITER_COMMANDS[name]), False
        raise _MathParseError(f"unsupported command {name}")

    def _parse_symbol_command(self, symbol: str) -> tuple[ElementAbstract, bool] | None:
        """Parse a single-character symbol command.

        Args:
            symbol: The symbol character following the backslash.

        Returns:
            The node and whether it is a big operator, or ``None`` for
            empty math delimiters.

        Raises:
            _MathParseError: If the symbol command is unsupported.

        """
        if symbol in _SYMBOL_SPACING:
            return _el("mspace", {"width": _SYMBOL_SPACING[symbol]}), False
        if symbol == "\\":
            return _el("mspace", {"width": "0.5em"}), False
        if symbol == "{":
            return _el("mo", {}, "{"), False
        if symbol == "}":
            return _el("mo", {}, "}"), False
        if symbol == "|":
            return _el("mo", {}, "\u2016"), False
        if symbol in {"%", "&", "_", "$", "#", "/", "."}:
            return _el("mo", {}, symbol), False
        if symbol in {"(", ")"}:
            return None
        raise _MathParseError(f"unsupported symbol command {symbol}")

    def _parse_sqrt(self, depth: int) -> ElementAbstract:
        """Parse a square-root or root command after ``sqrt`` was consumed.

        Args:
            depth: Current recursion depth.

        Returns:
            The ``mroot`` or ``msqrt`` element.

        Raises:
            _MathParseError: If the radicand or index is malformed.

        """
        self._check_depth(depth)
        self._skip_spaces()
        index_nodes: list[ElementAbstract] | None = None
        if self._peek() == "[":
            self._i += 1
            index_nodes = self._parse_sequence(depth + 1, stop_chars=frozenset({"]"}))
            if self._peek() != "]":
                raise _MathParseError("unterminated root index")
            self._i += 1
        radicand = _wrap_nodes(self._parse_argument(depth + 1, single_digit=True))
        if index_nodes is not None:
            return _el("mroot", {}, radicand, _wrap_nodes(index_nodes))
        return _el("msqrt", {}, radicand)

    def _parse_delimiter(self, depth: int) -> str:
        """Parse one delimiter token after ``left`` or ``right``.

        Args:
            depth: Current recursion depth.

        Returns:
            The delimiter character, or an empty string for an invisible
            delimiter.

        Raises:
            _MathParseError: If the delimiter token is malformed.

        """
        self._check_depth(depth)
        self._skip_spaces()
        if self._i >= self._n:
            raise _MathParseError("missing delimiter")
        if self._text[self._i] == "\\":
            name, is_letter = self._read_command()
            if is_letter:
                if name in _DELIMITER_COMMANDS:
                    return _DELIMITER_COMMANDS[name]
                raise _MathParseError(f"unsupported delimiter {name}")
            if name == "{":
                return "{"
            if name == "}":
                return "}"
            if name == "|":
                return "\u2016"
            raise _MathParseError(f"unsupported delimiter {name}")
        char = self._text[self._i]
        self._i += 1
        if char == ".":
            return ""
        if char in "()[]|":
            return char
        raise _MathParseError(f"unsupported delimiter {char}")

    def _parse_left_right(self, depth: int) -> ElementAbstract:
        """Parse a ``left``/``right`` delimited group after ``left`` was consumed.

        Args:
            depth: Current recursion depth.

        Returns:
            An ``mrow`` element holding fenced delimiters and content.

        Raises:
            _MathParseError: If delimiters or the closing command are malformed.

        """
        self._check_depth(depth)
        left_char = self._parse_delimiter(depth + 1)
        inner = self._parse_sequence(depth + 1, stop_commands=frozenset({"right"}))
        if self._peek_command_name() != "right":
            raise _MathParseError("missing right command")
        self._read_command()
        right_char = self._parse_delimiter(depth + 1)
        children: list[ElementAbstract] = []
        if left_char:
            children.append(_el("mo", {"stretchy": "true", "fence": "true"}, left_char))
        children.extend(inner)
        if right_char:
            children.append(_el("mo", {"stretchy": "true", "fence": "true"}, right_char))
        return _el("mrow", {}, *children)

    def _parse_braced_name(self, depth: int) -> str:
        """Parse a braced environment name.

        Args:
            depth: Current recursion depth.

        Returns:
            The environment name without any trailing star.

        Raises:
            _MathParseError: If the braced name is missing or unterminated.

        """
        self._check_depth(depth)
        self._skip_spaces()
        if self._peek() != "{":
            raise _MathParseError("missing environment name")
        self._i += 1
        start = self._i
        while self._i < self._n and self._text[self._i] != "}":
            self._i += 1
        if self._i >= self._n:
            raise _MathParseError("unterminated environment name")
        name = self._text[start : self._i].strip()
        self._i += 1
        return name[:-1] if name.endswith("*") else name

    def _extract_raw_braced(self) -> str:
        """Extract raw braced content at the cursor.

        Returns:
            The raw content inside the braces.

        Raises:
            _MathParseError: If braces are missing or unterminated.

        """
        self._skip_spaces()
        if self._peek() != "{":
            raise _MathParseError("missing braced argument")
        self._i += 1
        start = self._i
        brace_depth = 1
        while self._i < self._n:
            char = self._text[self._i]
            if char == "\\":
                self._i += 2
                continue
            if char == "{":
                brace_depth += 1
            elif char == "}":
                brace_depth -= 1
                if brace_depth == 0:
                    raw = self._text[start : self._i]
                    self._i += 1
                    return raw
            self._i += 1
        raise _MathParseError("unterminated braced argument")

    def _parse_environment(self, depth: int) -> ElementAbstract:
        """Parse a matrix-like environment after ``begin`` was consumed.

        Args:
            depth: Current recursion depth.

        Returns:
            The table element, fenced in an ``mrow`` when required.

        Raises:
            _MathParseError: If the environment is unsupported or unterminated.

        """
        self._check_depth(depth)
        env_name = self._parse_braced_name(depth + 1)
        if env_name not in _ENVIRONMENTS:
            raise _MathParseError(f"unsupported environment {env_name}")
        left_fence, right_fence = _ENVIRONMENTS[env_name]
        rows: list[ElementAbstract] = []
        while True:
            self._skip_spaces()
            if self._i >= self._n:
                raise _MathParseError("unterminated environment")
            if self._peek_command_name() == "end":
                self._read_command()
                end_name = self._parse_braced_name(depth + 1)
                if end_name != env_name:
                    raise _MathParseError("mismatched environment end")
                break
            cells: list[ElementAbstract] = []
            while True:
                cell_nodes = self._parse_sequence(
                    depth + 1,
                    stop_chars=frozenset({"&"}),
                    stop_commands=frozenset({"end"}),
                    stop_row=True,
                )
                cells.append(_el("mtd", {}, *cell_nodes))
                self._skip_spaces()
                if self._peek() == "&":
                    self._i += 1
                    continue
                break
            rows.append(_el("mtr", {}, *cells))
            self._skip_spaces()
            if self._text[self._i : self._i + 2] == "\\\\":
                self._i += 2
                continue
        table = _el("mtable", {}, *rows)
        if left_fence is None and right_fence is None:
            return table
        children: list[ElementAbstract] = []
        if left_fence is not None:
            children.append(_el("mo", {"stretchy": "true", "fence": "true"}, left_fence))
        children.append(table)
        if right_fence is not None:
            children.append(_el("mo", {"stretchy": "true", "fence": "true"}, right_fence))
        return _el("mrow", {}, *children)

    def _parse_text_command(self, name: str) -> ElementAbstract:
        """Parse a text command argument as literal ``mtext`` content.

        Args:
            name: The consumed text command name.

        Returns:
            The ``mtext`` element.

        Raises:
            _MathParseError: If the argument is missing or unterminated.

        """
        self._skip_spaces()
        if self._peek() == "{":
            raw = self._extract_raw_braced()
        elif self._i < self._n:
            raw = self._text[self._i]
            self._i += 1
        else:
            raise _MathParseError("missing text argument")
        raw = raw.replace("\\&", "&").replace("\\%", "%").replace("\\{", "{").replace("\\}", "}")
        attrs: dict[str, str] = {}
        if name == "textbf":
            attrs["mathvariant"] = "bold"
        elif name in {"textit", "emph"}:
            attrs["mathvariant"] = "italic"
        return _el("mtext", attrs, raw)

    def _parse_mathbb(self, depth: int) -> ElementAbstract:
        """Parse a double-struck font argument after ``mathbb`` was consumed.

        Args:
            depth: Current recursion depth.

        Returns:
            An ``mi`` element holding the double-struck characters.

        Raises:
            _MathParseError: If the argument is missing or unterminated.

        """
        self._skip_spaces()
        if self._peek() == "{":
            raw = self._extract_raw_braced()
        elif self._i < self._n:
            raw = self._text[self._i]
            self._i += 1
        else:
            raise _MathParseError("missing mathbb argument")
        letters = "".join(char for char in raw if not char.isspace())
        mapped = "".join(_DOUBLE_STRUCK.get(char, char) for char in letters)
        return _el("mi", {"mathvariant": "double-struck"}, mapped)

    def _parse_font_command(self, name: str, depth: int) -> ElementAbstract:
        """Parse a font command argument applying a mathvariant to its nodes.

        Args:
            name: The consumed font command name.
            depth: Current recursion depth.

        Returns:
            The wrapped argument node.

        """
        variant = _FONT_VARIANTS[name]
        nodes = self._parse_argument(depth + 1)
        if not nodes:
            return _el("mrow", {})
        token_tags = frozenset({"mi", "mn", "mo", "mtext", "ms"})

        def _apply_variant(node: Any) -> None:
            tag = getattr(node, "_tag_name", None)
            if tag in token_tags:
                attrs = getattr(node, "_attrs", None)
                if isinstance(attrs, dict):
                    attrs["mathvariant"] = variant
                return
            for child in getattr(node, "_children", ()):
                _apply_variant(child)

        for node in nodes:
            _apply_variant(node)
        return _wrap_nodes(nodes)

    def _parse_accent_command(self, name: str, depth: int) -> ElementAbstract:
        """Parse an accent command argument.

        Args:
            name: The consumed accent command name.
            depth: Current recursion depth.

        Returns:
            The ``mover`` or ``munder`` element.

        """
        accent_char, is_over = _ACCENTS[name]
        base = _wrap_nodes(self._parse_argument(depth + 1))
        accent = _el("mo", {}, accent_char)
        return _el("mover" if is_over else "munder", {}, base, accent)


def compile_latex_to_mathml(latex: str, *, display: bool = False) -> tuple[ElementAbstract, bool]:
    """Compile a LaTeX expression to a MathML Core element tree.

    Args:
        latex: LaTeX source to compile.
        display: Whether to render as block-level display math.

    Returns:
        A tuple of the compiled ``math`` element (or an escaped text
        fallback) and whether the fallback was used.

    """
    text = latex if isinstance(latex, str) else "" if latex is None else str(latex)
    if _contains_raw_html(text) or _FORBIDDEN_COMMAND_RE.search(text) or _EVENT_HANDLER_RE.search(text):
        return TextElement(text), True
    if _contains_dangerous_scheme(text):
        return TextElement(_neutralize_dangerous_schemes(text)), True
    try:
        nodes = _Parser(text, bool(display)).parse()
    except _MathParseError:
        return TextElement(text), True
    except RecursionError:
        return TextElement(text), True
    root = create_element(
        "math",
        {"xmlns": _MATHML_NS, "display": "block" if display else "inline"},
        *nodes,
    )
    return root, False
