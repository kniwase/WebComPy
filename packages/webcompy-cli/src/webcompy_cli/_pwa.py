"""Build-time Progressive Web App generation: manifest serialization, precache enumeration, and worker emission.

The framework owns the Service Worker implementation as a vanilla JS
template embedded in this module; the effective PWA configuration is
serialized into it at build time so the worker operates offline from its
first install without fetching any runtime configuration.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from dataclasses import asdict
from typing import TYPE_CHECKING

from webcompy.exception import WebComPyException
from webcompy.ui._styles import UI_STYLES_URL_PREFIX, load_ui_styles_manifest
from webcompy_server._html import PYODIDE_VERSION, get_runtime_asset_prefix
from webcompy_server._runtime_assets import RUNTIME_URL_PREFIX, load_runtime_manifest

if TYPE_CHECKING:
    from collections.abc import Mapping

    from webcompy_cli._build import BuildArtifacts
    from webcompy_cli.config._pwa_config import PWAConfig

MANIFEST_FILENAME = "manifest.webmanifest"
SW_FILENAME = "sw.js"
PWA_OUTPUT_NAMES = frozenset({MANIFEST_FILENAME, SW_FILENAME})
MANIFEST_MEDIA_TYPE = "application/manifest+json"
SW_MEDIA_TYPE = "application/javascript"
RUNTIME_ASSET_PREFIX = f"{get_runtime_asset_prefix(PYODIDE_VERSION)}/"

_DEFAULT_OFFLINE_HTML = (
    '<!doctype html><html><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    "<title>Offline</title>"
    "<style>body{font-family:system-ui,sans-serif;text-align:center;padding:15vmin 24px;color:#333}</style>"
    "</head><body><main><h1>You're offline</h1>"
    "<p>This page is not available without a network connection.</p>"
    "</main></body></html>"
)

_SW_TEMPLATE = """const CONFIG = __WC_PWA_CONFIG__;
const PREFIX = "webcompy-pwa-";
const PRECACHE_NAME = PREFIX + "v-" + CONFIG.version;
const SCOPE_PATH = self.location.pathname.replace(/[^/]*$/, "");
const cachedAt = new Map();

function resolveUrl(url) {
  return new URL(url, self.location.href);
}

function scopeRelative(pathname) {
  return pathname.indexOf(SCOPE_PATH) === 0 ? "/" + pathname.slice(SCOPE_PATH.length) : pathname;
}

function ruleCacheName(index) {
  return PREFIX + "r" + index + "-" + CONFIG.version;
}

function globToRegex(glob) {
  var source = "";
  for (var i = 0; i < glob.length; i++) {
    var char = glob[i];
    if (char === "*") {
      if (glob[i + 1] === "*") {
        source += ".*";
        i++;
      } else {
        source += "[^/]*";
      }
    } else if ("\\\\.[]{}()+-?^$|".indexOf(char) !== -1) {
      source += "\\\\" + char;
    } else {
      source += char;
    }
  }
  return new RegExp("^" + source + "$");
}

function matchRule(url) {
  var rules = CONFIG.runtime || [];
  var pathname = scopeRelative(url.pathname);
  for (var i = 0; i < rules.length; i++) {
    var pattern = rules[i].pattern;
    var matched = pattern.indexOf("*") !== -1
      ? globToRegex(pattern).test(pathname)
      : pathname.indexOf(pattern) === 0;
    if (matched) {
      var rule = {};
      for (var key in rules[i]) rule[key] = rules[i][key];
      rule.cacheName = ruleCacheName(i);
      return rule;
    }
  }
  return null;
}

function isFresh(request, rule) {
  if (!rule.maxAge) return true;
  var stored = cachedAt.get(request.url);
  if (stored === undefined) return true;
  return Date.now() - stored <= rule.maxAge * 1000;
}

async function trimCache(cache, rule) {
  if (!rule.maxEntries) return;
  var keys = await cache.keys();
  if (keys.length <= rule.maxEntries) return;
  var excess = keys.slice(0, keys.length - rule.maxEntries);
  for (var entry of excess) {
    cachedAt.delete(entry.url);
    await cache.delete(entry);
  }
}

async function store(cache, request, response, rule) {
  if (response && response.ok) {
    await cache.put(request, response.clone());
    cachedAt.set(request.url, Date.now());
    await trimCache(cache, rule);
  }
}

async function cacheFirst(request, rule) {
  var cache = await caches.open(rule.cacheName);
  var hit = await cache.match(request);
  if (hit && isFresh(request, rule)) return hit;
  try {
    var fresh = await fetch(request);
    await store(cache, request, fresh, rule);
    return fresh;
  } catch (err) {
    if (hit) return hit;
    throw err;
  }
}

async function networkFirst(request, rule) {
  var cache = await caches.open(rule.cacheName);
  try {
    var fresh = await fetch(request);
    await store(cache, request, fresh, rule);
    return fresh;
  } catch (err) {
    var hit = await cache.match(request);
    if (hit) return hit;
    throw err;
  }
}

async function staleWhileRevalidate(request, rule) {
  var cache = await caches.open(rule.cacheName);
  var hit = await cache.match(request);
  var update = fetch(request)
    .then(function (fresh) {
      return store(cache, request, fresh, rule).then(function () {
        return fresh;
      });
    })
    .catch(function () {
      return null;
    });
  if (hit && isFresh(request, rule)) return hit;
  var fresh = await update;
  if (fresh) return fresh;
  if (hit) return hit;
  return fetch(request);
}

function hasFileExtension(pathname) {
  return pathname.lastIndexOf(".") > pathname.lastIndexOf("/");
}

async function navigationMatch(request) {
  var hit = await caches.match(request, { ignoreSearch: true });
  if (hit) return hit;
  var pathname = new URL(request.url).pathname;
  if (hasFileExtension(pathname)) return undefined;
  return caches.match(pathname.replace(/\\/?$/, "/index.html"));
}

async function offlineResponse() {
  if (CONFIG.fallback) {
    var hit = await caches.match(CONFIG.fallback);
    if (hit) return hit;
  }
  return new Response(CONFIG.offlineHtml, {
    status: 200,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "X-WebComPy-Offline": "fallback",
    },
  });
}

async function handleRequest(request, url) {
  if (request.mode === "navigate") {
    var cached = await navigationMatch(request);
    if (cached) return cached;
    try {
      return await fetch(request);
    } catch (err) {
      return offlineResponse();
    }
  }
  var rule = matchRule(url);
  if (!rule) return fetch(request);
  if (rule.strategy === "network-first") return networkFirst(request, rule);
  if (rule.strategy === "stale-while-revalidate") return staleWhileRevalidate(request, rule);
  return cacheFirst(request, rule);
}

async function precacheEntry(cache, entry) {
  var target = resolveUrl(entry);
  var init = target.origin === self.location.origin ? undefined : { mode: "no-cors" };
  var response = await fetch(new Request(target.href, init));
  if (response.ok || response.type === "opaque") {
    await cache.put(target.href, response);
    return;
  }
  throw new Error("HTTP " + response.status);
}

async function installPrecache() {
  var cache = await caches.open(PRECACHE_NAME);
  var entries = (CONFIG.precache || []).map(function (entry) {
    return precacheEntry(cache, entry).catch(function (err) {
      console.warn("[webcompy-pwa] precache failed:", entry, err);
    });
  });
  await Promise.all(entries);
}

self.addEventListener("install", function (event) {
  event.waitUntil(installPrecache().then(function () {
    return self.skipWaiting();
  }));
});

self.addEventListener("activate", function (event) {
  var keep = [PRECACHE_NAME];
  var rules = CONFIG.runtime || [];
  for (var i = 0; i < rules.length; i++) keep.push(ruleCacheName(i));
  event.waitUntil(
    caches.keys().then(function (names) {
      return Promise.all(names.filter(function (name) {
        return name.indexOf(PREFIX) === 0 && keep.indexOf(name) === -1;
      }).map(function (name) {
        return caches.delete(name);
      }));
    }).then(function () {
      return self.clients.claim();
    })
  );
});

self.addEventListener("fetch", function (event) {
  var request = event.request;
  if (request.method !== "GET") return;
  var url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  event.respondWith(handleRequest(request, url));
});"""


def serialize_manifest(pwa: PWAConfig, base_url: str) -> str:
    """Serialize the PWA manifest configuration to Web App Manifest JSON.

    Args:
        pwa: PWA configuration whose ``manifest`` is serialized.
        base_url: Application base URL (normalized with surrounding
            slashes) used for ``start_url`` and ``scope`` defaults.

    Returns:
        The ``manifest.webmanifest`` document as a JSON string.

    Raises:
        WebComPyException: If no manifest is configured.

    """
    manifest = pwa.manifest
    if manifest is None:
        raise WebComPyException("serialize_manifest requires PWAConfig.manifest to be set")
    data: dict = {
        "name": manifest.name,
        "start_url": base_url if manifest.start_url is None else manifest.start_url,
        "scope": base_url if manifest.scope is None else manifest.scope,
        "display": manifest.display,
    }
    if manifest.short_name is not None:
        data["short_name"] = manifest.short_name
    if manifest.theme_color is not None:
        data["theme_color"] = manifest.theme_color
    if manifest.background_color is not None:
        data["background_color"] = manifest.background_color
    if manifest.icons:
        data["icons"] = [
            {key: value for key, value in asdict(icon).items() if value is not None} for icon in manifest.icons
        ]
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def runtime_entry_urls(cdn_lockfile_url: str | None) -> list[str]:
    """List the known CDN entry URLs of the Python runtime for precaching.

    Args:
        cdn_lockfile_url: URL of the Pyodide lock file when the runtime is
            served from a CDN, or ``None`` when unavailable.

    Returns:
        Absolute URLs of the 5 Pyodide core runtime files and any distinct
        CDN lock file URL.

    """
    from webcompy_cli._runtime_downloader import get_pyodide_runtime_assets
    from webcompy_server._html import PYODIDE_CDN_BASE_URL, PYODIDE_VERSION

    urls = [f"{PYODIDE_CDN_BASE_URL}/{name}" for name in get_pyodide_runtime_assets(PYODIDE_VERSION)]
    if cdn_lockfile_url and cdn_lockfile_url not in urls:
        urls.append(cdn_lockfile_url)
    return urls


def _clean_page_url(rel: str) -> str | None:
    if rel == "index.html":
        return "./"
    if rel.endswith("/index.html"):
        return rel[: -len("index.html")]
    return None


def _is_worker_dep_archive_rel(rel: str) -> bool:
    return rel.startswith("_webcompy-app-package/worker_") and "_deps-" in rel and rel.endswith(".zip")


def build_precache_entries(
    pwa: PWAConfig,
    *,
    dist_dir: pathlib.Path | None = None,
    runtime_asset_files: dict[str, pathlib.Path] | None = None,
    cdn_runtime_urls: list[str] | None = None,
    worker_deferred_sizes: Mapping[str, int] | None = None,
    js_runtime_entries: tuple[str, ...] | None = None,
    css_asset_entries: tuple[str, ...] | None = None,
) -> list[str]:
    """Resolve the precache URL list for a PWA-enabled build or server start.

    With ``precache="none"`` the output directory is not enumerated and no
    build output is included; only a configured ``fallback_path`` remains
    in the manifest so an overridden offline page is still served offline.
    With ``"auto"`` and a ``dist_dir``, build output is enumerated as
    scope-relative paths, each generated page additionally contributes its
    clean URL, and the PWA output files are excluded.
    Runtime files and worker-only heavy assets (worker dependency archives and
    worker-only WASM wheels) are excluded regardless of serving mode unless
    ``precache_runtime`` is enabled, in which case the included set is
    extended with those assets, local runtime URLs, and/or given CDN runtime
    entry URLs and a size warning is logged to stderr. Lightweight
    ``/_webcompy-worker/*.py`` bootstrap scripts and ``_webcompy-runtime/*.js``
    host runtime bundles remain precached under ``precache="auto"``.

    Args:
        pwa: Validated PWA configuration.
        dist_dir: SSG output directory to enumerate, or ``None`` for
            dynamic server mode (no pages to precache).
        runtime_asset_files: Mapping of runtime asset paths (relative to
            the versioned ``_webcompy-assets/{PYODIDE_VERSION}/`` prefix) to on-disk source paths, for
            local runtime serving.
        cdn_runtime_urls: Absolute CDN entry URLs for runtime precaching
            when the runtime is served from a CDN.
        worker_deferred_sizes: Optional mapping of scope-relative worker asset
            paths (worker dependency archives and worker-only local WASM
            wheels) to byte sizes, deferred unless ``precache_runtime`` is enabled.
        js_runtime_entries: Optional scope-relative host runtime bundle paths
            (``_webcompy-runtime/<name>.<hash>.js``) to include under
            ``precache="auto"`` regardless of ``dist_dir``.
        css_asset_entries: Optional scope-relative hashed UI and static CSS
            paths (``_webcompy-ui/<name>.<hash>.css`` and
            ``_webcompy-static/<path>.<hash>.css``) to include under
            ``precache="auto"`` regardless of ``dist_dir``.

    Returns:
        Sorted precache entries (scope-relative paths and absolute URLs).

    """
    if pwa.precache == "none":
        return [pwa.fallback_path] if pwa.fallback_path is not None else []

    runtime_rels = frozenset(f"{RUNTIME_ASSET_PREFIX}{rel}" for rel in runtime_asset_files or {})
    deferred_rels = frozenset((worker_deferred_sizes or {}).keys())
    entries: set[str] = set()
    if js_runtime_entries:
        entries.update(js_runtime_entries)
    if css_asset_entries:
        entries.update(css_asset_entries)
    extra_worker_disk_bytes = 0

    if dist_dir is not None:
        for path in dist_dir.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(dist_dir).as_posix()
            if rel in PWA_OUTPUT_NAMES:
                continue
            is_deferred_worker = rel in deferred_rels or _is_worker_dep_archive_rel(rel)
            if not pwa.precache_runtime and (rel in runtime_rels or is_deferred_worker):
                continue
            if _is_worker_dep_archive_rel(rel) and rel not in deferred_rels:
                extra_worker_disk_bytes += path.stat().st_size
            entries.add(rel)
            clean = _clean_page_url(rel)
            if clean is not None:
                entries.add(clean)

    if pwa.precache_runtime:
        entries.update(runtime_rels)
        entries.update(deferred_rels)
        if cdn_runtime_urls:
            entries.update(cdn_runtime_urls)
        runtime_total = (
            sum(p.stat().st_size for p in runtime_asset_files.values() if p.is_file()) if runtime_asset_files else 0
        )
        worker_total = (sum(worker_deferred_sizes.values()) if worker_deferred_sizes else 0) + extra_worker_disk_bytes
        total = runtime_total + worker_total
        if total > 0 or runtime_asset_files:
            print(
                f"Warning: precache_runtime enabled: the Python runtime "
                f"({total / 1_000_000:.1f} MB) will be precached to device storage.",
                file=sys.stderr,
                flush=True,
            )
        if cdn_runtime_urls:
            print(
                "Warning: precache_runtime enabled with a CDN runtime: only runtime "
                "entry files are precached; offline startup is not guaranteed.",
                file=sys.stderr,
                flush=True,
            )

    if pwa.fallback_path is not None:
        entries.add(pwa.fallback_path)

    return sorted(entries)


def precache_entries_for_artifacts(
    pwa: PWAConfig, artifacts: BuildArtifacts, *, dist_dir: pathlib.Path | None = None
) -> list[str]:
    """Derive precache entries from resolved build artifacts.

    Always includes the scope-relative ``_webcompy-runtime/<name>.<hash>.js``
    host runtime bundles when ``pwa.precache == "auto"``, in both SSG
    (``dist_dir`` provided) and dynamic (``dist_dir=None``) modes.

    Args:
        pwa: Validated PWA configuration.
        artifacts: Resolved build artifacts describing runtime serving.
        dist_dir: SSG output directory to enumerate, or ``None`` for
            dynamic server mode.

    Returns:
        Sorted precache entries.

    """
    runtime_asset_files = artifacts.runtime_asset_files
    cdn_runtime_urls = None
    if pwa.precache_runtime and not runtime_asset_files:
        cdn_runtime_urls = runtime_entry_urls(artifacts.lockfile_url or artifacts.worker_lockfile_url)

    worker_deferred_sizes: dict[str, int] = {}
    for archive_name in (
        *(artifacts.worker_dep_archives or {}).values(),
        *(artifacts.worker_fw_archives or {}).values(),
    ):
        raw = artifacts.app_package_files.get(archive_name) if artifacts.app_package_files else None
        worker_deferred_sizes[f"_webcompy-app-package/{archive_name}"] = len(raw[0]) if raw is not None else 0

    main_wasm_filenames = {
        artifacts.wasm_local_urls[pkg].rsplit("/", 1)[-1]
        for pkg in artifacts.pyodide_package_names
        if artifacts.wasm_local_urls and pkg in artifacts.wasm_local_urls
    }
    for file_name, asset_path in (artifacts.wasm_asset_files or {}).items():
        if file_name not in main_wasm_filenames:
            size = asset_path.stat().st_size if asset_path.is_file() else 0
            worker_deferred_sizes[f"_webcompy-assets/packages/{file_name}"] = size

    js_runtime_entries = (
        tuple(f"{RUNTIME_URL_PREFIX}/{hashed}" for hashed in sorted(load_runtime_manifest().values()))
        if pwa.precache == "auto"
        else None
    )
    css_asset_entries: tuple[str, ...] | None = None
    if pwa.precache == "auto":
        ui_manifest = getattr(artifacts, "ui_css_manifest", None) or load_ui_styles_manifest()
        static_manifest = getattr(artifacts, "static_css_manifest", None) or {}
        css_asset_entries = tuple(
            sorted(
                {
                    *(f"{UI_STYLES_URL_PREFIX}/{hashed}" for hashed in ui_manifest.values()),
                    *(hashed_rel for hashed_rel in static_manifest.values()),
                }
            )
        )

    return build_precache_entries(
        pwa,
        dist_dir=dist_dir,
        runtime_asset_files=runtime_asset_files,
        cdn_runtime_urls=cdn_runtime_urls,
        worker_deferred_sizes=worker_deferred_sizes or None,
        js_runtime_entries=js_runtime_entries,
        css_asset_entries=css_asset_entries,
    )


def _normalize_pattern(pattern: str) -> str:
    if pattern.startswith("/"):
        return pattern
    return "/" + pattern


def generate_sw(pwa: PWAConfig, app_version: str, precache_entries: list[str]) -> str:
    """Generate the framework-owned Service Worker with the build config embedded.

    Runtime rule patterns are normalized to start with a slash so patterns
    written without the leading slash match the scope-relative request
    paths the worker compares against.

    Args:
        pwa: Validated PWA configuration.
        app_version: Application build version embedded in cache names.
        precache_entries: Precache manifest entries.

    Returns:
        The complete ``sw.js`` source with the serialized configuration.

    """
    rules: list[dict] = []
    for rule in pwa.runtime:
        entry: dict = {"pattern": _normalize_pattern(rule.pattern), "strategy": rule.strategy}
        if rule.max_entries is not None:
            entry["maxEntries"] = rule.max_entries
        if rule.max_age is not None:
            entry["maxAge"] = rule.max_age
        rules.append(entry)
    config: dict = {
        "precache": precache_entries,
        "runtime": rules,
        "fallback": pwa.fallback_path,
        "offlineHtml": _DEFAULT_OFFLINE_HTML,
    }
    digest = hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:12]
    config["version"] = f"{app_version}-{digest}"
    payload = json.dumps(config, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return _SW_TEMPLATE.replace("__WC_PWA_CONFIG__", payload)
