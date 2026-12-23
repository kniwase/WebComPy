# pwa-testing Specification

## Purpose

Verification specification for PWA generation and serving: each requirement traces exactly one `REQ-PWA-*` requirement to deterministic pass criteria covering manifest generation, service-worker precaching, runtime caching, and offline fallback behavior.

## Requirements

### Requirement: declarative disabled-by-default verification [TEST-PWA-001]

- **Traces**: `REQ-PWA-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default config field values, disabled build artifact and registration absence, enabled-without-manifest error
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default `PWAConfig` has `enabled=False`, `precache="auto"`, `precache_runtime=False`; a disabled build emits no `manifest.webmanifest`, no `sw.js`, and no registration entry; `enabled=True` without `ManifestConfig` raises an error naming the missing manifest.

#### Scenario: Traced requirement 001 holds

- **WHEN** default and invalid-enabled configurations are constructed and validated
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: manifest generation verification [TEST-PWA-002]

- **Traces**: `REQ-PWA-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; base URL default start_url and scope JSON, manifest route media type serving, head manifest link
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with base URL `/app/` and unset `start_url`/`scope`, serialized JSON has `"start_url": "/app/"` and `"scope": "/app/"`; the server serves it at `manifest.webmanifest` relative to the base URL with media type `application/manifest+json`; rendered head contains `<link rel="manifest" href="/app/manifest.webmanifest">`.

#### Scenario: Traced requirement 002 holds

- **WHEN** an enabled config is serialized, served, and rendered under base URL `/app/`
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: worker template generation verification [TEST-PWA-003]

- **Traces**: `REQ-PWA-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; no unsubstituted placeholder, embedded config JSON equality, sw.js media type and no-cache header
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated `sw.js` contains no unsubstituted template placeholder; its embedded config JSON equals the configured precache list, `/api/` rule with `network-first`, fallback path, and versioned cache prefix; dynamic serving returns media type `application/javascript` with `Cache-Control: no-cache` at `sw.js` relative to the base URL.

#### Scenario: Traced requirement 003 holds

- **WHEN** `sw.js` is generated for a config with one precache entry, one runtime rule, and a fallback path
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: precache enumeration verification [TEST-PWA-004]

- **Traces**: `REQ-PWA-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; auto fixture set and runtime bundles, none empty or fallback set, CDN five core plus lock URL opt-in, local size warning and CDN warning distinction, none plus runtime rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `"auto"` fixture equals `{"./", "index.html", "documents/foo/", "documents/foo/index.html", "app.js"}` (+3 runtime bundles dynamic); `"none"` equals `{}` or `{"offline.html"}`; CDN opt-in equals exactly the 5 core URLs (+distinct lock URL); local warns size, CDN not-guaranteed; `"none"`+runtime raises.

#### Scenario: Traced requirement 004 holds

- **WHEN** precache lists are built under `"auto"`, `"none"`, local and CDN opt-in
- **THEN** every stated pass criterion SHALL hold with exact set equality

### Requirement: runtime caching rules verification [TEST-PWA-005]

- **Traces**: `REQ-PWA-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; same-origin GET dispatch boundary, network-first API offline cache fallback, prefix and glob star depth matching, unmatched and cross-origin passthrough, rule cache isolation and max-entries trimming
- **Pass-Criteria**: The traced behavior SHALL hold exactly: dispatch handles same-origin GET only; `/api/` `network-first` serves the cached response when fetch fails; prefix matches by leading path, `*` one segment, `**` any depth; unmatched and cross-origin requests pass through with no cache store; rule caches differ from precache, and max-entries trims only that rule's cache.

#### Scenario: Traced requirement 005 holds

- **WHEN** the generated worker fetch handler is exercised for matching, unmatched, and cross-origin requests
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: worker update lifecycle verification [TEST-PWA-006]

- **Traces**: `REQ-PWA-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; skipWaiting install and clients claim activate, versioned cache names, old cache deletion and keep set, failing precache warning with install resolution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generated worker calls `skipWaiting` after precache install and `clients.claim()` on activate; precache and rule cache names contain the embedded build version; activate deletes every `webcompy-pwa-` cache not in the current keep set and keeps all current names; one failing precache entry logs a warning and install still resolves.

#### Scenario: Traced requirement 006 holds

- **WHEN** generated worker install and activate handlers run against a fake cache storage with a prior-version cache and one failing entry
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: offline fallback verification [TEST-PWA-007]

- **Traces**: `REQ-PWA-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; unmatched offline navigation status header and fallback body, fallback precache inclusion both modes, precached clean URL cached index response
- **Pass-Criteria**: The traced behavior SHALL hold exactly: unmatched offline navigation returns status `200`, header `X-WebComPy-Offline: fallback`, and the configured fallback body or the embedded default containing `You're offline`; fallback `offline.html` is in the precache set under both modes; a precached clean URL returns the cached `index.html`, not the fallback.

#### Scenario: Traced requirement 007 holds

- **WHEN** offline navigations run with and without a configured fallback, and to a precached clean URL
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: registration scope verification [TEST-PWA-008]

- **Traces**: `REQ-PWA-008`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; base URL sw_url and scope entry, manifest link href, real browser registration scope, default dev server route and entry absence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with base URL `/app/` the page manifest entry equals `{"sw_url": "/app/sw.js", "scope": "/app/"}` and the head link href equals `/app/manifest.webmanifest`; a real browser registration registers `sw.js` with scope `/app/`; under default dev-server settings no `sw.js` route and no registration entry exist.

#### Scenario: Traced requirement 008 holds

- **WHEN** a PWA-enabled page under base URL `/app/` is loaded in a browser, and the dev server runs with default settings
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: worker payload deferral verification [TEST-PWA-009]

- **Traces**: `REQ-PWA-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; auto precache worker bootstrap and main archive inclusion, worker-only WASM and dependency archive exclusion, main-required WASM retention, precache_runtime true inclusion and warned total
- **Pass-Criteria**: The traced behavior SHALL hold exactly: under `"auto"`/`precache_runtime=False` the set includes `/_webcompy-worker/*.py` bootstraps and main archives, excludes worker dependency archives and worker-only WASM wheels, and keeps any main-required WASM wheel; with `True` both excluded kinds are included and counted in the warned total.

#### Scenario: Traced requirement 009 holds

- **WHEN** precache lists are built for a fixture worker app under both `precache_runtime` values
- **THEN** every stated pass criterion SHALL hold with exact set equality
