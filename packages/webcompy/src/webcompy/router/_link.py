"""``RouterLink`` anchor element for client-side navigation."""

from __future__ import annotations

import logging
import urllib.parse
from inspect import iscoroutine, iscoroutinefunction
from typing import (
    Any,
    Generic,
    TypeAlias,
    TypeVar,
    cast,
)

from webcompy.aio import resolve_async
from webcompy.di import inject
from webcompy.di._exceptions import InjectionError
from webcompy.di._keys import _ROUTER_KEY
from webcompy.elements._dom_objs import DOMEvent
from webcompy.elements._dsl import ClassValue
from webcompy.elements.typealias._element_property import (
    AttrValue,
    ElementChildren,
    EventHandler,
)
from webcompy.elements.types._element import Element
from webcompy.router._pages import WebComPyRouterException
from webcompy.signal import Computed, SignalBase, computed_property

ParamsType = TypeVar("ParamsType")
QueryParamsType = TypeVar("QueryParamsType")
PathParamsType = TypeVar("PathParamsType")


class TypedRouterLink(Generic[ParamsType, QueryParamsType, PathParamsType], Element):
    """Anchor element performing client-side navigation through the DI ``Router``.

    Args:
        to: Destination route path string or reactive path signal.
        text: Optional list of text strings or reactive signals rendered inside
            the anchor. Omit when providing children via ``[...]`` subscripting.
        params: Optional reactive route params mapping.
        query: Optional reactive query params mapping.
        path_params: Optional reactive path interpolation params mapping.
        attrs: Optional extra HTML attributes applied to the ``<a>`` element.
        active_class: Optional class name or signal applied when the route
            matches.
        cls: Optional rich ``ClassValue`` classes composed ahead of
            ``active_class``.
        exact: When ``True``, require an exact path match for active state.
        on_click: Optional click callback invoked after preventing default
            anchor navigation and before router navigation.
        _children_override: Pre-flattened child nodes supplied via subscript
            syntax.
        _from_subscript: Whether this instance was created via ``[...]``
            subscripting.

    Raises:
        WebComPyRouterException: If no ``Router`` instance is provided via DI.
        TypeError: If ``on_click`` is neither ``None`` nor callable.

    """

    _query: SignalBase[dict[str, str]] | None
    _params: SignalBase[dict[str, Any]] | None
    _path_params: SignalBase[dict[str, str]] | None
    _active_class: str | SignalBase[str] | None
    _exact: bool
    _user_on_click: EventHandler | None
    _class_attr: Computed[str | bool] | None
    _aria_current_attr: Computed[str | bool] | None

    def __init__(
        self,
        *,
        to: str | SignalBase[str],
        text: list[str | SignalBase[Any]] | None = None,
        params: SignalBase[ParamsType] | None = None,
        query: SignalBase[QueryParamsType] | None = None,
        path_params: SignalBase[PathParamsType] | None = None,
        attrs: dict[str, AttrValue] | None = None,
        active_class: str | SignalBase[str] | None = None,
        cls: ClassValue = None,
        exact: bool = False,
        on_click: EventHandler | None = None,
        _children_override: list[ElementChildren] | None = None,
        _from_subscript: bool = False,
    ) -> None:
        if on_click is not None and not callable(on_click):
            raise TypeError(f"Event handler 'on_click' must be callable, got {type(on_click).__name__}")
        if cls is not None and attrs is not None and "class" in attrs:
            raise TypeError("RouterLink cls cannot be combined with attrs['class']")
        try:
            router = inject(_ROUTER_KEY)
        except InjectionError:
            raise WebComPyRouterException("'Router' instance is not provided via DI.") from None
        self._given_attrs = attrs
        self._to = to
        self._query = cast("SignalBase[dict[str, str]]", query) if query is not None else None
        self._params = cast("SignalBase[dict[str, Any]]", params) if params is not None else None
        self._path_params = cast("SignalBase[dict[str, str]]", path_params) if path_params is not None else None
        self._has_explicit_text = bool(text)
        self._has_subscript_children = _from_subscript
        if _children_override is not None:
            self._text: list[ElementChildren] = list(_children_override)
        elif text is not None:
            self._text = cast("list[ElementChildren]", list(text))
        else:
            self._text = []
        self._router = router
        self._given_cls = cls
        self._cls_static: str | None = None
        self._cls_eval: Any = None
        self._class_logic_initialized = False
        self._active_class = active_class
        self._exact = exact
        self._user_on_click = on_click
        self._class_attr = None
        self._aria_current_attr = None
        self._reactive_attrs_initialized = False
        super().__init__(
            "a",
            attrs={},
            events={
                "click": self._on_click,
                "mouseenter": self._on_preload_trigger,
                "focus": self._on_preload_trigger,
            },
            children=self._generate_children(),
        )

    def _ensure_reactive_attrs(self) -> None:
        if self._reactive_attrs_initialized:
            return
        self._reactive_attrs_initialized = True
        self._attrs = self._generate_attrs()

    def _get_processed_attrs(self):
        self._ensure_reactive_attrs()
        return super()._get_processed_attrs()

    def _bind_node_interactions(self, node) -> None:
        self._ensure_reactive_attrs()
        super()._bind_node_interactions(node)
        if isinstance(self._to, SignalBase):
            self._add_callback_node(self._to.on_after_updating(self._refresh))

    def __getitem__(self, children: Any) -> TypedRouterLink[ParamsType, QueryParamsType, PathParamsType]:
        """Return a new ``TypedRouterLink`` carrying the supplied subscript children.

        Args:
            children: Single child or tuple of children passed in ``[...]``.

        Returns:
            A new ``TypedRouterLink`` containing the flattened children.

        Raises:
            WebComPyRouterException: If non-empty ``text=`` was already
                supplied or if this link already has subscript children.

        """
        from webcompy.elements._dsl import _flatten_children

        if self._has_explicit_text:
            raise WebComPyRouterException("RouterLink cannot combine non-empty text= with subscript children '[...]'")
        if self._has_subscript_children:
            raise WebComPyRouterException("RouterLink already has subscript children")
        flat = _flatten_children(children)
        return TypedRouterLink(
            to=self._to,
            text=None,
            params=cast("SignalBase[ParamsType] | None", self._params),
            query=cast("SignalBase[QueryParamsType] | None", self._query),
            path_params=cast("SignalBase[PathParamsType] | None", self._path_params),
            attrs=dict(self._given_attrs) if self._given_attrs else None,
            active_class=self._active_class,
            cls=self._given_cls,
            exact=self._exact,
            on_click=self._user_on_click,
            _children_override=flat,
            _from_subscript=True,
        )

    async def _refresh(self, *_: Any):
        self._attrs = self._generate_attrs()
        self._event_handlers = {
            "click": self._on_click,
            "mouseenter": self._on_preload_trigger,
            "focus": self._on_preload_trigger,
        }
        if not self._has_subscript_children:
            self._init_children(self._generate_children())
        await self._render()

    def _generate_children(self) -> list[ElementChildren]:
        return self._text

    def _route_event_error(self, err: Exception) -> None:
        from webcompy.elements.types._error_boundary import route_error_sync

        route_error_sync(self, err, is_event_error=True)

    def _on_click(self, ev: DOMEvent) -> None:
        ev.preventDefault()
        if self._user_on_click is not None:
            if iscoroutinefunction(self._user_on_click):
                resolve_async(self._user_on_click(ev), on_error=self._route_event_error)
            else:
                result = self._user_on_click(ev)
                if iscoroutine(result):
                    resolve_async(result, on_error=self._route_event_error)
        if self._query is not None:
            if not isinstance(self._query, SignalBase) or not isinstance(self._query.value, dict):
                raise WebComPyRouterException("Argument 'query' of RouterLink must be Signal Object of Dict.")
            if any(not isinstance(k, str) for k in self._query.value):
                raise WebComPyRouterException("Keys of Argument 'query' of RouterLink must be str.")
            if any(not isinstance(v, str) for v in self._query.value.values()):
                raise WebComPyRouterException("Values of Argument 'query' of RouterLink must be str.")
        if self._params is not None:
            if not isinstance(self._params, SignalBase) or not isinstance(self._params.value, dict):
                raise WebComPyRouterException("Argument 'params' of RouterLink must be Signal Object of Dict.")
            if any(not isinstance(k, str) for k in self._params.value):
                raise WebComPyRouterException("Keys of Argument 'params' of RouterLink must be str.")
        href = self._href.value if isinstance(self._href, SignalBase) else self._href
        params = None if self._params is None else dict(self._params.value.items())
        self._router.__set_path__(href, params)

    def _on_preload_trigger(self, _ev: Any = None) -> None:
        try:
            path = self._target_path()
        except (KeyError, IndexError, ValueError):
            to_path = self._to.value if isinstance(self._to, SignalBase) else self._to
            path = to_path.split("?", 1)[0].split("#", 1)[0]
        self._router.preload_route(path)

    _on_mouseenter = _on_preload_trigger

    def _target_path(self) -> str:
        to = self._to.value if isinstance(self._to, SignalBase) else self._to
        if self._path_params is not None:
            to = to.format(**self._path_params.value)
        to = to.split("?", 1)[0].split("#", 1)[0]
        stripped = to.strip("/")
        return f"/{stripped}" if stripped else "/"

    def _is_active(self) -> bool:
        match = self._router.current_match.value
        if match is None:
            return False
        target = self._target_path()
        current = "/" + match.path.strip("/")
        if target == "/":
            return current == "/"
        if self._exact:
            return current == target
        return current == target or current.startswith(target + "/")

    def _compute_class_attr(self) -> str | bool:
        tokens: dict[str, None] = {}

        def _add_tokens(value: str) -> None:
            for token in value.split():
                tokens[token] = None

        if self._given_cls is not None:
            cls_value = self._cls_eval() if self._cls_eval is not None else self._cls_static
            if isinstance(cls_value, str) and cls_value:
                _add_tokens(cls_value)
        else:
            user_class: AttrValue | None = (self._given_attrs or {}).get("class")
            base = user_class.value if isinstance(user_class, SignalBase) else user_class
            if isinstance(base, str):
                base_str = base
            elif base is None or isinstance(base, bool):
                base_str = ""
            else:
                if not isinstance(base, int):
                    logging.warning("Argument 'class' of RouterLink has an unsupported type; converting to string.")
                base_str = str(base)
            if base_str:
                _add_tokens(base_str)
        if self._active_class is not None and self._is_active():
            ac = self._active_class
            ac_str = (ac.value if isinstance(ac, SignalBase) else ac) or ""
            if ac_str:
                _add_tokens(str(ac_str))
        return " ".join(tokens) if tokens else False

    def _compute_aria_current_attr(self) -> str | bool:
        return "page" if self._is_active() else False

    def _ensure_class_source(self) -> None:
        if self._class_logic_initialized:
            return
        self._class_logic_initialized = True
        if self._given_cls is None:
            return
        from webcompy.css._collector import _record_css_refs
        from webcompy.elements._dsl import _compile_cls_evaluator
        from webcompy.signal._computed import _claim_owned_computed

        static_cls, cls_eval, refs, inner_owned = _compile_cls_evaluator(self._given_cls)
        if refs:
            _record_css_refs(refs)
        for idx, owned in enumerate(inner_owned):
            _claim_owned_computed(self, f"__cls_inner_owned_{idx}", owned)
        self._cls_static = static_cls
        self._cls_eval = cls_eval

    def _generate_attrs(self) -> dict[str, AttrValue]:
        attrs = self._given_attrs if self._given_attrs else {}
        self._ensure_class_source()
        needs_class_computed = self._active_class is not None or self._cls_eval is not None
        if needs_class_computed and self._class_attr is None:
            self._class_attr = Computed(self._compute_class_attr)
            self.__set_signal_member__("_class_attr", self._class_attr)
        if self._active_class is not None and self._aria_current_attr is None:
            self._aria_current_attr = Computed(self._compute_aria_current_attr)
            self.__set_signal_member__("_aria_current_attr", self._aria_current_attr)
        out: dict[str, AttrValue] = {
            k: v
            for k, v in attrs.items()
            if not k.startswith("@")
            and not ((self._class_attr is not None or self._given_cls is not None) and k == "class")
        }
        out["href"] = self._href
        out["webcompy-routerlink"] = True
        if self._aria_current_attr is not None:
            out["aria-current"] = self._aria_current_attr
        if self._class_attr is not None:
            out["class"] = self._class_attr
        elif self._given_cls is not None and self._cls_static:
            out["class"] = self._cls_static
        return out

    @computed_property
    def _href(self) -> str:
        to = self._to.value if isinstance(self._to, SignalBase) else self._to
        if self._path_params is not None:
            to = to.format(**self._path_params.value)
        path_encoded = "/".join(map(urllib.parse.quote, to.strip("/").split("/")))
        to = f"/{path_encoded}/" if path_encoded else "/"
        query_encoded = urllib.parse.urlencode(self._query.value if self._query else {})
        query = "?" + query_encoded if query_encoded else ""
        if self._router.__mode__ == "hash":
            return "#" + to + query
        elif self._router.__base_url__:
            return "/" + self._router.__base_url__ + to + query
        else:
            return to + query


RouterLink: TypeAlias = TypedRouterLink[dict[str, Any], dict[str, str], dict[str, str]]
"""Type alias of ``TypedRouterLink`` with untyped parameter dicts."""
