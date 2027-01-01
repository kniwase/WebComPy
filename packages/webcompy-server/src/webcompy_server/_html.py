"""HTML generation for server-side rendering and hydration payload injection."""

from __future__ import annotations

import base64
import html as html_module
import json
import re
from logging import getLogger
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, TypeAlias, cast

from webcompy.app._config import _LOADING_DEFAULTS, PluginScript
from webcompy.components._component import Component, _active_app_context, _set_app_instance
from webcompy.di import inject
from webcompy.di._keys import STATIC_ASSET_MANIFEST_KEY
from webcompy.elements._head import _escape_script_text as _escape_js_script
from webcompy.elements._head import _escape_style_text as _escape_style_content
from webcompy.elements.typealias import ElementChildren
from webcompy.elements.types import Element
from webcompy.elements.types._base import ElementWithChildren
from webcompy.exception import WebComPyException
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY
from webcompy.ui._styles import (
    get_bundled_index_css,
    get_bundled_prose_css,
    load_ui_styles_manifest,
    ui_style_asset_url,
)
from webcompy_server._runtime_assets import load_runtime_manifest, read_runtime_file, runtime_asset_url
from webcompy_server._teleport_emission import emit_teleport_blocks
from webcompy_server.ports._dom import ServerDOMPort

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from webcompy.app._render_context import RenderContext

_logger = getLogger(__name__)

Scripts: TypeAlias = list[tuple[dict[str, str], str | None]]

PYODIDE_VERSION = "314.0.3"
"""Pinned Pyodide runtime version loaded directly by the browser host."""

PYODIDE_CDN_BASE_URL = f"https://cdn.jsdelivr.net/pyodide/v{PYODIDE_VERSION}/full"
"""Base CDN URL for the pinned Pyodide distribution."""


def get_runtime_asset_prefix(pyodide_version: str = PYODIDE_VERSION) -> str:
    """Return the relative URL path prefix for versioned local runtime assets.

    Args:
        pyodide_version: Target Pyodide version string. Defaults to
            ``PYODIDE_VERSION``.

    Returns:
        Relative path prefix of the form ``_webcompy-assets/{pyodide_version}``.

    """
    return f"_webcompy-assets/{pyodide_version}"


class _DummyParent:
    def __init__(self, node) -> None:
        self._node = node

    def _get_node(self):
        return self._node

    def _get_belonging_component(self):
        return ""

    def _get_belonging_components(self):
        return ()

    def _re_index_children(self, recursive):
        pass


class _HtmlElement(Element):
    def __init__(
        self,
        tag_name: str,
        attrs: dict[str, str],
        *children: ElementChildren,
    ) -> None:
        super().__init__(
            tag_name,
            attrs,  # type: ignore
            {},
            None,
            children,
        )

    async def render_html(self):
        port = inject(DOM_PORT_KEY)
        root_node = port.create_element("div")
        root_node.__webcompy_node__ = False
        root_node.__webcompy_prerendered_node__ = True
        self._parent = cast("ElementWithChildren", _DummyParent(root_node))
        self._node_idx = 0
        self._clear_node_cache()
        await self._render()
        root_child = root_node.childNodes[0] if root_node.childNodes.length > 0 else None
        if root_child is None:
            return ""
        return port.render_html(root_child)

    def _get_belonging_component(self):
        return ""

    def _get_belonging_components(self) -> tuple[Component, ...]:
        return tuple([])


class _Loadscreen(_HtmlElement):
    def __init__(self, mode: str, structure: str, loading: dict) -> None:
        delay_ms = loading["reveal_delay_ms"]
        fade_ms = loading["fade_out_ms"]
        children: list[ElementChildren] = []
        if structure == "bar":
            children.append(
                _HtmlElement(
                    "div",
                    {"class": "wc-bar"},
                    _HtmlElement("div", {"class": "wc-bar-fill", "data-wc-bar": ""}),
                )
            )
        elif structure == "splash":
            children.append(
                _HtmlElement(
                    "div",
                    {"class": "wc-splash"},
                    _HtmlElement("div", {"class": "wc-splash-logo", "aria-hidden": "true"}),
                )
            )
        else:
            children.append(_HtmlElement("div", {"class": "wc-loader"}))
        if loading["stages"]:
            children.append(
                _HtmlElement(
                    "div",
                    {"class": "wc-status"},
                    _HtmlElement("span", {"data-wc-status": ""}),
                    _HtmlElement(
                        "span",
                        {"class": "wc-substatus", "data-wc-substatus": "", "aria-hidden": "true"},
                    ),
                )
            )
        children.append(
            _HtmlElement(
                "div",
                {"class": "wc-timeout", "data-wc-timeout": "", "hidden": ""},
                _HtmlElement("span", {}, "Taking longer than usual… "),
                _HtmlElement("button", {"class": "wc-reload", "data-wc-reload": ""}, "Reload"),
            )
        )
        attrs: dict[str, str] = {
            "id": "webcompy-loading",
            "role": "status",
            "data-wc-mode": mode,
            "data-wc-fade": str(fade_ms),
            "style": f"--wc-delay:{delay_ms}ms;--wc-fade:{fade_ms}ms",
        }
        if mode == "content":
            attrs["data-wc-interaction"] = loading["interaction"]
        super().__init__("div", attrs, *children)


_LOADING_BASE_CSS = (
    "#webcompy-loading{position:fixed;inset:0;display:flex;flex-direction:column;align-items:center;"
    "justify-content:center;gap:16px;background:var(--wc-backdrop, rgba(0, 0, 0, 0.15));z-index:9999;} "
    "#webcompy-loading[data-wc-mode='content']{background:transparent;} "
    "#webcompy-loading[data-wc-mode='content'][data-wc-interaction='passthrough']{pointer-events:none;} "
    "#webcompy-loading [hidden]{display:none;} "
    ".wc-bar{position:fixed;top:0;left:0;right:0;height:3px;opacity:0;"
    "animation:wc-reveal 0.01s linear var(--wc-delay, 350ms) forwards;} "
    ".wc-bar-fill{height:100%;background:var(--wc-accent, var(--color-accent, light-dark(#1d4ed8, #7dd3fc)));"
    "transform:scaleX(var(--wc-progress, 0));transform-origin:left top;transition:transform 0.2s ease;} "
    "#webcompy-loading[data-wc-complete] .wc-bar-fill{transform:scaleX(1);} "
    ".wc-loader{opacity:0;width:40px;height:40px;border:3px solid;"
    "border-color:var(--wc-ring, var(--color-border, light-dark(#d3d3d3, #4b5563)));"
    "border-top-color:var(--wc-accent, var(--color-accent, light-dark(#87ceeb, #7dd3fc)));"
    "border-radius:50%;animation:wc-spin 0.8s linear infinite, "
    "wc-reveal 0.01s linear var(--wc-delay, 350ms) forwards;} "
    ".wc-splash{display:flex;flex-direction:column;align-items:center;gap:8px;opacity:0;"
    "animation:wc-reveal 0.01s linear var(--wc-delay, 350ms) forwards;} "
    ".wc-splash-logo{width:48px;height:48px;border-radius:12px;"
    "background:var(--color-bg-elevated, light-dark(#e5e7eb, #374151));} "
    ".wc-status{opacity:0;animation:wc-reveal 0.01s linear var(--wc-delay, 350ms) forwards;"
    "text-align:center;color:var(--wc-fg, var(--color-fg, light-dark(#333333, #cccccc)));font-family:system-ui, sans-serif;"
    "font-size:14px;min-height:1.5em;} "
    "#webcompy-loading[data-wc-mode='content'] .wc-status{position:fixed;left:16px;bottom:16px;text-align:left;} "
    ".wc-substatus{display:block;font-size:12px;opacity:0.7;} "
    ".wc-timeout{color:var(--wc-fg, var(--color-fg, light-dark(#333333, #cccccc)));font-family:system-ui, sans-serif;"
    "font-size:14px;pointer-events:auto;} "
    ".wc-reload{background:none;border:none;padding:0;color:var(--wc-accent, var(--color-accent, light-dark(#1d4ed8, #7dd3fc)));"
    "text-decoration:underline;cursor:pointer;font:inherit;} "
    "html[data-theme='dark'] .wc-loader{--wc-ring:#4b5563;--wc-accent:#7dd3fc;} "
    "html[data-theme='dark'] .wc-status{--wc-fg:#cccccc;} "
    "html[data-theme='dark'] .wc-timeout{--wc-fg:#cccccc;} "
    "html[data-theme='dark'] .wc-reload{--wc-accent:#7dd3fc;} "
    "html[data-theme='dark'] #webcompy-loading[data-wc-mode='overlay']{background:rgba(0, 0, 0, 0.35);} "
    "@keyframes wc-spin{0%{transform:rotate(0deg);}100%{transform:rotate(360deg);}} "
    "@keyframes wc-reveal{to{opacity:1;}} "
    "@keyframes wc-dormant-in{to{opacity:var(--wc-dormant-opacity, 0.9);"
    "filter:saturate(var(--wc-dormant-saturation, 0.85));}} "
    "body.wc-booting #webcompy-app{animation:wc-dormant-in 0.01s linear var(--wc-delay, 350ms) forwards;} "
    "body:is(.wc-booting, .wc-waking) #webcompy-app{transition:opacity 0.3s ease, filter 0.3s ease;} "
    "body.wc-waking #webcompy-app{animation:none;opacity:1;filter:none;} "
    "#webcompy-loading.wc-fading{opacity:0 !important;transition:opacity var(--wc-fade, 250ms) ease;} "
    "@media (prefers-reduced-motion: reduce){"
    ".wc-loader{animation:wc-reveal 0.01s linear var(--wc-delay, 350ms) forwards;}"
    ".wc-status{animation:wc-reveal 0.01s linear var(--wc-delay, 350ms) forwards;}"
    ".wc-bar-fill{transition:none;}"
    "body:is(.wc-booting, .wc-waking) #webcompy-app{transition:none;}"
    "#webcompy-loading.wc-fading{transition:none;}}"
)


def _loading_base_css(loading: dict, selector: str) -> str:
    return (
        _LOADING_BASE_CSS.replace("var(--wc-delay, 350ms)", f"var(--wc-delay, {loading['reveal_delay_ms']}ms)")
        .replace("var(--wc-fade, 250ms)", f"var(--wc-fade, {loading['fade_out_ms']}ms)")
        .replace("#webcompy-app", selector)
    )


_LOADING_STRUCTURES = {"overlay": "spinner", "bar": "bar", "splash": "splash"}

_LOADING_TEMPLATE_HOOKS = ("data-wc-status", "data-wc-substatus", "data-wc-bar", "data-wc-timeout", "data-wc-reload")

_LOADING_TEMPLATE_MARKER = '<div id="webcompy-loading" data-wc-template-marker=""></div>'


def _loading_structure(loading: dict, mode: str) -> str:
    template = loading["template"]
    if template in _LOADING_STRUCTURES:
        return _LOADING_STRUCTURES[template]
    return "bar" if mode == "content" else "spinner"


def _resolve_loading_template(template: str | None, app_package_path: Path | None) -> str | None:
    if template is None or template in _LOADING_STRUCTURES:
        return None
    if template.lstrip().startswith("<"):
        return template
    base = app_package_path or Path.cwd()
    path = base / template
    if not path.is_file():
        raise WebComPyException(f"Loading template file not found: {path}")
    return path.read_text(encoding="utf-8")


def _validate_loading_template(template_html: str) -> None:
    matches = re.findall(r'id\s*=\s*["\']webcompy-loading["\']', template_html)
    if len(matches) != 1:
        raise WebComPyException(
            f'Custom loading template must contain exactly one element with id="webcompy-loading", found {len(matches)}'
        )
    if not any(hook in template_html for hook in _LOADING_TEMPLATE_HOOKS):
        _logger.warning("Custom loading template contains no documented hooks; progress plumbing will not drive it")


def _find_tag_end(html: str, start: int) -> int:
    quote: str | None = None
    for i in range(start, len(html)):
        char = html[i]
        if quote is not None:
            if char == quote:
                quote = None
        elif char in ('"', "'"):
            quote = char
        elif char == ">":
            return i
    return -1


def _inject_loading_template_attrs(template_html: str, loading: dict, mode: str) -> str:
    match = re.search(r'id\s*=\s*["\']webcompy-loading["\']', template_html)
    if match is None:
        raise WebComPyException('Custom loading template must contain exactly one element with id="webcompy-loading"')
    tag_end = _find_tag_end(template_html, match.end())
    if tag_end == -1:
        raise WebComPyException("Custom loading template contains an unclosed #webcompy-loading tag")
    tag = template_html[:tag_end]
    injections: list[str] = []
    if not re.search(r"role\s*=", tag):
        injections.append('role="status"')
    if "data-wc-mode" not in tag:
        injections.append(f'data-wc-mode="{mode}"')
    if mode == "content" and "data-wc-interaction" not in tag:
        injections.append(f'data-wc-interaction="{loading["interaction"]}"')
    if "data-wc-fade" not in tag:
        injections.append(f'data-wc-fade="{loading["fade_out_ms"]}"')
    if "style" not in tag:
        injections.append(f'style="--wc-delay:{loading["reveal_delay_ms"]}ms;--wc-fade:{loading["fade_out_ms"]}ms"')
    if not injections:
        return template_html
    return template_html[: match.end()] + " " + " ".join(injections) + template_html[match.end() :]


def _resolve_loading_config(config: dict | None) -> dict:
    merged = dict(_LOADING_DEFAULTS)
    if config:
        merged.update(config)
    merged["messages"] = dict(merged["messages"])
    return merged


def _resolve_loading_mode(loading: dict, prerender: bool) -> str:
    if loading["mode"] == "auto":
        return "content" if prerender else "overlay"
    return loading["mode"]


_LOADING_DEFAULT_MESSAGES = {
    "runtime_prepare": "Preparing Python runtime…",
    "runtime_download": "Downloading Python runtime…",
    "packages": "Installing packages…",
    "runtime_ready": "Runtime ready…",
    "app_start": "Starting app…",
}

_LOADING_STAGE_CEILINGS = {
    "runtime_prepare": 35,
    "runtime_download": 60,
    "packages": 85,
    "runtime_ready": 93,
    "app_start": 97,
}


_INLINE_INDEX_CSS_MARKER = '<style data-webcompy-index-css="__wc_marker__"></style>'
_INLINE_PROSE_CSS_MARKER = '<style data-webcompy-prose-css="__wc_marker__"></style>'
_PRE_PAINT_JSON_OPEN = '<script type="application/json" id="wc-pre-paint">'


def _escape_json_script(payload: str) -> str:
    return payload.replace("</", "<\\/").replace("<!--", "\\u003c!--")


def _inline_framework_index_css() -> str:
    return _escape_style_content(get_bundled_index_css().decode("utf-8"))


def _inline_framework_prose_css() -> str:
    return _escape_style_content(get_bundled_prose_css().decode("utf-8"))


def _extract_archive_bytes(
    filename: str,
    files_map: Mapping[str, bytes | tuple[bytes, str]] | None,
) -> bytes:
    if files_map is None or filename not in files_map:
        raise WebComPyException(f"Missing inline asset bytes for {filename!r}")
    entry = files_map[filename]
    return entry[0] if isinstance(entry, tuple) else entry


def _to_inline_uri(filename: str, data: bytes) -> str:
    encoded = base64.b64encode(data).decode("ascii")
    return f"inline:{filename};base64,{encoded}"


def _inject_inline_pre_paint_script(head_html: str, pre_paint_js_code: str) -> str:
    start_idx = head_html.find(_PRE_PAINT_JSON_OPEN)
    if start_idx == -1:
        return head_html
    close_tag = "</script>"
    end_idx = head_html.find(close_tag, start_idx + len(_PRE_PAINT_JSON_OPEN))
    if end_idx == -1:
        return head_html
    insert_pos = end_idx + len(close_tag)
    inline_tag = f"<script>{_escape_js_script(pre_paint_js_code)}</script>"
    return f"{head_html[:insert_pos]}\n{inline_tag}{head_html[insert_pos:]}"


_SPECIAL_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.IGNORECASE)
_HREF_ATTR_RE = re.compile(r'(\bhref\s*=\s*)(["\'])([^"\']*)\2', re.IGNORECASE)


def _rewrite_static_css_url(
    url: str,
    base_url: str,
    static_css_manifest: Mapping[str, str] | None,
) -> str:
    if not static_css_manifest or not url:
        return url
    url_no_frag, frag_sep, fragment = url.partition("#")
    path_part, qsep, query = url_no_frag.partition("?")
    if not path_part or path_part.startswith("//") or _SPECIAL_SCHEME_RE.match(path_part):
        return url
    stripped_base = base_url.strip("/")
    normalized_base = f"/{stripped_base}/" if stripped_base else "/"
    if path_part.startswith(normalized_base):
        rel = path_part[len(normalized_base) :]
    elif path_part.startswith("/"):
        rel = path_part[1:]
    else:
        rel = path_part
        while rel.startswith("./"):
            rel = rel[2:]
    hashed_rel = static_css_manifest.get(rel)
    if hashed_rel is None:
        return url
    return f"{normalized_base}{hashed_rel}{qsep}{query}{frag_sep}{fragment}"


def _rewrite_head_link_hrefs(
    head_html: str,
    base_url: str,
    static_css_manifest: Mapping[str, str] | None,
) -> str:
    if not static_css_manifest or not head_html:
        return head_html

    def _rewrite_link_tag(tag_match: re.Match[str]) -> str:
        tag = tag_match.group(0)

        def _rewrite_href(attr_match: re.Match[str]) -> str:
            prefix, quote, raw_href = attr_match.groups()
            unescaped = html_module.unescape(raw_href)
            rewritten = _rewrite_static_css_url(unescaped, base_url, static_css_manifest)
            if rewritten == unescaped:
                return attr_match.group(0)
            escaped = html_module.escape(rewritten, quote=True)
            return f"{prefix}{quote}{escaped}{quote}"

        return _HREF_ATTR_RE.sub(_rewrite_href, tag, count=1)

    return _LINK_TAG_RE.sub(_rewrite_link_tag, head_html)


def _load_scripts(
    scripts: Scripts,
    *,
    escape_js: bool = False,
):
    return [
        _HtmlElement(
            "script",
            attrs,
            _escape_js_script(script) if (escape_js and script is not None) else script,
        )
        for attrs, script in scripts
    ]


def _render_plugin_script(
    ps: PluginScript,
    *,
    escape_js: bool = False,
) -> _HtmlElement:
    attrs = ps.attrs
    script_body = _escape_js_script(ps.script) if (escape_js and ps.script) else ps.script
    if ps.condition is None:
        return _HtmlElement("script", attrs, script_body)
    condition = _escape_js_script(ps.condition) if escape_js else ps.condition
    target = "document.head" if (ps.in_head or ps.pre_paint) else "document.body"
    if "src" in attrs:
        js_parts: list[str] = [
            "(function(){",
            f"  if ({condition}) {{",
            "    var __wc_s = document.createElement('script');",
        ]
        for key, value in attrs.items():
            escaped = json.dumps(value)
            js_parts.append(f"    __wc_s.setAttribute({json.dumps(key)}, {escaped});")
        if script_body:
            js_parts.append(f"    __wc_s.onload = function() {{ {script_body} }};")
        js_parts.append(f"    {target}.appendChild(__wc_s);")
        js_parts.extend(["  }", "})();"])
        return _HtmlElement("script", {}, "\n".join(js_parts))
    if not script_body:
        return _HtmlElement("script", {})
    js_parts = [
        "(function(){",
        f"  if ({condition}) {{",
        f"    {script_body}",
        "  }",
        "})();",
    ]
    return _HtmlElement("script", {}, "\n".join(js_parts))


def _build_runtime_preload_links(
    *,
    base_url: str,
    runtime_serving: str,
    runtime_prefix: str,
    wheel_filename: str,
    extra_wheel_filenames: Sequence[str] | None = None,
    runtime_asset_files: Sequence[str] | None = None,
) -> list[_HtmlElement]:
    archive_urls = [f"{base_url}_webcompy-app-package/{name}" for name in (extra_wheel_filenames or ())]
    archive_urls.append(f"{base_url}_webcompy-app-package/{wheel_filename}")

    links: list[_HtmlElement] = [
        _HtmlElement("link", {"rel": "modulepreload", "href": runtime_asset_url(base_url, "main.js")}),
    ]
    if runtime_serving == "local":
        base_runtime_url = f"{base_url}{runtime_prefix}"
        links.append(_HtmlElement("link", {"rel": "modulepreload", "href": f"{base_runtime_url}/pyodide/pyodide.mjs"}))

        asset_set = set(runtime_asset_files or ())
        if "pyodide/pyodide.asm.js" in asset_set and "pyodide/pyodide.asm.mjs" not in asset_set:
            links.append(
                _HtmlElement(
                    "link", {"rel": "preload", "href": f"{base_runtime_url}/pyodide/pyodide.asm.js", "as": "script"}
                )
            )
        else:
            links.append(
                _HtmlElement("link", {"rel": "modulepreload", "href": f"{base_runtime_url}/pyodide/pyodide.asm.mjs"})
            )
        links.append(
            _HtmlElement(
                "link",
                {
                    "rel": "preload",
                    "href": f"{base_runtime_url}/pyodide/pyodide.asm.wasm",
                    "as": "fetch",
                    "crossorigin": "anonymous",
                },
            )
        )
        links.append(
            _HtmlElement(
                "link",
                {
                    "rel": "preload",
                    "href": f"{base_runtime_url}/pyodide/python_stdlib.zip",
                    "as": "fetch",
                    "crossorigin": "anonymous",
                },
            )
        )

    for archive_url in archive_urls:
        links.append(
            _HtmlElement(
                "link",
                {
                    "rel": "preload",
                    "href": archive_url,
                    "as": "fetch",
                    "crossorigin": "anonymous",
                },
            )
        )
    return links


def _split_zip_import_paths(extra_wheel_filenames: Sequence[str]) -> list[str]:
    return ["./_wc_app"] + [
        "./_wc_fw" if name.startswith("webcompy-") else f"./_wc_extra_{idx}"
        for idx, name in enumerate(extra_wheel_filenames)
    ]


async def generate_html(
    ctx: RenderContext,
    app_package_name: str,
    dev_mode: bool,
    prerender: bool,
    wheel_filename: str,
    pyodide_package_names: list[str] | None = None,
    wasm_local_urls: dict[str, str] | None = None,
    lockfile_url: str | None = None,
    runtime_serving: str = "cdn",
    extra_wheel_filenames: list[str] | None = None,
    app_package_path: Path | None = None,
    pwa_enabled: bool = False,
    ui_css_manifest: Mapping[str, str] | None = None,
    static_css_manifest: Mapping[str, str] | None = None,
    resource_version: str | None = None,
    preloaded_loading_template: str | None = None,
    runtime_asset_files: Sequence[str] | None = None,
    worker_scripts: Mapping[str, str] | None = None,
    worker_packages: Mapping[str, Sequence[str]] | None = None,
    worker_dep_archives: Mapping[str, str] | None = None,
    worker_fw_archives: Mapping[str, str] | None = None,
    worker_lockfile_url: str | None = None,
    single_file: bool = False,
    app_package_files: Mapping[str, bytes | tuple[bytes, str]] | None = None,
    worker_script_files: Mapping[str, bytes | tuple[bytes, str]] | None = None,
):
    """Generate the full HTML document for the application.

    Args:
        ctx: Render context providing app config and DI scope.
        app_package_name: Importable name of the app package.
        dev_mode: Whether to enable dev-server live reload in the runtime manifest.
        prerender: Whether to prerender the app root and inject hydration data.
        wheel_filename: Filename of the app package wheel or zip archive.
        pyodide_package_names: Extra Pyodide packages to include.
        wasm_local_urls: Mapping of package names to local WASM URLs.
        lockfile_url: URL of the Pyodide lock file when serving remotely.
        runtime_serving: How the Pyodide runtime is served (``"cdn"`` or ``"local"``).
        extra_wheel_filenames: Additional archive filenames to preload.
        app_package_path: Filesystem path of the app package for template resolution.
        pwa_enabled: Whether to inject PWA manifest link and service worker registration config.
        ui_css_manifest: Optional logical-to-hashed manifest mapping framework
            UI stylesheet names (``"index.css"``, ``"prose.css"``) to hashed
            filenames served under ``_webcompy-ui/``.
        static_css_manifest: Optional mapping of ``static/``-relative CSS paths
            to hashed ``"_webcompy-static/<path>.<hash>.css"`` serving paths,
            used to rewrite ``<link href>`` tags and populate
            ``#wc-manifest.static_assets``.
        resource_version: Optional aggregate digest for allow-listed package
            resources, included in ``#wc-manifest`` and emitted as
            ``<meta name="webcompy-resource-version">`` in non-dev builds.
        preloaded_loading_template: Pre-resolved and pre-validated custom
            loading template markup used without disk reads when provided.
        runtime_asset_files: Optional relative runtime asset filenames
            used to emit version-aware ``<link rel="modulepreload">`` and
            ``<link rel="preload">`` hints in ``<head>``.
        worker_scripts: Optional mapping of registered worker names to generated
            bootstrap script filenames under ``_webcompy-worker/``, emitted inside
            ``#wc-manifest.workers.entries``.
        worker_packages: Optional mapping of worker names to package names
            emitted inside ``#wc-manifest.workers.entries``.
        worker_dep_archives: Optional mapping of worker names to dependency
            ``.zip`` archive filenames under ``_webcompy-app-package/``.
        worker_fw_archives: Optional mapping of worker names to pruned framework
            ``.zip`` archive filenames replacing the main split ``webcompy`` archive
            inside ``#wc-manifest.workers.entries[name].config.files``.
        worker_lockfile_url: Optional Pyodide lockfile URL forwarded to workers
            with external packages when ``runtime_serving != "local"``.
        single_file: Whether to emit a self-contained single HTML document
            with inline JS, CSS, manifest, and Base64-encoded archives.
        app_package_files: Mapping of app/framework/worker archive filenames to
            raw bytes (or ``(bytes, media_type)`` tuples) embedded as ``inline:``
            Base64 entries when ``single_file=True``.
        worker_script_files: Mapping of generated worker script filenames to
            raw bytes (or ``(bytes, media_type)`` tuples) embedded as ``inline:``
            Base64 entries when ``single_file=True``.

    Returns:
        Rendered HTML string for the document.

    """
    resolved_ui_manifest = load_ui_styles_manifest() if ui_css_manifest is None else ui_css_manifest
    if static_css_manifest is not None and ctx.di_scope is not None:
        ctx.di_scope.provide(STATIC_ASSET_MANIFEST_KEY, MappingProxyType(dict(static_css_manifest)))
    token = _active_app_context.set(ctx)
    _set_app_instance(ctx)
    try:
        html_output, app_loader_html, pre_paint_plugin_html = await _generate_html_impl(
            ctx,
            app_package_name,
            dev_mode,
            prerender,
            wheel_filename,
            pyodide_package_names,
            wasm_local_urls,
            lockfile_url,
            runtime_serving,
            extra_wheel_filenames,
            app_package_path,
            pwa_enabled,
            resolved_ui_manifest,
            static_css_manifest,
            resource_version,
            preloaded_loading_template,
            runtime_asset_files,
            worker_scripts,
            worker_packages,
            worker_dep_archives,
            worker_fw_archives,
            worker_lockfile_url,
            single_file,
            app_package_files,
            worker_script_files,
        )
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
        await scheduler.await_pending()
        assert ctx._root is not None
        runtime_manifest = load_runtime_manifest() if single_file else None
        head_content_html = _rewrite_head_link_hrefs(
            ctx._root._head_element.get_head_content_html(
                extra_pre_paint_html=pre_paint_plugin_html,
                pre_paint_script_src=(None if single_file else runtime_asset_url(ctx.config.base_url, "pre-paint.js")),
            ),
            ctx.config.base_url,
            static_css_manifest,
        )
        if single_file and runtime_manifest is not None:
            pre_paint_js = read_runtime_file(runtime_manifest["pre-paint.js"]).decode("utf-8")
            head_content_html = _inject_inline_pre_paint_script(head_content_html, pre_paint_js)
        layered_styles_html = ctx._root._head_element.get_layered_styles_html()
        html_output = html_output.replace("<head>", f"<head>\n{head_content_html}", 1)
        if layered_styles_html:
            if single_file:
                anchor_open = (
                    "<style data-webcompy-prose-css>"
                    if ctx.config.use_prose_style
                    else "<style data-webcompy-index-css>"
                )
                open_pos = html_output.find(anchor_open)
                assert open_pos != -1
                close_pos = html_output.find("</style>", open_pos + len(anchor_open))
                assert close_pos != -1
                insert_pos = close_pos + len("</style>")
                html_output = f"{html_output[:insert_pos]}\n{layered_styles_html}{html_output[insert_pos:]}"
            else:
                anchor_logical = "prose.css" if ctx.config.use_prose_style else "index.css"
                anchor_href = ui_style_asset_url(ctx.config.base_url, anchor_logical, manifest=resolved_ui_manifest)
                anchor_link_html = f'<link rel="stylesheet" href="{html_module.escape(anchor_href, quote=True)}">'
                assert anchor_link_html in html_output
                html_output = html_output.replace(
                    anchor_link_html,
                    f"{anchor_link_html}\n{layered_styles_html}",
                    1,
                )
        if prerender and ctx._root is not None:
            try:
                payload_json = ctx._root._collect_transfer_data()
                data_script = f'<script type="application/json" id="__webcompy_data__">{payload_json}</script>'
                html_output = html_output.replace(
                    "</body>",
                    f"{data_script}\n{app_loader_html}</body>",
                )
            except Exception as e:
                _logger.warning("Failed to inject hydration data payload: %s", e)
                html_output = html_output.replace("</body>", f"{app_loader_html}</body>")
        else:
            html_output = html_output.replace("</body>", f"{app_loader_html}</body>")
        return html_output
    finally:
        _active_app_context.reset(token)
        _set_app_instance(None)


async def _generate_html_impl(
    ctx: RenderContext,
    app_package_name: str,
    dev_mode: bool,
    prerender: bool,
    wheel_filename: str,
    pyodide_package_names: list[str] | None = None,
    wasm_local_urls: dict[str, str] | None = None,
    lockfile_url: str | None = None,
    runtime_serving: str = "cdn",
    extra_wheel_filenames: list[str] | None = None,
    app_package_path: Path | None = None,
    pwa_enabled: bool = False,
    ui_css_manifest: Mapping[str, str] | None = None,
    static_css_manifest: Mapping[str, str] | None = None,
    resource_version: str | None = None,
    preloaded_loading_template: str | None = None,
    runtime_asset_files: Sequence[str] | None = None,
    worker_scripts: Mapping[str, str] | None = None,
    worker_packages: Mapping[str, Sequence[str]] | None = None,
    worker_dep_archives: Mapping[str, str] | None = None,
    worker_fw_archives: Mapping[str, str] | None = None,
    worker_lockfile_url: str | None = None,
    single_file: bool = False,
    app_package_files: Mapping[str, bytes | tuple[bytes, str]] | None = None,
    worker_script_files: Mapping[str, bytes | tuple[bytes, str]] | None = None,
):
    app = ctx._app
    base_url = ctx.config.base_url
    selector_id = ctx.config.selector.lstrip("#")
    loading_config = _resolve_loading_config(ctx.config.loading)
    loading_mode = _resolve_loading_mode(loading_config, prerender)
    body_attrs: dict[str, str] = {}
    if loading_mode == "content" and loading_config["dormant"]:
        body_attrs["class"] = "wc-booting"
    app_root = (
        ctx._root
        if prerender
        else _HtmlElement(
            "div",
            {"id": selector_id, "hidden": ""},
        )
    )
    scripts_head: Scripts = []
    scripts_body: Scripts = []

    runtime_prefix = get_runtime_asset_prefix(PYODIDE_VERSION)
    pyodide_index_url = (
        f"{base_url}{runtime_prefix}/pyodide/"
        if (runtime_serving == "local" and not single_file)
        else f"{PYODIDE_CDN_BASE_URL}/"
    )

    app_wheel_url = f"{base_url}_webcompy-app-package/{wheel_filename}"
    use_files_zip = wheel_filename.endswith(".zip") and not pyodide_package_names
    pyodide_cfg: dict[str, object] = {"index_url": pyodide_index_url}
    main_fw_files_key: str | None = None
    if single_file:
        files_map: dict[str, str] = {}
        if extra_wheel_filenames:
            for idx, name in enumerate(extra_wheel_filenames):
                dest_dir = "./_wc_fw" if name.startswith("webcompy-") else f"./_wc_extra_{idx}"
                entry_key = _to_inline_uri(name, _extract_archive_bytes(name, app_package_files))
                files_map[entry_key] = dest_dir
                if dest_dir == "./_wc_fw":
                    main_fw_files_key = entry_key
            files_map[_to_inline_uri(wheel_filename, _extract_archive_bytes(wheel_filename, app_package_files))] = (
                "./_wc_app"
            )
        else:
            files_map[_to_inline_uri(wheel_filename, _extract_archive_bytes(wheel_filename, app_package_files))] = "./"
        pyodide_cfg["files"] = files_map
        if pyodide_package_names:
            pyodide_cfg["packages"] = list(pyodide_package_names)
        if lockfile_url is not None and pyodide_package_names:
            pyodide_cfg["lockfile_url"] = lockfile_url
    elif use_files_zip:
        if extra_wheel_filenames:
            files_map = {}
            for idx, name in enumerate(extra_wheel_filenames):
                dest_dir = "./_wc_fw" if name.startswith("webcompy-") else f"./_wc_extra_{idx}"
                entry_key = f"{base_url}_webcompy-app-package/{name}"
                files_map[entry_key] = dest_dir
                if dest_dir == "./_wc_fw":
                    main_fw_files_key = entry_key
            files_map[app_wheel_url] = "./_wc_app"
        else:
            files_map = {app_wheel_url: "./"}
        pyodide_cfg["files"] = files_map
    else:
        py_packages = [app_wheel_url]
        if extra_wheel_filenames:
            for name in extra_wheel_filenames:
                py_packages.insert(0, f"{base_url}_webcompy-app-package/{name}")
        for name in pyodide_package_names or []:
            if wasm_local_urls and name in wasm_local_urls:
                py_packages.append(wasm_local_urls[name])
            else:
                py_packages.append(name)
        pyodide_cfg["packages"] = py_packages
    if not single_file:
        if runtime_serving == "local":
            pyodide_cfg["lockfile_url"] = f"{base_url}{runtime_prefix}/pyodide/pyodide-lock.json"
        elif lockfile_url is not None and not use_files_zip:
            pyodide_cfg["lockfile_url"] = lockfile_url

    app_manifest: dict[str, object] = {
        "selector": ctx.config.selector,
        "module": f"{app_package_name}.app",
        "attr": "app",
    }
    if ctx.config.profile:
        app_manifest["profile"] = ctx.config.profile
    if (use_files_zip or single_file) and extra_wheel_filenames:
        app_manifest["sys_path_prepend"] = _split_zip_import_paths(extra_wheel_filenames)

    worker_entries: dict[str, dict[str, object]] = {
        "__webcompy_executor__": {"role": "executor"},
    }
    worker_names = sorted(
        set(worker_scripts or ())
        | set(worker_packages or ())
        | set(worker_dep_archives or ())
        | set(worker_fw_archives or ())
    )
    for name in worker_names:
        if name == "__webcompy_executor__":
            continue
        worker_entry: dict[str, object] = {"role": "compute"}
        if worker_scripts and name in worker_scripts:
            script_name = worker_scripts[name]
            if single_file:
                worker_entry["script_url"] = _to_inline_uri(
                    script_name,
                    _extract_archive_bytes(script_name, worker_script_files),
                )
            else:
                worker_entry["script_url"] = f"{base_url}_webcompy-worker/{script_name}"
        worker_cfg: dict[str, object] = {}
        raw_pkgs = list(worker_packages.get(name, ())) if worker_packages else []
        if raw_pkgs:
            worker_cfg["packages"] = [
                wasm_local_urls[pkg] if wasm_local_urls and pkg in wasm_local_urls else pkg for pkg in raw_pkgs
            ]
            if (
                runtime_serving != "local"
                and worker_lockfile_url is not None
                and (wasm_local_urls is None or any(pkg in wasm_local_urls for pkg in raw_pkgs))
            ):
                worker_cfg["lockfile_url"] = worker_lockfile_url
        worker_files_cfg: dict[str, str | None] = {}
        archive_name = worker_dep_archives.get(name) if worker_dep_archives else None
        if archive_name:
            if single_file:
                worker_files_cfg[
                    _to_inline_uri(archive_name, _extract_archive_bytes(archive_name, app_package_files))
                ] = "./_wc_worker_deps"
            else:
                worker_files_cfg[f"{base_url}_webcompy-app-package/{archive_name}"] = "./_wc_worker_deps"
        fw_archive_name = worker_fw_archives.get(name) if worker_fw_archives else None
        if fw_archive_name and main_fw_files_key is not None and not single_file:
            worker_files_cfg[main_fw_files_key] = None
            pruned_key = f"{base_url}_webcompy-app-package/{fw_archive_name}"
            worker_files_cfg[pruned_key] = "./_wc_fw"
        if worker_files_cfg:
            worker_cfg["files"] = worker_files_cfg
        if worker_cfg:
            worker_entry["config"] = worker_cfg
        worker_entries[name] = worker_entry

    loading_messages = dict(_LOADING_DEFAULT_MESSAGES)
    if loading_config["stages"]:
        loading_messages.update(loading_config.get("messages") or {})
    loading_manifest: dict[str, object] = {
        "selector": "#webcompy-loading",
        "mode": loading_mode,
        "interaction": loading_config["interaction"],
        "stages": loading_config["stages"],
        "dormant": loading_config["dormant"],
        "reveal_delay_ms": loading_config["reveal_delay_ms"],
        "timeout_seconds": loading_config["timeout_seconds"],
        "fade_out_ms": loading_config["fade_out_ms"],
        "messages": loading_messages,
        "stage_ceilings": dict(_LOADING_STAGE_CEILINGS),
    }

    runtime_manifest = load_runtime_manifest() if single_file else None
    if single_file and runtime_manifest is not None:
        workers_manifest: dict[str, object] = {
            "inline_entry_code": read_runtime_file(runtime_manifest["worker-entry.js"]).decode("utf-8"),
            "entries": worker_entries,
        }
    else:
        workers_manifest = {
            "default_entry_url": runtime_asset_url(base_url, "worker-entry.js"),
            "entries": worker_entries,
        }

    wc_manifest: dict[str, object] = {
        "v": 2,
        "app": app_manifest,
        "pyodide": pyodide_cfg,
        "workers": workers_manifest,
        "loading": loading_manifest,
    }
    if not dev_mode and resource_version:
        wc_manifest["resource_version"] = resource_version
    if static_css_manifest:
        wc_manifest["static_assets"] = dict(static_css_manifest)
    if pwa_enabled and not single_file:
        wc_manifest["pwa"] = {"sw_url": f"{base_url}sw.js", "scope": base_url}
    if dev_mode and not single_file:
        wc_manifest["dev_reload_url"] = f"{base_url}_webcompy_reload"

    manifest_json = _escape_json_script(json.dumps(wc_manifest, ensure_ascii=False, separators=(",", ":")))
    if single_file and runtime_manifest is not None:
        main_js_code = _escape_js_script(read_runtime_file(runtime_manifest["main.js"]).decode("utf-8"))
        app_loader_html = (
            f'<script type="application/json" id="wc-manifest">{manifest_json}</script>\n'
            f'<script type="module">{main_js_code}</script>'
        )
    else:
        main_js_url = html_module.escape(runtime_asset_url(base_url, "main.js"), quote=True)
        app_loader_html = (
            f'<script type="application/json" id="wc-manifest">{manifest_json}</script>\n'
            f'<script type="module" src="{main_js_url}"></script>'
        )

    scripts_head.extend(ctx.head["script"])
    scripts_body.extend(ctx.scripts)
    plugin_pre_paint_scripts: list[_HtmlElement] = []
    plugin_head_scripts: list[_HtmlElement] = []
    plugin_body_scripts: list[_HtmlElement] = []
    for ps in (*ctx.config.scripts, *app._plugin_manager.scripts):
        rendered_script = _render_plugin_script(
            ps,
            escape_js=single_file,
        )
        if ps.pre_paint:
            plugin_pre_paint_scripts.append(rendered_script)
        elif ps.in_head:
            plugin_head_scripts.append(rendered_script)
        else:
            plugin_body_scripts.append(rendered_script)

    assert ctx._root is not None
    if preloaded_loading_template is not None:
        custom_template: str | None = preloaded_loading_template
    else:
        custom_template = _resolve_loading_template(loading_config["template"], app_package_path)
        if custom_template is not None:
            _validate_loading_template(custom_template)
    loading_css = _loading_base_css(loading_config, ctx.config.selector)
    if single_file:
        loading_css = _escape_style_content(loading_css)
    if custom_template is not None:
        custom_template = _inject_loading_template_attrs(custom_template, loading_config, loading_mode)
        loading_body: list[ElementChildren] = [
            _HtmlElement("style", {}, loading_css),
            _HtmlElement("div", {"id": "webcompy-loading", "data-wc-template-marker": ""}),
        ]
    else:
        loading_body = [
            _HtmlElement("style", {}, loading_css),
            _Loadscreen(
                loading_mode,
                _loading_structure(loading_config, loading_mode),
                loading_config,
            ),
        ]

    pwa_head_links: list[_HtmlElement] = []
    if pwa_enabled and not single_file:
        pwa_head_links.append(_HtmlElement("link", {"rel": "manifest", "href": f"{base_url}manifest.webmanifest"}))

    meta_elements: list[_HtmlElement] = [
        _HtmlElement("meta", {"name": "color-scheme", "content": "light dark"}),
    ]
    if not dev_mode and resource_version:
        meta_elements.append(
            _HtmlElement("meta", {"name": "webcompy-resource-version", "content": resource_version}),
        )

    head_children: list[ElementChildren] = []
    if not single_file:
        head_children.append(_HtmlElement("base", {"href": ctx.config.base_url}))
    head_children.extend(meta_elements)
    resolved_ui_manifest = load_ui_styles_manifest() if ui_css_manifest is None else ui_css_manifest
    if single_file:
        head_children.append(_HtmlElement("style", {"data-webcompy-index-css": "__wc_marker__"}))
        if ctx.config.use_prose_style:
            head_children.append(_HtmlElement("style", {"data-webcompy-prose-css": "__wc_marker__"}))
    else:
        index_css_href = ui_style_asset_url(base_url, "index.css", manifest=resolved_ui_manifest)
        head_children.append(_HtmlElement("link", {"rel": "stylesheet", "href": index_css_href}))
        if ctx.config.use_prose_style:
            prose_css_href = ui_style_asset_url(base_url, "prose.css", manifest=resolved_ui_manifest)
            head_children.append(_HtmlElement("link", {"rel": "stylesheet", "href": prose_css_href}))
        runtime_preload_links = _build_runtime_preload_links(
            base_url=base_url,
            runtime_serving=runtime_serving,
            runtime_prefix=runtime_prefix,
            wheel_filename=wheel_filename,
            extra_wheel_filenames=extra_wheel_filenames,
            runtime_asset_files=runtime_asset_files,
        )
        head_children.extend(pwa_head_links)
        head_children.extend(runtime_preload_links)
    head_children.extend(_load_scripts(scripts_head, escape_js=single_file))
    head_children.extend(plugin_head_scripts)

    document = _HtmlElement(
        "html",
        ctx._root.html_attrs,
        _HtmlElement(
            "head",
            {},
            *head_children,
        ),
        _HtmlElement(
            "body",
            body_attrs,
            *loading_body,
            app_root,
            *_load_scripts(scripts_body, escape_js=single_file),
            *plugin_body_scripts,
        ),
    )

    dom_port = inject(DOM_PORT_KEY)
    dummy_root = dom_port.create_element("div")
    document._parent = cast("ElementWithChildren", _DummyParent(dummy_root))
    document._node_idx = 0
    document._clear_node_cache()
    await document._render()
    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
    await scheduler.await_pending()
    if prerender and isinstance(dom_port, ServerDOMPort) and dummy_root.childNodes.length > 0:
        dom_port._attach_document_root(dummy_root.childNodes[0])
        await emit_teleport_blocks(ctx._root._node_cache)
        await scheduler.await_pending()

    html_output = "<!doctype html>" + dom_port.render_html(dummy_root.childNodes[0])

    if single_file:
        assert _INLINE_INDEX_CSS_MARKER in html_output
        html_output = html_output.replace(
            _INLINE_INDEX_CSS_MARKER,
            f"<style data-webcompy-index-css>{_inline_framework_index_css()}</style>",
            1,
        )
        if ctx.config.use_prose_style:
            assert _INLINE_PROSE_CSS_MARKER in html_output
            html_output = html_output.replace(
                _INLINE_PROSE_CSS_MARKER,
                f"<style data-webcompy-prose-css>{_inline_framework_prose_css()}</style>",
                1,
            )

    if custom_template is not None:
        if _LOADING_TEMPLATE_MARKER not in html_output:
            raise WebComPyException(
                "Failed to inject custom loading template: contract marker not found in generated HTML"
            )
        html_output = html_output.replace(_LOADING_TEMPLATE_MARKER, custom_template)

    pre_paint_parts: list[str] = []
    for script_el in plugin_pre_paint_scripts:
        rendered_part = await script_el.render_html()
        if rendered_part:
            pre_paint_parts.append(rendered_part)

    return html_output, app_loader_html, "\n".join(pre_paint_parts)
