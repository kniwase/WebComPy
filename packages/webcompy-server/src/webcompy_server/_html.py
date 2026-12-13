"""HTML generation for server-side rendering and hydration payload injection."""

from __future__ import annotations

import html as html_module
import json
import re
from logging import getLogger
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, TypeAlias, cast
from urllib.parse import parse_qsl

from webcompy.app._config import _LOADING_DEFAULTS, PluginScript
from webcompy.components._component import Component, _active_app_context, _set_app_instance
from webcompy.di import inject
from webcompy.elements.typealias import ElementChildren
from webcompy.elements.types import Element
from webcompy.elements.types._base import ElementWithChildren
from webcompy.exception import WebComPyException
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY
from webcompy_server._teleport_emission import emit_teleport_blocks
from webcompy_server.ports._dom import ServerDOMPort

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from webcompy.app._render_context import RenderContext

_logger = getLogger(__name__)

Scripts: TypeAlias = list[tuple[dict[str, str], str | None]]

PYSCRIPT_VERSION = "2026.7.3"
PYSCRIPT_BASE_URL = f"https://pyscript.net/releases/{PYSCRIPT_VERSION}"


def get_runtime_asset_prefix(pyscript_version: str = PYSCRIPT_VERSION) -> str:
    """Return the relative URL path prefix for versioned local runtime assets.

    Args:
        pyscript_version: Target PyScript version string. Defaults to
            ``PYSCRIPT_VERSION``.

    Returns:
        Relative path prefix of the form ``_webcompy-assets/{pyscript_version}``.

    """
    return f"_webcompy-assets/{pyscript_version}"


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
            tag_name,  # type: ignore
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

_LOADING_STAGE_EVENTS = [
    ("Loading Pyodide", "runtime_prepare"),
    ("Loading interpreter", "runtime_download"),
    ("Loaded interpreter", "packages"),
    ("Loaded Pyodide", "runtime_ready"),
]

_LOADING_CONTROLLER_TEMPLATE = """(function () {
  var root = document.getElementById("webcompy-loading");
  if (!root) return;
  if (root.hasAttribute("data-wc-fade")) {
    root.style.setProperty("--wc-fade", root.getAttribute("data-wc-fade") + "ms");
  }
  var CONFIG = __WC_CONFIG__;
  var STAGES = __WC_STAGES__;
  var CEILINGS = __WC_CEILINGS__;
  var FIXED_CEILING = 97;
  var statusEl = root.querySelector("[data-wc-status]");
  var substatusEl = root.querySelector("[data-wc-substatus]");
  var barEl = root.querySelector("[data-wc-bar]");
  var timeoutEl = root.querySelector("[data-wc-timeout]");
  var reloadEl = root.querySelector("[data-wc-reload]");
  if (timeoutEl) timeoutEl.hidden = true;
  var STAGE_KEYS = Object.keys(CEILINGS);
  var ceiling = CONFIG.stages ? CEILINGS.runtime_prepare : FIXED_CEILING;
  var progress = 0;
  var start = Date.now();
  var watchdog = null;
  var showSub = false;
  var reducedMotion = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  function setStage(key) {
    var index = STAGE_KEYS.indexOf(key);
    if (index > 0) setBar(CEILINGS[STAGE_KEYS[index - 1]]);
    ceiling = CEILINGS[key];
    showSub = key === "packages";
    if (!CONFIG.stages) return;
    if (statusEl) statusEl.textContent = (CONFIG.messages && CONFIG.messages[key]) || key;
  }

  function setSub(text) {
    if (!CONFIG.stages || !substatusEl) return;
    substatusEl.textContent = text;
  }

  function setBar(value) {
    if (!barEl) return;
    if (value <= progress) return;
    progress = value;
    barEl.style.setProperty("--wc-progress", String(value / 100));
  }

  function resetWatchdog() {
    if (!CONFIG.timeoutSeconds) return;
    if (watchdog) clearTimeout(watchdog);
    watchdog = setTimeout(function () {
      if (timeoutEl && timeoutEl.hidden && !root.hasAttribute("data-wc-complete")) timeoutEl.hidden = false;
    }, CONFIG.timeoutSeconds * 1000);
  }

  function onProgress(e) {
    var detail = e.detail;
    if (typeof detail !== "string") return;
    if (CONFIG.stages) {
      for (var i = 0; i < STAGES.length; i++) {
        if (STAGES[i][0] === detail) {
          setStage(STAGES[i][1]);
          resetWatchdog();
          return;
        }
      }
      if (showSub) setSub(detail);
    }
    resetWatchdog();
  }

  function onReady() {
    setStage("app_start");
    resetWatchdog();
  }

  if (CONFIG.stages) {
    window.addEventListener("py:progress", onProgress);
    window.addEventListener("py:ready", onReady);
  } else {
    window.addEventListener("py:progress", resetWatchdog);
    window.addEventListener("py:ready", resetWatchdog);
  }

  if (reloadEl) {
    reloadEl.addEventListener("click", function () {
      window.location.reload();
    });
  }

  function applyMountState() {
    if (!CONFIG.selector) return;
    var mount = document.querySelector(CONFIG.selector);
    if (!mount) return;
    mount.setAttribute("aria-busy", "true");
    if (CONFIG.interaction === "inert") mount.setAttribute("inert", "");
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", applyMountState);
  } else {
    applyMountState();
  }

  function trickle() {
    if (root.hasAttribute("data-wc-complete") || !root.isConnected || reducedMotion) return;
    var elapsed = (Date.now() - start) / 1000;
    var target = ceiling * (2 / Math.PI) * Math.atan(elapsed / 6);
    setBar(target);
    requestAnimationFrame(trickle);
  }

  resetWatchdog();
  if (CONFIG.stages) setStage("runtime_prepare");
  trickle();
})();"""


def _loading_controller_script(loading: dict, mode: str, selector: str) -> str:
    messages = dict(_LOADING_DEFAULT_MESSAGES)
    if loading["stages"]:
        messages.update(loading.get("messages") or {})
    config: dict = {
        "stages": loading["stages"],
        "timeoutSeconds": loading["timeout_seconds"],
        "selector": selector,
    }
    if mode == "content":
        config["interaction"] = loading["interaction"]
    if loading["stages"]:
        config["messages"] = messages
    payload = json.dumps(config, ensure_ascii=False).replace("</", "<\\/")
    stages_payload = json.dumps(_LOADING_STAGE_EVENTS).replace("</", "<\\/")
    ceilings_payload = json.dumps(_LOADING_STAGE_CEILINGS).replace("</", "<\\/")
    return (
        _LOADING_CONTROLLER_TEMPLATE.replace("__WC_CONFIG__", payload)
        .replace("__WC_STAGES__", stages_payload)
        .replace("__WC_CEILINGS__", ceilings_payload)
    )


_SPECIAL_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.IGNORECASE)
_HREF_ATTR_RE = re.compile(r'(\bhref\s*=\s*)(["\'])([^"\']*)\2', re.IGNORECASE)


def _append_asset_version(
    url: str,
    base_url: str,
    asset_hashes: dict[str, str] | None,
) -> str:
    if not asset_hashes or not url:
        return url
    url_no_frag, frag_sep, fragment = url.partition("#")
    path_part, _qsep, query = url_no_frag.partition("?")
    if not path_part or path_part.startswith("//") or _SPECIAL_SCHEME_RE.match(path_part):
        return url
    if query and any(k == "v" for k, _ in parse_qsl(query, keep_blank_values=True)):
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
    digest = asset_hashes.get(rel)
    if digest is None:
        return url
    new_query = f"{query}&v={digest}" if query else f"v={digest}"
    return f"{path_part}?{new_query}{frag_sep}{fragment}"


def _rewrite_head_link_hrefs(
    head_html: str,
    base_url: str,
    asset_hashes: dict[str, str] | None,
) -> str:
    if not asset_hashes or not head_html:
        return head_html

    def _rewrite_link_tag(tag_match: re.Match[str]) -> str:
        tag = tag_match.group(0)

        def _rewrite_href(attr_match: re.Match[str]) -> str:
            prefix, quote, raw_href = attr_match.groups()
            unescaped = html_module.unescape(raw_href)
            rewritten = _append_asset_version(unescaped, base_url, asset_hashes)
            if rewritten == unescaped:
                return attr_match.group(0)
            escaped = html_module.escape(rewritten, quote=True)
            return f"{prefix}{quote}{escaped}{quote}"

        return _HREF_ATTR_RE.sub(_rewrite_href, tag, count=1)

    return _LINK_TAG_RE.sub(_rewrite_link_tag, head_html)


def _rewrite_script_attrs(
    attrs: dict[str, str],
    base_url: str,
    asset_hashes: dict[str, str] | None,
) -> dict[str, str]:
    if not asset_hashes or "src" not in attrs:
        return attrs
    src = attrs["src"]
    rewritten = _append_asset_version(src, base_url, asset_hashes)
    if rewritten == src:
        return attrs
    updated = dict(attrs)
    updated["src"] = rewritten
    return updated


def _load_scripts(
    scripts: Scripts,
    *,
    base_url: str = "",
    asset_hashes: dict[str, str] | None = None,
):
    return [
        _HtmlElement(
            "script",
            _rewrite_script_attrs(attrs, base_url, asset_hashes),
            script,
        )
        for attrs, script in scripts
    ]


def _render_plugin_script(
    ps: PluginScript,
    *,
    base_url: str = "",
    asset_hashes: dict[str, str] | None = None,
) -> _HtmlElement:
    attrs = _rewrite_script_attrs(ps.attrs, base_url, asset_hashes)
    if ps.condition is None:
        return _HtmlElement("script", attrs, ps.script)
    target = "document.head" if (ps.in_head or ps.pre_paint) else "document.body"
    if "src" in attrs:
        js_parts: list[str] = [
            "(function(){",
            f"  if ({ps.condition}) {{",
            "    var __wc_s = document.createElement('script');",
        ]
        for key, value in attrs.items():
            escaped = json.dumps(value)
            js_parts.append(f"    __wc_s.setAttribute({json.dumps(key)}, {escaped});")
        if ps.script:
            js_parts.append(f"    __wc_s.onload = function() {{ {ps.script} }};")
        js_parts.append(f"    {target}.appendChild(__wc_s);")
        js_parts.extend(["  }", "})();"])
        return _HtmlElement("script", {}, "\n".join(js_parts))
    if not ps.script:
        return _HtmlElement("script", {})
    js_parts = [
        "(function(){",
        f"  if ({ps.condition}) {{",
        f"    {ps.script}",
        "  }",
        "})();",
    ]
    return _HtmlElement("script", {}, "\n".join(js_parts))


_WCP_JS_GATE_SCRIPT = (
    '(function(){var dce={};var f=function(e){return[false,null,(e&&e.name)?String(e.name):"Error",'
    "(e&&e.message!==void 0)?String(e.message):String(e)]};\n"
    "window.__wcp_js_gate={call:function(o,p,a){try{return[true,o[p].apply(o,a||[]),'','']}catch(e){return f(e)}},\n"
    "set:function(o,p,v){try{o[p]=v;return[true,null,'','']}catch(e){return f(e)}},\n"
    "get:function(o,p){try{return[true,o[p],'','']}catch(e){return f(e)}},\n"
    "construct:function(c,a){try{return[true,Reflect.construct(c,a||[]),'','']}catch(e){return f(e)}},\n"
    "same:function(a,b){return a===b},\n"
    "isNullish:function(v){return v===null||v===undefined},\n"
    "defineCustomElement:function(n,o){try{var tag=String(n).toLowerCase();var obs=[];"
    "if(o){for(var i=0;i<o.length;i++)obs.push(String(o[i]));}"
    "var ex=customElements.get(tag);"
    "if(ex){var prev=ex.__wcp_observed__;"
    "if(Array.isArray(prev)&&prev.length===obs.length&&prev.every(function(v,i){return v===obs[i]})){"
    "dce[tag]=obs.slice();return[true,false,'','']}"
    'throw new Error("Custom element \'"+tag+"\' is already defined with incompatible metadata")}'
    "function WcpElement(){return Reflect.construct(HTMLElement,[],new.target)}"
    "WcpElement.prototype=Object.create(HTMLElement.prototype);"
    "WcpElement.prototype.constructor=WcpElement;"
    "Object.setPrototypeOf(WcpElement,HTMLElement);"
    "Object.defineProperty(WcpElement,'observedAttributes',{get:function(){return obs.slice()}});"
    "WcpElement.__wcp_observed__=obs.slice();"
    "WcpElement.prototype.connectedCallback=function(){if(this.__wcp_cb__)this.__wcp_cb__(this.__wcp_bid__,1,null,null)};"
    "WcpElement.prototype.disconnectedCallback=function(){if(this.__wcp_cb__)this.__wcp_cb__(this.__wcp_bid__,2,null,null)};"
    "WcpElement.prototype.attributeChangedCallback=function(a,ov,nv){if(ov!==nv&&this.__wcp_cb__)this.__wcp_cb__(this.__wcp_bid__,3,a,nv)};"
    "customElements.define(tag,WcpElement);dce[tag]=obs.slice();return[true,true,'','']}catch(e){return f(e)}},\n"
    "getDefinedCustomElements:function(d){try{var res={};"
    "for(var k in dce){if(Object.prototype.hasOwnProperty.call(dce,k))res[k]=dce[k].slice()}"
    "if(d&&typeof d.querySelectorAll==='function'){var els=d.querySelectorAll('*');"
    "for(var i=0;i<els.length;i++){var t=String(els[i].tagName||'').toLowerCase();"
    "if(t.indexOf('-')!==-1&&!Object.prototype.hasOwnProperty.call(res,t)){"
    "var c=customElements.get(t);if(c)res[t]=Array.isArray(c.__wcp_observed__)?c.__wcp_observed__.slice():null}}}"
    "return[true,res,'','']}catch(e){return f(e)}},\n"
    "triggerDownload:function(b,fn,mt){try{var blob=new Blob([b],{type:mt||'application/octet-stream'});"
    "var u=URL.createObjectURL(blob);var a=document.createElement('a');a.href=u;a.download=fn||'download';"
    "a.style.display='none';var host=document.body||document.documentElement;"
    "if(host){host.appendChild(a);a.click();a.remove()}else{a.click()}"
    "setTimeout(function(){try{URL.revokeObjectURL(u)}catch(_){}},60000);return[true,null,'','']}catch(e){return f(e)}},\n"
    "writeClipboard:function(t,cb){try{var s=String(t==null?'':t);"
    "var fb=function(){try{var prev=document.activeElement;var ta=document.createElement('textarea');"
    "ta.value=s;ta.setAttribute('readonly','');ta.style.position='fixed';ta.style.top='-9999px';ta.style.opacity='0';"
    "var host=document.body||document.documentElement;if(!host)return false;host.appendChild(ta);ta.select();"
    "var ok=false;try{ok=!!(document.execCommand&&document.execCommand('copy'))}catch(_){ok=false}"
    "ta.remove();if(prev&&typeof prev.focus==='function'){try{prev.focus()}catch(_){}}return ok}catch(_){return false}};"
    "if(typeof navigator!=='undefined'&&navigator.clipboard&&typeof navigator.clipboard.writeText==='function'){"
    "navigator.clipboard.writeText(s).then(function(){cb(true,null)},function(e){if(fb()){cb(true,null)}"
    "else{cb(false,(e&&e.message!==void 0)?String(e.message):String(e))}})}"
    "else if(fb()){cb(true,null)}"
    "else{cb(false,'Clipboard API unavailable')}return[true,null,'','']}catch(e){return f(e)}},\n"
    "postWithFiles:function(p,m,fl){try{if(fl&&fl.length){var arr=[];for(var i=0;i<fl.length;i++)arr.push(fl[i]);"
    "if(m&&m.ev)m.ev.files=arr}p.postMessage(m);return[true,null,'','']}catch(e){return f(e)}},\n"
    "snapshotDom:function(d,ms){try{var used={'__doc__':1,'__win__':1,'__head__':1,'__body__':1};var res={};"
    "var cRes=function(el){if(!el)return;if(el.getAttribute){var v=(el.getAttribute('data-wc-id')||'').trim();if(v)res[v]=1}"
    "if(el.querySelectorAll){var all=el.querySelectorAll('[data-wc-id]');for(var i=0;i<all.length;i++){var a=(all[i].getAttribute('data-wc-id')||'').trim();if(a)res[a]=1}}};"
    "var ctr=1;var aId=function(n,raw){var c=(raw||'').trim();if(c&&!used[c]){used[c]=1;n.__wcp_id=c;return c}"
    "for(;;){var id='s'+(ctr++);if(!used[id]&&!res[id]){used[id]=1;n.__wcp_id=id;return id}}};"
    "var ids=[],refs=[],pOf={},cIds={'__head__':[],'__body__':[]},inIds={};var hyd=null,mSpec=null;"
    "var hd=d.head,bd=d.body,mEl=d.querySelector(ms);"
    "if(hd){hd.__wcp_id='__head__';cRes(hd)}if(bd){bd.__wcp_id='__body__';cRes(bd)}if(mEl)cRes(mEl);"
    "var wk=function(n,pid,sk){var nt=n.nodeType;if(nt===3||nt===8){var id=aId(n,'');ids.push(id);refs.push(n);pOf[id]=pid;"
    "return{t:nt,id:id,text:n.data==null?'':String(n.data)}}if(nt!==1)return null;var isM=!!(mEl&&n===mEl);"
    "var eid=n.getAttribute('id')||'';if(sk&&!isM&&(eid==='webcompy-loading'||eid==='wc-manifest'))return null;"
    "if(eid==='__webcompy_data__'&&hyd===null&&n.textContent!=null)hyd=String(n.textContent);"
    "var tag=String(n.tagName||'div').toLowerCase();var attrs={},rWc='';var na=n.attributes;"
    "if(na){for(var i=0;i<na.length;i++){var a=na[i];if(a&&a.name){var av=a.value==null?'':String(a.value);attrs[a.name]=av;if(a.name==='data-wc-id')rWc=av}}}"
    "var id=aId(n,rWc);ids.push(id);refs.push(n);pOf[id]=pid;"
    "if(tag==='script'||tag==='template'){cIds[id]=[];var sp={t:1,id:id,tag:tag,attrs:attrs,children:[]};if(eid!=='__webcompy_data__'){sp.inert=true;inIds[id]=true}return sp}"
    "var csk=sk||isM;var csp=[],ci=[];var cn=n.childNodes;if(cn){for(var j=0;j<cn.length;j++){var ch=cn[j];if(ch==null)continue;var cs=wk(ch,id,csk);if(cs!==null){csp.push(cs);ci.push(cs.id)}}}"
    "cIds[id]=ci;var esp={t:1,id:id,tag:tag,attrs:attrs,children:csp};if(isM&&mSpec===null)mSpec=esp;return esp};"
    "var hSnap=[];if(hd&&hd.childNodes){for(var i=0;i<hd.childNodes.length;i++){var ch=hd.childNodes[i];if(ch==null)continue;var cs=wk(ch,'__head__',false);if(cs!==null){hSnap.push(cs);cIds['__head__'].push(cs.id)}}}"
    "var bAttrs={},bCh=[];if(bd){var bna=bd.attributes;if(bna){for(var i=0;i<bna.length;i++){var a=bna[i];if(a&&a.name)bAttrs[a.name]=a.value==null?'':String(a.value)}}"
    "if(bd.childNodes){for(var i=0;i<bd.childNodes.length;i++){var ch=bd.childNodes[i];if(ch==null)continue;var cs=wk(ch,'__body__',false);if(cs!==null){bCh.push(cs);cIds['__body__'].push(cs.id)}}}}"
    "if(mSpec===null&&mEl){mSpec=wk(mEl,'__body__',true);if(mSpec!==null){bCh.push(mSpec);cIds['__body__'].push(mSpec.id)}}"
    "if(hyd===null&&d.getElementById){var de=d.getElementById('__webcompy_data__');if(de&&de.textContent!=null)hyd=String(de.textContent)}"
    "return[true,{snapshot:mSpec,body:{t:1,id:'__body__',tag:'body',attrs:bAttrs,children:bCh},head_snapshot:hSnap,hydration_data:hyd,"
    "mount_id:mSpec?mSpec.id:null,ids_json:JSON.stringify(ids),refs:refs,parent_of_json:JSON.stringify(pOf),"
    "children_ids_json:JSON.stringify(cIds),inert_ids_json:JSON.stringify(inIds)},'','']}catch(e){return f(e)}},\n"
    "postBootWithSnap:function(p,mj,sn){try{var m=JSON.parse(mj);m.snapshot=sn.snapshot;m.body=sn.body;m.head_snapshot=sn.head_snapshot;m.hydration_data=sn.hydration_data;p.postMessage(m);return[true,null,'','']}catch(e){return f(e)}}};})();"
)

_WC_DECLARATIVE_ATTRS: tuple[str, ...] = (
    "data-wc-state",
    "data-wc-bind-attr",
    "data-wc-bind-class",
    "data-wc-bind-text",
    "data-wc-local",
    "data-wc-replay",
)

_WC_BOOLEAN_HTML_ATTRS: frozenset[str] = frozenset(
    {
        "checked",
        "disabled",
        "hidden",
        "inert",
        "multiple",
        "open",
        "readonly",
        "required",
        "selected",
    }
)


def _parse_wc_literal(raw: str) -> Any:
    text = raw.strip()
    if text == "true":
        return True
    if text == "false":
        return False
    if text == "null":
        return None
    try:
        return json.loads(text)
    except Exception:
        return text


def _find_mount_node(doc_root: Any, selector_id: str) -> Any:
    if doc_root is None:
        return None
    stack: list[Any] = [doc_root]
    while stack:
        node = stack.pop()
        if getattr(node, "nodeType", 0) != 1:
            continue
        if node.getAttribute("id") == selector_id:
            return node
        raw_lazy = getattr(node, "_lazy_inner_html", None)
        if raw_lazy is not None and selector_id not in raw_lazy:
            continue
        children = node.childNodes
        for idx in range(children.length - 1, -1, -1):
            stack.append(children[idx])
    return doc_root


def _walk_element_preorder(root: Any) -> list[Any]:
    result: list[Any] = []
    if root is None:
        return result
    stack: list[Any] = [root]
    while stack:
        node = stack.pop()
        if getattr(node, "nodeType", 0) != 1:
            continue
        el_id = node.getAttribute("id")
        if el_id in ("webcompy-loading", "wc-manifest"):
            continue
        result.append(node)
        raw_lazy = getattr(node, "_lazy_inner_html", None)
        if raw_lazy is not None and "data-wc-" not in raw_lazy:
            continue
        children = node.childNodes
        for idx in range(children.length - 1, -1, -1):
            stack.append(children[idx])
    return result


def _parse_wc_state_attr(raw: str, states: dict[str, Any]) -> None:
    stripped = raw.strip()
    if not stripped:
        return
    if stripped.startswith("{"):
        try:
            parsed = json.loads(stripped)
        except Exception:
            return
        if isinstance(parsed, dict):
            for k, v in parsed.items():
                states[str(k)] = v
        return
    for clause in stripped.split(";"):
        item = clause.strip()
        if not item:
            continue
        if "=" in item:
            key, val = item.split("=", 1)
            states[key.strip()] = _parse_wc_literal(val)
        elif ":" in item:
            key, val = item.split(":", 1)
            states[key.strip()] = _parse_wc_literal(val)


def _parse_wc_bind_class_attr(raw: str, nid: str, bindings: list[dict[str, Any]]) -> None:
    stripped = raw.strip()
    if not stripped:
        return
    if stripped.startswith(("{", "[")):
        try:
            parsed = json.loads(stripped)
        except Exception:
            return
        if isinstance(parsed, dict):
            for cls_name, st_key in parsed.items():
                bindings.append({"node_id": nid, "state": str(st_key), "kind": "class", "target": str(cls_name)})
        elif isinstance(parsed, list):
            for item in parsed:
                if isinstance(item, dict):
                    entry = dict(item)
                    entry.setdefault("node_id", nid)
                    entry.setdefault("kind", "class")
                    bindings.append(entry)
        return
    for clause in stripped.split(";"):
        item = clause.strip()
        if not item:
            continue
        if "=" in item:
            cls_name, state_key = item.split("=", 1)
        elif ":" in item:
            state_key, cls_name = item.split(":", 1)
        else:
            continue
        bindings.append(
            {
                "node_id": nid,
                "state": state_key.strip(),
                "kind": "class",
                "target": cls_name.strip(),
            }
        )


def _parse_wc_bind_attr(raw: str, nid: str, bindings: list[dict[str, Any]]) -> None:
    stripped = raw.strip()
    if not stripped:
        return
    if stripped.startswith(("{", "[")):
        try:
            parsed = json.loads(stripped)
        except Exception:
            return
        if isinstance(parsed, dict):
            for attr_name, st_key in parsed.items():
                bindings.append({"node_id": nid, "state": str(st_key), "kind": "attr", "target": str(attr_name)})
        elif isinstance(parsed, list):
            for item in parsed:
                if isinstance(item, dict):
                    entry = dict(item)
                    entry.setdefault("node_id", nid)
                    entry.setdefault("kind", "attr")
                    bindings.append(entry)
        return
    for clause in stripped.split(";"):
        item = clause.strip()
        if not item:
            continue
        if "=" in item:
            lhs, rhs = item.split("=", 1)
            lhs = lhs.strip()
            rhs = rhs.strip()
            explicit_bool = lhs.startswith("bool:")
            target = lhs.removeprefix("bool:")
            has_branch = "?" in rhs
            if has_branch:
                state_key, branch_expr = rhs.split("?", 1)
                state_key = state_key.strip()
                if ":" in branch_expr:
                    true_val, false_val = branch_expr.split(":", 1)
                    bindings.append(
                        {
                            "node_id": nid,
                            "state": state_key,
                            "kind": "attr",
                            "target": target,
                            "true_val": true_val,
                            "false_val": false_val,
                        }
                    )
                else:
                    bindings.append(
                        {
                            "node_id": nid,
                            "state": state_key,
                            "kind": "bool_attr" if explicit_bool else "attr",
                            "target": target,
                            "true_val": branch_expr,
                        }
                    )
            else:
                kind = "bool_attr" if (explicit_bool or target in _WC_BOOLEAN_HTML_ATTRS) else "attr"
                bindings.append({"node_id": nid, "state": rhs, "kind": kind, "target": target})
        elif ":" in item:
            parts = item.split(":")
            if len(parts) == 2:
                bindings.append({"node_id": nid, "state": parts[0].strip(), "kind": "attr", "target": parts[1].strip()})
            elif len(parts) >= 4:
                bindings.append(
                    {
                        "node_id": nid,
                        "state": parts[0].strip(),
                        "kind": "attr",
                        "target": parts[1].strip(),
                        "true_val": parts[2],
                        "false_val": parts[3],
                    }
                )


def _parse_wc_bind_text(raw: str, nid: str, bindings: list[dict[str, Any]]) -> None:
    stripped = raw.strip()
    if not stripped:
        return
    if stripped.startswith("{"):
        try:
            parsed = json.loads(stripped)
        except Exception:
            return
        if isinstance(parsed, dict):
            entry = dict(parsed)
            entry.setdefault("node_id", nid)
            entry.setdefault("kind", "text")
            entry.setdefault("target", "")
            bindings.append(entry)
        return
    if "?" in stripped:
        state_key, branch_expr = stripped.split("?", 1)
        if ":" in branch_expr:
            true_val, false_val = branch_expr.split(":", 1)
            bindings.append(
                {
                    "node_id": nid,
                    "state": state_key.strip(),
                    "kind": "text",
                    "target": "",
                    "true_val": true_val,
                    "false_val": false_val,
                }
            )
            return
    bindings.append({"node_id": nid, "state": stripped, "kind": "text", "target": ""})


def _parse_wc_replay_events(raw: str | None) -> list[str]:
    if not raw:
        return []
    stripped = raw.strip()
    if not stripped:
        return []
    if stripped.startswith("["):
        try:
            parsed = json.loads(stripped)
        except Exception:
            return []
        if isinstance(parsed, list):
            return [str(ev).strip() for ev in parsed if str(ev).strip()]
        return []
    events: list[str] = []
    for part in re.split(r"[,;\s]+", stripped):
        tok = part.strip()
        if tok and tok not in events:
            events.append(tok)
    return events


def _parse_wc_listeners(
    local_raw: str | None,
    replay_raw: str | None,
    nid: str,
    listeners: list[dict[str, Any]],
) -> None:
    replay_events = _parse_wc_replay_events(replay_raw)
    remaining_replays = list(replay_events)

    if local_raw:
        stripped = local_raw.strip()
        if stripped.startswith(("[", "{")):
            try:
                parsed = json.loads(stripped)
            except Exception:
                parsed = None
            items = [parsed] if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
            for item in items:
                if not isinstance(item, dict):
                    continue
                entry = dict(item)
                entry.setdefault("node_id", nid)
                entry.setdefault("mode", "local")
                ev_name = str(entry.get("event", "")).strip()
                if ev_name and ev_name in remaining_replays:
                    entry["also_replay"] = True
                    remaining_replays.remove(ev_name)
                listeners.append(entry)
        else:
            for clause in stripped.split(";"):
                item = clause.strip()
                if not item:
                    continue
                head, sep, _rest = item.partition(":")
                if not sep:
                    continue
                if head.strip() in ("toggle", "set"):
                    parts = item.split(":", 2)
                    ev_name = "click"
                    op = parts[0].strip()
                    state_key = parts[1].strip()
                    action_val = _parse_wc_literal(parts[2]) if len(parts) >= 3 else None
                    has_val = len(parts) >= 3
                else:
                    parts = item.split(":", 3)
                    if len(parts) < 3:
                        continue
                    ev_name = parts[0].strip()
                    op = parts[1].strip()
                    state_key = parts[2].strip()
                    action_val = _parse_wc_literal(parts[3]) if len(parts) >= 4 else None
                    has_val = len(parts) >= 4
                action: list[Any] = [op, state_key, action_val] if op == "set" and has_val else [op, state_key]
                listener: dict[str, Any] = {
                    "node_id": nid,
                    "event": ev_name,
                    "mode": "local",
                    "action": action,
                }
                if ev_name in remaining_replays:
                    listener["also_replay"] = True
                    remaining_replays.remove(ev_name)
                listeners.append(listener)

    for ev_name in remaining_replays:
        listeners.append({"node_id": nid, "event": ev_name, "mode": "replay"})


def _extract_wc_manifest(
    doc_root: Any,
    selector_id: str,
    *,
    app_worker_spec: dict[str, Any],
    loading_spec: dict[str, Any],
) -> dict[str, Any]:
    mount_node = _find_mount_node(doc_root, selector_id)
    elements = _walk_element_preorder(mount_node)

    used_ids: set[str] = set()
    for el in elements:
        existing_id = el.getAttribute("data-wc-id")
        if existing_id and existing_id.strip():
            used_ids.add(existing_id.strip())

    states: dict[str, Any] = {}
    bindings: list[dict[str, Any]] = []
    listeners: list[dict[str, Any]] = []
    counter = 1

    for el in elements:
        if not any(el.getAttribute(attr) is not None for attr in _WC_DECLARATIVE_ATTRS):
            continue
        raw_id = el.getAttribute("data-wc-id")
        if raw_id and raw_id.strip():
            nid = raw_id.strip()
        else:
            while f"wc-{counter}" in used_ids:
                counter += 1
            nid = f"wc-{counter}"
            counter += 1
            used_ids.add(nid)
            el.setAttribute("data-wc-id", nid)

        raw_state = el.getAttribute("data-wc-state")
        if raw_state is not None:
            _parse_wc_state_attr(raw_state, states)

        raw_bind_class = el.getAttribute("data-wc-bind-class")
        if raw_bind_class is not None:
            _parse_wc_bind_class_attr(raw_bind_class, nid, bindings)

        raw_bind_attr = el.getAttribute("data-wc-bind-attr")
        if raw_bind_attr is not None:
            _parse_wc_bind_attr(raw_bind_attr, nid, bindings)

        raw_bind_text = el.getAttribute("data-wc-bind-text")
        if raw_bind_text is not None:
            _parse_wc_bind_text(raw_bind_text, nid, bindings)

        raw_local = el.getAttribute("data-wc-local")
        raw_replay = el.getAttribute("data-wc-replay")
        if raw_local is not None or raw_replay is not None:
            _parse_wc_listeners(raw_local, raw_replay, nid, listeners)

    return {
        "v": 1,
        "states": states,
        "bindings": bindings,
        "listeners": listeners,
        "app_worker": app_worker_spec,
        "loading": loading_spec,
    }


def _build_runtime_preload_links(
    *,
    base_url: str,
    runtime_serving: str,
    runtime_prefix: str,
    wheel_filename: str,
    extra_wheel_filenames: Sequence[str] | None = None,
    runtime_asset_files: Sequence[str] | None = None,
    runtime_mode: str = "pyodide",
    mpy_wheel_filename: str | None = None,
) -> list[_HtmlElement]:
    if runtime_mode == "micropython-worker":
        mpy_links: list[_HtmlElement] = []
        if runtime_serving == "local":
            base_runtime_url = f"{base_url}{runtime_prefix}"
            mpy_links.append(_HtmlElement("link", {"rel": "modulepreload", "href": f"{base_runtime_url}/core.js"}))
            phase1_chunks = sorted(
                rel
                for rel in (runtime_asset_files or ())
                if "/" not in rel
                and (rel.startswith("core-") or rel.startswith("mpy-"))
                and rel.endswith((".js", ".mjs"))
            )
            for chunk in phase1_chunks:
                mpy_links.append(_HtmlElement("link", {"rel": "modulepreload", "href": f"{base_runtime_url}/{chunk}"}))
            mpy_links.append(
                _HtmlElement(
                    "link", {"rel": "modulepreload", "href": f"{base_runtime_url}/micropython/micropython.mjs"}
                )
            )
            mpy_links.append(
                _HtmlElement(
                    "link",
                    {
                        "rel": "preload",
                        "href": f"{base_runtime_url}/micropython/micropython.wasm",
                        "as": "fetch",
                        "crossorigin": "anonymous",
                    },
                )
            )
        else:
            mpy_links.append(_HtmlElement("link", {"rel": "modulepreload", "href": f"{PYSCRIPT_BASE_URL}/core.js"}))
        if mpy_wheel_filename:
            mpy_links.append(
                _HtmlElement(
                    "link",
                    {
                        "rel": "preload",
                        "href": f"{base_url}_webcompy-app-package/{mpy_wheel_filename}",
                        "as": "fetch",
                        "crossorigin": "anonymous",
                    },
                )
            )
        return mpy_links

    archive_urls = [f"{base_url}_webcompy-app-package/{name}" for name in (extra_wheel_filenames or ())]
    archive_urls.append(f"{base_url}_webcompy-app-package/{wheel_filename}")

    links: list[_HtmlElement] = []
    if runtime_serving == "local":
        base_runtime_url = f"{base_url}{runtime_prefix}"
        links.append(_HtmlElement("link", {"rel": "modulepreload", "href": f"{base_runtime_url}/core.js"}))
        core_chunks = sorted(
            rel
            for rel in (runtime_asset_files or ())
            if "/" not in rel and rel.startswith("core-") and rel.endswith((".js", ".mjs"))
        )
        for chunk in core_chunks:
            links.append(_HtmlElement("link", {"rel": "modulepreload", "href": f"{base_runtime_url}/{chunk}"}))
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
    else:
        links.append(_HtmlElement("link", {"rel": "modulepreload", "href": f"{PYSCRIPT_BASE_URL}/core.js"}))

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
    asset_hashes: dict[str, str] | None = None,
    resource_version: str | None = None,
    preloaded_loading_template: str | None = None,
    runtime_asset_files: Sequence[str] | None = None,
    worker_scripts: Mapping[str, str] | None = None,
    worker_packages: Mapping[str, Sequence[str]] | None = None,
    worker_dep_archives: Mapping[str, str] | None = None,
    worker_lockfile_url: str | None = None,
    *,
    runtime_mode: Literal["pyodide", "micropython-worker"] | str = "pyodide",
    mpy_wheel_filename: str | None = None,
    app_worker_script: str | None = None,
    app_var: str = "app",
):
    """Generate the full HTML document for the application.

    Args:
        ctx: Render context providing app config and DI scope.
        app_package_name: Importable name of the app package.
        dev_mode: Whether to inject dev-server reload support.
        prerender: Whether to prerender the app root and inject hydration data.
        wheel_filename: Filename of the app package wheel or zip archive.
        pyodide_package_names: Extra Pyodide packages to include.
        wasm_local_urls: Mapping of package names to local WASM URLs.
        lockfile_url: URL of the Pyodide lock file when serving remotely.
        runtime_serving: How the PyScript runtime is served.
        extra_wheel_filenames: Additional archive filenames to preload.
        app_package_path: Filesystem path of the app package for template resolution.
        pwa_enabled: Whether to inject PWA manifest and worker registration.
        asset_hashes: Optional mapping of relative asset paths (without
            leading slash) to short content hashes appended as ``?v=<hash>``
            to matching same-origin ``<link href>`` and ``<script src>`` URLs.
        resource_version: Optional aggregate digest for allow-listed package
            resources, emitted as ``<meta name="webcompy-resource-version">``
            in non-dev builds.
        preloaded_loading_template: Pre-resolved and pre-validated custom
            loading template markup used without disk reads when provided.
        runtime_asset_files: Optional relative runtime asset filenames
            used to emit version-aware ``<link rel="modulepreload">`` and
            ``<link rel="preload">`` hints in ``<head>``.
        worker_scripts: Optional mapping of registered worker names to generated
            bootstrap script filenames under ``_webcompy-worker/``, emitted as
            ``<meta name="webcompy-workers">`` when non-empty.
        worker_packages: Optional mapping of worker names to package names
            emitted in ``<meta name="webcompy-worker-configs">``.
        worker_dep_archives: Optional mapping of worker names to dependency
            ``.zip`` archive filenames under ``_webcompy-app-package/``.
        worker_lockfile_url: Optional Pyodide lockfile URL forwarded to workers
            with external packages when ``runtime_serving != "local"``.
        runtime_mode: Client runtime topology (``"pyodide"`` or
            ``"micropython-worker"``).
        mpy_wheel_filename: Filename of the MicroPython renderer archive in
            ``_webcompy-app-package/`` when ``runtime_mode == "micropython-worker"``.
        app_worker_script: Filename of the generated App Worker bootstrap script
            under ``_webcompy-worker/`` when ``runtime_mode == "micropython-worker"``.
        app_var: Attribute name holding the application instance in
            ``{app_package_name}.app``.

    Returns:
        Rendered HTML string for the document.

    """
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
            asset_hashes,
            resource_version,
            preloaded_loading_template,
            runtime_asset_files,
            worker_scripts,
            worker_packages,
            worker_dep_archives,
            worker_lockfile_url,
            runtime_mode=runtime_mode,
            mpy_wheel_filename=mpy_wheel_filename,
            app_worker_script=app_worker_script,
            app_var=app_var,
        )
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
        await scheduler.await_pending()
        assert ctx._root is not None
        head_content_html = _rewrite_head_link_hrefs(
            ctx._root._head_element.get_head_content_html(
                extra_pre_paint_html=pre_paint_plugin_html,
                script_attr_rewriter=lambda attrs: _rewrite_script_attrs(attrs, ctx.config.base_url, asset_hashes),
            ),
            ctx.config.base_url,
            asset_hashes,
        )
        scoped_styles_html = ctx._root._head_element.get_scoped_styles_html()
        html_output = html_output.replace("<head>", f"<head>\n{head_content_html}", 1)
        if scoped_styles_html:
            index_css_href = _append_asset_version(
                f"{ctx.config.base_url}_webcompy-ui/index.css",
                ctx.config.base_url,
                asset_hashes,
            )
            index_css_link_html = f'<link rel="stylesheet" href="{html_module.escape(index_css_href, quote=True)}">'
            assert index_css_link_html in html_output
            html_output = html_output.replace(
                index_css_link_html,
                f"{index_css_link_html}\n{scoped_styles_html}",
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
    asset_hashes: dict[str, str] | None = None,
    resource_version: str | None = None,
    preloaded_loading_template: str | None = None,
    runtime_asset_files: Sequence[str] | None = None,
    worker_scripts: Mapping[str, str] | None = None,
    worker_packages: Mapping[str, Sequence[str]] | None = None,
    worker_dep_archives: Mapping[str, str] | None = None,
    worker_lockfile_url: str | None = None,
    *,
    runtime_mode: Literal["pyodide", "micropython-worker"] | str = "pyodide",
    mpy_wheel_filename: str | None = None,
    app_worker_script: str | None = None,
    app_var: str = "app",
):
    if runtime_mode not in ("pyodide", "micropython-worker"):
        raise WebComPyException(
            f"Invalid runtime_mode: {runtime_mode!r}. Valid values: 'pyodide', 'micropython-worker'"
        )
    if runtime_mode == "micropython-worker" and (not mpy_wheel_filename or not app_worker_script):
        raise WebComPyException(
            "runtime_mode='micropython-worker' requires both mpy_wheel_filename and app_worker_script"
        )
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

    runtime_prefix = get_runtime_asset_prefix(PYSCRIPT_VERSION)
    core_js_url = (
        f"{base_url}{runtime_prefix}/core.js" if runtime_serving == "local" else f"{PYSCRIPT_BASE_URL}/core.js"
    )
    core_css_url = (
        f"{base_url}{runtime_prefix}/core.css" if runtime_serving == "local" else f"{PYSCRIPT_BASE_URL}/core.css"
    )

    scripts_head.append(
        (
            {
                "type": "module",
                "src": core_js_url,
            },
            None,
        )
    )

    app_wheel_url = f"{base_url}_webcompy-app-package/{wheel_filename}"
    use_files_zip = wheel_filename.endswith(".zip") and not pyodide_package_names
    if use_files_zip:
        if extra_wheel_filenames:
            files_map: dict[str, str] = {}
            for idx, name in enumerate(extra_wheel_filenames):
                dest_dir = "./_wc_fw/*" if name.startswith("webcompy-") else f"./_wc_extra_{idx}/*"
                files_map[f"{base_url}_webcompy-app-package/{name}"] = dest_dir
            files_map[app_wheel_url] = "./_wc_app/*"
        else:
            files_map = {app_wheel_url: "./*"}
        py_config_dict: dict = {"files": files_map, "experimental_create_proxy": "auto"}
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
        py_config_dict = {"packages": py_packages, "experimental_create_proxy": "auto"}
    if runtime_serving == "local":
        py_config_dict["interpreter"] = f"{base_url}{runtime_prefix}/pyodide/pyodide.mjs"
        py_config_dict["lockFileURL"] = f"{base_url}{runtime_prefix}/pyodide/pyodide-lock.json"
    elif lockfile_url is not None and not use_files_zip:
        py_config_dict["lockFileURL"] = lockfile_url
    py_config = html_module.escape(
        json.dumps(py_config_dict),
        quote=True,
    )
    py_script_lines: list[str] = []
    if ctx.config.profile:
        py_script_lines.append("import time")
        py_script_lines.append("_pyscript_ready = time.perf_counter()")
    if use_files_zip and extra_wheel_filenames:
        import_paths = _split_zip_import_paths(extra_wheel_filenames)
        py_script_lines.append("import sys")
        py_script_lines.append(f"sys.path[:0] = {json.dumps(import_paths)}")
    py_script_lines.append(f"from {app_package_name}.app import app")
    if ctx.config.profile:
        py_script_lines.append('app._profile_data["pyscript_ready"] = _pyscript_ready')
    py_script_lines.append("app.run()")
    py_script = "\n".join(py_script_lines)
    app_loader_html = f'<script type="py" config="{py_config}">\n{py_script}\n</script>'

    scripts_head.extend(ctx.head["script"])
    scripts_body.extend(ctx.scripts)
    plugin_pre_paint_scripts: list[_HtmlElement] = []
    plugin_head_scripts: list[_HtmlElement] = []
    plugin_body_scripts: list[_HtmlElement] = []
    for ps in (*ctx.config.scripts, *app._plugin_manager.scripts):
        rendered_script = _render_plugin_script(ps, base_url=base_url, asset_hashes=asset_hashes)
        if ps.pre_paint:
            plugin_pre_paint_scripts.append(rendered_script)
        elif ps.in_head:
            plugin_head_scripts.append(rendered_script)
        else:
            plugin_body_scripts.append(rendered_script)
    if dev_mode:
        scripts_body.append(
            (
                {"type": "text/javascript"},
                " ".join(
                    (
                        f"var stream = new EventSource('{ctx.config.base_url}_webcompy_reload');",
                        "stream.addEventListener('error', (e) => window.location.reload());",
                    )
                ),
            )
        )
    if pwa_enabled:
        sw_url = f"{base_url}sw.js"
        registration_script = " ".join(
            (
                'if ("serviceWorker" in navigator) {',
                'window.addEventListener("load", function () {',
                f"navigator.serviceWorker.register({json.dumps(sw_url)}, {{ scope: {json.dumps(base_url)} }});",
                "});}",
            )
        )
        scripts_body.append(({"type": "text/javascript"}, registration_script))

    assert ctx._root is not None
    if preloaded_loading_template is not None:
        custom_template: str | None = preloaded_loading_template
    else:
        custom_template = _resolve_loading_template(loading_config["template"], app_package_path)
        if custom_template is not None:
            _validate_loading_template(custom_template)
    if custom_template is not None:
        custom_template = _inject_loading_template_attrs(custom_template, loading_config, loading_mode)
        loading_body: list[ElementChildren] = [
            _HtmlElement("style", {}, _loading_base_css(loading_config, ctx.config.selector)),
            _HtmlElement("div", {"id": "webcompy-loading", "data-wc-template-marker": ""}),
        ]
    else:
        loading_body = [
            _HtmlElement("style", {}, _loading_base_css(loading_config, ctx.config.selector)),
            _Loadscreen(
                loading_mode,
                _loading_structure(loading_config, loading_mode),
                loading_config,
            ),
        ]

    pwa_head_links: list[_HtmlElement] = []
    if pwa_enabled:
        pwa_head_links.append(_HtmlElement("link", {"rel": "manifest", "href": f"{base_url}manifest.webmanifest"}))

    index_css_href = _append_asset_version(f"{base_url}_webcompy-ui/index.css", base_url, asset_hashes)

    meta_elements: list[_HtmlElement] = [
        _HtmlElement("meta", {"name": "color-scheme", "content": "light dark"}),
    ]
    if not dev_mode and resource_version:
        meta_elements.append(
            _HtmlElement("meta", {"name": "webcompy-resource-version", "content": resource_version}),
        )
    if worker_scripts:
        worker_url_map = {
            name: f"{base_url}_webcompy-worker/{filename}" for name, filename in sorted(worker_scripts.items())
        }
        meta_elements.append(
            _HtmlElement(
                "meta",
                {
                    "name": "webcompy-workers",
                    "content": json.dumps(worker_url_map, separators=(",", ":")),
                },
            )
        )

    worker_config_names = sorted(set(worker_packages or ()) | set(worker_dep_archives or ()))
    if worker_config_names:
        worker_configs_map: dict[str, dict[str, object]] = {}
        for name in worker_config_names:
            entry: dict[str, object] = {}
            raw_pkgs = list(worker_packages.get(name, ())) if worker_packages else []
            if raw_pkgs:
                entry["packages"] = [
                    wasm_local_urls[pkg] if wasm_local_urls and pkg in wasm_local_urls else pkg for pkg in raw_pkgs
                ]
                if (
                    runtime_serving != "local"
                    and worker_lockfile_url is not None
                    and (wasm_local_urls is None or any(pkg in wasm_local_urls for pkg in raw_pkgs))
                ):
                    entry["lockFileURL"] = worker_lockfile_url
            archive_name = worker_dep_archives.get(name) if worker_dep_archives else None
            if archive_name:
                entry["files"] = {
                    f"{base_url}_webcompy-app-package/{archive_name}": "./_wc_worker_deps/*",
                }
            if entry:
                worker_configs_map[name] = entry
        if worker_configs_map:
            meta_elements.append(
                _HtmlElement(
                    "meta",
                    {
                        "name": "webcompy-worker-configs",
                        "content": json.dumps(worker_configs_map, separators=(",", ":")),
                    },
                )
            )

    runtime_preload_links = _build_runtime_preload_links(
        base_url=base_url,
        runtime_serving=runtime_serving,
        runtime_prefix=runtime_prefix,
        wheel_filename=wheel_filename,
        extra_wheel_filenames=extra_wheel_filenames,
        runtime_asset_files=runtime_asset_files,
        runtime_mode=runtime_mode,
        mpy_wheel_filename=mpy_wheel_filename,
    )

    body_control_script = (
        _WCP_JS_GATE_SCRIPT
        if runtime_mode == "micropython-worker"
        else _loading_controller_script(loading_config, loading_mode, ctx.config.selector)
    )

    document = _HtmlElement(
        "html",
        ctx._root.html_attrs,
        _HtmlElement(
            "head",
            {},
            _HtmlElement("base", {"href": ctx.config.base_url}),
            *meta_elements,
            _HtmlElement(
                "link",
                {"rel": "stylesheet", "href": index_css_href},
            ),
            _HtmlElement(
                "link",
                {"rel": "stylesheet", "href": core_css_url},
            ),
            *pwa_head_links,
            *runtime_preload_links,
            *_load_scripts(scripts_head, base_url=base_url, asset_hashes=asset_hashes),
            *plugin_head_scripts,
        ),
        _HtmlElement(
            "body",
            body_attrs,
            *loading_body,
            _HtmlElement(
                "script",
                {},
                body_control_script,
            ),
            app_root,
            *_load_scripts(scripts_body, base_url=base_url, asset_hashes=asset_hashes),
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

    if runtime_mode == "micropython-worker":
        loading_spec: dict[str, Any] = {
            "stages": loading_config["stages"],
            "timeout_seconds": loading_config["timeout_seconds"],
            "fade_out_ms": loading_config["fade_out_ms"],
            "selector": ctx.config.selector,
            "mode": loading_mode,
            "interaction": loading_config["interaction"] if loading_mode == "content" else "block",
        }
        if loading_config["stages"]:
            loading_messages = dict(_LOADING_DEFAULT_MESSAGES)
            loading_messages.update(loading_config.get("messages") or {})
            loading_spec["messages"] = loading_messages
        app_worker_spec: dict[str, Any] = {
            "script": f"{base_url}_webcompy-worker/{app_worker_script}",
            "selector": ctx.config.selector,
            "config": py_config_dict,
            "app_var": app_var,
        }
        doc_root_node = dummy_root.childNodes[0] if dummy_root.childNodes.length > 0 else None
        wc_manifest = _extract_wc_manifest(
            doc_root_node,
            selector_id,
            app_worker_spec=app_worker_spec,
            loading_spec=loading_spec,
        )
        manifest_json = json.dumps(wc_manifest, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        mpy_config_dict: dict[str, Any] = {
            "files": {f"{base_url}_webcompy-app-package/{mpy_wheel_filename}": "./*"},
        }
        if runtime_serving == "local":
            mpy_config_dict["interpreter"] = f"{base_url}{runtime_prefix}/micropython/micropython.mjs"
        mpy_config = html_module.escape(
            json.dumps(mpy_config_dict),
            quote=True,
        )
        mpy_script = (
            "import asyncio\n"
            "import js\n"
            "from webcompy._mpy_renderer.boot import boot_hybrid_main\n"
            "async def _wc_boot():\n"
            "    try:\n"
            "        await boot_hybrid_main()\n"
            "    except Exception as _wc_exc:\n"
            "        try:\n"
            "            js.console.error(str(_wc_exc))\n"
            "        except Exception:\n"
            "            pass\n"
            "        try:\n"
            '            _root = js.document.getElementById("webcompy-loading")\n'
            "            if _root is not None:\n"
            '                _to = _root.querySelector("[data-wc-timeout]")\n'
            "                if _to is not None:\n"
            "                    _to.hidden = False\n"
            "        except Exception:\n"
            "            pass\n"
            "asyncio.create_task(_wc_boot())"
        )
        app_loader_html = (
            f'<script type="application/json" id="wc-manifest">{manifest_json}</script>\n'
            f'<script type="mpy" config="{mpy_config}">\n{mpy_script}\n</script>'
        )

    html_output = "<!doctype html>" + dom_port.render_html(dummy_root.childNodes[0])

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
