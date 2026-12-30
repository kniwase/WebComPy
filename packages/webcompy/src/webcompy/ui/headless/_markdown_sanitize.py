"""Code-span and fence-aware Markdown source pre-sanitizer."""

from __future__ import annotations

import html
import re
from typing import Any

from webcompy.template._parser import REJECTED_TAGS, VOID_ELEMENTS

__all__ = ["sanitize_markdown_source"]

_DANGEROUS_SCHEMES = ("javascript:", "data:", "vbscript:")
_ESCAPABLE = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
_ALLOWED_TAGS = frozenset(
    {
        "a",
        "abbr",
        "address",
        "area",
        "article",
        "aside",
        "audio",
        "b",
        "bdi",
        "bdo",
        "blockquote",
        "br",
        "canvas",
        "caption",
        "cite",
        "code",
        "col",
        "colgroup",
        "data",
        "datalist",
        "dd",
        "del",
        "details",
        "dfn",
        "div",
        "dl",
        "dt",
        "em",
        "fieldset",
        "figcaption",
        "figure",
        "footer",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "i",
        "img",
        "ins",
        "kbd",
        "label",
        "legend",
        "li",
        "main",
        "map",
        "mark",
        "menu",
        "meter",
        "nav",
        "ol",
        "optgroup",
        "option",
        "output",
        "p",
        "picture",
        "pre",
        "progress",
        "q",
        "rp",
        "rt",
        "ruby",
        "s",
        "samp",
        "search",
        "section",
        "select",
        "small",
        "source",
        "span",
        "strong",
        "sub",
        "summary",
        "sup",
        "table",
        "tbody",
        "td",
        "tfoot",
        "th",
        "thead",
        "time",
        "tr",
        "track",
        "u",
        "ul",
        "var",
        "video",
        "wbr",
    }
)
_URL_ATTRS = frozenset(
    {
        "href",
        "src",
        "srcset",
        "action",
        "formaction",
        "xlink:href",
        "poster",
        "data",
        "cite",
        "background",
        "longdesc",
    }
)
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
_SCHEME_AUTOLINK_RE = re.compile(r"<([A-Za-z][A-Za-z0-9.+\-]{1,31}:[^<>\s\x00-\x20\x7f]*)>")
_EMAIL_AUTOLINK_RE = re.compile(
    r"<([a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9]"
    r"(?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*)>"
)
_TAG_NAME_RE = re.compile(r"<([A-Za-z][A-Za-z0-9\-]*)")
_CLOSE_TAG_RE = re.compile(r"</([A-Za-z][A-Za-z0-9\-]*)\s*>")
_ATTR_RE = re.compile(
    r"([A-Za-z_@:\-][^\s\"'=<>`]*)"
    r"(?:\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\"'=<>`]+)))?"
)
_CONTROL_RE = re.compile(r"[\x00-\x20\x7f\\]+")
_SRCSET_DESCRIPTOR_RE = re.compile(r"\s+(?:\d+(?:\.\d+)?x|\d+w)\s*$", re.IGNORECASE)
_MAX_SANITIZE_PASSES = 8
_TEMPLATE_ENTITY_RE = re.compile(
    r"&(?:(?:lbrace|lcub|rbrace|rcub|percnt|num);|#0*(?:123|125|37|35);?|#[xX]0*(?:7[bB]|7[dD]|25|23);?)",
    re.IGNORECASE,
)
_TEMPLATE_MARKERS = {"{{": "}}", "{%": "%}", "{#": "#}"}


def _decode_template_entities(text: str) -> str:
    """Decode HTML entities representing template delimiter characters.

    Args:
        text: Source text outside code spans and fenced code blocks.

    Returns:
        Text with ``{``, ``}``, ``%``, and ``#`` entities decoded so
        template markers cannot bypass neutralization via entity encoding.

    """
    return _TEMPLATE_ENTITY_RE.sub(lambda m: html.unescape(m.group(0)), text)


def _normalize_for_check(raw: str) -> str:
    """Normalize a URL or style value for scheme detection.

    Args:
        raw: Raw attribute or link destination value.

    Returns:
        The HTML-unescaped value with ASCII whitespace, control
        characters, and backslashes removed, lowercased.

    """
    decoded = raw
    for _ in range(3):
        unescaped = html.unescape(decoded)
        if unescaped == decoded:
            break
        decoded = unescaped
    return _CONTROL_RE.sub("", decoded).lower()


def _is_dangerous_url(raw: str) -> bool:
    """Report whether a URL uses a dangerous scheme.

    Args:
        raw: Raw URL value to inspect.

    Returns:
        True when the normalized value starts with ``javascript:``,
        ``data:``, or ``vbscript:``.

    """
    return _normalize_for_check(raw).startswith(_DANGEROUS_SCHEMES)


def _escape_raw_html(text: str) -> str:
    """Escape raw HTML markup so it renders as literal text.

    Args:
        text: Raw markup chunk.

    Returns:
        The chunk with ``&``, ``<``, and ``>`` entity-escaped.

    """
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _encode_braces(destination: str) -> str:
    """Percent-encode braces in a link destination.

    Args:
        destination: Raw link destination.

    Returns:
        The destination with ``{`` and ``}`` replaced by ``%7B`` and ``%7D``.

    """
    return destination.replace("{", "%7B").replace("}", "%7D")


def _remove_template_spans(text: str) -> str:
    """Remove template syntax spans and stray markers from a value.

    Args:
        text: Value to clean, such as an attribute value or link title.

    Returns:
        The value without ``{{ }}``, ``{% %}``, or ``{# #}`` spans and
        without stray template opening markers.

    """
    text = _decode_template_entities(text)
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        marker = text[i : i + 2]
        if marker in _TEMPLATE_MARKERS:
            end = text.find(_TEMPLATE_MARKERS[marker], i + 2)
            if end == -1:
                i += 2
            else:
                i = end + 2
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def _find_label_end(text: str, bracket_index: int) -> int:
    """Find the closing bracket matching an opening label bracket.

    Args:
        text: Markdown source segment.
        bracket_index: Index of the opening ``[``.

    Returns:
        Index of the matching ``]``, or -1 when unmatched.

    """
    depth = 0
    i = bracket_index
    n = len(text)
    while i < n:
        char = text[i]
        if char == "\\" and i + 1 < n and text[i + 1] in _ESCAPABLE:
            i += 2
            continue
        if char == "`":
            run_end = i
            while run_end < n and text[run_end] == "`":
                run_end += 1
            closing = _find_code_span_close(text, run_end, run_end - i)
            i = closing if closing is not None else run_end
            continue
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _find_code_span_close(text: str, start: int, run_length: int) -> int | None:
    """Find a closing backtick run of exactly ``run_length``.

    Args:
        text: Markdown source segment.
        start: Index just after the opening backtick run.
        run_length: Exact length of the opening run.

    Returns:
        Index just after the closing run, or None when unmatched or
        when a blank line intervenes.

    """
    i = start
    n = len(text)
    while i < n:
        char = text[i]
        if char == "\n":
            j = i + 1
            while j < n and text[j] in " \t\r":
                j += 1
            if j < n and text[j] == "\n":
                return None
            i += 1
            continue
        if char == "`":
            run_end = i
            while run_end < n and text[run_end] == "`":
                run_end += 1
            if run_end - i == run_length:
                return run_end
            i = run_end
            continue
        i += 1
    return None


def _skip_spnl(text: str, pos: int) -> int:
    """Skip spaces and at most one newline.

    Args:
        text: Markdown source segment.
        pos: Starting index.

    Returns:
        Index after the skipped separator whitespace.

    """
    i = pos
    n = len(text)
    while i < n and text[i] in " \t":
        i += 1
    if i < n and text[i] == "\n":
        i += 1
        while i < n and text[i] in " \t":
            i += 1
    return i


def _parse_title_token(token: str) -> str | None:
    """Validate that a full string is a single link title token.

    Args:
        token: Candidate title text including delimiters.

    Returns:
        The token unchanged when valid, otherwise None.

    """
    stripped = token.strip(" \t\r\n")
    if len(stripped) < 2:
        return None
    if stripped[0] == '"' and stripped[-1] == '"':
        return stripped
    if stripped[0] == "'" and stripped[-1] == "'":
        return stripped
    if stripped[0] == "(" and stripped[-1] == ")":
        return stripped
    return None


def _parse_link_destination_inner(inner: str) -> tuple[str, bool, str | None] | None:
    """Parse the inside of an inline link destination parenthesis.

    Args:
        inner: Text between ``(`` and its matching ``)``.

    Returns:
        A tuple of destination, angle-bracket flag, and optional raw
        title token, or None when the content is not a strict
        destination with an optional title.

    """
    stripped = inner.strip(" \t\r\n")
    if not stripped:
        return ("", False, None)
    if stripped.startswith("<"):
        j = 1
        found = -1
        while j < len(stripped):
            char = stripped[j]
            if char == "\\" and j + 1 < len(stripped) and stripped[j + 1] in _ESCAPABLE:
                j += 2
                continue
            if char == ">":
                found = j
                break
            if char == "<" or char == "\n":
                return None
            j += 1
        if found == -1:
            return None
        destination = stripped[1:found]
        rest = stripped[found + 1 :].strip(" \t\r\n")
        if not rest:
            return (destination, True, None)
        title = _parse_title_token(rest)
        if title is None:
            return None
        return (destination, True, title)
    whitespace_index = -1
    for index, char in enumerate(stripped):
        if char in " \t\r\n":
            whitespace_index = index
            break
    if whitespace_index == -1:
        return (stripped, False, None)
    destination = stripped[:whitespace_index]
    rest = stripped[whitespace_index:].strip(" \t\r\n")
    if not rest:
        return (destination, False, None)
    title = _parse_title_token(rest)
    if title is None:
        return None
    return (destination, False, title)


def _find_matching_paren(text: str, open_index: int) -> int:
    """Find the closing parenthesis matching an opening parenthesis.

    Args:
        text: Markdown source segment.
        open_index: Index of ``(``.

    Returns:
        Index of the matching ``)``, or -1 when unmatched.

    """
    depth = 0
    i = open_index
    n = len(text)
    while i < n:
        char = text[i]
        if char == "\\" and i + 1 < n and text[i + 1] in _ESCAPABLE:
            i += 2
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _parse_inline_link_at(text: str, index: int) -> tuple[int, str, str, bool, str | None, bool, bool] | None:
    """Parse an inline link or image starting at an index.

    Args:
        text: Markdown source segment.
        index: Index of ``[`` or of ``!`` preceding ``[``.

    Returns:
        A tuple of end index, label, destination, angle flag, title
        token, image flag, and forced-dangerous flag, or None when no
        inline link starts there.

    """
    is_image = text[index] == "!"
    bracket = index + 1 if is_image else index
    label_end = _find_label_end(text, bracket)
    if label_end == -1:
        return None
    open_paren = label_end + 1
    if open_paren >= len(text) or text[open_paren] != "(":
        return None
    close_paren = _find_matching_paren(text, open_paren)
    if close_paren == -1:
        return None
    label = text[bracket + 1 : label_end]
    inner = text[open_paren + 1 : close_paren]
    parsed = _parse_link_destination_inner(inner)
    if parsed is None:
        candidate = inner.strip(" \t\r\n")
        if candidate and _is_dangerous_url(candidate):
            return (close_paren + 1, label, candidate, False, None, is_image, True)
        return None
    destination, is_angle, title = parsed
    return (close_paren + 1, label, destination, is_angle, title, is_image, False)


def _parse_reference_def_at(text: str, index: int) -> tuple[int, str, str, bool, str | None] | None:
    """Parse a reference link definition starting at a bracket.

    Args:
        text: Markdown source segment.
        index: Index of ``[``.

    Returns:
        A tuple of end index before the line ending, label,
        destination, angle flag, and optional title token, or None
        when no definition starts there.

    """
    line_start = text.rfind("\n", 0, index) + 1
    prefix = text[line_start:index]
    if len(prefix) > 3 or prefix.strip(" \t") != "":
        return None
    label_end = _find_label_end(text, index)
    if label_end == -1:
        return None
    pos = label_end + 1
    if pos >= len(text) or text[pos] != ":":
        return None
    pos = _skip_spnl(text, pos + 1)
    n = len(text)
    if pos >= n:
        return None
    is_angle = False
    destination = ""
    if text[pos] == "<":
        j = pos + 1
        found = -1
        while j < n:
            char = text[j]
            if char == "\\" and j + 1 < n and text[j + 1] in _ESCAPABLE:
                j += 2
                continue
            if char == ">":
                found = j
                break
            if char == "<" or char == "\n":
                return None
            j += 1
        if found == -1:
            return None
        destination = text[pos + 1 : found]
        is_angle = True
        pos = found + 1
    else:
        start = pos
        while pos < n and text[pos] not in " \t\r\n":
            if text[pos] == "\\" and pos + 1 < n and text[pos + 1] in _ESCAPABLE:
                pos += 2
                continue
            pos += 1
        if pos == start:
            return None
        destination = text[start:pos]
    probe = pos
    while probe < n and text[probe] in " \t":
        probe += 1
    title: str | None = None
    if probe < n and text[probe] in "\"'(":
        closing = {'"': '"', "'": "'", "(": ")"}[text[probe]]
        j = probe + 1
        found = -1
        while j < n:
            char = text[j]
            if char == "\\" and j + 1 < n and text[j + 1] in _ESCAPABLE:
                j += 2
                continue
            if char == closing:
                found = j
                break
            if char == "\n":
                return None
            j += 1
        if found == -1:
            return None
        title = text[probe : found + 1]
        probe = found + 1
        while probe < n and text[probe] in " \t":
            probe += 1
    if probe < n and text[probe] not in "\r\n":
        return None
    label = text[index + 1 : label_end]
    if not label.strip():
        return None
    return (probe, label, destination, is_angle, title)


def _parse_autolink_at(text: str, index: int) -> tuple[int, str, str] | None:
    """Parse an autolink starting at a ``<``.

    Args:
        text: Markdown source segment.
        index: Index of ``<``.

    Returns:
        A tuple of end index, inner destination, and kind
        (``scheme`` or ``email``), or None when unmatched.

    """
    match = _SCHEME_AUTOLINK_RE.match(text, index)
    if match is not None:
        return (match.end(), match.group(1), "scheme")
    match = _EMAIL_AUTOLINK_RE.match(text, index)
    if match is not None:
        return (match.end(), match.group(1), "email")
    return None


def _parse_attrs(inner: str) -> list[tuple[str, str | None]]:
    """Parse attributes from the inside of an HTML opening tag.

    Args:
        inner: Tag content between the tag name and ``>`` with any
            self-closing slash removed.

    Returns:
        Ordered attribute name and value pairs; boolean attributes
        have a value of None.

    """
    attrs: list[tuple[str, str | None]] = []
    for match in _ATTR_RE.finditer(inner):
        name = match.group(1)
        if match.group(2) is not None:
            value: str | None = match.group(2)
        elif match.group(3) is not None:
            value = match.group(3)
        elif match.group(4) is not None:
            value = match.group(4)
        elif "=" in match.group(0):
            value = ""
        else:
            value = None
        attrs.append((name, value))
    return attrs


def _parse_tag_at(text: str, index: int) -> dict[str, Any] | None:
    """Parse an HTML tag-like construct at a ``<``.

    Args:
        text: Markdown source segment.
        index: Index of ``<``.

    Returns:
        A mapping describing the construct, or None when ``<`` does
        not start a tag-like construct.

    """
    n = len(text)
    if text.startswith("<!--", index):
        end = text.find("-->", index + 4)
        if end == -1:
            return {"kind": "incomplete", "end": index + 1}
        return {"kind": "comment", "end": end + 3}
    if text.startswith("<![CDATA[", index):
        end = text.find("]]>", index + 9)
        if end == -1:
            return {"kind": "incomplete", "end": index + 1}
        return {"kind": "cdata", "end": end + 3}
    if text.startswith("<!", index):
        if index + 2 < n and text[index + 2].isalpha():
            end = text.find(">", index + 2)
            if end == -1:
                return {"kind": "incomplete", "end": index + 1}
            return {"kind": "decl", "end": end + 1}
        return None
    if text.startswith("<?", index):
        end = text.find("?>", index + 2)
        if end == -1:
            return {"kind": "incomplete", "end": index + 1}
        return {"kind": "pi", "end": end + 2}
    if text.startswith("</", index):
        match = _CLOSE_TAG_RE.match(text, index)
        if match is None:
            return {"kind": "incomplete", "end": index + 1}
        return {"kind": "closing", "end": match.end(), "name": match.group(1).lower()}
    match = _TAG_NAME_RE.match(text, index)
    if match is None:
        return None
    name = match.group(1).lower()
    pos = match.end()
    quote: str | None = None
    j = pos
    while j < n:
        char = text[j]
        if quote is not None:
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == ">":
            break
        j += 1
    if j >= n:
        return {"kind": "incomplete", "end": index + 1}
    inner = text[pos:j]
    stripped = inner.rstrip()
    self_closing = stripped.endswith("/")
    inner_core = stripped[:-1] if self_closing else inner
    return {
        "kind": "opening",
        "end": j + 1,
        "name": name,
        "attrs": _parse_attrs(inner_core),
        "self_closing": self_closing,
    }


class _MarkdownSanitizer:
    """Stateful sanitizer tracking output chunks and open tags.

    Initializes with empty output chunks and an empty open-tag stack.
    """

    def __init__(self) -> None:
        self._chunks: list[str] = []
        self._stack: list[tuple[str, int]] = []

    def sanitize(self, source: str) -> str:
        """Sanitize a full Markdown source string.

        Args:
            source: Raw Markdown source.

        Returns:
            The sanitized Markdown source with any still-open allowed
            tags retroactively escaped.

        """
        self._process_source(source)
        for _name, chunk_index in self._stack:
            self._chunks[chunk_index] = _escape_raw_html(self._chunks[chunk_index])
        return "".join(self._chunks)

    def _emit(self, text: str) -> int:
        """Append an output chunk.

        Args:
            text: Chunk to append.

        Returns:
            Index of the new chunk.

        """
        self._chunks.append(text)
        return len(self._chunks) - 1

    def _process_source(self, source: str) -> None:
        """Process a source segmented into fenced code and prose regions.

        Args:
            source: Raw Markdown source.

        """
        lines = source.splitlines(keepends=True)
        prose_lines: list[str] = []

        def flush_prose() -> None:
            """Process buffered prose lines through inline segmentation."""
            if prose_lines:
                self._process_inline_segments("".join(prose_lines))
                prose_lines.clear()

        index = 0
        while index < len(lines):
            line = lines[index]
            stripped = line.rstrip("\r\n")
            fence_match = _FENCE_OPEN_RE.match(stripped)
            if fence_match is not None:
                fence = fence_match.group(1)
                info = fence_match.group(2)
                if not (fence[0] == "`" and "`" in info):
                    flush_prose()
                    code_lines = [line]
                    index += 1
                    while index < len(lines):
                        current = lines[index]
                        code_lines.append(current)
                        index += 1
                        close_match = _FENCE_CLOSE_RE.match(current.rstrip("\r\n"))
                        if (
                            close_match is not None
                            and close_match.group(1)[0] == fence[0]
                            and len(close_match.group(1)) >= len(fence)
                        ):
                            break
                    self._emit("".join(code_lines))
                    continue
            prose_lines.append(line)
            index += 1
        flush_prose()

    def _process_inline_segments(self, text: str) -> None:
        """Split inline code spans from prose and process each part.

        Args:
            text: A prose region without fenced blocks.

        """
        n = len(text)
        i = 0
        prose_start = 0
        while i < n:
            char = text[i]
            if char == "\\" and i + 1 < n and text[i + 1] in _ESCAPABLE:
                i += 2
                continue
            if char == "[" or (char == "!" and i + 1 < n and text[i + 1] == "["):
                link = _parse_inline_link_at(text, i)
                if link is not None:
                    if i > prose_start:
                        self._process_prose(text[prose_start:i])
                    end = self._emit_link(text, link, lambda: None)
                    i = end
                    prose_start = i
                    continue
            if char == "`":
                run_end = i
                while run_end < n and text[run_end] == "`":
                    run_end += 1
                closing = _find_code_span_close(text, run_end, run_end - i)
                if closing is not None:
                    if i > prose_start:
                        self._process_prose(text[prose_start:i])
                    self._emit(text[i:closing])
                    i = closing
                    prose_start = i
                else:
                    i = run_end
                continue
            i += 1
        if n > prose_start:
            self._process_prose(text[prose_start:n])

    def _process_prose(self, text: str) -> None:
        """Sanitize one prose segment.

        Args:
            text: Prose segment without code spans or fences.

        """
        text = _decode_template_entities(text)
        n = len(text)
        i = 0
        buf: list[str] = []

        def flush() -> None:
            """Emit buffered plain text as one chunk."""
            if buf:
                self._emit("".join(buf))
                buf.clear()

        while i < n:
            char = text[i]
            if char == "\\" and i + 1 < n and text[i + 1] in _ESCAPABLE:
                if i + 2 < n and text[i + 1 : i + 3] in _TEMPLATE_MARKERS:
                    i += 1
                    continue
                buf.append(text[i : i + 2])
                i += 2
                continue
            if char == "{" and i + 1 < n and text[i + 1] in "{%#":
                marker = text[i : i + 2]
                closer = _TEMPLATE_MARKERS[marker]
                end = text.find(closer, i + 2)
                flush()
                if end != -1:
                    i = end + 2
                else:
                    i += 2
                continue
            if char == "<":
                i = self._process_angle(text, i, buf, flush)
                continue
            if char == "[":
                reference = _parse_reference_def_at(text, i)
                if reference is not None:
                    flush()
                    ref_end, label, destination, is_angle, title = reference
                    if _is_dangerous_url(destination):
                        destination_part = "<>"
                    else:
                        encoded = _encode_braces(destination)
                        destination_part = "<" + encoded + ">" if is_angle else encoded
                    emitted = "[" + _remove_template_spans(label) + "]: " + destination_part
                    if title is not None:
                        emitted += " " + _remove_template_spans(title)
                    self._emit(emitted)
                    i = ref_end
                    continue
                link = _parse_inline_link_at(text, i)
                if link is not None:
                    i = self._emit_link(text, link, flush)
                    continue
                buf.append(char)
                i += 1
                continue
            if char == "!" and i + 1 < n and text[i + 1] == "[":
                link = _parse_inline_link_at(text, i)
                if link is not None:
                    i = self._emit_link(text, link, flush)
                    continue
                buf.append(char)
                i += 1
                continue
            buf.append(char)
            i += 1
        flush()

    def _emit_link(self, text: str, link: tuple[int, str, str, bool, str | None, bool, bool], flush: Any) -> int:
        """Emit a parsed inline link or image.

        Args:
            text: Prose segment containing the link.
            link: Parsed link tuple from ``_parse_inline_link_at``.
            flush: Callable flushing buffered plain text.

        Returns:
            Index just after the link in ``text``.

        """
        del text
        end, label, destination, is_angle, title, is_image, forced = link
        flush()
        if forced or _is_dangerous_url(destination):
            self._process_inline_segments(label)
            return end
        self._emit("![" if is_image else "[")
        self._process_inline_segments(label)
        encoded = _encode_braces(destination)
        destination_part = "<" + encoded + ">" if is_angle else encoded
        suffix = "](" + destination_part
        if title is not None:
            suffix += " " + _remove_template_spans(title)
        suffix += ")"
        self._emit(suffix)
        return end

    def _process_angle(self, text: str, index: int, buf: list[str], flush: Any) -> int:
        """Process an autolink or raw HTML tag at a ``<``.

        Args:
            text: Prose segment.
            index: Index of ``<``.
            buf: Buffered plain text accumulator.
            flush: Callable flushing buffered plain text.

        Returns:
            Index just after the processed construct.

        """
        autolink = _parse_autolink_at(text, index)
        if autolink is not None:
            end, inner, kind = autolink
            flush()
            if kind == "scheme" and _is_dangerous_url(inner):
                self._emit(_escape_raw_html(_remove_template_spans(text[index:end])))
            elif kind == "scheme":
                self._emit("<" + _encode_braces(inner) + ">")
            else:
                self._emit(text[index:end])
            return end
        tag = _parse_tag_at(text, index)
        if tag is None or tag["kind"] == "incomplete":
            buf.append("&lt;")
            return index + 1
        end = int(tag["end"])
        raw = text[index:end]
        kind = str(tag["kind"])
        if kind in ("comment", "decl", "pi", "cdata"):
            flush()
            self._emit(_escape_raw_html(_remove_template_spans(raw)))
            return end
        if kind == "closing":
            name = str(tag["name"])
            flush()
            if name in REJECTED_TAGS:
                return end
            if name not in _ALLOWED_TAGS or "-" in name:
                self._emit(_escape_raw_html(_remove_template_spans(raw)))
                return end
            if self._stack and self._stack[-1][0] == name:
                self._stack.pop()
                self._emit(raw)
            else:
                self._emit(_escape_raw_html(_remove_template_spans(raw)))
            return end
        name = str(tag["name"])
        if name in REJECTED_TAGS:
            flush()
            if bool(tag["self_closing"]):
                return end
            closing_re = re.compile(r"</" + re.escape(name) + r"\s*>", re.IGNORECASE)
            closing_match = closing_re.search(text, end)
            if closing_match is not None:
                return closing_match.end()
            return end
        flush()
        if name not in _ALLOWED_TAGS or "-" in name:
            self._emit(_escape_raw_html(_remove_template_spans(raw)))
            return end
        rebuilt = self._rebuild_opening_tag(name, list(tag["attrs"]), bool(tag["self_closing"]))
        chunk_index = self._emit(rebuilt)
        if not bool(tag["self_closing"]) and name not in VOID_ELEMENTS:
            self._stack.append((name, chunk_index))
        return end

    def _rebuild_opening_tag(self, name: str, attrs: list[tuple[str, str | None]], self_closing: bool) -> str:
        """Rebuild an allowed opening tag with safe attributes only.

        Args:
            name: Lowercased tag name.
            attrs: Parsed attribute pairs.
            self_closing: Whether the tag was self-closing.

        Returns:
            The rebuilt tag markup.

        """
        parts = ["<", name]
        for attr_name, attr_value in attrs:
            lower = attr_name.lower()
            if lower.startswith("on") or lower.startswith("@") or ":" in lower or lower == "srcdoc":
                continue
            if lower in _URL_ATTRS and attr_value is not None:
                if lower == "srcset":
                    candidates = [
                        _SRCSET_DESCRIPTOR_RE.sub("", part.strip()) for part in attr_value.split(",") if part.strip()
                    ]
                    if any(_is_dangerous_url(candidate) for candidate in candidates):
                        continue
                elif _is_dangerous_url(attr_value):
                    continue
            if lower == "style" and attr_value is not None:
                normalized = _normalize_for_check(attr_value)
                if (
                    "javascript:" in normalized
                    or "vbscript:" in normalized
                    or "data:" in normalized
                    or "expression(" in normalized
                ):
                    continue
            if attr_value is None:
                parts.append(" " + attr_name)
            else:
                clean_value = _remove_template_spans(html.unescape(attr_value))
                parts.append(" " + attr_name + '="' + html.escape(clean_value, quote=True) + '"')
        parts.append("/>" if self_closing else ">")
        return "".join(parts)


def sanitize_markdown_source(source: str) -> str:
    """Pre-sanitize Markdown source outside code spans and fences.

    Fenced code blocks and inline code spans are preserved verbatim.
    In prose, rejected tags are stripped, dangerous link destinations
    and attributes are dropped, raw HTML tags are attribute-sanitized
    or escaped, and template syntax is neutralized.

    Args:
        source: Raw Markdown source.

    Returns:
        Sanitized Markdown source safe to pass to
        ``webcompy.template.render_markdown``.

    """
    if not source:
        return ""
    current = source
    for _ in range(_MAX_SANITIZE_PASSES):
        next_value = _MarkdownSanitizer().sanitize(current)
        if next_value == current:
            return current
        current = next_value
    return _escape_raw_html(_remove_template_spans(current))
