# Spec Delta

## ADDED Requirements

### Requirement: HYDRATION_DATA_KEY shall be a typed DI key [REQ-HYDRATE-001]

- **Boundary**: `contract`

`HYDRATION_DATA_KEY` SHALL be a typed DI key whose value is the `async_results` section of the transfer payload: a mapping from component transfer id to its async-result entry. Consumers SHALL read that mapping through the key, with `None` as the default when no payload is provided.

#### Scenario: [Contract] HYDRATION_DATA_KEY is importable

- **WHEN** a developer writes `from webcompy.di import HYDRATION_DATA_KEY`
- **THEN** the import SHALL succeed
- **AND** `HYDRATION_DATA_KEY` SHALL be usable as the first argument to `inject()`

### Requirement: has_resolved_data() shall query the transfer payload [REQ-HYDRATE-002]

- **Boundary**: `contract`

`has_resolved_data(component_id)` SHALL return `True` exactly when the injected hydration payload contains an entry for the given component transfer id. With no payload provided, it SHALL return `False` without raising.

#### Scenario: [Contract] has_resolved_data returns True for a transferred component

- **WHEN** `HYDRATION_DATA_KEY` is provided with a payload containing an entry for `"component-1"`
- **AND** `has_resolved_data("component-1")` is called
- **THEN** the return value SHALL be `True`

#### Scenario: [Contract] has_resolved_data returns False for a missing component

- **WHEN** `HYDRATION_DATA_KEY` is provided with a payload that does not contain `"component-x"`
- **AND** `has_resolved_data("component-x")` is called
- **THEN** the return value SHALL be `False`

#### Scenario: [Contract] has_resolved_data returns False when payload is missing

- **WHEN** `HYDRATION_DATA_KEY` is not provided in the DI scope
- **AND** `has_resolved_data("any-id")` is called
- **THEN** the return value SHALL be `False`
- **AND** no exception SHALL be raised

### Requirement: TransferPayload shall include fetches, async_results, signals, and resources [REQ-HYDRATE-003]

- **Boundary**: `contract`

`TransferPayload` SHALL carry `__webcompy_transfer_version__` (default `3`) plus `fetches`, `async_results`, `signals`, and `resources` mappings. Fetch entries hold status code, headers, and body; async-result entries hold state and data; signal entries map attribute names to values; resources map package-relative paths to base64 text.

#### Scenario: [Contract] TransferPayload fields are exposed

- **WHEN** a developer creates a `TransferPayload`
- **THEN** `__webcompy_transfer_version__`, `fetches`, `async_results`, `signals`, and `resources` SHALL be accessible as attributes
- **AND** the default value for `__webcompy_transfer_version__` SHALL be `3`

#### Scenario: [Contract] Serializing a version 3 payload

- **WHEN** a payload containing signals and resources is serialized
- **THEN** the JSON output SHALL include `"__webcompy_transfer_version__": 3`
- **AND** the `"signals"` and `"resources"` keys SHALL be present in the output

#### Scenario: [Contract] Deserializing a version 3 payload

- **WHEN** a version 3 JSON string is deserialized
- **THEN** the resulting payload SHALL have `fetches`, `async_results`, `signals`, and `resources` populated from the JSON

#### Scenario: [Contract] Deserializing a version 2 payload (backward compatibility)

- **WHEN** a version 2 JSON string without a `resources` key is deserialized
- **THEN** the resulting `signals` SHALL be populated from the JSON
- **AND** the resulting `resources` SHALL be an empty dict

#### Scenario: [Contract] Deserializing a version 1 payload (backward compatibility)

- **WHEN** a version 1 JSON string without `signals` or `resources` keys is deserialized
- **THEN** the resulting `signals` SHALL be an empty dict
- **AND** the resulting `resources` SHALL be an empty dict
- **AND** no error SHALL be raised

### Requirement: serialize_payload shall produce HTML-escaped JSON [REQ-HYDRATE-004]

- **Boundary**: `contract`

`serialize_payload(payload)` SHALL return HTML-escaped JSON suitable for embedding in the data script element, escaping special characters in string values. A value the codec cannot encode SHALL be excluded from its section, a warning SHALL be logged, and serialization of the remaining entries SHALL continue.

#### Scenario: [Contract] Serializing a payload with data

- **WHEN** a payload contains fetches and async_results
- **AND** `serialize_payload(payload)` is called
- **THEN** the return value SHALL be a valid JSON string after HTML-unescaping
- **AND** special characters (`<`, `>`, `&`, `"`) in the data SHALL be HTML-escaped

#### Scenario: [Contract] Serializing a payload with non-serializable data

- **WHEN** an async-result entry holds a value that is not JSON-serializable and cannot be codec-encoded
- **THEN** the entry SHALL be excluded from the serialized payload
- **AND** a warning SHALL be logged

### Requirement: deserialize_payload shall validate version and parse JSON [REQ-HYDRATE-005]

- **Boundary**: `contract`

`deserialize_payload(text)` SHALL HTML-unescape and parse JSON, accept transfer versions `1`, `2`, and `3`, codec-decode tagged values, and return `None` for malformed JSON, a non-object document, a missing version, or an unsupported version, without raising to the caller.

#### Scenario: [Contract] Deserializing a valid v1 payload

- **WHEN** a valid JSON string with `__webcompy_transfer_version__: 1` is passed
- **THEN** a payload SHALL be returned with the parsed fields
- **AND** `signals` and `resources` SHALL default to empty dicts

#### Scenario: [Contract] Deserializing a valid v2 payload

- **WHEN** a valid JSON string with `__webcompy_transfer_version__: 2` is passed
- **THEN** a payload SHALL be returned with `fetches`, `async_results`, and `signals` populated from the JSON
- **AND** `resources` SHALL default to an empty dict

#### Scenario: [Contract] Deserializing a valid v3 payload

- **WHEN** a valid JSON string with `__webcompy_transfer_version__: 3` is passed
- **THEN** a payload SHALL be returned with `fetches`, `async_results`, `signals`, and `resources` populated from the JSON

#### Scenario: [Contract] Deserializing an unknown version

- **WHEN** a JSON string with `__webcompy_transfer_version__: 999` is passed
- **THEN** the return value SHALL be `None`

#### Scenario: [Contract] Deserializing malformed JSON

- **WHEN** a malformed JSON string is passed
- **THEN** the return value SHALL be `None`
- **AND** no exception SHALL propagate to the caller

### Requirement: TransferPayload serialization shall use the codec engine [REQ-HYDRATE-006]

- **Boundary**: `contract`

Serialization SHALL codec-encode async-result data, fetch bodies, and signal values before JSON encoding, and deserialization SHALL decode them after parsing, for every accepted payload version. Plain JSON-native values SHALL pass through with no type tags added; a value that cannot be encoded SHALL be dropped with a warning.

#### Scenario: [Contract] AsyncResult data with datetime is transferred correctly

- **WHEN** an async result resolves to a value containing a `datetime` during server rendering
- **AND** the payload is serialized
- **THEN** the datetime SHALL be encoded as `{"__webcompy_type__": "datetime", "__webcompy_value__": "<isoformat>"}`
- **AND** the deserialized value SHALL equal the original `datetime`

#### Scenario: [Contract] AsyncResult data with a dataclass is transferred correctly

- **WHEN** an async result resolves to a dataclass instance during server rendering
- **AND** the payload is serialized
- **THEN** the dataclass SHALL be encoded with its module, class name, and field values
- **AND** the deserialized value SHALL equal the original dataclass instance

#### Scenario: [Contract] Non-serializable value failing the codec is dropped

- **WHEN** an async result resolves to a value the codec cannot encode
- **AND** the payload is serialized
- **THEN** the entry SHALL be dropped from the payload
- **AND** a warning SHALL be logged

#### Scenario: [Contract] Backward compatibility with plain JSON AsyncResult data

- **WHEN** an async result resolves to a plain JSON-native value such as `{"name": "Alice"}`
- **AND** the payload is serialized
- **THEN** the value SHALL pass through the codec unchanged with no type tags added
- **AND** the encoded output SHALL be identical to plain `json.dumps` output

### Requirement: ServerFetchPort shall cache self-site responses [REQ-HYDRATE-007]

- **Boundary**: `contract`

Server-side fetches of self-site URLs SHALL cache textual responses: GET responses by URL, and other methods by method, URL, and body. A repeated identical fetch SHALL return the cached response with no new network request. External-URL responses SHALL NOT be cached, and clearing the cache SHALL force the next fetch to use the network.

#### Scenario: [Contract] Self-site GET response is cached

- **WHEN** a self-site GET fetch for `"/api/data"` is called for the first time
- **THEN** a network request SHALL be made
- **AND** an identical second fetch SHALL return the same response

#### Scenario: [Contract] Self-site GET cache hit

- **WHEN** the same self-site GET fetch is called a second time
- **THEN** the cached response SHALL be returned
- **AND** no network request SHALL be made

#### Scenario: [Contract] External URL is not cached

- **WHEN** an external fetch for `"https://example.com/foo"` is called twice
- **THEN** the second call SHALL make a new network request

#### Scenario: [Contract] clear_cache empties the response cache

- **WHEN** `clear_cache()` is called after a self-site response was cached
- **THEN** the next fetch for that URL SHALL miss the cache and make a network request

### Requirement: ServerFetchPort shall expose transfer data [REQ-HYDRATE-008]

- **Boundary**: `contract`

Transfer fetch data SHALL include only cached self-site textual responses with a non-empty body and a status other than `204`. External, empty, `204`, and non-textual binary responses, including `application/vnd.webcompy.rpc-frame+bin` and `application/vnd.webcompy.rpc-stream+bin`, SHALL be excluded regardless of size.

#### Scenario: [Contract] Transfer data returns only self-site responses

- **WHEN** the cache contains self-site textual JSON responses and external responses and transfer data is collected
- **THEN** the returned mapping SHALL contain only the self-site textual entries

#### Scenario: [Contract] WCPB and binary Content-Type responses are excluded from SSR hydration baking

- **WHEN** a server render performs a JSON RPC call (`Content-Type: application/json`) and a binary RPC call (`Content-Type: application/vnd.webcompy.rpc-frame+bin`)
- **THEN** the transfer data SHALL include the `application/json` entry
- **AND** the transfer data SHALL omit the `application/vnd.webcompy.rpc-frame+bin` entry, so the client fetches the binary payload directly

### Requirement: AsyncResult shall support state restoration [REQ-HYDRATE-009]

- **Boundary**: `contract`

Restoring a transferred async result SHALL set its state to success with the transferred data and no error, without invoking the original async function and without an intermediate loading state.

#### Scenario: [Contract] Restoration sets state to SUCCESS

- **WHEN** a transferred value is restored into an async result
- **THEN** its state SHALL be success
- **AND** its data SHALL equal the transferred value
- **AND** its error SHALL be `None`

#### Scenario: [Contract] Restoration does not call the async function

- **WHEN** a transferred value is restored into an async result
- **THEN** the original async function SHALL NOT be invoked
- **AND** no loading state SHALL be observed

### Requirement: use_async_result shall check the transfer payload first [REQ-HYDRATE-010]

- **Boundary**: `contract`

`use_async_result` SHALL consult the injected hydration payload before scheduling execution, restoring only while the initial hydration window is open and only when the component transfer id has an entry with state `success`. Otherwise the normal pending, loading, then success or error lifecycle SHALL run.

#### Scenario: [Contract] use_async_result restores from payload

- **WHEN** `use_async_result` is called during component setup inside the initial hydration window
- **AND** the payload contains the component transfer id with state `success`
- **THEN** the result SHALL be in success state with the transferred data
- **AND** the async function SHALL NOT be invoked for that restoration

#### Scenario: [Contract] use_async_result falls through to normal lifecycle

- **WHEN** `use_async_result` is called during component setup
- **AND** the component transfer id is not in the transfer payload
- **THEN** the normal pending, loading, then success or error lifecycle SHALL run
- **AND** the async function SHALL be executed

#### Scenario: [Contract] use_async_result does not restore after the hydration window closed

- **WHEN** `use_async_result` is called during client-side navigation after the initial hydration window closed
- **AND** the initial page payload contains an entry for the same component name
- **THEN** the normal pending, loading, then success or error lifecycle SHALL run
- **AND** the async function SHALL be executed

### Requirement: BrowserFetchPort shall populate cache from transfer [REQ-HYDRATE-011]

- **Boundary**: `contract`

The browser fetch port SHALL store transferred fetch entries as cached responses under their transfer keys and SHALL return a matching cached response before any network request. A fetch with no transferred entry SHALL be made against the network.

#### Scenario: [Contract] populate_from_transfer caches responses

- **WHEN** transferred entries are seeded into the browser fetch port, including `"https://api/foo"`
- **THEN** a fetch for `"https://api/foo"` SHALL return the transferred response
- **AND** no network request SHALL be made for that URL

#### Scenario: [Contract] Cache miss makes a network request

- **WHEN** a fetch for `"https://api/not-cached"` is called and the URL is not in the cache
- **THEN** a network request SHALL be made
- **AND** the network response SHALL be returned to the caller

### Requirement: generate_html shall inject the transfer payload [REQ-HYDRATE-012]

- **Boundary**: `contract`

When prerendering produces a rendered app root, HTML generation SHALL collect transfer data, serialize it, and insert `<script type="application/json" id="__webcompy_data__">` at the end of the body, immediately before the Direct Pyodide app-loader scripts. Without prerendering or a rendered root, no data script SHALL be inserted.

#### Scenario: [Contract] SSG output contains the data script tag

- **WHEN** static generation produces an HTML file for a prerendered app
- **THEN** the HTML SHALL contain `<script type="application/json" id="__webcompy_data__">` at the end of the body, before the app-loader scripts
- **AND** the script content SHALL be valid JSON after HTML-unescaping
- **AND** the script content SHALL be HTML-escaped

### Requirement: app.run shall restore transfer data [REQ-HYDRATE-013]

- **Boundary**: `contract`

`app.run()` SHALL read and remove the data script before first render, seed the fetch cache from `fetches`, and provide `async_results`, `signals`, and `resources` via DI keys before setup; missing or invalid SHALL provide none. Async and signal restoration SHALL end at initial-render completion, including for JavaScript-originated callbacks; fetch cache and resources SHALL remain available.

#### Scenario: [Contract] Valid payload is restored during app.run

- **WHEN** `app.run()` is called and the DOM contains a valid `__webcompy_data__` script tag
- **THEN** the browser fetch cache SHALL be seeded with the `fetches` section
- **AND** `HYDRATION_DATA_KEY` SHALL be provided with the `async_results` section
- **AND** `HYDRATION_SIGNAL_DATA_KEY` SHALL be provided with the `signals` section
- **AND** `RESOURCE_DATA_KEY` SHALL be provided with the `resources` section
- **AND** all DI keys SHALL be available during component setup

#### Scenario: [Contract] Missing payload proceeds with empty data

- **WHEN** `app.run()` is called and the DOM does not contain a `__webcompy_data__` script tag
- **THEN** the browser fetch cache SHALL be empty
- **AND** `HYDRATION_DATA_KEY` SHALL NOT be provided
- **AND** `HYDRATION_SIGNAL_DATA_KEY` SHALL NOT be provided
- **AND** `RESOURCE_DATA_KEY` SHALL NOT be provided
- **AND** components SHALL use the normal lifecycle (factories run, async functions execute)

#### Scenario: [Contract] Script tag is removed after reading

- **WHEN** `app.run()` has read the `__webcompy_data__` script tag
- **THEN** the script tag SHALL be removed from the DOM

#### Scenario: [Contract] Signal data available during setup

- **WHEN** a component setup function calls `use_state(lambda: 0)`
- **AND** `HYDRATION_SIGNAL_DATA_KEY` was provided by `app.run()`
- **THEN** `inject(HYDRATION_SIGNAL_DATA_KEY)` SHALL return the signals payload
- **AND** `use_state()` SHALL check the payload for a matching key before running the factory

#### Scenario: [Contract] Signal payload is closed after initial hydration

- **WHEN** the initial hydration render pass has completed
- **AND** a new component setup calls `use_state()`, after client-side navigation or from a JavaScript-originated callback
- **THEN** `use_state()` SHALL NOT restore from `HYDRATION_SIGNAL_DATA_KEY`
- **AND** the factory SHALL run

#### Scenario: [Contract] Payload closes even when the initial render fails

- **WHEN** the initial hydration render pass raises an error
- **THEN** the hydration payload SHALL be closed
- **AND** subsequent component setups SHALL NOT restore from `HYDRATION_SIGNAL_DATA_KEY` or `HYDRATION_DATA_KEY`

#### Scenario: [Contract] Payload closes before loading teardown for non-hydrating apps

- **WHEN** the app runs in the browser with hydration disabled and the initial child render pass has completed
- **THEN** the hydration payload SHALL be closed before the loading-screen fade and lazy-route preload begin
- **AND** component setups running during those post-render startup steps SHALL NOT restore from `HYDRATION_SIGNAL_DATA_KEY` or `HYDRATION_DATA_KEY`

### Requirement: collect_transfer_data shall collect fetches, async_results, signals, and resources [REQ-HYDRATE-014]

- **Boundary**: `contract`

`collect_transfer_data(root)` SHALL assemble `fetches` from the fetch port, `resources` from recorded resources, `async_results` from successful transferable async results, and `signals` from non-computed signal members, keyed by per-instance transfer id. A signal value that cannot be encoded SHALL be dropped at serialization with a warning.

#### Scenario: [Contract] collect_transfer_data gathers all four sections

- **WHEN** `collect_transfer_data(root)` is called after server rendering
- **THEN** the returned payload SHALL have `fetches`, `async_results`, `signals`, and `resources` populated

#### Scenario: [Contract] collect_transfer_data handles components with no signals

- **WHEN** a component has no signal members
- **THEN** that component transfer id SHALL NOT appear in the `signals` mapping

#### Scenario: [Contract] Two instances of the same component produce distinct entries

- **WHEN** the rendered tree contains two instances of one component with transferable state
- **THEN** the `signals` (or `async_results`) section SHALL contain one entry per instance, keyed by distinct transfer ids

### Requirement: serialize_payload and deserialize_payload shall support compressed payloads [REQ-HYDRATE-015]

- **Boundary**: `contract`

`serialize_payload` SHALL accept `compression_threshold`; when the JSON size exceeds the threshold, the payload SHALL be zlib-compressed, base64-encoded, and wrapped in a `__webcompy_compressed__` envelope carrying the transfer version. `deserialize_payload` SHALL detect that flag and decompress; payloads without the flag SHALL parse as plain JSON.

#### Scenario: [Contract] Round-trip compressed payload

- **WHEN** a payload is serialized with compression enabled and its size exceeds the threshold
- **AND** the compressed output is passed to `deserialize_payload()`
- **THEN** the resulting payload SHALL equal the original payload in every section

#### Scenario: [Contract] Uncompressed payload backward compatibility

- **WHEN** `deserialize_payload()` receives a payload without `__webcompy_compressed__`
- **THEN** the payload SHALL be parsed as uncompressed JSON
- **AND** the result SHALL be identical to parsing the same JSON directly

### Requirement: RESOURCE_DATA_KEY shall expose embedded resource bytes to the browser port [REQ-HYDRATE-016]

- **Boundary**: `contract`

`RESOURCE_DATA_KEY` SHALL be a typed DI key holding the resources mapping from package-relative path to base64 text. The browser resource port SHALL resolve a requested path from that mapping, base64-decoding the entry, before issuing any HTTP fetch.

#### Scenario: [Contract] RESOURCE_DATA_KEY importable

- **WHEN** a developer writes `from webcompy.di import RESOURCE_DATA_KEY`
- **THEN** the import SHALL succeed
- **AND** the key SHALL be usable as the first argument to `inject()`

#### Scenario: [Contract] Browser port consumes RESOURCE_DATA_KEY during hydration

- **WHEN** a component loads `"templates/card.html"` and `RESOURCE_DATA_KEY` is provided with a matching entry
- **THEN** the base64-decoded content SHALL be returned
- **AND** no HTTP fetch SHALL be issued

### Requirement: SSR shall populate payload.resources from ServerResourcePort [REQ-HYDRATE-017]

- **Boundary**: `contract`

During SSR/SSG, each render pass SHALL record loaded resources in a resource port scoped to that pass, and collection SHALL copy them into `resources` as base64 text. Failed loads SHALL NOT be recorded, repeated loads of one path SHALL keep a single entry, and resources from other passes SHALL NOT appear.

#### Scenario: [Contract] Loaded resource appears in hydration payload

- **WHEN** an async component in a server-rendered page loads `"templates/card.html"` and the resource file exists
- **THEN** the `__webcompy_data__` script SHALL include `"templates/card.html"` in `resources`
- **AND** the value SHALL be the base64 of the file bytes

#### Scenario: [Contract] Failed load does not appear in payload

- **WHEN** a component loads `"missing.html"` and the load raises
- **THEN** `resources` SHALL NOT contain `"missing.html"` after server rendering

#### Scenario: [Contract] Same resource loaded twice appears once in payload

- **WHEN** two components load `"templates/card.html"` during the same server render pass
- **THEN** `resources` SHALL contain a single entry for `"templates/card.html"`

#### Scenario: [Contract] Previously generated page's resources do not leak

- **WHEN** SSG generates page A loading `documents/a.md` and then page B loading `documents/b.md`
- **THEN** page B `resources` SHALL contain `"documents/b.md"` but NOT `"documents/a.md"` in the default used-transfer mode
- **AND** page A `resources` SHALL contain `"documents/a.md"` only

### Requirement: SSG SHALL support an opt-in full text-resource transfer mode [REQ-HYDRATE-018]

- **Boundary**: `contract`

SSG SHALL support an opt-in `all-text` transfer mode embedding every allow-listed text resource (`.md`, `.markdown`, `.txt`, `.json`, `.csv`, `.yaml`, `.yml`, `.toml`, `.svg`, `.html`, `.xml`) in every page and excluding binary resources, with the default `used` mode embedding only resources loaded by that page. An oversize resource SHALL still be embedded and a warning SHALL be issued.

#### Scenario: [Contract] Full text-resource transfer enabled

- **WHEN** SSG runs with `all-text` mode enabled and the allow-list contains `documents/a.md` through `documents/z.md`
- **THEN** every generated page payload SHALL contain all of those markdown resources
- **AND** the output SHALL be identical regardless of route generation order

#### Scenario: [Contract] Navigation issues no resource fetch in full-transfer mode

- **WHEN** a user lands on a generated page built with `all-text` mode
- **AND** navigates client-side to a page whose component loads an allow-listed text resource
- **THEN** the resource SHALL resolve from the transferred payload or browser cache
- **AND** no request to the resource endpoint SHALL be issued

#### Scenario: [Contract] Binary resources are excluded from full transfer

- **WHEN** the allow-list contains `assets/logo.png` and `all-text` mode is enabled
- **THEN** generated payloads SHALL NOT contain `assets/logo.png`

### Requirement: Payload compression shall apply to the resources field [REQ-HYDRATE-019]

- **Boundary**: `contract`

Payload compression SHALL apply uniformly to the whole version 3 payload, including `resources`, when its size exceeds the configured threshold. No resource-specific compression path SHALL exist.

#### Scenario: [Contract] Large resources trigger compression

- **WHEN** the unencoded payload size exceeds the configured `compression_threshold`
- **THEN** the serialized output SHALL be zlib-compressed and base64-encoded in the `__webcompy_compressed__` envelope
- **AND** decompressing the output SHALL yield JSON containing the `resources` field

## REMOVED Requirements

### Requirement: HYDRATION_DATA_KEY shall be a typed DI key
**Reason**: Replaced by the refreshed `REQ-HYDRATE-001` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-001` in ADDED Requirements above.

### Requirement: has_resolved_data() shall query the transfer payload
**Reason**: Replaced by the refreshed `REQ-HYDRATE-002` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-002` in ADDED Requirements above.

### Requirement: TransferPayload shall include fetches, async_results, signals, and resources
**Reason**: Replaced by the refreshed `REQ-HYDRATE-003` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-003` in ADDED Requirements above.

### Requirement: serialize_payload shall produce HTML-escaped JSON
**Reason**: Replaced by the refreshed `REQ-HYDRATE-004` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-004` in ADDED Requirements above.

### Requirement: deserialize_payload shall validate version and parse JSON
**Reason**: Replaced by the refreshed `REQ-HYDRATE-005` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-005` in ADDED Requirements above.

### Requirement: TransferPayload serialization shall use the codec engine
**Reason**: Replaced by the refreshed `REQ-HYDRATE-006` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-006` in ADDED Requirements above.

### Requirement: ServerFetchPort shall cache self-site responses
**Reason**: Replaced by the refreshed `REQ-HYDRATE-007` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-007` in ADDED Requirements above.

### Requirement: ServerFetchPort shall expose transfer data
**Reason**: Replaced by the refreshed `REQ-HYDRATE-008` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-008` in ADDED Requirements above.

### Requirement: AsyncResult shall support state restoration
**Reason**: Replaced by the refreshed `REQ-HYDRATE-009` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-009` in ADDED Requirements above.

### Requirement: use_async_result shall check the transfer payload first
**Reason**: Replaced by the refreshed `REQ-HYDRATE-010` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-010` in ADDED Requirements above.

### Requirement: BrowserFetchPort shall populate cache from transfer
**Reason**: Replaced by the refreshed `REQ-HYDRATE-011` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-011` in ADDED Requirements above.

### Requirement: generate_html shall inject the transfer payload
**Reason**: Replaced by the refreshed `REQ-HYDRATE-012` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-012` in ADDED Requirements above.

### Requirement: app.run shall restore transfer data
**Reason**: Replaced by the refreshed `REQ-HYDRATE-013` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-013` in ADDED Requirements above.

### Requirement: collect_transfer_data shall collect fetches, async_results, signals, and resources
**Reason**: Replaced by the refreshed `REQ-HYDRATE-014` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-014` in ADDED Requirements above.

### Requirement: serialize_payload and deserialize_payload shall support compressed payloads
**Reason**: Replaced by the refreshed `REQ-HYDRATE-015` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-015` in ADDED Requirements above.

### Requirement: RESOURCE_DATA_KEY shall expose embedded resource bytes to the browser port
**Reason**: Replaced by the refreshed `REQ-HYDRATE-016` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-016` in ADDED Requirements above.

### Requirement: SSR shall populate payload.resources from ServerResourcePort
**Reason**: Replaced by the refreshed `REQ-HYDRATE-017` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-017` in ADDED Requirements above.

### Requirement: SSG SHALL support an opt-in full text-resource transfer mode
**Reason**: Replaced by the refreshed `REQ-HYDRATE-018` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-018` in ADDED Requirements above.

### Requirement: Payload compression shall apply to the resources field
**Reason**: Replaced by the refreshed `REQ-HYDRATE-019` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-HYDRATE-019` in ADDED Requirements above.
