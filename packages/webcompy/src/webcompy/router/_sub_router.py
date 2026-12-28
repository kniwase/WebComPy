"""Sub-router, shared route collector, and path-derived custom element naming."""

from __future__ import annotations

from collections.abc import Callable, Coroutine, Sequence
from re import compile as re_compile
from typing import TYPE_CHECKING, Any, Literal, Protocol, TypeAlias, TypeVar, cast, overload

from webcompy.components._generator import (
    _VALID_DISPLAY_VALUES,
    ComponentDisplay,
    ComponentGenerator,
    FuncComponentDef,
    _is_component_display,
    _validate_custom_element_name,
)
from webcompy.components._libs import ComponentContext, ComponentTemplateResult
from webcompy.router._context import TypedRouterContext
from webcompy.router._lazy import LazyComponentGenerator, lazy
from webcompy.router._pages import RouterPage, WebComPyRouterException
from webcompy.utils._casing import pascal_to_kebab

if TYPE_CHECKING:
    from webcompy.elements._dsl import ClassValue

RouterContextT = TypeVar("RouterContextT", bound=TypedRouterContext[Any, Any, Any])
RoutedComponentDef: TypeAlias = (
    Callable[[ComponentContext[TypedRouterContext[Any, Any, Any]]], ComponentTemplateResult]
    | Callable[[ComponentContext[TypedRouterContext[Any, Any, Any]]], Coroutine[Any, Any, ComponentTemplateResult]]
)

_NON_TAG_CHARS_RE = re_compile(r"[^a-z0-9._-]+")
_MULTI_HYPHEN_RE = re_compile(r"-+")


class _RouteDecorator(Protocol):
    @overload
    def __call__(self, component: ComponentGenerator[RouterContextT]) -> ComponentGenerator[RouterContextT]: ...

    @overload
    def __call__(self, component: RoutedComponentDef) -> ComponentGenerator[TypedRouterContext[Any, Any, Any]]: ...


def _join_paths(prefix: str, path: str) -> str:
    left = prefix.strip("/")
    right = path.strip("/")
    if not left and not right:
        return "/"
    if not left:
        return f"/{right}"
    if not right:
        return f"/{left}"
    return f"/{left}/{right}"


def _derive_custom_element_name(path: str, *, suffix: Literal["page", "layout"] = "page") -> str:
    raw = path.strip().strip("/")
    if not raw:
        tag = "home-page" if suffix == "page" else "root-layout"
        _validate_custom_element_name(tag)
        return tag

    cleaned = raw.replace("{", "").replace("}", "").replace("/", "-").replace("_", "-")
    kebab = pascal_to_kebab(cleaned)
    kebab = _NON_TAG_CHARS_RE.sub("-", kebab)
    kebab = _MULTI_HYPHEN_RE.sub("-", kebab).strip("-.")
    if not kebab:
        tag = "home-page" if suffix == "page" else "root-layout"
    elif not kebab[0].isalpha():
        tag = f"{suffix}-{kebab}"
    else:
        tag = f"{kebab}-{suffix}"
    _validate_custom_element_name(tag)
    return tag


def _validate_page_fields(
    path: str,
    *,
    resources: Sequence[str] | None = None,
    prerender: bool | None = None,
    check_prerender: bool = False,
) -> None:
    if resources is not None:
        if isinstance(resources, (str, bytes)) or not isinstance(resources, Sequence):
            raise WebComPyRouterException(
                f"RouterPage 'resources' for path {path!r} must be a sequence of resource paths"
            )
        for item in resources:
            if not isinstance(item, str):
                raise WebComPyRouterException(f"RouterPage 'resources' items for path {path!r} must be strings")

    if (check_prerender or prerender is not None) and not isinstance(prerender, bool):
        raise WebComPyRouterException(
            f"RouterPage 'prerender' for path {path!r} must be a bool, got {type(prerender).__name__}"
        )


def _validate_page_tree(pages: Sequence[RouterPage]) -> None:
    for page in pages:
        _validate_page_fields(
            page["path"],
            resources=page.get("resources"),
            prerender=page.get("prerender"),
            check_prerender="prerender" in page,
        )
        children = page.get("children")
        if children:
            _validate_page_tree(children)


def _resolve_route_component(
    component: ComponentGenerator[Any] | RoutedComponentDef,
    *,
    derived_tag: str,
    custom_element_name: str | None = None,
    display: ComponentDisplay | None = None,
    cls: ClassValue = None,
) -> ComponentGenerator[Any]:
    if isinstance(component, ComponentGenerator):
        if custom_element_name is not None or display is not None or cls is not None:
            raise WebComPyRouterException(
                "Cannot specify 'custom_element_name', 'display', or 'cls' for an already-decorated ComponentGenerator."
            )
        return component

    tag = custom_element_name if custom_element_name is not None else derived_tag
    _validate_custom_element_name(tag)
    if display is not None and (not isinstance(display, str) or not _is_component_display(display)):
        valid = ", ".join(sorted(_VALID_DISPLAY_VALUES))
        raise WebComPyRouterException(f"Invalid display value: {display!r}. Valid values: {valid}")
    if getattr(component, "__webcompy_component_definition__", False):
        raise WebComPyRouterException(
            f"'{getattr(component, '__name__', component)}' is already a component definition "
            "and cannot be decorated again."
        )
    cast("Any", component).__webcompy_component_definition__ = True
    return ComponentGenerator(
        tag,
        cast("FuncComponentDef[Any]", component),
        custom_element_name=tag,
        display=display,
        cls=cls,
    )


def _collect_route_components(
    pages: Sequence[RouterPage],
    extra: Sequence[ComponentGenerator[Any]] = (),
) -> dict[str, ComponentGenerator[Any]]:
    collected: dict[str, ComponentGenerator[Any]] = {}

    def _record(comp: Any) -> None:
        if isinstance(comp, ComponentGenerator) and not isinstance(comp, LazyComponentGenerator):
            tag = getattr(comp, "_custom_element_name", None)
            if isinstance(tag, str):
                existing = collected.get(tag)
                if existing is not None and existing is not comp:
                    raise WebComPyRouterException(
                        f"Duplicate custom element name {tag!r} across distinct route components. "
                        'Pass an explicit custom_element_name="..." to disambiguate.'
                    )
                collected[tag] = comp

    for extra_comp in extra:
        _record(extra_comp)
    for page in pages:
        _record(page["component"])
        children = page.get("children")
        if children:
            child_collected = _collect_route_components(children)
            for tag, child_comp in child_collected.items():
                existing = collected.get(tag)
                if existing is not None and existing is not child_comp:
                    raise WebComPyRouterException(
                        f"Duplicate custom element name {tag!r} across distinct route components. "
                        'Pass an explicit custom_element_name="..." to disambiguate.'
                    )
                collected[tag] = child_comp
    return collected


def _assert_no_tag_collision(
    existing_pages: Sequence[RouterPage],
    new_pages: Sequence[RouterPage],
    *,
    extra_existing: Sequence[ComponentGenerator[Any]] = (),
) -> None:
    existing = _collect_route_components(existing_pages, extra_existing)
    incoming = _collect_route_components(new_pages)
    for tag, comp in incoming.items():
        prev = existing.get(tag)
        if prev is not None and prev is not comp:
            raise WebComPyRouterException(
                f"Duplicate custom element name {tag!r} across distinct route components. "
                'Pass an explicit custom_element_name="..." to disambiguate.'
            )


def _check_candidate_tag_collision(
    component: ComponentGenerator[Any] | RoutedComponentDef,
    *,
    derived_tag: str,
    custom_element_name: str | None = None,
    existing_pages: Sequence[RouterPage],
    extra_existing: Sequence[ComponentGenerator[Any]] = (),
) -> None:
    existing = _collect_route_components(existing_pages, extra_existing)
    if isinstance(component, ComponentGenerator):
        if isinstance(component, LazyComponentGenerator):
            return
        tag = getattr(component, "_custom_element_name", None)
        if not isinstance(tag, str):
            return
        prev = existing.get(tag)
        if prev is not None and prev is not component:
            raise WebComPyRouterException(
                f"Duplicate custom element name {tag!r} across distinct route components. "
                'Pass an explicit custom_element_name="..." to disambiguate.'
            )
        return

    tag = custom_element_name if custom_element_name is not None else derived_tag
    if tag in existing:
        raise WebComPyRouterException(
            f"Duplicate custom element name {tag!r} across distinct route components. "
            'Pass an explicit custom_element_name="..." to disambiguate.'
        )


def _merge_meta(parent_meta: Any, child_meta: Any) -> Any:
    if isinstance(parent_meta, dict) and isinstance(child_meta, dict):
        return {**parent_meta, **child_meta}
    return child_meta if child_meta is not None else parent_meta


def _merge_resources(
    parent_resources: Sequence[str] | None,
    child_resources: Sequence[str] | None,
) -> list[str] | None:
    if parent_resources is None and child_resources is None:
        return None
    merged: list[str] = []
    seen: set[str] = set()
    for source in (parent_resources, child_resources):
        if source is None:
            continue
        for item in source:
            if item not in seen:
                seen.add(item)
                merged.append(item)
    return merged


def _merge_path_params(
    parent_params: list[dict[str, str]] | None,
    child_params: list[dict[str, str]] | None,
) -> list[dict[str, str]] | None:
    if not parent_params and not child_params:
        return None
    if parent_params and not child_params:
        return [dict(item) for item in parent_params]
    if child_params and not parent_params:
        return [dict(item) for item in child_params]
    assert parent_params is not None and child_params is not None
    return [{**p, **c} for p in parent_params for c in child_params]


def _build_router_page(
    path: str,
    component: ComponentGenerator[TypedRouterContext[Any, Any, Any]],
    *,
    path_params: list[dict[str, str]] | None = None,
    meta: Any = None,
    resources: Sequence[str] | None = None,
    prerender: bool | None = None,
    children: list[RouterPage] | None = None,
) -> RouterPage:
    page: RouterPage = {"path": path, "component": component}
    if path_params is not None:
        page["path_params"] = [dict(item) for item in path_params]
    if meta is not None:
        page["meta"] = meta
    if resources is not None:
        page["resources"] = list(resources)
    if prerender is not None:
        page["prerender"] = prerender
    if children is not None:
        page["children"] = children
    return page


class _RouteCollector:
    _pages: list[RouterPage]

    def _mark_dirty(self) -> None:
        return None

    def _effective_prefix(self) -> str:
        return ""

    def _extra_collision_components(self) -> Sequence[ComponentGenerator[Any]]:
        return ()

    def _do_add_page(
        self,
        path: str,
        component: ComponentGenerator[Any] | RoutedComponentDef,
        *,
        custom_element_name: str | None = None,
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> ComponentGenerator[Any]:
        _validate_page_fields(path, resources=resources, prerender=prerender)
        effective_path = _join_paths(self._effective_prefix(), path)
        derived_tag = _derive_custom_element_name(effective_path, suffix="page")
        _check_candidate_tag_collision(
            component,
            derived_tag=derived_tag,
            custom_element_name=custom_element_name,
            existing_pages=self._pages,
            extra_existing=self._extra_collision_components(),
        )
        resolved = _resolve_route_component(
            component,
            derived_tag=derived_tag,
            custom_element_name=custom_element_name,
            display=display,
            cls=cls,
        )
        page = _build_router_page(
            path,
            cast("ComponentGenerator[TypedRouterContext[Any, Any, Any]]", resolved),
            path_params=path_params,
            meta=meta,
            resources=resources,
            prerender=prerender,
        )
        self._pages.append(page)
        self._mark_dirty()
        return cast("ComponentGenerator[RouterContextT]", resolved)

    def _make_page_decorator(
        self,
        path: str,
        *,
        custom_element_name: str | None = None,
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> _RouteDecorator:
        _validate_page_fields(path, resources=resources, prerender=prerender)

        def _decorator(component: Any) -> ComponentGenerator[Any]:
            effective_path = _join_paths(self._effective_prefix(), path)
            derived_tag = _derive_custom_element_name(effective_path, suffix="page")
            _check_candidate_tag_collision(
                component,
                derived_tag=derived_tag,
                custom_element_name=custom_element_name,
                existing_pages=self._pages,
                extra_existing=self._extra_collision_components(),
            )
            resolved = _resolve_route_component(
                component,
                derived_tag=derived_tag,
                custom_element_name=custom_element_name,
                display=display,
                cls=cls,
            )
            page = _build_router_page(
                path,
                cast("ComponentGenerator[TypedRouterContext[Any, Any, Any]]", resolved),
                path_params=path_params,
                meta=meta,
                resources=resources,
                prerender=prerender,
            )
            self._pages.append(page)
            self._mark_dirty()
            return resolved

        return cast("_RouteDecorator", _decorator)

    def _do_add_lazy_page(
        self,
        path: str,
        import_path: str,
        caller_file: str,
        *,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> ComponentGenerator[TypedRouterContext[Any, Any, Any]]:
        _validate_page_fields(path, resources=resources, prerender=prerender)
        lazy_component = lazy(import_path, caller_file)
        page = _build_router_page(
            path,
            lazy_component,
            path_params=path_params,
            meta=meta,
            resources=resources,
            prerender=prerender,
        )
        self._pages.append(page)
        self._mark_dirty()
        return lazy_component

    def _do_include_router(
        self,
        sub_router: SubRouter,
        *,
        prefix: str = "",
        layout: ComponentGenerator[RouterContextT] | None = None,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> None:
        _validate_page_fields(prefix, resources=resources, prerender=prerender)
        built = sub_router._build_pages(
            outer_prefix=prefix,
            outer_layout=cast("ComponentGenerator[TypedRouterContext[Any, Any, Any]] | None", layout),
            outer_path_params=path_params,
            outer_meta=meta,
            outer_resources=resources,
            outer_prerender=prerender,
        )
        _assert_no_tag_collision(
            self._pages,
            built,
            extra_existing=self._extra_collision_components(),
        )
        self._pages.extend(built)
        self._mark_dirty()


class SubRouter(_RouteCollector):
    """Modular route group with optional prefix, layout, and group defaults.

    Collects ``RouterPage`` declarations via dictionary tables, decorators
    (``@sub.page``, ``@sub.layout``), imperative helpers, or nested
    ``include_router`` calls. When included into a ``Router`` or another
    ``SubRouter``, groups with a layout expand as a parent ``RouterPage``
    with ``children``; groups without a layout expand flat with the
    effective prefix prepended and defaults inherited.

    Args:
        *pages: Initial ``RouterPage`` declarations.
        prefix: URL path prefix applied to routes in this group.
        layout: Optional layout component wrapping child routes via a
            nested ``RouterView``.
        path_params: Default SSG variant parameter dicts for this group.
        meta: Default route metadata merged into child routes.
        resources: Default package-relative resource paths for preloading.
        prerender: Default SSG prerender flag inherited when children do
            not specify one.

    """

    def __init__(
        self,
        *pages: RouterPage,
        prefix: str = "",
        layout: ComponentGenerator[RouterContextT] | None = None,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> None:
        _validate_page_fields(prefix, resources=resources, prerender=prerender)
        _validate_page_tree(pages)
        self._pages: list[RouterPage] = list(pages)
        self._prefix = prefix.strip().strip("/")
        self._layout: ComponentGenerator[TypedRouterContext[Any, Any, Any]] | None = cast(
            "ComponentGenerator[TypedRouterContext[Any, Any, Any]] | None",
            layout,
        )
        self._path_params: list[dict[str, str]] | None = (
            [dict(item) for item in path_params] if path_params is not None else None
        )
        self._meta: Any = meta
        self._resources: list[str] | None = list(resources) if resources is not None else None
        self._prerender: bool | None = prerender
        self._included_sub_routers: list[SubRouter] = []

    def _effective_prefix(self) -> str:
        return self._prefix

    def _extra_collision_components(self) -> Sequence[ComponentGenerator[Any]]:
        return (self._layout,) if self._layout is not None else ()

    def _contains_sub_router(self, target: SubRouter, seen: set[int] | None = None) -> bool:
        visited = set() if seen is None else seen
        node_id = id(self)
        if node_id in visited:
            return False
        visited.add(node_id)
        for child in self._included_sub_routers:
            if child is target or child._contains_sub_router(target, visited):
                return True
        return False

    @overload
    def layout(
        self,
        component: ComponentGenerator[RouterContextT],
        *,
        custom_element_name: str | None = None,
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
    ) -> ComponentGenerator[RouterContextT]: ...

    @overload
    def layout(
        self,
        component: RoutedComponentDef,
        *,
        custom_element_name: str | None = None,
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
    ) -> ComponentGenerator[TypedRouterContext[Any, Any, Any]]: ...

    @overload
    def layout(
        self,
        component: None = None,
        *,
        custom_element_name: str | None = None,
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
    ) -> _RouteDecorator: ...

    def layout(
        self,
        component: ComponentGenerator[Any] | RoutedComponentDef | None = None,
        *,
        custom_element_name: str | None = None,
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
    ) -> ComponentGenerator[Any] | _RouteDecorator:
        """Attach a layout component wrapping routes in this sub-router.

        Supports both bare (``@sub.layout``) and parameterized
        (``@sub.layout(custom_element_name=..., display=...)``) syntax.
        Registering a second layout on the same ``SubRouter`` raises
        ``WebComPyRouterException``.

        Args:
            component: Raw setup function or existing ``ComponentGenerator``
                when used without parentheses, or ``None`` when used as a
                decorator factory.
            custom_element_name: Optional explicit custom element tag name.
            display: Optional CSS ``display`` mode for a raw setup function.
            cls: Optional static host wrapper ``ClassValue`` styling classes.

        Returns:
            The registered ``ComponentGenerator``, or a decorator accepting
            a setup function or ``ComponentGenerator``.

        """

        def _register(target: ComponentGenerator[Any] | RoutedComponentDef) -> ComponentGenerator[Any]:
            if self._layout is not None:
                raise WebComPyRouterException("Layout is already registered on this SubRouter.")
            derived_tag = _derive_custom_element_name(self._prefix, suffix="layout")
            _check_candidate_tag_collision(
                target,
                derived_tag=derived_tag,
                custom_element_name=custom_element_name,
                existing_pages=self._pages,
            )
            resolved = _resolve_route_component(
                target,
                derived_tag=derived_tag,
                custom_element_name=custom_element_name,
                display=display,
                cls=cls,
            )
            self._layout = cast("ComponentGenerator[TypedRouterContext[Any, Any, Any]]", resolved)
            return resolved

        if component is not None:
            return _register(component)
        return cast("_RouteDecorator", _register)

    def page(
        self,
        path: str,
        *,
        custom_element_name: str | None = None,
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> _RouteDecorator:
        """Register a route component via decorator syntax.

        Args:
            path: Route path relative to this sub-router's prefix.
            custom_element_name: Optional explicit custom element tag name.
            display: Optional CSS ``display`` mode for a raw setup function.
            cls: Optional static host wrapper ``ClassValue`` styling classes.
            path_params: Optional SSG variant parameter dicts.
            meta: Optional route metadata.
            resources: Optional package-relative resource paths for preloading.
            prerender: Optional SSG prerender override for this route.

        Returns:
            A decorator registering a setup function or existing
            ``ComponentGenerator`` and returning the ``ComponentGenerator``.

        """
        return self._make_page_decorator(
            path,
            custom_element_name=custom_element_name,
            display=display,
            cls=cls,
            path_params=path_params,
            meta=meta,
            resources=resources,
            prerender=prerender,
        )

    @overload
    def add_page(
        self,
        path: str,
        component: ComponentGenerator[RouterContextT],
        *,
        custom_element_name: str | None = None,
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> ComponentGenerator[RouterContextT]: ...

    @overload
    def add_page(
        self,
        path: str,
        component: RoutedComponentDef,
        *,
        custom_element_name: str | None = None,
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> ComponentGenerator[TypedRouterContext[Any, Any, Any]]: ...

    def add_page(
        self,
        path: str,
        component: ComponentGenerator[Any] | RoutedComponentDef,
        *,
        custom_element_name: str | None = None,
        display: ComponentDisplay | None = None,
        cls: ClassValue = None,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> ComponentGenerator[Any]:
        """Register a route component imperatively on this sub-router.

        Accepts either a raw sync/async setup function or an existing
        ``ComponentGenerator``. Passing an already-decorated generator
        registers it without double-wrapping.

        Args:
            path: Route path relative to this sub-router's prefix.
            component: Raw setup function or ``ComponentGenerator`` to
                associate with ``path``.
            custom_element_name: Optional explicit custom element tag name
                for a raw setup function (rejected when ``component`` is
                already a generator).
            display: Optional CSS ``display`` mode for a raw setup function
                (rejected when ``component`` is already a generator).
            cls: Optional static host wrapper ``ClassValue`` styling classes
                (rejected when ``component`` is already a generator).
            path_params: Optional SSG variant parameter dicts.
            meta: Optional route metadata.
            resources: Optional package-relative resource paths for preloading.
            prerender: Optional SSG prerender override for this route.

        Returns:
            The registered ``ComponentGenerator``.

        """
        return self._do_add_page(
            path,
            component,
            custom_element_name=custom_element_name,
            display=display,
            cls=cls,
            path_params=path_params,
            meta=meta,
            resources=resources,
            prerender=prerender,
        )

    def add_lazy_page(
        self,
        path: str,
        import_path: str,
        caller_file: str,
        *,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> ComponentGenerator[TypedRouterContext[Any, Any, Any]]:
        """Register a lazily imported route component on this sub-router.

        Args:
            path: Route path relative to this sub-router's prefix.
            import_path: Absolute dotted ``"module:Attribute"`` import path.
            caller_file: Path of the file declaring the lazy route.
            path_params: Optional SSG variant parameter dicts.
            meta: Optional route metadata.
            resources: Optional package-relative resource paths for preloading.
            prerender: Optional SSG prerender override for this route.

        Returns:
            The created lazy ``ComponentGenerator``.

        """
        return self._do_add_lazy_page(
            path,
            import_path,
            caller_file,
            path_params=path_params,
            meta=meta,
            resources=resources,
            prerender=prerender,
        )

    def include_router(
        self,
        sub_router: SubRouter,
        *,
        prefix: str = "",
        layout: ComponentGenerator[RouterContextT] | None = None,
        path_params: list[dict[str, str]] | None = None,
        meta: Any = None,
        resources: Sequence[str] | None = None,
        prerender: bool | None = None,
    ) -> None:
        """Mount a child ``SubRouter`` inside this sub-router.

        In flat prefix mode, group defaults are resolved at include time
        with precedence ``child > include-override > group-default``; any
        ``prerender`` value resolved onto child entries becomes part of
        those entries when this parent is later included elsewhere.

        Args:
            sub_router: Child sub-router to merge into this group.
            prefix: Additional URL prefix prepended at include time.
            layout: Optional layout override replacing the child's layout.
            path_params: Optional SSG variant parameter dicts merged with
                child defaults.
            meta: Optional metadata merged with child defaults.
            resources: Optional resource paths merged with child defaults.
            prerender: Optional prerender default overriding the child's
                group default.

        Raises:
            WebComPyRouterException: On self-inclusion or circular
                ``SubRouter`` graphs.

        """
        if sub_router is self or sub_router._contains_sub_router(self):
            raise WebComPyRouterException("Circular SubRouter inclusion detected.")
        self._do_include_router(
            sub_router,
            prefix=prefix,
            layout=layout,
            path_params=path_params,
            meta=meta,
            resources=resources,
            prerender=prerender,
        )
        self._included_sub_routers.append(sub_router)

    def _build_pages(
        self,
        *,
        outer_prefix: str = "",
        outer_layout: ComponentGenerator[TypedRouterContext[Any, Any, Any]] | None = None,
        outer_path_params: list[dict[str, str]] | None = None,
        outer_meta: Any = None,
        outer_resources: Sequence[str] | None = None,
        outer_prerender: bool | None = None,
    ) -> list[RouterPage]:
        if outer_prefix and self._prefix:
            effective_prefix = _join_paths(outer_prefix, self._prefix)
        elif outer_prefix:
            effective_prefix = _join_paths("", outer_prefix)
        elif self._prefix:
            effective_prefix = _join_paths("", self._prefix)
        else:
            effective_prefix = ""

        effective_layout = outer_layout if outer_layout is not None else self._layout
        effective_prerender = outer_prerender if outer_prerender is not None else self._prerender
        effective_meta = _merge_meta(self._meta, outer_meta)
        effective_resources = _merge_resources(self._resources, outer_resources)
        effective_path_params = _merge_path_params(self._path_params, outer_path_params)

        if effective_layout is not None:
            children: list[RouterPage] = [cast("RouterPage", dict(page)) for page in self._pages]
            _assert_no_tag_collision(
                children,
                [{"path": effective_prefix or "/", "component": effective_layout}],
            )
            parent = _build_router_page(
                effective_prefix or "/",
                effective_layout,
                path_params=effective_path_params,
                meta=effective_meta,
                resources=effective_resources,
                prerender=effective_prerender,
                children=children,
            )
            return [parent]

        expanded: list[RouterPage] = []
        for page in self._pages:
            entry = cast("RouterPage", dict(page))
            entry["path"] = _join_paths(effective_prefix, page["path"]) if effective_prefix else page["path"]
            if effective_prerender is not None and "prerender" not in page:
                entry["prerender"] = effective_prerender
            merged_meta = _merge_meta(effective_meta, page.get("meta"))
            if merged_meta is not None:
                entry["meta"] = merged_meta
            merged_resources = _merge_resources(effective_resources, page.get("resources"))
            if merged_resources is not None:
                entry["resources"] = merged_resources
            merged_path_params = _merge_path_params(effective_path_params, page.get("path_params"))
            if merged_path_params is not None:
                entry["path_params"] = merged_path_params
            expanded.append(entry)
        return expanded
