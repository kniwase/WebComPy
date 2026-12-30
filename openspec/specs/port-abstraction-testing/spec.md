# port-abstraction-testing Specification

## Purpose

Verification specification for `port-abstraction`: each requirement traces exactly one `REQ-PORT-*` requirement to deterministic pass criteria. Tier-1 tests use CPython with constructed ports, server ports, and fake browser doubles, without a browser or network. Tier-2 tests require the Direct Pyodide browser harness and are TEST-PORT-002, TEST-PORT-017, TEST-PORT-019, TEST-PORT-020, TEST-PORT-021, TEST-PORT-023, TEST-PORT-027, TEST-PORT-028, TEST-PORT-029, TEST-PORT-035, and TEST-PORT-037, because those criteria observe native DOM, history, registry, socket, stream, channel, worker, layout, or download behavior.

## Requirements

### Requirement: port ABC definitions verification [TEST-PORT-001]

- **Traces**: `REQ-PORT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; six core ABCs and DOMNode import from webcompy.ports, direct ABC instantiation TypeError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the six core ABCs and `DOMNode` import from `webcompy.ports`, and direct instantiation of each core ABC raises `TypeError`.

#### Scenario: Traced requirement 001 holds

- **WHEN** the core ABCs are imported and each is instantiated directly
- **THEN** every stated pass criterion SHALL hold with exact accessibility and exception type

### Requirement: browser port implementations verification [TEST-PORT-002]

- **Traces**: `REQ-PORT-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; browser-main native DOM element/text nodes, FFI create_proxy invocation, location value read, history teardown popstate/proxy cleanup
- **Pass-Criteria**: SHALL hold: in `"browser-main"`, element and text creation return native nodes, FFI `create_proxy` is invoked, history `value` reads the normalized location.

#### Scenario: Traced requirement 002 holds

- **WHEN** the browser DOM, FFI, and history ports run in `"browser-main"` and the history port is then finalized or torn down
- **THEN** every stated pass criterion SHALL hold with exact node kinds, call records, path value, and listener removal
- **AND** Teardown/finalization of `BrowserHistoryPort` removes the `popstate` listener and destroys its proxy.

### Requirement: server port equivalence verification [TEST-PORT-003]

- **Traces**: `REQ-PORT-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; virtual HTML escaping and void tags, attached vs unattached/pseudo-class selector ValueError, httpx fetch, history initial_path, sync server macro task
- **Pass-Criteria**: SHALL hold: virtual elements serialize with escaped text and unclosed void elements, selectors resolve or return `None` or raise `ValueError` for `div:hover`, fetch uses `httpx`, history stores `initial_path`.

#### Scenario: Traced requirement 003 holds

- **WHEN** server DOM, fetch, and history ports are exercised with attached and unattached documents
- **THEN** every stated pass criterion SHALL hold with exact values, exception type, and callback-before-return ordering
- **AND** Server host macro tasks run synchronously.

### Requirement: server cookie emission verification [TEST-PORT-004]

- **Traces**: `REQ-PORT-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; retained cookie attributes, per-write SSR Set-Cookie with cross-context isolation, delete Max-Age=0, SSG/hash-mode omission
- **Pass-Criteria**: The traced behavior SHALL hold exactly: all attributes are retained, SSR emits them per write with no cross-context leakage, `delete` emits `Max-Age=0`, SSG ignores writes, and hash-mode shells emit none.

#### Scenario: Traced requirement 004 holds

- **WHEN** cookies are set and deleted during SSR, SSG, and hash-mode pre-render across two contexts
- **THEN** every stated pass criterion SHALL hold with exact header names, values, counts, and ordering

### Requirement: cookie expires and domain verification [TEST-PORT-005]

- **Traces**: `REQ-PORT-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; omitted expires/domain backward compatibility, browser UTC expires and domain serialization, SSR Set-Cookie Expires/Domain preservation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: omitting `expires` and `domain` preserves prior writes, browser writes include the UTC `expires` string and `domain`, and SSR `Set-Cookie` preserves both attributes.

#### Scenario: Traced requirement 005 holds

- **WHEN** cookie writes run with and without `expires` and `domain` on browser-double and server ports
- **THEN** every stated pass criterion SHALL hold with exact serialized cookie strings

### Requirement: DI keys verification [TEST-PORT-006]

- **Traces**: `REQ-PORT-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; distinct InjectKey imports for core ports and FETCH_MIDDLEWARE_KEY, provide/inject resolution in scope
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each core port key and `FETCH_MIDDLEWARE_KEY` imports as a distinct `InjectKey` from `webcompy.ports` and resolves through `provide()` and `inject()`.

#### Scenario: Traced requirement 006 holds

- **WHEN** the port keys are imported, provided, and injected in one scope
- **THEN** every stated pass criterion SHALL hold with exact key identity and resolved values

### Requirement: DOMNode protocol verification [TEST-PORT-007]

- **Traces**: `REQ-PORT-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; structural DOMNode conformance on raw element double, DOMNodeList length and indexing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a raw element double satisfies `DOMNode` structurally through tree, attribute, listener, dispatch, content, and marker members, and `childNodes` yields a `DOMNodeList` with exact `length` and indexing.

#### Scenario: Traced requirement 007 holds

- **WHEN** protocol members are called on a raw node double and its `childNodes` are indexed
- **THEN** every stated pass criterion SHALL hold with exact return values and list contents

### Requirement: port responsibility scoping verification [TEST-PORT-008]

- **Traces**: `REQ-PORT-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; document-to-DOMPort vs window-to-HostPort scoping, dedicated sub-API/FFI ports without general-port absorption
- **Pass-Criteria**: The traced behavior SHALL hold exactly: document operations resolve to `DOMPort`, window operations to `HostPort`, cookie, history, fetch, and FFI surfaces each resolve to their dedicated ports, and no general port absorbs them.

#### Scenario: Traced requirement 008 holds

- **WHEN** framework operations for each named surface are routed through the injected ports
- **THEN** every stated pass criterion SHALL hold with exact port type per operation

### Requirement: DOM event factory verification [TEST-PORT-009]

- **Traces**: `REQ-PORT-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser-double native Event vs server VirtualDOMEvent, exact type/bubbles/cancelable preservation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the browser port returns an event double carrying the requested type, `bubbles`, and `cancelable`, and the server port returns a `VirtualDOMEvent` with identical values.

#### Scenario: Traced requirement 009 holds

- **WHEN** `create_event` is called on browser-double and server DOM ports with differing flags
- **THEN** every stated pass criterion SHALL hold with exact type and flag equality

### Requirement: DOM comment factory verification [TEST-PORT-010]

- **Traces**: `REQ-PORT-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser-double/server/fake create_comment parity, nodeName #comment and nodeType 8, textContent data equality
- **Pass-Criteria**: The traced behavior SHALL hold exactly: browser-double, server, and testing-fake comment creation each return a `#comment` node whose data equals the input via `textContent`.

#### Scenario: Traced requirement 010 holds

- **WHEN** `create_comment("webcompy-teleport-anchor")` is called on each of the three port kinds
- **THEN** every stated pass criterion SHALL hold with exact name, node type, and data

### Requirement: DOMNode dispatchEvent verification [TEST-PORT-011]

- **Traces**: `REQ-PORT-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; native node dispatchEvent delegation, VirtualDOMNode at-target/bubbling order, stopped propagation and preventDefault False return
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a native node double records delegation to native `dispatchEvent`, and `VirtualDOMNode` runs at-target then bubbling handlers in order, honoring stopped propagation and returning `False` after `preventDefault()`.

#### Scenario: Traced requirement 011 holds

- **WHEN** events are dispatched on a native double and on a virtual parent-child tree
- **THEN** every stated pass criterion SHALL hold with exact call order and return values

### Requirement: DOMEvent protocol location verification [TEST-PORT-012]

- **Traces**: `REQ-PORT-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; DOMEvent export and member surface in webcompy.elements, webcompy.ports ImportError exclusion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `DOMEvent` is importable from `webcompy.elements` exposing all listed members, and importing `DOMEvent` from `webcompy.ports` raises `ImportError`.

#### Scenario: Traced requirement 012 holds

- **WHEN** `DOMEvent` import is executed from `webcompy.elements` and attempted from `webcompy.ports`
- **THEN** `webcompy.elements.DOMEvent` SHALL expose all listed members and `from webcompy.ports import DOMEvent` SHALL raise `ImportError`

### Requirement: AsyncSchedulerPort ABC verification [TEST-PORT-013]

- **Traces**: `REQ-PORT-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; AsyncSchedulerPort webcompy.ports import, schedule/await_pending abstract methods, direct instantiation TypeError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `AsyncSchedulerPort` imports from `webcompy.ports` with `schedule` and `await_pending` as abstract methods, and direct instantiation raises `TypeError`.

#### Scenario: Traced requirement 013 holds

- **WHEN** `AsyncSchedulerPort` is imported, inspected, and instantiated directly
- **THEN** every stated pass criterion SHALL hold with exact abstract method names and exception type

### Requirement: async scheduler implementations verification [TEST-PORT-014]

- **Traces**: `REQ-PORT-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser scheduler non-browser-main WebComPyException guard, ServerAsyncSchedulerPort schedule and await_pending drain
- **Pass-Criteria**: The traced behavior SHALL hold exactly: construction outside `"browser-main"` raises `WebComPyException`, and `ServerAsyncSchedulerPort` schedules a coroutine and drains it through `await_pending`.

#### Scenario: Traced requirement 014 holds

- **WHEN** the browser scheduler is constructed on the server and the server scheduler runs a scheduled coroutine
- **THEN** every stated pass criterion SHALL hold with exact exception type and completed task result

### Requirement: MarkdownPort verification [TEST-PORT-015]

- **Traces**: `REQ-PORT-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; abstract MarkdownPort, DefaultMarkdownParser in browser/server contexts, custom MARKDOWN_PORT_KEY provider override
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `MarkdownPort` is importable and abstract, both render contexts inject a `DefaultMarkdownParser` under `MARKDOWN_PORT_KEY`, and a provided custom parser wins injection.

#### Scenario: Traced requirement 015 holds

- **WHEN** both render contexts are created, injected, and one context provides a custom parser
- **THEN** every stated pass criterion SHALL hold with exact instance types and identities

### Requirement: history classification hook verification [TEST-PORT-016]

- **Traces**: `REQ-PORT-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; effective navigate on_push, popstate on_pop across dispatch paths, same-value no-notify, no-manager unchanged behavior
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an effective navigation calls `on_push` once, a popstate navigation calls `on_pop` once on each dispatch path, same-value navigation calls neither, and no-manager behavior is unchanged.

#### Scenario: Traced requirement 016 holds

- **WHEN** a recording scroll manager observes push, popstate, same-value, and no-manager navigations
- **THEN** every stated pass criterion SHALL hold with exact call counts and path arguments

### Requirement: history URL ownership verification [TEST-PORT-017]

- **Traces**: `REQ-PORT-017`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; history-mode base_url vs hash-mode prefix, redirect replace_url, non-serializable state None fallback, server no-op vs fake recording
- **Pass-Criteria**: The traced behavior SHALL hold exactly: history-mode push records `/myapp/about/`, hash-mode push records `#/about/`, redirects use replace, non-serializable state becomes `None`, server ports do nothing, and fakes record both calls.

#### Scenario: Traced requirement 017 holds

- **WHEN** browser, server, and fake history ports receive push and replace calls in the browser harness
- **THEN** every stated pass criterion SHALL hold with exact recorded URLs and call counts

### Requirement: CustomElementPort ABC verification [TEST-PORT-018]

- **Traces**: `REQ-PORT-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; abstract CustomElementPort without component imports, fake ensure_defined and bind callback forwarding
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `CustomElementPort` is importable and abstract, its module imports no component class, and a fake implementation receives `ensure_defined` and `bind` calls with the supplied callbacks.

#### Scenario: Traced requirement 018 holds

- **WHEN** the ABC is imported and instantiated directly, and a recording implementation is driven
- **THEN** every stated pass criterion SHALL hold with exact exception type and recorded arguments

### Requirement: custom element registry conflict verification [TEST-PORT-019]

- **Traces**: `REQ-PORT-019`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; matching definition-key reuse without re-registering, foreign/differing key WebComPyComponentException rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a matching definition key reuses the existing definition with no second registration, and a foreign or differing key raises `WebComPyComponentException` leaving the definition unchanged.

#### Scenario: Traced requirement 019 holds

- **WHEN** the same name is ensured twice with matching and then differing definition keys in the browser harness
- **THEN** every stated pass criterion SHALL hold with exact registration counts and exception type

### Requirement: EventSourcePort verification [TEST-PORT-020]

- **Traces**: `REQ-PORT-020`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; abstract EventSourcePort, browser native EventSource construction/listener forwarding, cleanup close and listener removal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `EventSourcePort` is importable and abstract, the browser port constructs a native `EventSource` with listeners for the requested types, forwards messages to callbacks, and cleanup closes it and removes listeners.

#### Scenario: Traced requirement 020 holds

- **WHEN** a connection is opened and then cleaned up in the browser harness
- **THEN** every stated pass criterion SHALL hold with exact forwarded events and closed state

### Requirement: WebSocketPort verification [TEST-PORT-021]

- **Traces**: `REQ-PORT-021`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; abstract WebSocketPort, arraybuffer binaryType, text/bytes send and receive forwarding, close listener/proxy cleanup
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `WebSocketPort` is importable and abstract, the browser port sets `binaryType` to `"arraybuffer"`, forwards text and binary `bytes`, sends `str` and `bytes` frames, and `close()` removes listeners and destroys proxies.

#### Scenario: Traced requirement 021 holds

- **WHEN** a socket is opened, sends text and binary frames, receives frames, and is closed in the browser harness
- **THEN** every stated pass criterion SHALL hold with exact frame payloads and cleanup records

### Requirement: FetchPort streaming verification [TEST-PORT-022]

- **Traces**: `REQ-PORT-022`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; pre-iteration status/headers/ok metadata, multi-chunk concatenation and StopAsyncIteration, single-chunk default fallback, idempotent double close()
- **Pass-Criteria**: The traced behavior SHALL hold exactly: metadata is readable before iteration, chunks concatenate to the full text then raise `StopAsyncIteration`, the default stream yields one chunk, and double `close()` aborts without raising.

#### Scenario: Traced requirement 022 holds

- **WHEN** default and fake streaming ports are iterated and closed mid-stream twice
- **THEN** every stated pass criterion SHALL hold with exact chunks, metadata values, and call counts

### Requirement: browser FetchPort streaming verification [TEST-PORT-023]

- **Traces**: `REQ-PORT-023`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; incremental streaming method/headers/body passthrough, split multi-byte UTF-8 reassembly, close() abort signal and reader cancel
- **Pass-Criteria**: The traced behavior SHALL hold exactly: incremental reads pass method, headers, and body unchanged, a code point split across chunks reassembles without corruption, and `close()` aborts the signal and cancels the reader.

#### Scenario: Traced requirement 023 holds

- **WHEN** a streaming response with split UTF-8 bytes is consumed and closed in the browser harness
- **THEN** every stated pass criterion SHALL hold with exact decoded text and abort records

### Requirement: fetch text and binary bodies verification [TEST-PORT-024]

- **Traces**: `REQ-PORT-024`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; byte-identical bytes and str request bodies, deterministic bytes-body cache keys
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `bytes` and `str` bodies reach a recording transport byte-for-byte identical, and two identical `bytes` POSTs against a caching port share one cache entry.

#### Scenario: Traced requirement 024 holds

- **WHEN** binary and text POSTs run against a recording transport and a caching fake port
- **THEN** every stated pass criterion SHALL hold with exact transported bytes and cache entry identity

### Requirement: fetch middleware wrapping verification [TEST-PORT-025]

- **Traces**: `REQ-PORT-025`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; zero-middleware wrapper parity and delegation (transfer/cache/close/self-site/noop), dynamic post-registration middleware effect
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with no middleware the wrapper equals the bare port result and delegates transfer, cache, close, self-site, and `noop`, and a later registration changes subsequent request results.

#### Scenario: Traced requirement 025 holds

- **WHEN** requests run through an unwrapped port, a zero-middleware wrapper, and the wrapper after registration
- **THEN** every stated pass criterion SHALL hold with exact delegated values and result equality

### Requirement: fetch middleware DI key verification [TEST-PORT-026]

- **Traces**: `REQ-PORT-026`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; FETCH_MIDDLEWARE_KEY export in webcompy.ports, distinct per-context registry instances in browser and server contexts
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `FETCH_MIDDLEWARE_KEY` imports from `webcompy.ports` alongside the port keys, and browser and server contexts each inject a fresh registry under that key.

#### Scenario: Traced requirement 026 holds

- **WHEN** both render contexts are created and the key is injected in each
- **THEN** every stated pass criterion SHALL hold with exact registry types and distinct instances

### Requirement: static-element bulk creation verification [TEST-PORT-027]

- **Traces**: `REQ-PORT-027`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; hook-less custom port fallback, single-text direct creation vs bounded template clone cache, server-mode ServerDOMPort resolution
- **Pass-Criteria**: SHALL hold exactly: a hook-less custom port falls back to standard creation, one browser instance parses one template and clones it for the second rendering, single-text elements skip template parsing, and the server environment resolves `ServerDOMPort`.

#### Scenario: Traced requirement 027 holds

- **WHEN** static subtrees render through custom, browser, and server DOM ports in the browser harness
- **THEN** every stated pass criterion SHALL hold with exact template counts, clone identity, and port types

### Requirement: worker port verification [TEST-PORT-028]

- **Traces**: `REQ-PORT-028`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; worker spawn/close ready transition and proxy cleanup, bridge_peer MessageChannel req_id/lease_id transfer, ServerWorkerPort noop
- **Pass-Criteria**: The traced behavior SHALL hold exactly: spawn then close flips `ready` from `True` to `False` and destroys proxies, `bridge_peer` transfers a fresh `MessageChannel` pair with `req_id` and `lease_id`, and the server port spawns nothing with `noop` true.

#### Scenario: Traced requirement 028 holds

- **WHEN** browser connections are spawned, bridged, and closed, and the server port spawns once in the browser harness
- **THEN** every stated pass criterion SHALL hold with exact transfer records, readiness values, and call counts

### Requirement: network ports worker scope verification [TEST-PORT-029]

- **Traces**: `REQ-PORT-029`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; browser-worker instantiation without window/document across all three network ports, server environment WebComPyException
- **Pass-Criteria**: The traced behavior SHALL hold exactly: all three browser network ports construct in `"browser-worker"` without `window` or `document` access, and each raises `WebComPyException` in the `"server"` environment.

#### Scenario: Traced requirement 029 holds

- **WHEN** the three ports are constructed in a worker scope and in the server environment in the browser harness
- **THEN** every stated pass criterion SHALL hold with exact success, delegation target, and exception type

### Requirement: StoragePort verification [TEST-PORT-030]

- **Traces**: `REQ-PORT-030`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; abstract StoragePort, ServerStoragePort noop=True None/no-op defaults, browser-double null-key storage event subscriber notification
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `StoragePort` is abstract, the server port returns `None` with `noop` true and no-op mutations and unsubscribe, and a browser double dispatching a null-key event notifies every subscriber once.

#### Scenario: Traced requirement 030 holds

- **WHEN** the ABC is instantiated directly, the server port is mutated, and a fake storage event is dispatched
- **THEN** every stated pass criterion SHALL hold with exact exception type, return values, and callback counts

### Requirement: BlobUrlPort verification [TEST-PORT-031]

- **Traces**: `REQ-PORT-031`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; abstract BlobUrlPort, ServerBlobUrlPort noop=True empty-string returns for non-empty and empty bytes, safe revoke
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `BlobUrlPort` is abstract, and `ServerBlobUrlPort` has `noop` true, returns `""` for `b"abc"` and for empty bytes, and revoke never raises.

#### Scenario: Traced requirement 031 holds

- **WHEN** the ABC is instantiated directly and the server port creates and revokes URLs
- **THEN** every stated pass criterion SHALL hold with exact exception type and empty-string returns

### Requirement: IndexedDBPort verification [TEST-PORT-032]

- **Traces**: `REQ-PORT-032`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; StorageQuotaError export, ServerIndexedDBPort noop=True None get, empty keys, no-op put/delete/clear
- **Pass-Criteria**: The traced behavior SHALL hold exactly: awaiting server `get` returns `None`, `keys` returns `[]`, `put`, `delete`, and `clear` complete with `noop` true, and `StorageQuotaError` is importable from `webcompy.ports`.

#### Scenario: Traced requirement 032 holds

- **WHEN** every server IndexedDB method is awaited and the error type is imported
- **THEN** every stated pass criterion SHALL hold with exact return values and no raised exception

### Requirement: stream_bytes verification [TEST-PORT-033]

- **Traces**: `REQ-PORT-033`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default single-chunk stream_bytes, fake binary stream preserving invalid UTF-8 bytes, idempotent mid-stream double close()
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the default `stream_bytes` yields `fetch()` content as one raw chunk, a fake binary stream preserves invalid UTF-8 bytes exactly, and mid-stream double `close()` aborts idempotently.

#### Scenario: Traced requirement 033 holds

- **WHEN** default and fake byte streams are iterated with binary chunks and closed twice
- **THEN** every stated pass criterion SHALL hold with exact chunk bytes and abort counts

### Requirement: single-pass binary fetch verification [TEST-PORT-034]

- **Traces**: `REQ-PORT-034`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; non-textual octet-stream response single arrayBuffer() read, zero clone()/text() calls, empty text and raw bytes content
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a non-textual response records zero `clone()` and zero `text()` calls, one `arrayBuffer()` read, `text == ""`, and `content` equal to the raw bytes.

#### Scenario: Traced requirement 034 holds

- **WHEN** `BrowserFetchPort.fetch` runs against a recording browser-double response with an octet-stream type
- **THEN** every stated pass criterion SHALL hold with exact call counts and response fields

### Requirement: bounding rect verification [TEST-PORT-035]

- **Traces**: `REQ-PORT-035`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; mounted browser element eight-key float BoundingClientRect vs virtual node all-zero float values
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a mounted browser node returns float values for all eight keys matching its live layout box, and a virtual node returns `0.0` for every key.

#### Scenario: Traced requirement 035 holds

- **WHEN** the measurement is awaited on a mounted browser node and on a virtual node in the browser harness
- **THEN** every stated pass criterion SHALL hold with exact keys, float types, and server zero values

### Requirement: FilePort verification [TEST-PORT-036]

- **Traces**: `REQ-PORT-036`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; dataTransfer.files and target.files LocalFile extraction, absent payload empty list, ServerFilePort noop=True empty/False defaults
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a browser-double event with `dataTransfer.files` or target files yields one `LocalFile` per handle, an absent payload yields `[]`, and the server port returns `[]` and `False` with `noop` true.

#### Scenario: Traced requirement 036 holds

- **WHEN** extraction runs on browser-double and server ports with present and absent file payloads
- **THEN** every stated pass criterion SHALL hold with exact wrapper counts, names, and booleans

### Requirement: DownloadPort verification [TEST-PORT-037]

- **Traces**: `REQ-PORT-037`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; browser anchor download click with deferred timer revokeObjectURL (no sync revoke), ServerDownloadPort noop=True zero I/O
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the browser port clicks an `<a download>` anchor with the given filename and defers `revokeObjectURL` to the timer with no synchronous revoke, and the server port has `noop` true with no I/O.

#### Scenario: Traced requirement 037 holds

- **WHEN** a download is triggered in the browser harness and on the server port under a controlled timer
- **THEN** every stated pass criterion SHALL hold with exact anchor attributes, click count, and revoke timing order

### Requirement: TransitionPort verification [TEST-PORT-038]

- **Traces**: `REQ-PORT-038`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser-main vs non-browser guard, server enabled=False no-op, async resolve_computed_style delegation
- **Pass-Criteria**: SHALL hold: `TransitionPort` and `TRANSITION_PORT_KEY` import from `webcompy.ports`; `BrowserTransitionPort()` raises `WebComPyException` outside `"browser-main"`.

#### Scenario: Traced requirement 038 holds

- **WHEN** `TransitionPort` exports, browser environment guard, and `ServerTransitionPort` methods are exercised
- **THEN** every stated pass criterion SHALL hold with exact equality
- **AND** `ServerTransitionPort.enabled` is `False` with empty `get_property_value` and `resolve_computed_style` delegation matching `get_computed_style`.

### Requirement: MediaQueryPort verification [TEST-PORT-039]

- **Traces**: `REQ-PORT-039`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser-main guard, server `False`/no-op, `prefers_dark`/`prefers_reduced_motion`/`matches`, `subscribe` teardown
- **Pass-Criteria**: SHALL export from `webcompy.ports`, guard `"browser-main"`, delegate `matchMedia` and remove listeners on unsubscribe, and return `False`/no-op on server.

#### Scenario: Traced requirement 039 holds

- **WHEN** `MediaQueryPort` exports, browser environment guard, `matches()`, `subscribe()` teardown, and `ServerMediaQueryPort` queries are exercised
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: ClipboardPort verification [TEST-PORT-040]

- **Traces**: `REQ-PORT-040`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; exports, `"browser-main"` / missing `navigator.clipboard` `WebComPyException`, server `noop=True`
- **Pass-Criteria**: SHALL import from `webcompy.ports`, raise `WebComPyException` outside `"browser-main"` or without `navigator.clipboard`, and return `None` (`noop=True`) on server.

#### Scenario: Traced requirement 040 holds

- **WHEN** `ClipboardPort` exports, browser environment and missing-clipboard guards, and `ServerClipboardPort.write_text` are exercised
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: DOMPort XML-namespaced element creation verification [TEST-PORT-041]

- **Traces**: `REQ-PORT-041`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; fallback, `createElementNS`, `namespaceURI` (`None`/XHTML/`""`→`None`), `render_html` case, HTML void/raw, HTML `nodeName`
- **Pass-Criteria**: SHALL hold: fallback; `createElementNS`; exact `namespaceURI` (`""`→`None`); non-HTML case; void/raw HTML-only; HTML `nodeName` uppercased.

#### Scenario: Traced requirement 041 holds

- **WHEN** SVG (`linearGradient`), MathML (`mrow`), explicit `""` (`customTag`), non-HTML `<br>`/`<style>` via `render_html()`, HTML (`div`), `Text`/`Comment`, and a subclass lacking `create_element_ns` run
- **THEN** delegation, `namespaceURI` (incl. `""`→`None` per DOM §4.5), non-HTML case preservation (incl. `render_html()`), HTML/XHTML-gated void/raw-content serialization, HTML `nodeName` `"DIV"`, and fallback behavior SHALL match pass criteria exactly
