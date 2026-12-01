"""String-based syntax highlighting of code via the lexer registry."""

from __future__ import annotations

import html as html_module
from collections import OrderedDict
from collections.abc import Sequence
from typing import TYPE_CHECKING

from webcompy.elements.types._element import Element
from webcompy.elements.types._static import _StaticChildrenSpec, next_static_spec_id
from webcompy.ui.code_block._compatibility import PYGMENTS_SHORT_CLASS
from webcompy.ui.code_block._tokens import Token, TokenType
from webcompy.ui.code_block.lexers._registry import LexerNotFoundError, get_lexer, get_registry_generation

if TYPE_CHECKING:
    from webcompy.elements.typealias._element_property import ElementChildren

_TOKEN_CACHE_MAX_SIZE: int = 512
_TOKEN_CACHE_MAX_CODE_CHARS: int = 65_536
_token_cache: OrderedDict[tuple[int, str, str], tuple[Token, ...]] = OrderedDict()
_static_token_spec_cache: OrderedDict[tuple[int, str, str], _StaticChildrenSpec] = OrderedDict()
_SPAN_TAGS: frozenset[str] = frozenset({"span"})

_TOKEN_SPAN_CLASSES: dict[TokenType, str] = {
    token_type: (
        f"tok-{token_type} {PYGMENTS_SHORT_CLASS[token_type]}"
        if PYGMENTS_SHORT_CLASS.get(token_type)
        else f"tok-{token_type}"
    )
    for token_type in TokenType
}


def highlight(code: str, lang: str) -> str:
    """Highlight source code as an HTML string of token spans.

    Escapes HTML special characters in token text. When the language is
    unknown or the lexer yields no tokens, emits a single
    ``<span class="tok-ident">`` containing the escaped code.

    Args:
        code: Source code to highlight.
        lang: Language name, alias, or file extension for lexer lookup.

    Returns:
        A string of ``<span class="...">`` token spans.

    """
    return _render_tokens(_tokenize_with_fallback(code, lang))


def _token_span_classes(token_type: TokenType) -> str:
    cached = _TOKEN_SPAN_CLASSES.get(token_type)
    if cached is not None:
        return cached
    semantic_class = f"tok-{token_type}"
    pygments_class = PYGMENTS_SHORT_CLASS.get(token_type, "")
    if pygments_class:
        return f"{semantic_class} {pygments_class}"
    return semantic_class


def _tokenize_with_fallback(code: str, lang: str) -> tuple[Token, ...]:
    if not code:
        return ()
    use_cache = len(code) <= _TOKEN_CACHE_MAX_CODE_CHARS
    cache_key: tuple[int, str, str] | None = None
    if use_cache:
        cache_key = (get_registry_generation(), lang, code)
        cached = _token_cache.get(cache_key)
        if cached is not None:
            _token_cache.move_to_end(cache_key)
            return cached
    try:
        lexer = get_lexer(lang)
    except LexerNotFoundError:
        result: tuple[Token, ...] = (Token(TokenType.IDENTIFIER, code),)
    else:
        tokens = tuple(lexer.tokenize(code))
        result = tokens if tokens else (Token(TokenType.IDENTIFIER, code),)
    if cache_key is not None:
        _token_cache[cache_key] = result
        if len(_token_cache) > _TOKEN_CACHE_MAX_SIZE:
            _token_cache.popitem(last=False)
    return result


def _render_tokens(tokens: Sequence[Token]) -> str:
    out: list[str] = []
    for token in tokens:
        out.append(_render_token(token))
    return "".join(out)


def _render_token(token: Token) -> str:
    escaped = html_module.escape(token.value)
    return f'<span class="{_token_span_classes(token.type)}">{escaped}</span>'


def _build_static_token_spec(tokens: tuple[Token, ...]) -> _StaticChildrenSpec:
    chunks: list[str] = []
    pending_close = ""
    plain_parts: list[str] = []
    for token in tokens:
        cls = _token_span_classes(token.type)
        escaped = html_module.escape(token.value)
        chunks.append(f'{pending_close}<span class="{cls}"')
        pending_close = f">{escaped}</span>"
        plain_parts.append(token.value)
    chunks.append(pending_close)
    chunk_tuple = tuple(chunks)
    html_unscoped = "".join(chunk_tuple)

    def _scoped_factory(cid: str, pieces: tuple[str, ...] = chunk_tuple) -> str:
        return f' webcompy-cid-{cid}=""'.join(pieces)

    def _materialize(toks: tuple[Token, ...] = tokens) -> list[ElementChildren]:
        return [Element("span", {"class": _token_span_classes(t.type)}, {}, None, [t.value]) for t in toks]

    return _StaticChildrenSpec(
        spec_id=next_static_spec_id(),
        html_unscoped=html_unscoped,
        html_scoped_factory=_scoped_factory,
        single_text=None,
        plain_text="".join(plain_parts),
        subtree_tags=_SPAN_TAGS,
        materialize_children=_materialize,
    )


def _get_static_token_spec(code: str, lang: str) -> _StaticChildrenSpec | None:
    if not code:
        return None
    use_cache = len(code) <= _TOKEN_CACHE_MAX_CODE_CHARS
    cache_key: tuple[int, str, str] | None = None
    if use_cache:
        cache_key = (get_registry_generation(), lang, code)
        cached = _static_token_spec_cache.get(cache_key)
        if cached is not None:
            _static_token_spec_cache.move_to_end(cache_key)
            return cached
    tokens = _tokenize_with_fallback(code, lang)
    if not tokens:
        return None
    spec = _build_static_token_spec(tokens)
    if cache_key is not None:
        _static_token_spec_cache[cache_key] = spec
        if len(_static_token_spec_cache) > _TOKEN_CACHE_MAX_SIZE:
            _static_token_spec_cache.popitem(last=False)
    return spec
